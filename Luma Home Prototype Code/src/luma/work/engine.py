"""The execution engine: Luma plans the work, hands each step to a specialist agent, checks it, and delivers.

A request becomes a plan of steps. Luma (the orchestrator) spots the deliverables it asks for (research,
a financial model, a deck, a website, graphics, code, a game, a 3D model, a package) and orders them so
each specialist gets what it needs from the steps before it: the research feeds the model, the model's
numbers feed the deck's charts, the brand colors feed the website. Unusual requests are planned by the
brain instead.

Each step: the specialist (research, data, document, design, coding or QA agent) fills in its studio's
structured output; the studio builds real files; its checks run; anything that fails goes back to the
specialist with the reason, and it tries again. Progress is saved after every step, so a run that's
interrupted (Luma restarted, the laptop closed) picks up where it stopped. Steps that don't need each other run at once,
each its own specialist (`Engine._swarm`). Steps are rebuilt from scratch
when resumed, which is safe: studios only write files inside the project. Running code needs the owner's
OK wherever the operating system can't sandbox it.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time

from luma.work import knowledge, sandbox
from luma.work.studios import registry
from luma.work.studios.base import check

ROLES = {
    "research": "You are Luma's research agent. Find what's true from real sources, cite them by number, and say where they disagree. Never invent a number or a source.",
    "data": "You are Luma's data agent. Build on the research and the owner's files. Use real numbers where you have them and state every assumption plainly.",
    "document": "You are Luma's document agent. Write finished, specific, persuasive content someone could read today, using the real findings and numbers from earlier steps. No placeholders.",
    "design": "You are Luma's design agent. Clean, modern and on-brand: use the brand name and colors decided earlier and real words from the research, never generic filler.",
    "coding": "You are Luma's coding agent. Write complete, working, tested files. When something failed, fix the cause shown in the error; never hide or skip the error.",
    "qa": "You are Luma's QA agent. Make sure every deliverable opens and does what was asked.",
    "extract": "You are Luma's data agent, reading documents. Copy what each document says exactly; leave a blank rather than guess.",
    "video": "You are Luma's video agent. Write for the ear: short, plain sentences a friend would say out loud, true to the research, with one clear idea on screen at a time.",
}
AGENT_FOR = {"research": "research", "analyze_data": "data", "financial_model": "data", "document": "document", "deck": "document", "website": "design",
             "graphics": "design", "model3d": "design", "code": "coding", "game": "coding", "package": "qa", "video": "video", "video_edit": "video", "extract": "data", "spreadsheet": "data"}
DETECT = [
    ("extract", r"\b(?:pull|extract|grab|copy|collect)\b[^.]{0,80}\b(?:from|out of|in)\b[^.]{0,30}\b(?:invoices?|receipts?|pdfs?|documents?|docs|files|"
                r"statements?|bills?|forms?|contracts?|resumes?|cvs|reviews|scans?|paperwork)\b|\b(?:invoices?|receipts?|statements?|bills?|resumes?|"
                r"contracts?|pdfs?|documents?|paperwork)\b[^.]{0,40}\b(?:into|to|in) (?:a |an |one )?(?:spreadsheet|sheet|excel|table|csv)\b", "Pull it into a spreadsheet"),
    ("research", r"\bresearch|\bcompetitors?\b|\bcompetition\b|\bmarket\b|\blook into\b|\bfind out\b|\bsources?\b|\banaly[sz]e (?:the |this |my )?(?:idea|business|market|industry)", "Research the idea and the competition"),
    ("analyze_data", r"\b(?:analy[sz]e|summari[sz]e|crunch|dig into)\b.{0,40}\b(?:spreadsheet|csv|excel|xlsx|data|table|sales|numbers)\b|\.(?:csv|xlsx)\b", "Analyze the data"),
    ("financial_model", r"\bfinancials?\b|\bprojections?\b|\bforecast|\bp&l\b|profit and loss|revenue model|unit economics|break.?even|budget model", "Build the financial model"),
    # A spreadsheet made from one of Luma's templates (Dec 10): asked for as a spreadsheet, or by what it is.
    ("spreadsheet", r"\bspreadsheet\b|\bexcel\b|\bxlsx\b|\bworkbook\b|\b(?:monthly|annual|yearly|household|family|wedding|travel|trip|event|party) budget\b|\binvoice\b|"
                    r"\btime ?sheet\b|\b(?:price )?quote for\b|\b(?:expense|habit|bill|subscription|sales|order|job|goals?|issue|bug|donation) (?:tracker|log)\b|"
                    r"\b(?:inventory|gradebook|grade book|attendance sheet|meal planner|chore chart|packing list|guest list|content calendar|study planner|"
                    r"workout log|reading log|mileage log|risk register|decision matrix|shift schedule|price list|cash ?flow|profit and loss|net worth|"
                    r"debt payoff|savings (?:goal|tracker|plan))\b|"
                    # Dec 10, the second round of templates
                    r"\b(?:baby|feeding|sleep|pet|pet care|health|medication|car|fuel) log\b|\b(?:gift|vendor|supplier|college|apartment) list\b|"
                    r"\bseating (?:chart|plan)\b|\bsign[- ]?up (?:sheet|list)\b|\b(?:sales )?pipeline\b|\bpayroll\b|\brun of show\b|"
                    r"\bhome inventory\b|\bwatch ?list\b|\bweekly planner\b|\bmoving checklist\b|\bsplit (?:the )?(?:bills|rent|expenses|costs)\b|"
                    r"\bbill split\b|\bwho owes (?:me|what)\b|\brecipe cost|\bhow much each recipe costs\b|\bgarden planner\b|\bplanting schedule\b|"
                    r"\b(?:renovation|remodel) budget\b|\btax deductions?\b|\bcommissions?\b|\b(?:pto|time off|vacation day) tracker\b|"
                    r"\bvolunteer (?:schedule|roster)\b|\bteam stats\b|\bpricing calculator\b|\b(?:income|client|project) tracker\b|"
                    r"\btrack my (?:freelance )?income\b|\bcompare (?:the )?(?:apartments|colleges)\b", "Build the spreadsheet"),
    ("graphics", r"\bgraphics?\b|\blogo\b|\bbrand(?:ing)?\b|social (?:media )?posts?|\bbanners?\b|\bmockups?\b|\bicons?\b|visual assets", "Design the brand graphics"),
    ("document", r"\breport\b|business plan|\bdocument\b|\bdocx\b|\bword (?:doc|file|summary|version)|\bpdf\b|\bmemo\b|\bproposal\b|one.?pager|one.?page (?:summary|brief|report)|executive summary|white ?paper|write.?up|\bresume\b|\bcv\b|cover letter|"
                 r"\b(?:business|recommendation|resignation|complaint|thank[- ]you|offer|reference) letter\b|\bletter of\b|meeting (?:minutes|agenda)|press release|job description|"
                 r"lesson plan|\bsyllabus\b|statement of work|\bnewsletter\b|blog post|\bessay\b|\bitinerary\b|\bfaq\b|\bbio\b|user guide|"
                 r"(?:creative|project) brief|incident report|performance review|\bpolicy\b|operating procedure|grant (?:proposal|application)|"
                 # Dec 10, the second round of templates: agreements, letters, speeches, school and home papers
                 r"\bnda\b|non-?disclosure|confidentiality agreement|\blease\b|rental agreement|tenancy agreement|roommate agreement|bill of sale|"
                 r"loan agreement|promissory note|\b(?:service|client|freelance) (?:agreement|contract)\b|\bcontract\b|"
                 r"\b(?:a|an|the|my) (?:\w+ )?(?:letter|note) (?:to|for|excusing|asking|about|disputing)\b|\bletter to\b|\b(?:condolence|sympathy|apology|"
                 r"cancellation|dispute|invitation|donation|absence|excuse|sick) (?:letter|note|card)\b|\bnote excusing\b|\b(?:insurance )?claim letter\b|\binsurance claim\b|\bspeech\b|\btoast\b|"
                 r"\beulogy\b|\bobituary\b|\bvows\b|personal statement|college (?:application )?essay|statement of purpose|\bswot\b|handbook|"
                 r"\b(?:product|etsy|ebay|amazon|shop) (?:listing|description)\b|\bstudy guide\b|\bbirth plan\b|questions for my doctor|"
                 r"doctor(?:'s)? (?:visit|appointment) notes|\b(?:baby ?sitter|pet sitter|house sitter|nanny) (?:notes|instructions)\b|notes for the (?:baby ?sitter|sitter|nanny)|"
                 r"\b(?:video|youtube|podcast|tiktok|reel) (?:script|outline)\b|podcast script|artist statement|short story|bedtime story|"
                 r"\bask(?:ing)? for a (?:raise|higher salary)\b|accept(?:ing)? (?:a|the) (?:job )?offer", "Write the document"),
    ("deck", r"\b\d{1,2}[- ]slides?\b|\bdeck\b|power ?point|\bpptx\b|\bpresentation\b|\bslides\b|\bpitch\b|\bslideshow\b", "Create the PowerPoint deck"),
    ("website", r"\bwebsite\b|\bweb ?site\b|landing page|web page|homepage|\bsite\b", "Build the website"),
    ("code", r"\bscript\b|\bprogram\b|\bpython\b|\bjavascript\b|\bapi\b|\bcli\b|\bbot\b|\bautomation\b|\bbackend\b|\b(?:write|build|code) (?:me )?(?:an? )?(?:app|tool|calculator|converter)\b", "Write and test the code"),
    ("game", r"\bgame\b|\bplatformer\b|\bgodot\b|\bunity\b|\bunreal\b|\bplayable\b", "Build the game"),
    ("model3d", r"\b3d\b|\b3-d\b|\bcad\b|\bblender\b|\bopenscad\b|\bstl\b|\bprintable\b|\benclosure\b|\bbracket\b", "Design the 3D model"),
    ("video_edit", r"\b(?:edit|cut|trim|caption|subtitle|reframe|shorten|tighten|clean up)\b[^.]{0,40}\b(?:video|clip|footage|recording|vlog)\b|"
                   r"\b(?:video|clip|footage|recording)\b[^.]{0,30}\b(?:vertical|9 ?: ?16|captions?|subtitles?|shorter|trim(?:med)?|for (?:tiktok|reels|shorts))\b", "Edit the video"),
    ("video", r"\bexplainer\b|\b(?:make|create|generate|produce|build|do) (?:me |us )?(?:an? |the |my )?(?:short |quick |little |\d+[- ]minute )?"
              r"(?:narrated |animated |youtube |tiktok )?video (?:about|explaining|on|that explains|of how)\b|\bvideo (?:explaining|that explains)\b|"
              r"\bexplain\b[^.]{2,60}\b(?:in|as|with) a video\b|\bvoice ?over video\b", "Make the explainer video"),
    ("package", r"\bpackage\b|\bzip\b|\bbundle\b|all (?:the |of the )?files|deliver (?:it|them|everything)", "Package everything"),
]
ORDER = [tool for tool, _, _ in DETECT]
NEEDS = {"research": [], "analyze_data": [], "financial_model": ["research", "analyze_data"], "graphics": ["research"],
         "document": ["research", "analyze_data", "financial_model"], "deck": ["research", "analyze_data", "financial_model", "graphics"],
         "website": ["research", "graphics", "financial_model"], "code": ["research"], "game": [], "model3d": [], "video_edit": [], "video": ["research"], "extract": [], "spreadsheet": ["research", "analyze_data"],
         "package": None}
WIDTH = 3   # specialists at once on one run, unless told otherwise
STATES = ("pending", "running", "done", "attention", "waiting", "skipped", "stopped")


def detect(request):
    """The deliverables a request asks for, in a sensible order."""
    lowered = request.lower()
    found = [tool for tool, pattern, _ in DETECT if re.search(pattern, lowered)]
    if "code" in found and ("website" in found or "game" in found) and not re.search(r"\b(?:script|program|python|api|cli|bot|backend)\b", lowered):
        found.remove("code")
    if "video" in found and "video_edit" in found and not re.search(r"\b(?:my|this|the attached|our) (?:video|clip|footage|recording)\b", lowered):
        found.remove("video_edit")  # "make an explainer video and make it vertical": the explainer makes both shapes itself
    if "extract" in found and "spreadsheet" in found and re.search(r"\bsplit\b", lowered):
        found.remove("extract")       # splitting the bills in a sheet isn't pulling bills out of files
    if "spreadsheet" in found and ({"extract", "analyze_data", "financial_model"} & set(found)):
        found.remove("spreadsheet")   # pulling files into a sheet, analysing one, or a financial model: those studios make their own workbook
    if "spreadsheet" in found and "document" in found and re.search(r"\binvoice\b|\bquote for\b", lowered) and not re.search(r"\b(?:report|memo|letter|proposal|document)\b", lowered):
        found.remove("document")      # "an invoice as a pdf" is still the invoice
    if "spreadsheet" in found and "graphics" in found and re.search(r"\b(?:invoice|quote|estimate|bill)\b[^.]{0,30}\bfor\b", lowered) \
            and not re.search(r"\b(?:design|make|create|draw)\b[^.]{0,20}\b(?:logo|graphics?|banner|icons?|brand)", lowered):
        found.remove("graphics")      # "an invoice for the logo design work": the logo is what's billed, not what to make
    if "code" in found and "document" in found and re.search(r"\b(?:video|youtube|podcast|tiktok|reel)s? (?:script|outline)\b", lowered):
        found.remove("code")          # a script for a video is something to say, not a program
    if "research" in found and found == ["research"] and re.search(r"\breport\b|\bwrite\b", lowered):
        found.append("document")
    return found


def plan_from(request, tools):
    titles = {tool: title for tool, _, title in DETECT}
    if len([t for t in tools if t != "package"]) >= 2 and "package" not in tools:
        tools = tools + ["package"]
    steps = []
    for tool in ORDER:
        if tool not in tools:
            continue
        needs = [s["n"] for s in steps] if NEEDS[tool] is None else [s["n"] for s in steps if s["tool"] in NEEDS[tool]]
        steps.append({"n": len(steps) + 1, "title": titles[tool], "agent": AGENT_FOR[tool], "tool": tool, "task": request, "needs": needs, "state": "pending"})
    return steps


def compact(data, limit=3500):
    """An earlier step's results, short enough to hand to the next specialist."""
    if not data:
        return ""
    keep = dict(data)
    if "findings" in keep:
        keep["findings"] = [{"claim": f["claim"], "sources": f["sources"]} for f in keep["findings"][:12]]
        keep["sources"] = [f"[{s['id']}] {s['title']}" for s in keep.get("sources", [])[:12]]
    for noisy in ("profile", "level", "browser", "played", "renders", "runs", "compiled", "included"):
        keep.pop(noisy, None)
    out = json.dumps(keep, ensure_ascii=False, default=str)
    return out if len(out) <= limit else out[:limit] + "…"


class Context:
    """What a studio can use while it works on one step."""

    def __init__(self, engine, project, run, step, cancel):
        self.engine, self.project, self.run, self.step, self.cancel = engine, project, run, step, cancel
        self.request, self.task = run["request"], step.get("task") or run["request"]
        self.folder = engine.projects.folder(project["id"])
        self.can_render = engine.render

    # brains and the web
    def ask(self, prompt, fields, name, tier="heavy"):
        if self.cancel.is_set():
            raise InterruptedError("Stopped.")
        return self.engine.think(ROLES.get(self.step["agent"], "") + "\n\n" + prompt, fields, name, tier, self.cancel)

    def search(self, query):
        return self.engine.search(query) if self.engine.search else []

    def read(self, url):
        return self.engine.read(url) if self.engine.read else ""

    def picture(self, query):
        """A real photograph for a slide, saved in this project: {"path", "credit"}, or None (pictures are off, nothing
        was found, or the search failed: a deck is built without it)."""
        if not self.engine.picture or self.cancel.is_set():
            return None
        try:
            return self.engine.picture(query, self.path("deck/pictures"))
        except Exception:
            return None

    def knowledge(self, query):
        return knowledge.Index(self.folder).refresh().search(query, limit=4)

    def progress(self, message):
        self.engine.emit({"type": "progress", "project": self.project["id"], "run": self.run["id"], "step": self.step["n"], "message": str(message)[:300]})
        self.step.setdefault("log", []).append(str(message)[:300])
        self.step["log"] = self.step["log"][-20:]

    # files in the project
    def path(self, rel):
        return self.engine.projects.path(self.project["id"], rel)

    def write(self, rel, data):
        return self.engine.projects.write(self.project["id"], rel, data)

    def exists(self, rel):
        try:
            return self.path(rel).is_file()
        except ValueError:
            return False

    def read_text(self, rel):
        return self.engine.projects.read(self.project["id"], rel, limit=2_000_000)

    def files(self):
        return self.engine.projects.files(self.project["id"])

    # what came before
    def input(self, tool):
        done = [s for s in self.run["steps"] if s["tool"] == tool and s.get("state") in {"done", "attention"} and s.get("data")]
        return done[-1]["data"] if done else None

    def has_input(self, tool):
        return self.input(tool) is not None

    def run_steps(self):
        return self.run["steps"]

    # risky things wait for the owner
    def allow_code(self):
        return self.engine.code_allowed(self.project["id"])


class Engine:
    def __init__(self, projects, think=None, search=None, read=None, render=True, approver=None, clock=time.time, studios=None, width=None, picture=None):
        self.projects = projects
        self._think = think          # (prompt, fields, name, tier, cancel) -> dict | None
        self.search = search         # (query) -> [{"title","url","snippet","excerpt"}]
        self.read = read             # (url) -> page text
        self.picture = picture       # (query, folder) -> {"path", "credit"} | None: a freely licensed photograph, when the owner has pictures on
        self.render = render and self._browser_ok()
        self.approver = approver     # (question) -> bool, for a person at a terminal
        self.clock = clock
        self.studios = studios or registry()
        self.listeners = []
        self.active = {}             # project id -> cancel event
        self.lock = threading.Lock()
        self.saving = threading.Lock()
        # How many specialists work at once on one run (LUMA_AGENTS_AT_ONCE). A brain on this machine still answers
        # one at a time (its own lock); what runs side by side is the searching, reading, building and checking.
        self.width = int(width or os.environ.get("LUMA_AGENTS_AT_ONCE") or WIDTH)

    @staticmethod
    def _browser_ok():
        if os.environ.get("LUMA_WORK_NO_BROWSER") == "1":
            return False
        import importlib.util
        return importlib.util.find_spec("playwright") is not None

    # -- events ------------------------------------------------------------------
    def emit(self, event):
        for listener in list(self.listeners):
            try:
                listener(event)
            except Exception:
                pass

    def think(self, prompt, fields, name, tier, cancel):
        if not self._think:
            return None
        try:
            return self._think(prompt, fields, name, tier, cancel)
        except InterruptedError:
            raise
        except Exception as error:
            self.emit({"type": "progress", "message": f"The brain couldn't answer: {str(error)[:160]}"})
            return None

    def code_allowed(self, project_id):
        if sandbox.contained():
            return True
        project = self.projects.get(project_id)
        if project.get("code_ok"):
            return True
        if self.approver and self.approver("Luma wants to run the code it wrote for this project. This computer can't fully sandbox it "
                                           "(it runs with no keys and time limits, but could reach the network). Allow code runs for this project?"):
            self.projects.save(project, code_ok=True)
            return True
        return False

    def allow_code(self, project_id):
        return self.projects.save(self.projects.get(project_id), code_ok=True)

    # -- planning ------------------------------------------------------------------
    def plan(self, project, request, cancel=None):
        tools = detect(request)
        if tools:
            return plan_from(request, tools)
        answer = self.think(
            "Plan this project as a few steps. Each step names which specialist does it (agent), which studio tool it uses, what exactly to do (task), "
            "and the numbers of earlier steps it needs. Studios: research (web research with citations), analyze_data (a spreadsheet in the project), "
            "financial_model, document (Word, from Luma's templates), deck (PowerPoint, from Luma's templates), spreadsheet (Excel, from Luma's templates, "
            "with live formulas), website, code, game, model3d, graphics, package (zip everything; last).\n"
            f"Project: {project['name']}. {project.get('brief', '')}\nRequest: {request}",
            {"steps": "plan"}, "work.plan", "heavy", cancel or threading.Event())
        steps = []
        for raw in (answer or {}).get("steps") or []:
            tool = raw.get("tool")
            if tool not in self.studios:
                continue
            n = len(steps) + 1
            steps.append({"n": n, "title": str(raw.get("title") or self.studios[tool].title)[:90], "agent": AGENT_FOR[tool], "tool": tool,
                          "task": str(raw.get("task") or request)[:1500], "needs": [int(x) for x in raw.get("needs") or [] if isinstance(x, int) and 0 < x < n],
                          "state": "pending"})
        return steps[:12] or plan_from(request, ["research", "document"])

    # -- running -------------------------------------------------------------------
    def start(self, project_id, request, cancel=None, resume=None):
        """Plan (or pick up) a run and work through it. Returns the finished run."""
        project = self.projects.get(project_id)
        cancel = cancel or threading.Event()
        with self.lock:
            if project_id in self.active:
                raise ValueError("Luma is already working on this project. Stop it first, or wait.")
            self.active[project_id] = cancel
        try:
            if resume:
                run = next((r for r in project.get("runs", []) if r["id"] == resume), None)
                if not run:
                    raise ValueError("That run doesn't exist.")
                run.update(state="running", resumed=self.clock())
            else:
                run = {"id": os.urandom(4).hex(), "request": " ".join(str(request).split())[:4000], "state": "planning", "started": self.clock(), "steps": []}
                self._save(project_id, run)
                self.emit({"type": "planning", "project": project_id, "run": run["id"]})
                run["steps"] = self.plan(project, run["request"], cancel)
                run["state"] = "running"
            self._save(project_id, run)
            self.emit({"type": "plan", "project": project_id, "run": run["id"], "steps": [{k: s[k] for k in ("n", "title", "agent", "tool")} for s in run["steps"]]})
            step = self._swarm(project_id, run, cancel)
            if step is not None:
                run["state"] = "waiting"
                run["summary"] = step.get("summary")
                self._save(project_id, run)
                self.emit({"type": "waiting", "project": project_id, "run": run["id"], "step": step["n"], "message": step.get("summary")})
                return run
            if cancel.is_set():
                run["state"] = "stopped"
                for step in run["steps"]:
                    if step["state"] in {"pending", "running"}:
                        step["state"] = "stopped" if step["state"] == "running" else step["state"]
                run["summary"] = "Stopped. Finished steps are kept; pick it back up any time."
            else:
                run["state"] = "done"
                run["summary"] = self._summary(run)
            run["finished"] = self.clock()
            self._save(project_id, run)
            self.emit({"type": "done", "project": project_id, "run": run["id"], "state": run["state"], "summary": run["summary"]})
            return run
        finally:
            with self.lock:
                self.active.pop(project_id, None)

    @staticmethod
    def _needs(run, step):
        """The steps this one waits for. Packaging waits for everything before it, whatever a plan says; a step saved
        before plans said what they need waits for everything before it, as runs always did."""
        if step["tool"] == "package" or "needs" not in step:
            return [s["n"] for s in run["steps"] if s["n"] < step["n"]]
        return list(step["needs"])

    def _swarm(self, project_id, run, cancel):
        """Every step whose needs are finished runs at once, each its own specialist in its own thread, up to `width`
        at a time: the research and the spreadsheet don't wait for each other, the deck waits for both. A step that
        waits for the owner stops new ones starting; the ones already going finish. Returns that step, or None.
        A step counts as finished whatever its state (one that needs a look doesn't hold the rest back), as it did when
        steps ran one by one. With width 1 the order is the one they always ran in."""
        steps = {s["n"]: s for s in run["steps"]}
        left = [s["n"] for s in run["steps"] if s.get("state") not in {"done", "skipped"}]
        finished, going, waiting = set(), {}, []
        turn = threading.Condition()

        def ready(n):
            return all(m not in left or m in finished for m in self._needs(run, steps[n]))

        def work(n):
            try:
                self._step(project_id, run, steps[n], cancel)
            finally:
                with turn:
                    finished.add(n)
                    going.pop(n, None)
                    if steps[n].get("state") == "waiting":
                        waiting.append(steps[n])
                    turn.notify_all()

        with turn:
            while True:
                if not cancel.is_set() and not waiting:
                    for n in left:
                        if len(going) >= max(1, self.width):
                            break
                        if n not in finished and n not in going and ready(n):
                            going[n] = threading.Thread(target=work, args=(n,), daemon=True, name=f"luma-agent-{steps[n]['agent']}-{n}")
                            going[n].start()
                if not going:
                    break
                turn.wait()
        return waiting[0] if waiting else None

    def stop(self, project_id):
        event = self.active.get(project_id)
        if event:
            event.set()
        return bool(event)

    def _step(self, project_id, run, step, cancel):
        studio = self.studios[step["tool"]]
        project = self.projects.get(project_id)
        ctx = Context(self, project, run, step, cancel)
        step.update(state="running", started=self.clock(), checks=[], files=[], log=[])
        self._save(project_id, run)
        self.emit({"type": "step", "project": project_id, "run": run["id"], "step": step["n"], "state": "running", "title": step["title"], "agent": step["agent"]})
        started = time.time()
        args, failures, result = None, [], None
        try:
            for attempt in range(getattr(studio, "retries", 1) + 1):
                if cancel.is_set():
                    break
                if attempt == 0 or (args is not None and failures):
                    fresh = self._ask_studio(ctx, studio, step, run, failures if attempt else None)
                    if fresh is None and attempt:
                        break  # no brain to fix it: keep what we have
                    args = fresh if fresh is not None else (args if args is not None else studio.fallback(ctx, step["task"]))
                if args is None:
                    failures = [check("a brain to do this step", False, "No brain answered, and this step can't be done without one. Turn on the local model or a cloud brain.")]
                    break
                try:
                    result = studio.make(ctx, args)
                    result.checks = studio.check(ctx, result)
                    failures = result.failures()
                except PermissionError as error:
                    step.update(state="waiting", summary=str(error), approval="code")
                    self._log(project_id, run, step, "waiting", time.time() - started, False, str(error))
                    return
                except (ValueError, KeyError, TypeError) as error:
                    failures = [check("valid input", False, str(error)[:300])]
                    result = None
                ctx.progress(("Checks passed" if not failures else "Checks failed: " + "; ".join(f["check"] for f in failures)) + (f" (try {attempt + 1})" if attempt else ""))
                if not failures:
                    break
        except InterruptedError:
            step.update(state="stopped", summary="Stopped while working on this.")
            return
        except Exception as error:  # a bug or a missing library shouldn't sink the whole run
            failures = [check("finished without errors", False, f"{type(error).__name__}: {str(error)[:300]}")]
        if result is not None:
            step.update(files=result.files, summary=result.summary, data=self._trim(result.data), checks=result.checks)
        else:
            step.update(checks=failures, summary="Couldn't finish: " + "; ".join(f["detail"] or f["check"] for f in failures)[:400])
        step["state"] = "done" if result is not None and not failures else ("stopped" if cancel.is_set() else "attention")
        step["seconds"] = round(time.time() - started, 1)
        self._log(project_id, run, step, step["state"], step["seconds"], step["state"] == "done", step.get("summary", ""))
        self._save(project_id, run)
        self.emit({"type": "step", "project": project_id, "run": run["id"], "step": step["n"], "state": step["state"], "title": step["title"],
                   "summary": step.get("summary"), "files": step.get("files", []), "checks": step.get("checks", [])})

    def _ask_studio(self, ctx, studio, step, run, failures):
        if not studio.fields:
            return studio.fallback(ctx, step["task"])
        project = ctx.project
        earlier = [s for s in run["steps"] if s["n"] in step.get("needs", []) and s.get("data")]
        notes = [n["text"] for n in project.get("notes", [])]
        prompt = [f"Project: {project['name']}." + (f" {project['brief']}" if project.get("brief") else ""), f"The whole request: {run['request']}"]
        if notes:
            prompt.append("Decisions the owner approved (follow them): " + "; ".join(notes))
        for s in earlier:
            prompt.append(f"Result of step {s['n']} ({s['title']}): {s.get('summary', '')}\n{compact(s.get('data'))}")
        prompt.append(f"Your step: {step['title']}. {step['task'] if step['task'] != run['request'] else ''}".strip())
        prompt.append(studio.description)
        brief = studio.brief(ctx, step["task"]) if hasattr(studio, "brief") else ""
        if brief:
            prompt.append(brief)
        if failures:
            prompt.append("The last attempt didn't pass these checks; fix exactly these: " + "; ".join(f"{f['check']}: {f['detail']}" for f in failures))
        prompt.append(f"Answer by calling work.{studio.name} with every field filled in.")
        return ctx.ask("\n\n".join(prompt), studio.fields, f"work.{studio.name}", studio.tier)

    @staticmethod
    def _trim(data, limit=24000):
        text = json.dumps(data, ensure_ascii=False, default=str)
        if len(text) <= limit:
            return json.loads(text)
        keep = {k: v for k, v in data.items() if k not in {"profile", "level", "browser", "played", "runs", "included", "renders"}}
        text = json.dumps(keep, ensure_ascii=False, default=str)
        return json.loads(text) if len(text) <= limit else {"note": "too large to keep", "keys": list(data)[:20]}

    def _summary(self, run):
        done = [s for s in run["steps"] if s["state"] == "done"]
        attention = [s for s in run["steps"] if s["state"] == "attention"]
        package = next((f for s in done if s["tool"] == "package" for f in s.get("files", []) if f.endswith(".zip")), None)
        parts = [f"Finished {len(done)} of {len(run['steps'])} steps."]
        if attention:
            parts.append("Needs a look: " + "; ".join(f"{s['title']} ({(s.get('summary') or '')[:120]})" for s in attention))
        if package:
            parts.append(f"Everything is packaged in {package}.")
        return " ".join(parts)

    def _save(self, project_id, run):
        """Saved as it stands, one save at a time: several specialists finish steps of the same run at once."""
        with self.saving:
            for _ in range(50):
                try:   # another specialist can be adding a line to its own step while this one is copied
                    snapshot = json.loads(json.dumps(run, ensure_ascii=False, default=str))
                    break
                except RuntimeError:
                    time.sleep(0.002)
            else:
                snapshot = json.loads(json.dumps(run, ensure_ascii=False, default=str))
            self.projects.record_run(project_id, snapshot)

    def _log(self, project_id, run, step, event, seconds, ok, detail):
        """One line per step in the project's run log: what ran, how long, whether it passed (for monitoring)."""
        try:
            folder = self.projects.folder(project_id) / ".luma" / "runs"
            folder.mkdir(parents=True, exist_ok=True)
            with open(folder / f"{run['id']}.jsonl", "a") as log:
                log.write(json.dumps({"at": self.clock(), "step": step["n"], "tool": step["tool"], "agent": step["agent"], "event": event,
                                      "seconds": round(seconds, 2), "ok": ok, "detail": str(detail)[:300]}) + "\n")
        except OSError:
            pass


def for_agent(agent, approver=None):
    """An engine wired to a running Luma: its brain (picked by how hard each step is), its web search and its browser."""
    from luma.work.projects import Projects
    projects = Projects(agent.store, agent.files_dir / "projects", agent.clock)

    def think(prompt, fields, name, tier, cancel):
        if not agent.use_model and agent.planner is None:
            return None
        answer = agent.call_planner([{"role": "user", "content": prompt}], [], {name: {"description": "Fill this in for the current step.", "fields": fields}},
                                    cancel or threading.Event(), tier=tier)
        if isinstance(answer, dict) and answer.get("type") == "tool" and answer.get("name") == name and isinstance(answer.get("arguments"), dict):
            return answer["arguments"]
        return None

    def search(query):
        if not agent.integration_on("web_search") or agent.rules.for_tool("web.search")[1] == "block":
            raise ValueError("Web search is off in Luma's settings.")
        return (agent.search_web(query) or {}).get("results", [])

    def read(url):
        return (agent.browser.open(url) or {}).get("text", "")

    def picture(query, folder):
        # Off until the owner switches pictures on; never with web search off; never in kids mode. Only the few words
        # that say what the slide shows are sent (luma.skills.pictures).
        if agent.mode == "kids" or not agent.integration_on("pictures") or not agent.integration_on("web_search"):
            return None
        from luma.skills import pictures
        return pictures.find(query, folder)

    return Engine(projects, think=think, search=search, read=read, approver=approver, clock=agent.clock, picture=picture)
