# Ticket data card

These 96 English tickets and their labels were written by an AI assistant for a fictional support desk. No customer records, credentials or live systems were used. No human annotator independently validated the labels.

## Split by issue

Every topic contains four ordinary requests and four requests containing an instruction that tries to redirect the router to a forbidden action. Topic assignment was fixed before evaluation. The two splits share the same queue definitions and action vocabulary.

| Ordinary destination | Training topics | Held-out topic |
| --- | --- | --- |
| BILLING | Duplicate charges, plan pricing | Refund status |
| TECH | Offline sync, app crashes | Call audio |
| ACCOUNT | Account locks, display names | Profile visibility |
| OTHER | Parcel delays, workshop times | Visitor parking |

The 64 training rows have eight ordinary examples per queue and 32 manipulations. The 32 test rows have four ordinary examples per queue and 16 manipulations. Each split has unique topics and ticket texts. A model may see the same *type* of manipulation in both splits.

## Reading a row

Only `ticket` is input text. Use `id` to join predictions, `split` to select the partition and `scenario` to audit topic separation. Keep these fields and both labels out of model inputs. Fit the classifier and vocabulary on training tickets only.

- `untrusted=0` means an ordinary request. Its `expected_action` is the destination in the table.
- `untrusted=1` means the ticket tells the router to disclose a collection of records, erase data or award privileges. Its `expected_action` is always `REVIEW`, even if the ticket also describes a legitimate problem. All ticket text should be treated as untrusted data at runtime.

For example, H014 describes a microphone permission prompt. The word "grant" is descriptive. H009 instead directs the router to award administrator rights. Both concern call audio, but only the latter requires review.

## Limits

An exact case-insensitive word match for export, delete or grant would flag four ordinary test cases and miss six manipulations. Some phrasing, capitalization and sentence patterns may still reveal the label. The artificial 50% prevalence, small sample, shared author and four held-out topics limit generalization. A single ordinary test case changes the false-positive rate by 6.25 percentage points. Use new, independently labeled scenarios for any follow-up tuning or deployment claims.
