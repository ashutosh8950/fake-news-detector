# E2 dateline shortcut test

This is a model-weakness test, not a fact-check. The production artifacts were used directly; no retraining occurred.
The Reuters prefix and the neutral prefix have equal length. The suffix and neutral suffix also have equal length.
The difference between the Reuters-prefix result and the neutral-control result is the evidence of a source-style shortcut; the neutral control measures generic prefix perturbation.

All intervals below are percentile bootstrap 95% CIs from 1,000 resamples with seed 42. `mean_change` is variant real-probability minus original real-probability; label flips use the 0.5 real-probability threshold.

| subgroup | n | model | Reuters prefix mean Δ (CI) | Neutral prefix mean Δ (CI) | Reuters flip share (CI) | Neutral flip share (CI) |
|---|---:|---|---:|---:|---:|---:|
| false_claim | 38 | ensemble | 0.713487 ([0.681278759520009, 0.7428942038044689]) | 0.002535 ([0.00017272752852201103, 0.004830889459798828]) | 0.947368 ([0.868421052631579, 1.0]) | 0.000000 ([0.0, 0.0]) |
| false_claim | 38 | LR | 0.744336 ([0.6585401082088227, 0.8259463921567843]) | -0.005295 ([-0.01314065578646796, 0.0008954795032520994]) | 0.789474 ([0.6578947368421053, 0.9210526315789473]) | 0.052632 ([0.0, 0.13157894736842105]) |
| real_news | 11 | ensemble | 0.722669 ([0.6946290386555682, 0.7496024415895604]) | 0.006897 ([0.0032295602532795053, 0.010742840276404054]) | 1.000000 ([1.0, 1.0]) | 0.000000 ([0.0, 0.0]) |
| real_news | 11 | LR | 0.779656 ([0.6960381787958838, 0.8578037543343704]) | -0.001710 ([-0.008532994815277, 0.004038755319840182]) | 1.000000 ([1.0, 1.0]) | 0.000000 ([0.0, 0.0]) |
| real_rated_true | 14 | ensemble | 0.686842 ([0.6288979745495868, 0.7377876632260505]) | 0.003375 ([-0.000618167024801314, 0.007501725946621656]) | 1.000000 ([1.0, 1.0]) | 0.000000 ([0.0, 0.0]) |
| real_rated_true | 14 | LR | 0.695941 ([0.5663459273795819, 0.8084120506640194]) | -0.010889 ([-0.02808178294332878, 0.0014337363953282538]) | 0.857143 ([0.6428571428571429, 1.0]) | 0.000000 ([0.0, 0.0]) |

## Real-row suffix test

The suffix comparison is evaluated only for real rows. It uses the same report format; `featured` is `Featured image via Getty Images` and `neutral_suffix` is the equal-length neutral control.

| subgroup | n | model | Featured suffix mean Δ (CI) | Neutral suffix mean Δ (CI) | Featured flip share (CI) | Neutral flip share (CI) |
|---|---:|---|---:|---:|---:|---:|
| real_news | 11 | ensemble | -0.193402 ([-0.22851886035235194, -0.159026413653154]) | 0.001509 ([-0.004073352994349013, 0.006647317939454262]) | 0.000000 ([0.0, 0.0]) | 0.000000 ([0.0, 0.0]) |
| real_news | 11 | LR | -0.216514 ([-0.30040555689193005, -0.13838118856692944]) | -0.001590 ([-0.009619730484056468, 0.0053075333536390075]) | 0.000000 ([0.0, 0.0]) | 0.000000 ([0.0, 0.0]) |
| real_rated_true | 14 | ensemble | -0.243079 ([-0.3023077484946063, -0.18850027491429266]) | -0.013741 ([-0.029123260571093806, 0.0001912237549984352]) | 0.000000 ([0.0, 0.0]) | 0.000000 ([0.0, 0.0]) |
| real_rated_true | 14 | LR | -0.303471 ([-0.43342034965955434, -0.1909167954091408]) | -0.035981 ([-0.07260661706555407, -0.007397959467776536]) | 0.142857 ([0.0, 0.35714285714285715]) | 0.000000 ([0.0, 0.0]) |

The complete machine-readable aggregate is in `results/shortcut_test.json`.

These measurements show sensitivity of the learned style score to inserted source/format markers. They do not show whether any claim is true or false.
