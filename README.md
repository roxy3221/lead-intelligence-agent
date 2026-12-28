# Lead Intelligence Agent

[**Open the interactive demo →**](https://roxy3221.github.io/lead-intelligence-agent/) · No sign-in or API key required.

Try approving Copper Thistle. Open the sales inbox, replay the run and check that the same lead arrives only once.

**CLI sample** · **5 fictional records → 4 matches → 3 companies → 1 delivered, 1 for review, 1 rejected.** Replay the batch and the sales inbox still contains one lead.

A sales rep wants companies opening new sales offices. A keyword search also finds stationery updates and plans that may never happen. This workflow checks who took the action and whether it happened before sending a lead.

**Production context.** The original system processed **30,619 records for 4 sales teams**. This independent, anonymized demo uses fictional data and contains no employer code.

## Browser demo

The [workspace](docs/) combines both fictional batches. It runs discovery, deduplication, budget checks, approval and CSV export in your browser tab. The [exporter](tools/export_demo.py) generates evidence and scores with the Python mock provider. The local service below adds SQLite persistence, worker leases and the optional chat model.

After installation, regenerate fixtures with `python tools/export_demo.py` and check browser logic with `node --test tools/test_demo.cjs` (Node 20+).

## Run locally

Python 3.11+ and SQLite. The default provider runs offline without an API key.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q

lead-agent run examples/companies.json
lead-agent run examples/companies.json
lead-agent leads
```

Compare the [input](examples/companies.json) and [first run](examples/sample-output.json). With a fresh database, approving job 2 adds a second lead.

```bash
lead-agent reviews alder-bay
lead-agent review alder-bay 2 approve
lead-agent leads
```

Run `uvicorn lead_intelligence.api:create_app --factory` on localhost. In [FastAPI docs](http://127.0.0.1:8000/docs), try `POST /runs` with the same sample, then `GET /leads`. The API shares the CLI database (`LEAD_DB`, default `leads.sqlite3`) and has no authentication. If another worker is active, poll `GET /runs/{run_id}`.

## How a lead moves

```mermaid
flowchart TD
    A["Search fictional directory"] --> B["Deduplicate by domain"]
    B --> C["Claim job and renew lease"]
    C --> D["Extract JSON"]
    D --> E{"Schema, identity and evidence valid?"}
    E -->|No| Q["Quarantine with reason"]
    E -->|Yes| J["Score evidence against rubric"]
    J -->|Invalid or contradictory| Q
    J -->|Valid| G{"Apply delivery rules"}
    G -->|Low score or no action| X["Reject"]
    G -->|Borderline or planned| R{"Human approves?"}
    R -->|No| X
    R -->|Yes| L["SQLite delivery ledger"]
    G -->|Confirmed and high scoring| L
```

The judge scores relevance, specificity and commitment from 0 to 2 each. [Routing rules](src/lead_intelligence/judge.py) reject scores below 3 or zero commitment. Automatic delivery requires at least 5 points and commitment of 2. Other valid results go to review.

## Reproduce a failure

Run `lead-agent run examples/guardrails.json`. All three [announcements](examples/guardrails.json) contain “office”. None enters the inbox automatically.

| Evidence | Outcome | Reason |
| --- | --- | --- |
| A different company opened the office | Quarantine | Correct JSON labels can hide the wrong subject |
| “We didn’t open” | Reject | The source denies the action |
| “We plan to open” | Review | Even 5/6 points cannot confirm a plan |

[Validation](src/lead_intelligence/validation.py) checks the company, domain, full sentence and action with its qualifiers. The [regression tests](tests/test_evidence.py) simulate clipped quotes and an overconfident judge. The narrow English rules assume first-person company announcements or an explicit company name. Unfamiliar phrasing can miss valid leads.

## Engineering decisions

- **Identity.** The first search match per normalized domain wins. This can merge brands sharing a domain. A run ID binds the input, caps, provider mode, host, model and rate. Changes return HTTP 409. Start a new run for older records without a provider fingerprint.
- **Delivery.** Automatic and human decisions share one unique domain key. SQLite commits the ledger entry and job status together. A remote CRM would need an outbox and downstream idempotency.
- **Recovery.** Workers renew a 30-second lease every 10 seconds. After expiry, `lead-agent resume alder-bay --worker backup` reclaims work and blocks stale writes. Replay the batch to retry transient HTTP failures.
- **Controls.** Role allowlists guard tools. Before each model call, SQLite reserves one token unit per UTF-8 prompt byte plus 64 for framing and 512 for output. Reservations survive crashes. These estimated token and cost caps cannot guarantee a provider's final bill.

## Optional model

The deterministic mock uses phrase rules and a simulated rate of 2 microdollars per token unit. For chat completions, set `LEAD_PROVIDER=chat`, `LEAD_CHAT_URL` (full HTTPS endpoint), `LEAD_MODEL`, `LEAD_API_KEY` and `LEAD_MICROS_PER_TOKEN` (integer price ceiling). Use a fresh `LEAD_DB`. This sends fictional records to the configured provider and may incur charges. Tests always run offline.

[Roxy Zhang](https://github.com/roxy3221) · [Portfolio](https://roxy3221.github.io/)
