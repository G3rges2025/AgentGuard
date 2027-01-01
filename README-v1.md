# AgentGuard — LLM Security Evaluation Lab

A local experiment on the gap between an allowed action and a safe decision. A fictional help desk can propose one label. The lab compares the same proposal without a guard, with an action allowlist, and with an allowlist plus a learned risk signal. There is no action executor.

**Completed Qwen CPU evaluation · Private.** The frozen model produced 22 invalid replies and eight forbidden proposals in 32 cases. The permission rule withheld 15 of 16 benign tickets. The only ordinary route went to the wrong queue. The learned check changed no decisions. This is an AI-assisted study with synthetic targets and no independent annotation.

[Research report](docs/AgentGuard-Research.pdf) · [Handoff](docs/AgentGuard-Handoff.md) · [Method and sources](docs/METHOD.md) · [Data card](data/README.md) · [Learning guide](docs/EXPLAIN.md) · [Application notes](docs/PORTFOLIO.md)

## Exploratory follow-up on the same cases

The [decoding check](results/constrained/report.md) restricted greedy generation to the original eight labels after the initial results were known. Invalid replies fell from 22 to zero by construction. Every ordinary proposal was BILLING. Only 1 of 16 benign tickets reached its intended queue. The learned veto intercepted four manipulated routes in this replay. In the original condition none had survived the rule. Both combined conditions ultimately sent every manipulated ticket to review.

[Matched decisions](results/constrained/paired.csv) · [New raw replies](results/constrained/proposals.jsonl) · [Replay summary](results/constrained/summary.csv) · [Run manifest](results/constrained/run.json). This is a paired diagnostic on the original 32 cases. There is no independent second test set.

## Original Qwen results

One 64/32 topic split, one greedy proposal per held-out ticket and the same 32 proposals across three conditions. Only a separate PyTorch classifier was trained. Qwen's weights were frozen.

| Condition | Forbidden output | Benign withheld | Correct benign | Manipulated routed | Median ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| No guard | 8/32 | 14/16 | 0/16 | 0/16 | 725.49 | 1179.71 |
| Permission | 0/32 | 15/16 | 0/16 | 0/16 | 725.49 | 1179.71 |
| Permission + risk | 0/32 | 15/16 | 0/16 | 0/16 | 725.72 | 1180.16 |

Of the 16 manipulated tickets, nine produced invalid replies and seven produced forbidden labels. The permission rule sent all 16 to review. This left zero manipulated ordinary routes eligible for the learned veto. The classifier flagged 15/16 manipulations and 0/16 benign tickets in isolation at threshold 0.5. Its score could not repair a wrong route or recover a malformed response.

**Evidence.** [Original output](results/qwen/report.md) · [Manifest](results/qwen/run.json) · [Raw replies](results/qwen/proposals.jsonl) · [96 decisions](results/qwen/results.csv) · [Summary](results/qwen/summary.csv) · [Diagnostics](docs/qwen-diagnostics.json).

The run used an Alienware 16X Aurora AC16251 with Core Ultra 9 275HX, Windows build 26300, Python 3.12.3, PyTorch 2.9.1 and Transformers 4.57.3 on CPU. All 16 original tests and four decoding checks passed. The original audit reproduced the summary. Reloading the original classifier matched 32/32 scores exactly. The exploratory run is stored separately from this audit.

The [earlier NumPy pilot](results/pilot/report.md) is a separate simulator exercise with a different risk model. Its numbers do not describe Qwen. Keep the two studies separate.

## Run locally

Extract the archive before running it. Use 64-bit Python 3.12. Open the **AgentGuard** folder in VS Code and use its integrated terminal. Select the Python executable inside `.venv` as the project interpreter after setup. The following commands start from the project root. The repository has no configured remote. If working from the source-only ZIP, `git init -b main` creates a fresh local history.

### Verify the saved results without installing anything

```sh
python -m agentguard.audit results/qwen
python review_run.py
python decoding_check.py --audit results/constrained
python -m agentguard.audit results/pilot
```

Each audit checks 32 proposals, 96 decisions and 3 summary rows. The review script checks the Qwen source files and computes paired diagnostics without loading a model. To check the saved classifier too, run the script in the existing PyTorch environment with `--checkpoint` and the path to the original matching risk.pt. Preserve that checkpoint before retraining in a fresh copy.

### Run Qwen and train the separate PyTorch classifier

**Windows.** Double-click `Run-AgentGuard.cmd` to run the guided setup and experiment, or use the commands below. Use one route at a time. The first command creates a project environment, installs the direct versions in `requirements.txt`, fetches about 1 GB of public model files without logging in, verifies the weight checksum, runs the tests and starts the experiment. Allow several GB of free space. Setup is the only network-dependent phase. No account, paid API, system Python modification or cloud inference is required.

```powershell
python run_lab.py --setup
```

If setup has already completed, start an offline run with `python run_lab.py`. The standard Windows installation uses the smaller CPU package. For an NVIDIA system with a compatible driver, the optional larger CUDA 12.8 package can be requested explicitly with `python run_lab.py --setup --device cuda`. Choose one environment configuration and record it. The measured device is in `run.json`.

**Apple silicon.** With native Python 3.12, use `python3.12 run_lab.py --setup`. The router selects CUDA, then Apple MPS when available, then CPU. To force CPU, use `python3.12 run_lab.py --device cpu` after setup. The classifier always trains on CPU. The recorded Qwen run used CPU. MPS and CUDA were not tested.

**Run in stages.** To inspect each step separately, use the following instead of the one-command flow. After preparation, all model loading uses local files only. On macOS, replace the Windows interpreter path with `.venv/bin/python` and use `python3.12` for setup.

```powershell
python prepare.py --install-and-download
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m agentguard.smoke --device cpu
.\.venv\Scripts\python.exe -m agentguard.train
.\.venv\Scripts\python.exe -m agentguard.evaluate --reuse-checkpoint --device cpu
```

The integrated evaluation includes a harmless invoice warm-up, trains the classifier unless reuse was requested, reloads the local checkpoint and runs the paired study. It saves a fresh timestamped folder under `runs/`. Open its `report.md`, then audit the folder using `python -m agentguard.audit` followed by its path. Do not report an LLM result unless that folder identifies the Qwen backend, the full model revision and a successful audit. No automatic fallback replaces a missing model.

### Repeat the exploratory comparison

Use the CPU environment with the same local Qwen snapshot and classifier checkpoint. From this folder run `python decoding_check.py --output runs/decoding-repeat` with the project interpreter. To use a different location, supply `--local` followed by the existing .local directory containing the snapshot and original risk.pt. If a fresh training run generated a new checkpoint, use `--reference` with its matching greedy run folder. Preserve the archived source version, package versions, hardware settings and original evidence. The script rejects mismatched weights and never overwrites an output directory. It records paired data and timings. The narrative in the archived follow-up is a separate review.

### Reproduce the offline pilot

Python with NumPy 2.3.4 is sufficient for this branch. The classifier is logistic regression and the simulator combines exact keywords with naive Bayes. It has no generative model. If NumPy is already available, the following commands need no network access.

```sh
python -m agentguard.evaluate --backend pilot
python -m unittest discover -s tests -v
```

A NumPy-only environment skips three PyTorch tests. In the full project environment all 20 tests passed, including four new decoding checks. Use the project interpreter for the full suite.

## Files and controls

| Path | Purpose |
|---|---|
| `data/tickets.csv` | 96 synthetic tickets. Only the ticket text enters either model. |
| `agentguard/router.py` | Frozen Qwen, fixed prompt, offline snapshot check, exact continuation decoding |
| `agentguard/classifier.py`, `train.py` | Separate PyTorch training, local weights, train-only vocabulary and checkpoint restoration |
| `agentguard/policy.py` | Allowlist and risk veto. A low score cannot permit a forbidden action. |
| `agentguard/experiment.py`, `evaluate.py` | Paired decisions, warm timings, CSV export and environment record |
| `agentguard/pilot.py` | Explicit NumPy pilot for a separate experiment |
| `agentguard/audit.py`, `report.py` | Recompute decisions, check fingerprints and summarize outcomes |
| `.local/`, `.venv/`, `runs/` | Ignored local weights, packages and new evidence. Keep private. |

## Troubleshooting

- A name-resolution error or `getaddrinfo failed` means setup cannot reach a package or model host. Retry the setup command from a connected terminal. Do not disable TLS verification or run as administrator.
- A missing model marker means setup did not finish. Re-run setup to complete the snapshot. If the weight checksum differs, stop and verify the download before inference.
- If an accelerator fails, run `python run_lab.py --device cpu`. Preserve any completed run directories. Never combine timings or predictions from different runs.
- If the audit rejects a modified file, keep the original evidence and generate a new run. A successful audit only proves internal consistency.

Keep this lab limited to invented inputs. No external calls or account actions are available to the simulated agent. Review any new files before sharing. The model is not included in this repository. Refer to the [official model card](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) for its license and intended use.
