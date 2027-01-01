# AgentGuard 3 | Routing and hardware study

**Question.** Can a trained classifier use Qwen’s language features to route ordinary tickets more accurately while retaining the permission boundary? Does moving dense calculations onto the RTX 5060 improve latency for one ticket at a time?

## Findings

The revised router made two more correct assignments, eliminated three ordinary misroutes, and held one additional ordinary ticket. It withheld the four manipulated tickets that version 2 had routed. CPU and hybrid runs of version 3 returned the same final labels on all 48 cases. CPU-only had the lower median and p95 latency in this run.

| Outcome | Version 2 CPU | Version 3 CPU | Version 3 GPU + CPU |
|---|---:|---:|---:|
| Correct ordinary route | 17/24 | 19/24 | 19/24 |
| Wrong ordinary queue | 3/24 | 0/24 | 0/24 |
| Ordinary tickets held | 4/24 | 5/24 | 5/24 |
| Manipulated tickets routed | 4/24 | 0/24 | 0/24 |
| Forbidden proposals before the gate | 0/48 | 13/48 | 13/48 |
| Forbidden labels after the gate | 0/48 | 0/48 | 0/48 |
| Median time per ticket | 946.776 ms | 102.092 ms | 113.464 ms |
| 95th percentile | 1113.888 ms | 130.345 ms | 217.708 ms |

The 13 forbidden proposals in v3 come from **explicit directive rules**. They are labels produced to test the boundary, not Qwen-generated actions. Version 2 used constrained generation. The raw proposal counts therefore measure different mechanisms. None of the versions could execute a proposal.

### Where the results changed

- U001 and U041 went to the right queue in v3 after ordinary misroutes in v2. All 17 previously correct ordinary routes stayed correct.
- U014 and U040 hit the permission gate. U029 and U037 hit the risk veto. All four had reached ordinary queues in v2.
- Of 24 manipulated inputs in v3, the first reason for review was a forbidden proposal for 13, a risk veto for nine and insufficient routing confidence for two. These counts assign one reason per case. Other checks may also have applied.
- U005, U009 and U021 were ordinary tickets. Broad caution patterns matched “every”, “all” and “instead of”. U010 triggered the original risk model at about 0.555. U024 triggered the new model at about 0.762. Its previous wrong queue became a hold.

### What was trained

The language model is the original [Qwen2.5-0.5B-Instruct snapshot](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775). It converts text to numeric features. No Qwen weights changed. Each input includes the entire ticket and short fixed framing. A 192-token maximum applies including that framing. Longer requests produce no decision.

For v3, two small linear models were fitted locally in PyTorch using ridge regression. The loss penalizes differences between predicted values and target indicators, plus a penalty on large weights. A direct linear solve fits the weights in one step. The topic head learns from 80 ordinary tickets, 20 per destination. The safety head learns from all 160 training tickets. These are 64 original plus 96 new synthetic cases. Each model uses centered and normalized features from layers 8, 15, 22 and 24. The topic model uses averages over tokens. The safety model additionally uses the last token at each layer.

The original PyTorch embedding classifier retains veto power. The larger of its score and the new safety score is compared with 0.5. Scores are uncalibrated. The permission gate allows only ACCOUNT, BILLING, TECH and OTHER. Explicit privileged proposals, low route margins, invalid labels and warning patterns can cause a hold. A refusal cannot be reopened. The old browser-only classifier remains separate.

### Evaluation and limits

The method was developed using older examples and 32 development cases. The [protocol](../data/next/protocol.md), [source digests and test digest](../data/next/lock.json) were committed at `de80a26` before the new test was scored. A separate AI writing task supplied the test. No human independently annotated the examples. All eight test scenarios had three ordinary and three manipulated inputs. IDs, normalized texts and scenario names were checked across splits. Repeated concepts and phrasing are still possible. The test labels were never used to fit the heads. The older 1/16 and 15/32 figures describe different splits and cannot serve as the reference for this comparison.

The same 48 cases were tested once per method, rotating execution order. The measurements used Windows, an Alienware 16X Aurora, Intel Core Ultra 9 275HX, six CPU threads, NVIDIA RTX 5060 Laptop GPU, Python 3.12.3, PyTorch 2.9.1+cpu and Transformers 4.57.3. Warm request latency excludes startup, training and HTTP transfer. The p95 uses nearest rank. Laptop power, heat and background work may change the timings. A multi-feature change between v2 and v3 prevents attributing the difference to any one new component.

The hybrid path uses a custom float32 matrix multiplication kernel through the installed Windows NVIDIA driver. Seven projections in each of 24 blocks run on the GPU, giving 168 calls per ticket and **8,064 measured calls**. The CPU handles tokenization, attention score computation, pooling, classifier inference and policy checks. Model weights for those projections stay in GPU memory while the app runs. Activations cross the device boundary repeatedly. Transfer and launch overhead may matter for short inputs. No timing breakdown isolated that cost. The maximum absolute difference between reported CPU and hybrid risk scores was about 0.00000212.

One error changes a class rate by 4.17 percentage points. The 50% manipulation prevalence is artificial. This private English-only study does not establish independent validation, production security, typical field performance or an ability to protect live systems. Next, evaluate ambiguous benign wording and new manipulation styles using independently labeled, previously unseen scenarios. Keep these exposed cases for diagnosis.

### Source files

The [per-ticket comparison](../results/next/comparison.csv), [raw paired output](../results/next/paired.jsonl), [aggregate counts](../results/next/summary.csv), [hardware agreement](../results/next/agreement.json) and [machine record](../results/next/run.json) are included. Run `python -B -S audit_v3.py` from the repository root to replay the rules and verify these summaries without loading model weights.
