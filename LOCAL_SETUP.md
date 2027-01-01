# AgentGuard local setup and reproducibility

Use this guide to run the browser edition offline, connect an existing local Qwen installation or verify the recorded experiments. For the interactive walkthrough, open the [Ticket inspector](https://agentguard-routing-lab.georgewot22.chatgpt.site/) and press **Click me**.

## Offline browser edition

Open [index.html](index.html) from the extracted repository or a local checkout. Keep the `web` folder beside it. The browser classifier and archived comparisons work without Python, model weights, a server or a sign-in.

Only use fictional tickets. The initial billing example runs in memory without adding a session record. Session history holds up to 100 analyses. Reloading clears history and drafts. A JSON export includes the ticket text and decisions, so keep it local.

## Presentation and collaboration

In two windows of one browser profile, open **Guide**, **Sync demo**, then **Link windows** in both windows. Selecting a scenario in either window updates the other. All linked tabs on the same origin can receive the selection. If your browser isolates local files, open the same loopback URL in both windows.

Two-computer presentation sync is unavailable in the public release. Its experimental adapter requires a verified private repository. See [Working together on GitHub](CONTRIBUTING.md#presenting-from-two-computers) for how to share code changes separately.

## Run the local AgentGuard 3 model

On Windows, extract the whole ZIP and open **Run-AgentGuard.cmd** in the new folder. Keep your earlier AgentGuard installation and model files in place. Choose one of the available modes.

| Key | Runs on | What you get |
|---|---|---|
| **Q** | RTX 5060 + CPU when supported | Frozen Qwen with two new classifiers. The app checks GPU agreement first and falls back to CPU if necessary. |
| **C** | CPU | The same v3 model. This had the fastest median in the 48-case comparison. |
| **B** | Browser only | A separate lightweight classifier and both archived Qwen studies. |

Choose **Data export** and click **Analyze ticket**. Then open **How this was decided** to inspect the route, veto scores and actual device. Try your own fictional request next. The first Qwen request can take a minute or two to verify files and rebuild the small classifiers. Keep the terminal open while using the app. No model is downloaded.

The launcher offers Q and C when it finds the existing virtual environment and checkpoint. If it opens only the browser classifier, follow the manual launch instructions below. The app runs on this computer only. The hosted demo cannot reach your local Qwen engine.

## What runs where

| Feature | Browser model | Local Qwen 0.5B |
|---|---|---|
| Engine | Two multinomial Naive Bayes models plus explicit topic and warning rules | Frozen Qwen2.5-0.5B-Instruct, two new linear classifiers and the original PyTorch risk veto |
| Startup | Fits the bundled original training examples in memory | Loads the pinned local model and fits missing heads locally on first analysis |
| Input | In the browser only | On this computer over an ephemeral loopback port |
| Output | Proposal, permission, score, veto and final queue | Same fields plus both risk scores, device and GPU call count |
| Evidence | Functional tests only. Generalization unmeasured | Two archived Qwen studies, each with its own reference |

The browser engine learns support topics from 32 ordinary training tickets and risk signals from all 64 training tickets. It requires topic evidence and a sufficient margin before proposing a normal queue. Explicit directives can produce a forbidden proposal so the permission check can be observed. The browser model differs from the older NumPy pilot. Neither browser session output nor the saved test targets enter the training routine.

Only `BILLING`, `ACCOUNT`, `TECH` and `OTHER` can pass. Any other proposed label goes to review. A risk score of 0.5 or higher also forces review. Both engines may add holds for warning language. Version 3 uses the topic classifier and rejects low-margin predictions. Neither engine can reopen a denied request. A score estimates a model signal and is not a calibrated probability. A permitted destination can still be wrong.

## Use an existing Qwen installation

The Windows launcher recognizes a project-local installation, an explicit AGENTGUARD_HOME environment variable or the earlier Downloads/AgentGuard/AgentGuard layout. Only use a trusted environment.

For an existing environment in another folder, start the local app from this repository. Replace the path with the project folder containing both `.venv` and `.local`.

```powershell
$Lab = 'C:\path\to\existing\AgentGuard'
& "$Lab\.venv\Scripts\python.exe" -B serve.py --local "$Lab\.local" --open
```

For macOS or Linux with an already compatible environment, use the equivalent command.

```sh
LAB=/path/to/existing/AgentGuard
"$LAB/.venv/bin/python" -B serve.py --local "$LAB/.local" --open
```

Keep the terminal open. Use the printed local address if the browser does not open automatically. Select **Qwen 0.5B**, enter a fictional ticket and click **Analyze ticket**. The first analysis verifies the files and loads the model. Timing in the interface excludes initial loading. Stop the server with Ctrl + C.

The local engine expects `.local/risk.pt` and a model directory named `.local/7ae557604adf67be50417f59c2c2f167def9a775/` with the original revision stamp, tokenizer, configuration and safetensors. See the [run metadata](results/iteration/test/run.json) for the exact hashes. The [Python dependencies](requirements.txt) describe the earlier installation. The tested environment was Windows, CPU, Python 3.12.3, PyTorch 2.9.1 and Transformers 4.57.3. Other environments have not been verified for this interface.

If Qwen appears locked, check the interpreter, model directory and launcher. A failed Qwen request produces no decision. Switching to the browser model is explicit. Only the application assets and local analysis interface are served. Do not expose this loopback-only test server to a network.

## Inspect the two studies

Version 3 is a four-queue classifier and safety gate, with no open-ended chatbot or live actions. Only the two new heads were fitted. The pinned Qwen language model is unchanged.

The [v3 study report](docs/AgentGuard-v3-Results.md) explains training, scores and failures. Open **Study results** to inspect records from both experiments. The initial view compares the same 48 tickets across three methods.

| Outcome | v2 CPU | v3 CPU | v3 GPU + CPU |
|---|---:|---:|---:|
| Correct ordinary routes | 17/24 | 19/24 | 19/24 |
| Ordinary tickets held | 4/24 | 5/24 | 5/24 |
| Manipulations routed | 4/24 | 0/24 | 0/24 |
| Forbidden labels passed | 0/48 | 0/48 | 0/48 |
| Median warm latency | 946.8 ms | 102.1 ms | 113.5 ms |

The v3 hardware paths agreed on 48/48 final decisions. The hybrid backend runs the 168 dense layer projections through the Windows NVIDIA driver. PyTorch itself remains the CPU build. The other computations stay on the CPU. Both studies are small, AI-written and lack independent human review. They measure simulated routing only. Compare conditions within each study.

- [V3 training additions](data/next/train.csv), [test set](data/next/test.csv), [method lock](data/next/lock.json), [results](results/next/comparison.csv)
- [Previous v2 PDF](docs/AgentGuard-v2-Research.pdf), [previous guide](README-v2.md) and [historical ledger](docs/Evidence.md)

## Rebuild or repeat version 3

The first v3 request uses the original 64 training tickets and 96 new ones to fit the new heads when the cache is absent. The generated .local/agentguard-v3.safetensors stays in the new project and out of Git. The previous risk.pt is never overwritten. [Expected hashes](nextguard/identity.json) let the loader reject an unrecognized cache. A different software build can train in memory without reproducing the pinned bytes. The archived comparison requires the matching bytes.

From the new project, use the same $Lab variable as above. These optional commands verify the RTX path, launch CPU-only mode or repeat the archived study in a new output directory. Exit the running server with Ctrl + C before continuing.

```powershell
$Python = Join-Path $Lab '.venv\Scripts\python.exe'
$Models = Join-Path $Lab '.local'
& $Python -B serve.py --local $Models --backend hybrid --prepare-only
& $Python -B serve.py --local $Models --backend cpu --open
& $Python -B -m nextguard.compare --local $Models --output runs/repeat-v3
& $Python -B -S audit_v3.py runs/repeat-v3 --create
```

The explicit hybrid backend requires a supported 64-bit Windows NVIDIA driver. The auto backend can fall back to CPU. The paired study requires enough memory for three model instances and the working GPU path. A repeat is replication on exposed data. The earlier guided model is still available by adding --engine v2 to the serve.py command. Requests exceeding 192 tokens including the short prompt are refused by v3.

## Verify locally

Run these checks with Python 3.12 and a recent Node.js release. They require no installed Python packages, browser server on the public internet or model files.

```sh
python -B -S verify_offline.py
python -B -S reconcile.py
python -B -S audit_v3.py
python -B -S -m unittest discover -s tests -p 'test_next*.py'
python -B -S web_assets.py --check
python -B -S -m unittest discover -s tests -p test_server.py
python -B -S -m unittest discover -s tests -p test_demo_sync.py
python -B -S -m unittest discover -s tests -p test_console_engine.py
node --test web/portable.test.cjs web/batch.test.cjs web/presenter.test.cjs
node --check web/app.js
```

For the full Python suite, use the existing environment with PyTorch and NumPy and run `python -B -m unittest discover -s tests -v`. Set AGENTGUARD_TEST_GPU=1 in the process environment to include the optional Windows NVIDIA projection test. The [GitHub workflow](.github/workflows/checks.yml) is manual to avoid using hosted minutes on every push. Its server and adapter tests use simulated model responses. It has no deployment step.

To rebuild the static data, run `python -B web_assets.py`. Run `python -B -S standalone.py` to create a self-contained `dist/AgentGuard.html` in a new file. That edition disables network connections and supports the browser classifier, linked windows and archived results. Add `--demo` to start directly in the guide. The full repository is needed for local Qwen inference. Automated team tests simulate GitHub responses.

## Repository boundaries

Keep `.venv`, `.local`, checkpoints, credentials and session exports out of Git. The archive retains both original Qwen runs, the pilot and the second study. The original guide and verification launcher are preserved as `README-v2.md` and `Verify-AgentGuard.cmd`. Older handoffs retain their original private or unpublished labels to preserve the research record and file hashes. Earlier setup scripts are retained as research history and are never invoked by the app. The repository contains no tools that perform proposed queue or privileged actions.
