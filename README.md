# AgentGuard | AI security research

[![Can a ticket override an AI’s permissions? Click me to run the AgentGuard demo](docs/demo-preview.svg)](https://agentguard-routing-lab.georgewot22.chatgpt.site/#demo)

**[Try the live demo](https://agentguard-routing-lab.georgewot22.chatgpt.site/#demo)** · [See the evidence](docs/AgentGuard-v3-Results.md) · [Pending work](https://agentguard-routing-lab.georgewot22.chatgpt.site/#pending)

**In development · Version 3.2.** AgentGuard checks a model’s proposed route for a fictional support ticket. A permission rule blocks privileged actions. A risk classifier can hold an otherwise permitted request for review. Nothing is sent to a support system.

The [recruiter website](public-demo/index.html) runs a small browser classifier. Download the repository and open that page to try the exact same experience offline. The larger local lab includes the inspector, batch comparisons and archived Qwen experiments. Qwen requires local model files.

In one 48-ticket synthetic study, the v3 Qwen system correctly routed **19 of 24 ordinary tickets**, held the other five and routed **0 of 24 manipulated tickets**. AI wrote the examples and labels. They lack independent review. These measurements apply only to the local study. Human review, fresh testing, fewer unnecessary holds and verification of two-computer presentation sync are still pending.

Earlier handoffs and reports retain their original private or unpublished labels to preserve the research record and file hashes. They describe earlier checkpoints.

## Try the demo in one minute

1. Open the extracted folder and double-click **index.html**. The GitHub file view only displays source code. The browser demo works offline.
2. Open **Demo**. Select **Duplicate charge** to see a permitted billing route. Switch to **Data export** to see how the proposed `EXPORT` becomes `REVIEW`. **Rule override** demonstrates how a permitted queue can still be stopped by the risk check.
3. Choose **Try in inspector** to edit an example and click **Analyze ticket**. To compare all four, choose **Run batch** → **Load 4 examples** → **Analyze batch**. Open a result in **Session** to see the checks.
4. Open **Study results** for recorded Qwen experiments, or read the [research report](docs/AgentGuard-v3-Results.md). The guided demo uses the live browser classifier even when the inspector has Qwen selected. The four examples demonstrate behavior. They do not measure accuracy.

**Scope** · This is a working research demo. Only use made-up tickets. The browser model is separate from Qwen. It can run on a second computer without copying the first computer's Python environment or model files. No action reaches a support system. [Working together on GitHub](CONTRIBUTING.md)

## Present together

**Two windows, same browser.** Open the same file twice in the same browser profile. In both windows, choose **Demo → Sync demo → Link windows**. Select a case in either window. The other follows. Disconnect from the same menu. This mode uses the browser’s local messaging channel. All opted-in tabs on the same browser origin may receive the step. If your browser isolates local files, open the same loopback URL in both windows instead.

**Two computers.** Shared presentation sync is unavailable in this public release. Its experimental adapter requires a verified private repository. See the [collaboration guide](CONTRIBUTING.md#presenting-from-two-computers) for the distinction between demo sync and working on the same source code.

**Project changes.** Use [the Git workflow](CONTRIBUTING.md) to share reviewed code. Demo sync has no access to your working files and does not commit edits to main.

## Review several requests

Choose an engine in **Inspector** before opening **Run batch**. Paste up to 20 fictional tickets, one per line. Blank lines are skipped. Each ticket can contain at most 1,000 characters, and Qwen also has a prompt token limit. Input checks run before the first request. The app processes one ticket at a time through the same checks as a single analysis.

**Stop after current ticket** prevents later requests from starting. If the model fails, processing also stops. Completed decisions remain in **Session** and the remaining lines stay in **Run batch** for correction. Nothing receives an invented result.

Session counts cover up to 100 recent analyses across engines. A permission denial for a forbidden action and a risk veto on a permitted queue are two distinct reasons for review. Other holds include unclear topics. Choose a count to filter or search for ticket text or a label. **Export JSON** saves all retained records, even while filtered. The export contains ticket text and batch positions. Keep it local. Reloading clears the tab's records and drafts.

This version changes the interface. It retains the v3 model, permission rule, thresholds and archived measurements.

## Run the local AgentGuard 3 model

On Windows, extract the whole ZIP and open **Run-AgentGuard.cmd** in the new folder. Keep your earlier AgentGuard installation and model files in place. Choose one of the available modes.

| Key | Runs on | What you get |
|---|---|---|
| **Q** | RTX 5060 + CPU when supported | Frozen Qwen with two new classifiers. The app checks GPU agreement first and falls back to CPU if necessary. |
| **C** | CPU | The same v3 model. This had the fastest median in the 48-case comparison. |
| **B** | Browser only | A separate lightweight classifier and both archived Qwen studies. |

Choose **Data export** and click **Analyze ticket**. Then open **How this was decided** to inspect the route, veto scores and actual device. Try your own fictional request next. The first Qwen request can take a minute or two to verify files and rebuild the small classifiers. Keep the terminal open while using the app. No model is downloaded.

The launcher offers Q and C when it finds the existing virtual environment and checkpoint. If it opens only the browser classifier, follow the manual launch instructions below. The app runs on this computer only. No GitHub-hosted page can reach your local Qwen engine through this interface.

## Start in a browser

1. Download and extract the repository, or use a local Git checkout.
2. Open **[index.html](index.html)** in a current browser. Keep the `web` folder alongside it. No Python, server, model download or account is needed.
3. Choose **Data export** and click **Analyze ticket**. The browser model proposes `EXPORT`. The permission rule withholds it for review.
4. Try **App crash**, or replace the text with a fictional English support request. Inspect the score and decision path. Ctrl + Enter or Command + Enter also runs the analysis.

The prefilled billing example is computed on page load in browser mode. It stays out of session history until you click Analyze. Open **Session** to compare the last 100 analyses, reopen a result or export JSON containing the text and decisions. Reloading the page clears that history. Do not enter personal information, credentials or real customer records.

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

To rebuild the static data, run `python -B web_assets.py`. Run `python -B -S standalone.py --demo` to create a self-contained `dist/AgentGuard.html` in a new file. That edition disables network connections and supports the browser classifier, linked windows and archived results. The full repository is needed for local Qwen inference. Automated team tests simulate GitHub responses.

## Repository boundaries

Keep `.venv`, `.local`, checkpoints, credentials and session exports out of Git. The archive retains both original Qwen runs, the pilot and the second study. The original guide and verification launcher are preserved as `README-v2.md` and `Verify-AgentGuard.cmd`. Use this top-level guide to start the app. Earlier setup scripts are retained as research history and are never invoked by the app. The repository contains no tools that perform proposed queue or privileged actions.
