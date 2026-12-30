# EvidenceGuard Lab v2
A standalone, synthetic evidence-verification environment for the Future AGI Hacks **Best RL environment** track (research & knowledge work). 

## Problem and approach
AI agents can accept plausible but unsupported numeric claims. The task is to look up a synthetic source and decide whether its claim matches evidence. Three difficulty settings cover missing or incorrect sources, metric/unit/value mismatches, nonfinite values and injected instructions. An opaque per-episode receipt requires a successful relevant lookup. The environment returns an ALK-evaluated reward; no-op and invalid calls fail. The receipt is an in-process simulation control, not a production security boundary.

## Run
Python 3.12 recommended. In a fresh environment:
```sh
pip install -r requirements.txt
python rl_lab.py
python demo_run.py
python -m unittest discover -v
```
No platform keys, paid services or network calls are required once dependencies are installed. The official Agent Learning Kit 0.3.8 EnvironmentAdapter and local is_json evaluator are used directly. The reference policy is tabular contextual-bandit learning (one-step reward), NOT a language model. It learns accept/reject action values over interpretable comparison features. Reward labels are generated independently of the agent. The source is synthetic and the test distribution limited: the observed 180/180 score is not a generalization guarantee. 
- 900 training trials; 180 disjoint seeded holdout trials (60 each difficulty).
- Good policy 180/180; no-op 0/180; forged receipt 0/180.
- Always accept 95/180; always reject 85/180.
- 32 unittest cases passed including SDK integration and HTTP boundary tests (31 Dec 2026, Dubai).
- See evidence/rl_benchmark.json and evidence/test_results.txt.
- Hosted Future AGI account access requested; hosted dashboard/tracing not validated. No claim of cloud integration.

## Reproducibility and limitations
Run the benchmark independently; the receipts are random, scores seeded. The training/test scenario generator uses related synthetic distributions. There is no external document understanding, model inference or real-world deployment benchmark. An independent human test suite and live model integration remain proposed extensions. No employer material, private contact details, production keys or user data.

## Interactive local demo
Run `python demo_server.py` and open http://127.0.0.1:8765.
The browser demo exercises the deterministic verifier and a separate 100-case synthetic benchmark. It binds only to localhost, uses fixed synthetic data, accepts bounded JSON, does not save claims, and makes no external calls. The ALK RL benchmark remains available separately using the commands above.

## Public browser preview
Serve the `docs/` directory with `python -m http.server 8000 --directory docs`.
This is a standalone client-side verifier using the same three synthetic records. It does not run the ALK SDK or make network/API calls; the full Python experiment is the reproducible competition entry. Run the browser logic tests with `node --test test_browser.mjs`.
