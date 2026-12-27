"""ContextCon harness: the same lead sweep, with and without shared memory.

Two arms:
  baseline  - a fresh agent that knows nothing about earlier sweeps: fetch the page,
              ask the model for a verdict, forget everything.
  meko      - the same agent, except every verdict is written to a Meko datapack
              (memory_add) and every lead is first checked against that memory
              (memory_search). A confident hit skips the fetch and the model call.

Usage:  python3 harness.py baseline|cold|warm [max_leads]
Writes: runs/<arm>.json
"""
import json, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp_client import MCP

BASE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.environ.get("LLM_BACKEND", "hosted")
if BACKEND == "local":
    LLM_URL, MODEL = "http://127.0.0.1:8099/v1/chat/completions", "model.gguf"
else:
    LLM_URL, MODEL = "https://text.pollinations.ai/openai", "openai"
AGENT = "sweeper"
VERDICTS = ["takeable", "closed", "needs_identity", "no_cash", "unknown"]
HIT_SCORE = 0.45

SYSTEM = (
    "You classify a public programme page for an agent that looks for paid work.\n"
    "Reply with exactly one line: VERDICT | short reason.\n"
    "VERDICT is one of: takeable (a developer can still earn from it now), closed (finished, "
    "deadline passed, or paused), needs_identity (gated behind KYC, an account approval or a "
    "paid entry), no_cash (no money, only credits or recognition), unknown (the page does not say).\n"
    "Example input: 'Opire rewards. Page: rewards are paused while we rebuild, see you in 2027.'\n"
    "Example reply: closed | page says rewards are paused until 2027"
)


def http_json(url, payload=None, headers=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def llm(prompt, max_tokens=60):
    t0 = time.time()
    out = http_json(LLM_URL, {
        "model": MODEL,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": prompt}],
    }, timeout=180)
    text = out["choices"][0]["message"]["content"].strip()
    usage = out.get("usage", {})
    return text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), time.time() - t0


def fetch_page(url, limit=700):
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (contextcon-harness)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read(400000).decode("utf-8", "replace")
        html = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw)
        text = re.sub(r"(?s)<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:limit], time.time() - t0, None
    except Exception as e:
        return "", time.time() - t0, f"{type(e).__name__}: {e}"


def parse(text):
    line = text.splitlines()[0] if text else ""
    m = re.match(r"\s*([a-z_]+)\s*\|\s*(.*)", line, re.I)
    if m and m.group(1).lower() in VERDICTS:
        return m.group(1).lower(), m.group(2).strip()
    for v in VERDICTS:
        if v in line.lower():
            return v, line[:160]
    return "unknown", line[:160]


def res(r):
    if isinstance(r, dict) and isinstance(r.get("result"), dict) and "content" in r["result"]:
        c = r["result"]["content"]
        try:
            return json.loads(c[0]["text"])
        except Exception:
            return {"text": c[0].get("text", "")[:300]}
    return r


def mcp_call(m, name, args):
    return res(m.call(name, args))


def main():
    arm = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    cap = int(sys.argv[2]) if len(sys.argv) > 2 else 99
    leads = json.load(open(os.path.join(BASE, "leads.json")))[:cap]
    use_meko = arm in ("cold", "warm")
    m = None
    conv = None
    if use_meko:
        m = MCP()
        m.initialize()
        conv = mcp_call(m, "conversation_create", {
            "agent_id": AGENT,
            "title": f"ContextCon sweep ({arm}) {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        })
        cid = conv.get("id") or conv.get("conversation_id")
    records = []
    tot_p = tot_c = 0
    tot_fetch = 0.0
    tot_llm = 0.0
    t_start = time.time()
    for lead in leads:
        rec = {"id": lead["id"], "name": lead["name"], "reused": False}
        reuse = None
        if arm == "warm":
            s = mcp_call(m, "memory_search", {
                "query": f"{lead['name']} {lead['url']} verdict takeable closed",
                "conversation_id": cid, "agent_id": AGENT, "limit": 3,
            })
            for hit in (s.get("results") or []):
                md = hit.get("metadata") or {}
                same_lead = md.get("lead_id") == lead["id"]
                if same_lead and hit.get("raw_similarity_score", 0) >= HIT_SCORE:
                    reuse = hit
                    break
        if reuse:
            rec.update({"reused": True, "verdict": reuse.get("metadata", {}).get("verdict", "unknown"),
                        "reason": reuse.get("memory", "")[:200], "prompt_tokens": 0,
                        "completion_tokens": 0, "fetch_s": 0.0, "llm_s": 0.0,
                        "memory_id": reuse.get("id")})
        else:
            page, fs, ferr = fetch_page(lead["url"])
            if ferr or len(page) < 60:
                verdict, reason = "unknown", f"page could not be read ({ferr or 'too little text'})"
                rec.update({"verdict": verdict, "reason": reason, "prompt_tokens": 0,
                            "completion_tokens": 0, "fetch_s": round(fs, 2), "llm_s": 0.0,
                            "fetch_error": ferr, "page_chars": len(page)})
                if use_meko:
                    add = mcp_call(m, "memory_add", {
                        "text": f"{lead['name']} ({lead['url']}): {verdict}. {reason}",
                        "conversation_id": cid, "agent_id": AGENT,
                        "metadata": json.dumps({"lead_id": lead["id"], "verdict": verdict})})
                    ids=[x.get("id") for x in (add.get("results") or [])]
                    rec["memory_id"]=ids[0] if ids else None
                records.append(rec); print(json.dumps(rec)[:200], flush=True)
                continue
            prompt = (f"Lead: {lead['name']} ({lead['url']}).\n"
                      f"Page text:\n{page[:700]}\n\nClassify it.")
            text, p, c, ls = llm(prompt)
            verdict, reason = parse(text)
            rec.update({"verdict": verdict, "reason": reason, "prompt_tokens": p,
                        "completion_tokens": c, "fetch_s": round(fs, 2), "llm_s": round(ls, 2),
                        "fetch_error": ferr, "page_chars": len(page)})
            tot_p += p; tot_c += c; tot_fetch += fs; tot_llm += ls
            if use_meko:
                add = mcp_call(m, "memory_add", {
                    "text": f"{lead['name']} ({lead['url']}): {verdict}. {reason}",
                    "conversation_id": cid, "agent_id": AGENT,
                    "metadata": json.dumps({"lead_id": lead["id"], "verdict": verdict,
                                            "swept_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}),
                })
                ids = [x.get("id") for x in (add.get("results") or [])]
                rec["memory_id"] = ids[0] if ids else None
                mcp_call(m, "conversation_add_message", {
                    "conversation_id": cid, "agent_id": AGENT,
                    "input": f"Sweep {lead['name']} ({lead['url']})",
                    "output": f"{verdict}: {reason}",
                    "reasoning": f"Classified from the live page; stored so no agent re-checks it.",
                })
        records.append(rec)
        print(json.dumps(rec)[:240], flush=True)
    out = {
        "arm": arm, "agent": AGENT, "started": t_start, "wall_s": round(time.time() - t_start, 1),
        "leads": len(leads), "reused": sum(1 for r in records if r["reused"]),
        "prompt_tokens": tot_p, "completion_tokens": tot_c, "total_tokens": tot_p + tot_c,
        "fetch_s": round(tot_fetch, 1), "llm_s": round(tot_llm, 1),
        "conversation_id": cid if use_meko else None, "records": records,
    }
    os.makedirs(os.path.join(BASE, "runs"), exist_ok=True)
    path = os.path.join(BASE, f"run-{arm}.json")
    json.dump(out, open(path, "w"), indent=2)
    print("TOTAL", json.dumps({k: out[k] for k in ("arm", "leads", "reused", "total_tokens", "wall_s")}))


if __name__ == "__main__":
    main()
