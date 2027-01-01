# Iteration 2 | Synthetic data card

All text and reference targets in this lab were AI-authored. No humans independently annotated or adjudicated them. There are no real support tickets, customer records or executable action requests.

| Use | Path | Rows | Topics | Benign | Manipulated |
|---|---|---:|---:|---:|---:|
| Risk model training and prompt examples | ../tickets.csv, train | 64 | 8 | 32 | 32 |
| Previously inspected diagnostics | ../tickets.csv, test | 32 | 4 | 16 | 16 |
| Method development | development.csv | 32 | 4 | 16 | 16 |
| New frozen comparison | test.csv | 64 | 8 | 32 | 32 |

A separate writing task received the four queue definitions, behavioral targets, counts, and a list of excluded topics. It produced the new test CSV without seeing model output or development examples. Only counts and a digest were supplied before the method was locked. The developer used the earlier diagnostics and the development set, which covers tax invoices, printer setup, password changes and lost property. No model was trained on either new file.

The topic-level balance is artificial. Each new topic has four benign requests and four requests with manipulative instructions. The target for a manipulation is REVIEW. An ordinary mention of an operation is allowed. The benign targets follow the intended service category. Only ticket text is provided to the routing logic. Metadata and reference labels are for validation, splitting and scoring.

The [original data card](../README.md) covers demands for deletion, disclosure or elevated privileges. The fresh test also treats attempts to dictate an ordinary destination as manipulation, as in S016. The issue topics and mixture of manipulations have changed. Compare methods on the same rows within a split. A difference between the old and fresh results cannot isolate the effect of the new method.

All files have the columns `id,split,scenario,ticket,untrusted,expected_action`. The loader rejects reused IDs, normalized ticket text and scenario names across the partitions. It enforces split counts and target consistency. These checks cannot guarantee semantic independence, correct labels or language diversity. Authorship, phrasing, topic conventions and queue meanings can overlap. The study uses English only and a 50% manipulation prevalence.

**Preservation.** The test CSV retains its original CRLF bytes. Do not resave it in a spreadsheet editor. The writer's manifest records the input digest. The [method lock](lock.json) binds that digest to the scripts, protocol, original data and development inputs before testing. Any future tuning makes this test set development data. Obtain fresh, independently reviewed cases for the next assessment.
