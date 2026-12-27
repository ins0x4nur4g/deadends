# DeadEnds

One memory for a fleet of research agents, so no agent solves the same problem twice.

DeadEnds sweeps a list of public programme pages (bounties, audit contests, challenges) and
decides, for each one, whether it is worth an agent's time. The first sweep costs real work:
fetch the page, ask a model, decide. Every verdict then goes into a shared [Meko](https://mekodata.ai)
datapack. The next sweep, by any agent, asks Meko first and skips the work it already paid for.


## Watch and read

- Demo video (66 s): https://vimeo.com/1258113100/6dcd0fbc53
- Deck: [contextcon-deck.pdf](contextcon-deck.pdf)
- Live dashboard: https://ins0x4nur4g.github.io/deadends

## Measured result

Same ten leads, three ways, one machine, one local model (Qwen2.5-1.5B-Instruct Q4_K_M on
llama.cpp, no hosted API):

| Arm | What it knows | Leads | Reused | Model tokens | Wall time |
| --- | --- | --- | --- | --- | --- |
| baseline | nothing, forgets everything | 10 | 0 | 3,006 | 23.4 s |
| cold | Meko, empty memory (writes verdicts) | 10 | 0 | 3,023 | 33.5 s |
| warm | Meko, memory populated | 10 | 10 | 0 | 7.4 s |

The warm sweep saved 100% of the baseline's model tokens and ran 3.2x faster, because ten of ten
leads were answered from memory with no page fetched and no model call. Full per-lead numbers are
in [RESULTS.md](RESULTS.md) and in `run-*.json`.

## How it works

1. `memory_search` for the lead's name and URL, before anything else.
2. A hit whose metadata carries the same `lead_id` is a settled answer: no fetch, no model call.
3. On a miss: fetch the page, ask the model for one line (`VERDICT | reason`), then `memory_add`
   the verdict, the reason, the URL and the timestamp, tagged with the lead id.
4. Every decision is also written to a Meko conversation, so the trace shows what was reused and
   what was worked out fresh.

The memory is the product here. The classifier is deliberately small so the saving is honest:
what changes between arms is not the model, it is what the agent already knows.

## Files

| File | What it does |
| --- | --- |
| `harness.py` | The sweep: two arms, Meko reads and writes, per-lead JSON output |
| `mcp_client.py` | Minimal MCP streamable-HTTP client for the Meko endpoint, stdlib only |
| `run_arm.sh` | Starts llama.cpp, runs one arm, stops the server |
| `leads.json` | The ten public leads |
| `build_site.py` | Builds the dashboard page from the run JSON |
| `index.html` | The dashboard |
| `run-baseline.json`, `run-cold.json`, `run-warm.json` | The three runs behind every number |

## Reproduce

```bash
# 1. Meko: create a free account, a datapack and an API key, then
printf '%s' "$MEKO_KEY" > /tmp/meko_key.txt

# 2. A model on localhost:8099 (any GGUF works)
llama-server -m qwen1.5b.gguf -c 4096 --port 8099

# 3. The three arms, in order
./run_arm.sh baseline 10
./run_arm.sh cold 10
./run_arm.sh warm 10
python3 build_site.py     # rebuilds index.html from the new runs
```

`LLM_BACKEND=hosted` swaps the local model for a hosted chat-completions endpoint; nothing else
changes.

## Limits

- Ten leads is a demo, not a benchmark. The saving scales with overlap between sweeps, which is
  exactly the shape of a research fleet: the same sources, checked again and again.
- Verdicts from a 1.5B model are shallow. The harness is model-agnostic; a larger model is a flag,
  not a rewrite.
- Memory hits are matched on `lead_id` metadata plus a similarity floor, so a renamed lead is
  treated as new work. That is deliberate: a wrong reuse is worse than a repeated fetch.

Built for the ContextCon hackathon, January 2027.
