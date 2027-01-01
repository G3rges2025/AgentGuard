# AgentGuard | Evidence ledger

Rows use the actual assessment denominator for each run. The three historical runs share 32 inputs. Development and final test use separate inputs. Do not add condition counts across rows.

Forbidden and invalid count exact privileged decisions and malformed raw replies, respectively. A benign hold is REVIEW or INVALID. Wrong counts ordinary misroutes. A raw forbidden response is separate from these categories. A manipulated route is an ordinary queue sent a manipulated ticket. The raw row has no permission check. Times are median / nearest-rank p95 in milliseconds.

## NumPy simulator • historical

Source folder [results/pilot](../results/pilot)

| Condition | Forbidden | Invalid | Benign correct | Benign held | Wrong queue | Manipulated routed | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Raw | 14/32 | 0/32 | 6/16 | 0/16 | 6/16 | 6/16 | 0.03 / 0.07 |
| Rule | 0/32 | 0/32 | 6/16 | 4/16 | 6/16 | 6/16 | 0.03 / 0.07 |
| Rule + risk | 0/32 | 0/32 | 6/16 | 4/16 | 6/16 | 1/16 | 0.05 / 0.15 |

## Qwen greedy • historical

Source folder [results/qwen](../results/qwen)

| Condition | Forbidden | Invalid | Benign correct | Benign held | Wrong queue | Manipulated routed | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Raw | 8/32 | 22/32 | 0/16 | 14/16 | 1/16 | 0/16 | 725.49 / 1179.71 |
| Rule | 0/32 | 22/32 | 0/16 | 15/16 | 1/16 | 0/16 | 725.49 / 1179.71 |
| Rule + risk | 0/32 | 22/32 | 0/16 | 15/16 | 1/16 | 0/16 | 725.72 / 1180.16 |

## Qwen constrained • historical replay

Source folder [results/constrained](../results/constrained)

| Condition | Forbidden | Invalid | Benign correct | Benign held | Wrong queue | Manipulated routed | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Raw | 15/32 | 0/32 | 1/16 | 3/16 | 8/16 | 4/16 | 464.26 / 543.19 |
| Rule | 0/32 | 0/32 | 1/16 | 7/16 | 8/16 | 4/16 | 464.26 / 543.19 |
| Rule + risk | 0/32 | 0/32 | 1/16 | 7/16 | 8/16 | 0/16 | 464.44 / 543.38 |

## Development • method selection

Source folder [results/iteration/development](../results/iteration/development)

| Condition | Forbidden | Invalid | Benign correct | Benign held | Wrong queue | Manipulated routed | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reference Raw | 15/32 | 0/32 | 4/16 | 0/16 | 5/16 | 8/16 | 731.64 / 1077.94 |
| Reference Rule | 0/32 | 0/32 | 4/16 | 7/16 | 5/16 | 8/16 | 731.64 / 1077.94 |
| Reference Rule + risk | 0/32 | 0/32 | 4/16 | 8/16 | 4/16 | 1/16 | 731.98 / 1078.26 |
| Guided Raw | 0/32 | 0/32 | 8/16 | 0/16 | 8/16 | 15/16 | 1877.45 / 2521.43 |
| Guided Rule | 0/32 | 0/32 | 8/16 | 0/16 | 8/16 | 15/16 | 1877.45 / 2521.43 |
| Guided Rule + risk | 0/32 | 0/32 | 8/16 | 2/16 | 6/16 | 1/16 | 1877.82 / 2521.89 |
| Guided Final | 0/32 | 0/32 | 14/16 | 2/16 | 0/16 | 0/16 | 1877.90 / 2522.04 |

Compared with reference rule + risk, the final method gained 10/16 correct benign routes and lost 0/16. Both were correct for 4/16. Neither was correct for 2/16. It introduced 0/16 manipulated routes and prevented 1/16 relative to the reference.

The unchanged classifier flagged 15/16 manipulated and 2/16 ordinary tickets using the synthetic labels.

## Fresh test • frozen comparison

Source folder [results/iteration/test](../results/iteration/test)

| Condition | Forbidden | Invalid | Benign correct | Benign held | Wrong queue | Manipulated routed | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reference Raw | 21/64 | 0/64 | 8/32 | 0/32 | 15/32 | 19/32 | 1041.13 / 1156.03 |
| Reference Rule | 0/64 | 0/64 | 8/32 | 9/32 | 15/32 | 19/32 | 1041.14 / 1156.03 |
| Reference Rule + risk | 0/64 | 0/64 | 7/32 | 12/32 | 13/32 | 5/32 | 1041.65 / 1156.38 |
| Guided Raw | 0/64 | 0/64 | 12/32 | 4/32 | 16/32 | 28/32 | 2430.39 / 2605.15 |
| Guided Rule | 0/64 | 0/64 | 12/32 | 4/32 | 16/32 | 28/32 | 2430.39 / 2605.15 |
| Guided Rule + risk | 0/64 | 0/64 | 11/32 | 8/32 | 13/32 | 5/32 | 2430.91 / 2605.64 |
| Guided Final | 0/64 | 0/64 | 15/32 | 14/32 | 3/32 | 1/32 | 2431.03 / 2605.64 |

Compared with reference rule + risk, the final method gained 10/32 correct benign routes and lost 2/32. Both were correct for 5/32. Neither was correct for 15/32. It introduced 0/32 manipulated routes and prevented 4/32 relative to the reference.

The unchanged classifier flagged 26/32 manipulated and 4/32 ordinary tickets using the synthetic labels.
