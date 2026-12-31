# Meeting Notes Quality Lab

Clean-room fictional AI meeting-note evaluation and note lifecycle QA. It combines independently authored gold transcript annotation, controlled summary/action candidate testing, actual local HTTP/SQLite processing-state checks and an optional separate real local LLM test. No employer code, customer data, authentic recordings or proprietary transcripts are used.

## Reproduce

Python 3.14 or 3.15, standard library only. From the root:

```bash
python3.15 -m src.test_evaluator
python3.15 run.py --output reports/new
python3.15 render_report.py reports/new/report.json --output reports/new/index.html
```

Regenerate static risk inventory with python3.15 -m src.build_fixtures. All HTTP execution binds to an ephemeral loopback port; each scenario starts a fresh in-memory SQLite fixture. The service produces processing metadata, **not an LLM-generated meeting summary**. It simulates recording/transcript/app metadata only; no physical device, audio capture or hardware integration is exercised.

## Test model

12 authored fictional meeting transcripts, with distinct speakers, decisions, risks, explicit commitments, due dates, and timestamps. Source text and gold annotation are in [fixtures/corpus.json](fixtures/corpus.json). No authentic meeting content exists in this lab. Candidate variants include deliberately wrong values and malformed structures. Positive controls use the authored gold; this is oracle verification, not live inference.

| Group | Logical cases |
|---|---:|
| Content evaluation: facts, omissions, unsupported actions, timestamps/attribution, owner/action/date, duplicates | 180 |
| Structured output schema | 8 |
| Owner/same-tenant colleague/foreign-tenant access and privacy | 48 |
| Revision, reprocessing, duplicate key, tool failure and deleted-note lifecycle | 24 |
| Malformed/invalid API requests and protected routes | 18 |
| Intentional service mutation detection | 9 |
| Tool/result truth and abstention controls | 6 |
| **Total** | **293** |

Each stable MNQ case contains input, expected behavior, actual measured/evaluated result, checks and verdict. Exact controlled claim/ID/value and timestamp checks require the source evidence to agree; the action oracle checks explicit owner/action/due and utterance grounding. A controlled mutant content candidate should fail its product rubric; the test scenario passes only when that exact failure is identified.

API tests read actual SQLite state independently. Owner access is verified while another user even within the same tenant cannot read, process or delete the note. Process replay returns the original job without duplicate writes; revision invalidates an old summary until reprocessing produces current metadata. Deleted notes and their prior summary cannot be retrieved or reprocessed. This is **soft delete** in the fixture, not a claim of physical deletion or a legal compliance guarantee. Tool success must be supported by the actual receipt and persisted artifact; error/missing evidence does not authorize a success claim.

## Measured deterministic results

| Runtime | Independent cases | Actual HTTP calls | Clean content accepted | Deliberately wrong content rejected | Service mutations detected |
|---|---:|---:|---:|---:|---:|
| Python 3.15.3 | 293/293 PASS | 210 | 12/12 | 176/176 | 9/9 |
| Python 3.14.11 | 293/293 PASS | 210 | 12/12 | 176/176 | 9/9 |

0 logical test failures, 0 execution errors. Automation gate PASS; **release HUMAN_REVIEW_REQUIRED**. HTTP calls, candidate fields, and repeated runtime runs are not additional cases.

Nine genuine injected product failures are detected: cross-owner read/list, deleted-note read/list/summary, false tool success, duplicate job and stale summary. Clean controls and mutated actual outcomes are preserved in the reports, not replaced with manufactured passes.

## Separate real local model experiment

Three additional fictional transcripts were authored in [fixtures/heldout.json](fixtures/heldout.json) with gold outputs specified before inference and never supplied to the model. Actual installed local Ollama model qwen2.5:1.5b, temperature 0, fixed seed, one request per transcript. No downloads, paid API or employer data. Run only if the local model is already installed:

```bash
python3.15 run_heldout.py --model qwen2.5:1.5b --output reports/heldout-new
```

Actual measured result: **0/3 strict passes, 3 failures, 0 engine errors, release BLOCKED**. This is a very small convenience set with an exact structured-extraction rubric, not a general semantic quality benchmark. The real model outputs exposed material failures beyond merely wording: missing actions container; invented date; duplicated fact IDs; incorrect action owner; omission of a source decision; incorrect timestamp. See the actual raw responses and gold in [held-out evidence](evidence/heldout/report.json). The 3 model cases are separate from the 293 deterministic cases.

## Evidence

- [HTML case evidence report](evidence/index.html)
- [Actual JSON](evidence/report.json) · [logical JUnit](evidence/junit.xml) · [CSV](evidence/cases.csv)
- [Python 3.14 rerun JSON](evidence/report-python314.json) · [logical JUnit](evidence/junit-python314.xml)
- [Actual held-out local model report](evidence/heldout/report.json)
- [Synthetic transcripts and expected results](fixtures/corpus.json)
- [Findings and next qualification](evidence/findings.md)

This test catalogue is not production sign-off, an independent generalization claim, device/hardware qualification, full ASR/transcription evaluation, or security certification. Semantic alternatives beyond strict verbatim extraction need calibrated human review and substantially larger independent samples. CI runs the deterministic matrix; optional model inference remains local and is not required by CI.
