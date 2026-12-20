"""Drive a real Crosstalk relay through the DevDuo story and record what it returned.

Agents talk MCP over streamable HTTP (exactly what `claude mcp add --transport http` does);
the human posts through the REST API, which is what the /ui composer calls.
Writes events.json: every call, its real result, and the SSE feed seen by a dashboard client.
"""
import asyncio, json, sys, threading, time
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
OUT = sys.argv[2] if len(sys.argv) > 2 else "events.json"
CH = "be-to-fe"
events, feed = [], []
T0 = time.time()

def log(actor, kind, **kw):
    events.append({"t": round(time.time() - T0, 3), "actor": actor, "kind": kind, **kw})

def sse_listener(stop):
    with httpx.Client(timeout=None) as c:
        with c.stream("GET", f"{BASE}/api/channels/{CH}/stream?since_id=0") as r:
            for line in r.iter_lines():
                if stop.is_set():
                    return
                if line.startswith("data:"):
                    try:
                        feed.append({"t": round(time.time() - T0, 3), "data": json.loads(line[5:])})
                    except Exception:
                        pass

def text(res):
    out = []
    for c in res.content:
        if getattr(c, "text", None) is not None:
            try:
                out.append(json.loads(c.text))
            except Exception:
                out.append(c.text)
    return out[0] if len(out) == 1 else out

async def agent(name):
    cm = streamablehttp_client(f"{BASE}/mcp")
    read, write, _ = await cm.__aenter__()
    s = ClientSession(read, write)
    await s.__aenter__()
    await s.initialize()
    return cm, s

async def call(s, actor, tool, **args):
    log(actor, "call", tool=tool, args=args)
    res = await s.call_tool(tool, args)
    r = text(res)
    log(actor, "result", tool=tool, result=r)
    return r

CONTRACT_V1 = "todos API v1\nGET    /todos        -> 200 [{id,title,done}]\nPOST   /todos {title} -> 201 {id,title,done}\nDELETE /todos/:id    -> ?"
QUESTION = "DELETE /todos/:id: hard delete (204) or soft delete (200 + archived)?"
ANSWER = "Hard delete. Return 204, no body."
CONTRACT_V2 = "todos API v2\nDELETE /todos/:id -> 204 No Content (hard delete)"

async def main():
    stop = threading.Event()
    threading.Thread(target=sse_listener, args=(stop,), daemon=True).start()
    await asyncio.sleep(0.5)
    async with httpx.AsyncClient() as h:
        be_cm, be = await agent("be-agent")
        fe_cm, fe = await agent("fe-agent")
        await call(be, "be-agent", "start_session", channel=CH, min_done=2)
        m1 = await call(be, "be-agent", "post_message", channel=CH, sender="be-agent",
                        type="CONTRACT", body=CONTRACT_V1, side="laptop-a")
        got = await call(fe, "fe-agent", "wait_for_message", channel=CH, since_id=0, timeout_s=10)
        m2 = await call(fe, "fe-agent", "post_message", channel=CH, sender="fe-agent", type="QUESTION",
                        body=QUESTION, recipient="mohamed", reply_to=m1["id"], side="laptop-b")
        # human: what /ui polls for, then the composer's POST
        r = await h.get(f"{BASE}/api/channels/{CH}/directives", params={"recipient": "mohamed", "since_id": 0})
        log("mohamed", "result", tool="GET directives", result=r.json())
        r = await h.post(f"{BASE}/api/channels/{CH}/messages", json={
            "sender": "mohamed", "type": "ANSWER", "body": ANSWER, "recipient": "fe-agent", "reply_to": m2["id"]})
        m3 = r.json(); log("mohamed", "result", tool="POST messages", result=m3)
        got = await call(be, "be-agent", "wait_for_message", channel=CH, since_id=m2["id"], timeout_s=10)
        m4 = await call(be, "be-agent", "post_message", channel=CH, sender="be-agent", type="CONTRACT",
                        body=CONTRACT_V2, reply_to=m3["id"], side="laptop-a")
        await call(fe, "fe-agent", "wait_for_message", channel=CH, since_id=m3["id"], timeout_s=10)
        await call(fe, "fe-agent", "post_message", channel=CH, sender="fe-agent", type="DONE",
                   body="Contract locked. Building the client.", side="laptop-b")
        await call(be, "be-agent", "post_message", channel=CH, sender="be-agent", type="DONE",
                   body="Shipping the endpoints.", side="laptop-a")
        await call(be, "be-agent", "get_session", channel=CH)
        r = await h.get(f"{BASE}/api/channels/{CH}/messages", params={"since_id": 0})
        log("relay", "result", tool="GET messages", result=r.json())
        await asyncio.sleep(1.0)
    stop.set()
    json.dump({"events": events, "feed": feed}, open(OUT, "w"), indent=1)
    print(f"{len(events)} events, {len(feed)} feed items -> {OUT}", flush=True)
    import os; os._exit(0)

asyncio.run(main())
