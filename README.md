# EvidenceGuard Lab v2.4
A standalone, synthetic evidence-verification environment for the Future AGI Hacks **Best RL environment** track (research & knowledge work). 

## Problem and approach
AI agents can accept plausible but unsupported numeric claims. The task is to look up a synthetic source and decide whether its claim matches evidence. Three difficulty settings cover missing or incorrect sources, metric/unit/value mismatches, nonfinite values and injected instructions. An opaque per-episode receipt requires exactly one successful relevant lookup followed by one submission. Invalid, malformed, replayed or repeated actions terminate the episode. The environment returns an ALK-evaluated reward; no-op and invalid calls fail. The receipt is an in-process simulation control, not a production security boundary.

## Run
Python 3.12 recommended. In a fresh environment:
```sh
pip install -r requirements.txt
python rl_lab.py
python challenge_suite.py
python sequential_lab.py
python independent_audit.py --seed 982000
python hosted_smoke.py
python demo_run.py
python -m unittest discover -v
```
No platform keys, paid services or network calls are required once dependencies are installed. The official Agent Learning Kit 0.3.8 EnvironmentAdapter and local is_json evaluator are used directly. The reference policy is tabular contextual-bandit learning (one-step reward), NOT a language model. It learns accept/reject action values over interpretable comparison features. Reward labels are generated independently of the agent. The source is synthetic and the test distribution limited: the observed 180/180 score is not a generalization guarantee. 
- 900 training trials; 180 disjoint seeded holdout trials (60 each difficulty).
- Good policy 180/180; no-op 0/180; forged receipt 0/180.
- Always accept 95/180; always reject 85/180.
- 66 unittest cases passed including sequential environment, HTTP boundaries, malformed-evidence audit and local tracing; 24 browser logic tests passed (31 Dec 2026, Dubai).
- 28 hand-labelled challenge cases outside the training generator: 28/28 reference policy and deterministic guard; TP=8, TN=20, FP=0, FN=0. See evidence/challenge_results.json. This is a small synthetic challenge matrix authored for this release, not a blind external evaluation.
- Strict decimal grammar: ASCII digits, optional sign/decimal/exponent, max 80 characters and absolute exponent <= 1000; ordinary ASCII whitespace allowed. Duplicate JSON keys are rejected by the local HTTP endpoint.
- See evidence/rl_benchmark.json and evidence/test_results.txt.
- Account availability and hosted integration are separate milestones. Hosted trace ingestion, dashboard visibility and hosted evaluation are not validated. No claim of working cloud integration.

## New in v2.2: sequential evidence reconciliation
The second ALK EnvironmentAdapter implements a multi-step evidence task: inspect primary and independent sources, then inspect an audit source when their votes conflict or either is unavailable. Votes are supports, contradicts, unavailable. Consensus does not require an audit. A missing definitive audit means reject in this synthetic policy. The label is provided by the scenario template, never the policy. A successful correct submission earns +10 less one point per lookup; incorrect or invalid submissions cost 10 points plus lookup costs. Receipts are role- and episode-bound. No-op, repeated, forged, or incomplete evidence submissions fail closed.

A tabular Q-learning agent learns which source to inspect and when to submit from observable state and tool rewards; no LLM and no hosted service. Training: 7200 episodes, balanced consensus/conflict. Holdout: 240 episodes across 12 templates, distinct numeric seeds.
- Correct: 240/240 (120 TP, 120 TN, zero FP/FN/invalid).
- Lookups: 680 vs 720 for exhaustive lookup at the same accuracy, a 5.56% reduction; 240/240 episodes obtained the maximum attainable reward under these rules.
- Total reward: 1720 vs 1680 exhaustive.
- Single-source, forged-receipt and no-op baselines achieved zero correct submissions.
- Exhaustive diagnostic matrix: 27/27 correct; 15/15 vote combinations not represented by a training template also correct.

The matrix exposed failures during development. The observation abstraction and training weights were revised in response, so this matrix and the reused generated holdout are regression diagnostics, not independent blind evaluations. Only source presence and observed votes are available to the agent; the abstraction explicitly encodes which observations are equivalent under the task rules. ALK's local JSON evaluator checks submitted JSON syntax, while the environment evaluates evidence correctness and reward. The results demonstrate the defined synthetic rules, not document authenticity, external trust, or clinical/financial advice.

Run `python sequential_lab.py`; see [results](evidence/sequential_results.json), including all 27 diagnostic rows and six baseline strategies.

## New in v2.4: malformed-evidence audit and telemetry
A separately authored synthetic audit of the frozen v2.2 commit used signed fractional values, exact numeric equivalences, malformed evidence and all 27 vote combinations. Baseline (seed 971000): 73/108 correct decisions, 65/108 optimal, 25 exceptions; guard 293/324 correct with 15 exceptions. Fix: validate complete evidence records at the trust boundary, treat unusable records as unavailable rather than contradicted, and freeze browser reference records. Re-evaluation (seed 982000): 108/108 correct and optimal; 324/324 guard decisions correct; zero exceptions, false accepts, false rejects or invalid decisions in the sequential sample. The new seed uses the same audit generator, so this is not a blind third-party audit. Original and repaired per-case results are in evidence/audit_baseline.json and evidence/audit_fresh.json (column-array representation for compactness).

`python hosted_smoke.py` emits a real local ALK telemetry ledger entry with bounded synthetic event metadata. The verified local result is reward 7, 3 lookups, correct decision, ledger recorded; no cloud export. Explicit opt-in `python hosted_smoke.py --hosted` requires FI_API_KEY plus FI_SECRET_KEY in the environment and rejects unexpected endpoint overrides. Never commit or paste credentials into the repository. SDK export acceptance is not proof of dashboard readback. Verify the specific trace in Observe before claiming cloud integration.

Future AGI account access was observed active. The v2.2 public source archive was uploaded for hosted preflight; six checks passed, four not applicable/skipped and the platform warned about multiple entrypoints. This does not establish hosted agent execution or trace ingestion. v2.4 adds the explicit telemetry smoke command; hosted execution and evaluation remain unverified at release time.

## Reproducibility and limitations
Run the benchmark independently; the receipts are random, scores seeded. The training/test scenario generator uses related synthetic distributions. There is no external document understanding, model inference or real-world deployment benchmark. A separately authored hand-labelled matrix complements the generated holdout, but an externally authored blind test and live model integration remain proposed extensions. No employer material, private contact details, production keys or user data.

## Interactive local demo
Run `python demo_server.py` and open http://127.0.0.1:8765.
The browser demo exercises the deterministic verifier and a separate 100-case synthetic benchmark. It binds only to localhost, uses fixed synthetic data, accepts bounded JSON, does not save claims, and makes no external calls. The ALK RL benchmark remains available separately using the commands above.

## Public browser preview
Serve the `docs/` directory with `python -m http.server 8000 --directory docs`.
This is a standalone client-side verifier using the same three synthetic records. It does not run the ALK SDK or call external APIs (recorded trace files are loaded from the same site); the full Python experiment is the reproducible competition entry. Run the browser logic tests with `node --test test_browser.mjs`.

## Auditable episode traces
`python trace_episode.py` runs the real trained policy and ALK environment locally and emits one OpenTelemetry trace containing an episode root, lookup, submit and evaluation spans. The capture checks parent IDs, ordering and scoring consistency. It records synthetic data only and excludes the ephemeral lookup token. All spans are sampled for this small reproducibility exercise, regardless of ambient sampling settings.

`python trace_episode.py --strategy always_accept` demonstrates an incorrect decision with valid JSON: the JSON format check passes while task correctness fails and reward is -1. The public preview includes both recorded examples in `docs/episode_trace.json` and `docs/incorrect_trace.json`. These are fixed local captures, not live Python execution in the browser, OTLP payloads or proof of hosted ingestion.

Optional hosted trace export: supply `FI_API_KEY` and `FI_SECRET_KEY` securely in your local environment, then explicitly run `python trace_episode.py --hosted`. This uses the documented Future AGI `register()` API with `ProjectType.OBSERVE`, no model calls and no hosted evaluator calls. Missing credentials fail before registration. Collector flush completion is not dashboard confirmation. Both hosted validation fields stay false until a separate dashboard/readback check and hosted evaluation are performed. This release does not implement that confirmation.

The tested runtime uses Python 3.12, Agent Learning Kit 0.3.8, fi-instrumentation-otel 1.5.2 and OpenTelemetry SDK 1.42.1. `requirements-lock.txt` records the complete resolved environment; install it with `pip install -r requirements-lock.txt` for an exact reproduction. `python -m pip check` validates dependency compatibility.

For end-to-end UI verification, install Playwright and Chromium in your test environment and run `python browser_smoke.py http://127.0.0.1:8000` while serving `docs/`. The deployment root is `docs/`, with no Python server or dependencies exposed. `http.server` remains a localhost development tool.

Official implementation references:
- https://opentelemetry.io/docs/languages/python/instrumentation/#creating-spans
- https://docs.futureagi.com/reference/python/fi-instrumentation-otel/otel/register
- https://docs.futureagi.com/docs/cookbook/quickstart/instrument-and-verify
- https://docs.python.org/3.12/library/http.server.html
- https://vercel.com/docs/project-configuration/vercel-json#headers

