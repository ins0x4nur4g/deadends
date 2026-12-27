"""Build the static dashboard from runs/*.json into site/index.html (no dependencies)."""
import json, os, html
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(BASE, "runs")
OUT = os.path.join(BASE, "site")


def load(arm):
    p = os.path.join(RUNS, f"{arm}.json")
    return json.load(open(p)) if os.path.exists(p) else None


def fmt(n):
    return f"{n:,}"


def main():
    arms = {a: load(a) for a in ("baseline", "cold", "warm")}
    base, cold, warm = arms["baseline"], arms["cold"], arms["warm"]
    if not (base and warm):
        raise SystemExit("need baseline and warm runs")
    saved = base["total_tokens"] - warm["total_tokens"]
    pct = 100.0 * saved / base["total_tokens"] if base["total_tokens"] else 0
    speed = base["wall_s"] / warm["wall_s"] if warm["wall_s"] else 0

    by_id = {r["id"]: r for r in warm["records"]}
    rows = []
    for r in base["records"]:
        w = by_id.get(r["id"], {})
        rows.append(
            "<tr>"
            f"<td class='lead'>{html.escape(r['name'])}</td>"
            f"<td>{html.escape(r.get('verdict',''))}</td>"
            f"<td class='num'>{fmt(r.get('prompt_tokens',0)+r.get('completion_tokens',0))}</td>"
            f"<td class='num'>{r.get('fetch_s',0)}s</td>"
            f"<td>{'reused from memory' if w.get('reused') else 'worked again'}</td>"
            f"<td class='num'>{fmt(w.get('prompt_tokens',0)+w.get('completion_tokens',0))}</td>"
            "</tr>")

    cards = []
    for label, d, note in (
        ("Baseline, no memory", base, "fetch + model call for every lead, nothing kept"),
        ("Cold, Meko empty", cold, "same work, plus the verdict written to Meko"),
        ("Warm, Meko populated", warm, "memory answers first, nothing fetched twice"),
    ):
        if not d:
            continue
        cards.append(f"""
      <div class="card{' win' if label.startswith('Warm') else ''}">
        <div class="k">{label}</div>
        <div class="v">{fmt(d['total_tokens'])}<span class="u"> model tokens</span></div>
        <div class="sub">{d['wall_s']} s · {d['reused']}/{d['leads']} leads reused</div>
        <div class="note">{note}</div>
      </div>""")

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DeadEnds — one memory for a fleet of research agents</title>
<style>
  :root {{ color-scheme: light dark; --ink:#111; --muted:#666; --line:#e4e4e7; --accent:#0a7c66; --bg:#fbfbfa; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --ink:#f4f4f5; --muted:#a1a1aa; --line:#27272a; --bg:#0b0b0c; }} }}
  * {{ box-sizing:border-box }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font:16px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }}
  main {{ max-width:980px; margin:0 auto; padding:56px 24px 96px; }}
  h1 {{ font-size:34px; line-height:1.15; margin:0 0 12px; letter-spacing:-.02em; }}
  h2 {{ font-size:19px; margin:48px 0 12px; letter-spacing:-.01em; }}
  p {{ margin:0 0 12px; }}
  .lede {{ font-size:18px; color:var(--muted); max-width:70ch; }}
  .tag {{ display:inline-block; font-size:12px; letter-spacing:.08em; text-transform:uppercase;
    color:var(--accent); border:1px solid var(--accent); border-radius:999px; padding:3px 10px; margin-bottom:18px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:14px; margin:28px 0 8px; }}
  .card {{ border:1px solid var(--line); border-radius:14px; padding:18px; }}
  .card.win {{ border-color:var(--accent); box-shadow:0 0 0 1px var(--accent) inset; }}
  .k {{ font-size:13px; color:var(--muted); text-transform:uppercase; letter-spacing:.06em; }}
  .v {{ font-size:32px; font-weight:600; margin:8px 0 2px; letter-spacing:-.02em; }}
  .u {{ font-size:13px; font-weight:400; color:var(--muted); }}
  .sub {{ font-size:14px; }}
  .note {{ font-size:13px; color:var(--muted); margin-top:8px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; margin-top:8px; }}
  th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ font-size:12px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); font-weight:600; }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  td.lead {{ font-weight:500; }}
  code {{ font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; background:rgba(127,127,127,.12);
    padding:1px 5px; border-radius:5px; }}
  .foot {{ margin-top:56px; color:var(--muted); font-size:13px; border-top:1px solid var(--line); padding-top:18px; }}
  ul {{ margin:8px 0 12px; padding-left:20px; }}
</style></head>
<body><main>
  <div class="tag">ContextCon · Never solve it twice</div>
  <h1>DeadEnds: one memory for a fleet of research agents</h1>
  <p class="lede">Ten public programme pages, swept three ways by the same agent. The first sweep
  pays for the research. The second sweep asks Meko what is already known, and pays nothing.</p>

  <div class="cards">{''.join(cards)}</div>
  <p style="color:var(--muted);font-size:14px">Warm sweep saved {fmt(saved)} tokens
  ({pct:.0f}% of the baseline) and ran {speed:.1f}× faster. Every number on this page comes from
  <code>runs/*.json</code> written by the harness.</p>

  <h2>Lead by lead</h2>
  <table>
    <thead><tr><th>Lead</th><th>Verdict</th><th>Baseline tokens</th><th>Fetch</th>
    <th>Second sweep</th><th>Warm tokens</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>

  <h2>How the memory works</h2>
  <ul>
    <li>Before touching a lead, the agent calls Meko <code>memory_search</code> with the lead's name and URL.</li>
    <li>A hit whose metadata carries the same <code>lead_id</code> is a settled answer: the page is not fetched and the model is not called.</li>
    <li>On a miss the agent fetches the page, asks the model for a verdict, and writes it back with
        <code>memory_add</code>: the verdict, the reason, the URL and the timestamp, tagged with the lead id.</li>
    <li>Every decision is also written to a Meko conversation, so the trace shows what was reused and what was worked out fresh.</li>
    <li>Memory is shared across agents: the same datapack answers any agent, on any machine, that holds the key.</li>
  </ul>

  <h2>Run it yourself</h2>
  <p>Clone the repo, put a Meko key in <code>/tmp/meko_key.txt</code>, start any GGUF model on
  <code>localhost:8099</code>, then:</p>
  <p><code>./run_arm.sh baseline 10</code> · <code>./run_arm.sh cold 10</code> · <code>./run_arm.sh warm 10</code></p>

  <div class="foot">Built for the ContextCon hackathon, January 2027. Model: Qwen2.5-1.5B-Instruct (Q4_K_M)
  served by llama.cpp, no hosted API. Memory: Meko datapack over MCP.
  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}.</div>
</main></body></html>
"""
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "index.html"), "w").write(page)
    print("wrote", os.path.join(OUT, "index.html"), len(page), "bytes")
    print(json.dumps({"baseline_tokens": base["total_tokens"], "warm_tokens": warm["total_tokens"],
                      "saved": saved, "pct": round(pct, 1), "speedup": round(speed, 2),
                      "reused": warm["reused"], "leads": warm["leads"]}))


if __name__ == "__main__":
    main()
