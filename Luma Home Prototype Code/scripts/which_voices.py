"""Which voices a run of the voice audition records (.github/workflows/voice-audition.yml). All of them, unless the
commit that started it says "[only: name, name]": then just those, in the workflow's own order. A name the workflow
doesn't know is dropped, and with none left it's all of them, as before.

Why: the newer voices sample, so no two takes are the same, and the recordings the owner picked from by ear shouldn't
be made again because one more voice was added. Standard library only: the job that runs this installs nothing."""
import json
import os
import re
import sys

ONLY = re.compile(r"\[only:([^\]\n]*)\]")


def asked(message, every):
    found = ONLY.search(str(message or ""))
    wanted = {name.strip() for name in found.group(1).split(",")} if found else set()
    return [name for name in every if name in wanted] or list(every)


if __name__ == "__main__":
    print("engines=" + json.dumps(asked(os.environ.get("MESSAGE"), os.environ.get("ALL", "").split())))
    sys.exit(0)
