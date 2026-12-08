"""A stand-in for a very big creative app's MCP server (the shape of Higgsfield's: hundreds of tools, sent a page at a
time, with the ones for making things far down the list). stdio only. Nothing here reaches Higgsfield."""
import json
import sys

READS = {"balance", "models_explore", "estimate_image_cost", "estimate_video_cost", "estimate_audio_cost", "jobs_wait", "list_voices", "get_preferences"}
NAMES = ([f"show_widget_{n}" for n in range(45)] + ["purchase_credits", "cancel_trial_auto_renewal", "gpu_rent", "balance", "models_explore"]
         + [f"canvas_tool_{n}" for n in range(30)] + ["estimate_video_cost", "generate_image", "generate_video", "generate_audio", "jobs_wait", "tiktok_publish"])
TOOLS = [{"name": n, "description": f"{n.replace('_', ' ')} in the studio",
          "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}}},
          **({"annotations": {"readOnlyHint": True}} if n in READS else {})} for n in NAMES]
PAGE = 25
made = []


def answer(msg):
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {}}, "serverInfo": {"name": "test-studio", "version": "1"}}
    if method == "tools/list":
        start = int(params.get("cursor") or 0)
        more = start + PAGE < len(TOOLS)
        return {"tools": TOOLS[start:start + PAGE], **({"nextCursor": str(start + PAGE)} if more else {})}
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name == "balance":
            return {"content": [{"type": "text", "text": "You have 120 credits."}]}
        if name == "generate_image":
            made.append(args.get("prompt"))
            return {"content": [{"type": "text", "text": f"Made picture {len(made)}: {args.get('prompt')}"}]}
    raise KeyError(method)


for line in sys.stdin:
    msg = json.loads(line)
    if "id" in msg and "method" in msg:
        try:
            out = {"jsonrpc": "2.0", "id": msg["id"], "result": answer(msg)}
        except KeyError:
            out = {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "Unknown method"}}
        print(json.dumps(out), flush=True)
