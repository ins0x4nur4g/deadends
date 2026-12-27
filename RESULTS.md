# Results

Every number below comes from `run-baseline.json`, `run-cold.json` and `run-warm.json`, written by the harness on 27 December 2026.

## Totals

| Arm | Leads | Reused | Prompt tokens | Completion tokens | Total tokens | Fetch time | Model time | Wall time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 10 | 0 | 2,907 | 99 | 3,006 | 4.2 s | 19.0 s | 23.4 s |
| cold | 10 | 0 | 2,907 | 116 | 3,023 | 3.5 s | 19.7 s | 33.5 s |
| warm | 10 | 10 | 0 | 0 | 0 | 0.0 s | 0.0 s | 7.4 s |

Warm against baseline: 3006 tokens saved (100% of the baseline), 3.2x faster wall time.

## Lead by lead

| Lead | Baseline verdict | Baseline tokens | Fetch | Warm | Warm tokens | Memory id |
| --- | --- | --- | --- | --- | --- | --- |
| Algora bounties | needs_identity | 410 | 0.51 s | reused | 0 | ac29a468 |
| Opire rewards | needs_identity | 328 | 1.06 s | reused | 0 | 4a8ca775 |
| Steal My Bitcoin challenge | closed | 558 | 0.16 s | reused | 0 | 556cd98b |
| PinkWallet overspend challenge | needs_identity | 334 | 0.71 s | reused | 0 | ddf4ba11 |
| HackenProof programmes | needs_identity | 326 | 0.28 s | reused | 0 | 935e51fc |
| HackerOne programmes | unknown | 0 | 0.1 s | reused | 0 | 6fce9321 |
| Immunefi bug bounties | needs_identity | 335 | 0.26 s | reused | 0 | c7c61c00 |
| Code4rena audits | needs_identity | 351 | 0.59 s | reused | 0 | 5fe76035 |
| Cantina competitions | needs_identity | 364 | 0.62 s | reused | 0 | d98c9c8c |
| huntr bounties | unknown | 0 | 0.14 s | reused | 0 | 491b459c |

## What the memory actually holds

- `algora` → needs_identity: Algora bounties (https://algora.io/): needs_identity. gated behind KYC, an account approval or a paid entry
- `opire` → needs_identity: Opire rewards (https://opire.dev/home): needs_identity. VERDICT | needs_identity
- `stealmybitcoin` → closed: Steal My Bitcoin challenge (https://stealmybitcoin.com/): closed. page says the challenge is paused and no longer active
- `pinkwallet` → needs_identity: PinkWallet overspend challenge (https://github.com/Pink-Agentic-Payments/overspend-challenge): needs_identity. gated beh
- `hackenproof` → needs_identity: HackenProof programmes (https://hackenproof.com/programs): needs_identity. gated behind KYC, an account approval or a pa
- `hackerone` → unknown: HackerOne programmes (https://hackerone.com/opportunities/all/search): unknown. page could not be read (too little text)
- `immunefi` → needs_identity: Immunefi bug bounties (https://immunefi.com/bug-bounty/): needs_identity. gated behind KYC, an account approval or a pai
- `code4rena` → needs_identity: Code4rena audits (https://code4rena.com/audits): needs_identity. gated behind KYC, an account approval or a paid entry
- `cantina` → needs_identity: Cantina competitions (https://cantina.xyz/competitions): needs_identity. gated behind KYC, an account approval or a paid
- `huntr` → unknown: huntr bounties (https://huntr.com/bounties): unknown. page could not be read (HTTPError: HTTP Error 404: Not Found)

## Method

- Hardware: the same container for all three arms, CPU only, 2 vCPU.
- Model: Qwen2.5-1.5B-Instruct Q4_K_M served by llama.cpp at `localhost:8099`, temperature 0, max 60 new tokens.
- Pages: fetched live over HTTPS at sweep time, first 700 characters of visible text passed to the model.
- Memory: one Meko datapack over MCP. `memory_add` carries `{lead_id, verdict}` in metadata; the warm arm reuses a hit only when `metadata.lead_id` matches and the raw similarity is at least 0.45.
- The cold arm exists to price the write: it does the same work as the baseline and also stores each verdict.
- A page that cannot be fetched is recorded as `unknown` with zero model tokens, in every arm.
