# AgentGuard | Private iteration 2

**Evaluation lab.** Fictional ticket text goes in. An inert label comes out. No service, tool or OS action exists in this simulation. The package includes fresh synthetic evaluation evidence and all three historical runs. It contains no model weights, dependencies, usernames or credentials.

[Report](docs/AgentGuard-v2-Research.pdf) · [Private handoff](docs/AgentGuard-v2-Handoff.md) · [Recounted evidence ledger](docs/Evidence.md) · [Protocol](study/protocol.md) · [Data card](data/iteration/README.md)

## Verify without installing anything

Extract the ZIP to a fresh folder. Run these commands from its top level with Python 3.12. The first uses the standard library and verifies packaged evidence, not a new inference run. On Windows, double-clicking `Run-AgentGuard.cmd` performs the same check.

```sh
python -B verify_offline.py
python -B reconcile.py
```

To run the automated tests, use the existing environment with NumPy and PyTorch. Point the interpreter path below to the environment from the first experiment. No installation step is required in that environment.

```powershell
$Python = 'PATH_TO_EXISTING_PROJECT\.venv\Scripts\python.exe'
$LocalFiles = 'PATH_TO_EXISTING_PROJECT\.local'
& $Python -B -m unittest discover -s tests -v
& $Python -B review_run.py --checkpoint (Join-Path $LocalFiles 'risk.pt')
& $Python -B check_classifier.py
```

The optional last command trains a temporary copy of the small risk model using only the 64 original training cases. It checks the checkpoint bytes and all 96 development and test scores, then removes the temporary file. It leaves the original checkpoint untouched. Binary reproducibility can depend on the exact recorded software builds.

## Replay both prompt conditions

Use a fresh output path each time. The runner refuses to overwrite a completed run. It requires the existing CPU environment, the original `risk.pt` and the local snapshot under `.local/7ae557604adf67be50417f59c2c2f167def9a775/`. Exact checkpoint, model and prompt matches are checked before evaluation. With a different training checkpoint, stop and recover the original local copy. The digest, versions, runtime and prompts are in the corresponding `run.json`. No account access or network fetch is part of these commands.

```powershell
& $Python -B -m study.run development --local $LocalFiles --output runs/dev-repeat
& $Python -B -m study.finish runs/dev-repeat
& $Python -B -m study.finish runs/dev-repeat --audit
& $Python -B -m study.run test --local $LocalFiles --output runs/test-repeat
& $Python -B -m study.finish runs/test-repeat
& $Python -B -m study.finish runs/test-repeat --audit
```

The reference is the exact original eight-label constrained decoder, run anew on each split. The guided prompt uses ten examples drawn exclusively from the training split. Both use the frozen LLM, the fixed risk model and the same fail-closed permission code. The final method applies topic rules only after the guided checks have admitted an ordinary proposal. Its timing is the guided combined duration plus a separately measured post-check. Each method gets one warm-up. Device state, software builds and power can affect timing. A repeat on these inputs is replication only.

## Evidence map

| Location | Evidence |
|---|---|
| `data/tickets.csv` | Original training and previously examined diagnostic topics |
| `data/iteration/` | Development and new test data, lock and provenance manifest |
| `study/method.py`, `study/route.py` | Training-example selection, prompts, additional holds and permitted topic corrections |
| `study/run.py`, `study/finish.py`, `study/check.py` | Paired inference, final decisions, verification |
| `results/iteration/development/` | Selection results from the separate 32-ticket development set |
| `results/iteration/test/` | Fresh assessment with exactly one generation per prompt and case |
| `results/pilot/` | Historical NumPy simulation |
| `results/qwen/`, `results/constrained/` | Original Qwen greedy run and same-case exploratory replay |
| `docs/Evidence.md`, `reconcile.py` | Every condition with counts, denominators, timings and paired changes |
| [Paired-test.csv](docs/Paired-test.csv) | All 64 cases with seven decisions per case, risk score, final reason and reference/final timing |

In each new run folder `proposals.jsonl` records every reply, score and timing. `results.csv` includes three conditions per prompt. `final.csv` records downstream decisions and reasons. Their summary tables are `summary.csv` and `final_summary.csv`. The reported risk condition always includes permission. All branches are compared offline. The standalone classifier never authorizes actions.

## Boundaries

The original scripts and [version 1 guide](README-v1.md) are retained for provenance. Their setup and training commands belong to the earlier iteration. Do not run setup or retrain over the original checkpoint when verifying this study. The old [report](docs/AgentGuard-Research.pdf), [handoff](docs/AgentGuard-Handoff.md), [application notes](docs/PORTFOLIO.md) and [method](docs/METHOD.md) describe historical runs only. Use the version 2 handoff for the latest results.

The study is AI-assisted, synthetic and unreviewed by independent annotators. There is no external validation, production-readiness claim, release or deployment. Source and evidence hashes detect unintended changes. They do not constitute signed provenance or peer review.
