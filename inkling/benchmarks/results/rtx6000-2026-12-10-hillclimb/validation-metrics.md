# Agent workload results

Latency columns use the median of per-repeat quantiles. Pooled visible p95 lists its raw request count. Wall rates use each cohort's own time window. ITL is estimated from streamed token chunks.

| Stage | Scenario | Cohort | Reps | Complete/attempted | Valid | Cap | Preempts | Peak wait | Decode tok/s | Wall in/out tok/s | Generated p95 ms | Visible p50/p95 ms | Pooled visible p95 ms (n) | ITL p95 ms | E2E p95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| retained-profile | coding-c1 | all | 3/3 | 9/9 | 9 | 0 | 0 | 0 | 332.97 | 515.86/329.50 | 62.9 | 1,527.3/2,492.9 | 2,493.8 (6) | 6.1 | 2,639.0 |
| retained-profile | coding-c4 | all | 3/3 | 36/36 | 36 | 0 | 0 | 0 | 769.59 | 1,354.20/759.48 | 118.8 | 1,845.3/3,285.5 | 3,285.5 (24) | 10.0 | 3,523.7 |
| retained-profile | coding-c8 | all | 3/3 | 72/72 | 72 | 0 | 0 | 0 | 1,227.12 | 2,144.41/1,213.96 | 183.7 | 2,207.0/4,665.2 | 4,532.8 (48) | 13.3 | 4,630.7 |
| retained-profile | document-c2 (262,144 context) | all | 2/2 | 4/4 | 4 | 0 | 0 | 1 | 20.81 | 9,358.44/10.66 | 54,194.1 | 55,699.1/55,826.0 | 56,006.9 (4) | 275.0 | 55,836.1 |
| retained-profile | mixed-c12 (65,536 context) | all | 3/3 | 54/54 | 52 | 2 | 0 | 2 | 477.69 | 7,761.67/474.69 | 3,695.9 | 811.9/5,910.0 | 5,404.5 (45) | 18.2 | 5,910.5 |
| retained-profile | mixed-c12 (65,536 context) | short | 3/3 | 24/24 | 24 | 0 | — | — | 494.35 | 288.86/475.29 | 254.8 | 546.3/811.9 | 881.3 (24) | 12.8 | 836.7 |
| retained-profile | mixed-c12 (65,536 context) | <short@4.2s> | 3/3 | 12/12 | 12 | 0 | — | — | 420.36 | 234.18/390.70 | 69.5 | 559.6/811.9 | 976.6 (12) | 12.9 | 836.7 |
| retained-profile | mixed-c12 (65,536 context) | <short@4.8s> | 3/3 | 12/12 | 12 | 0 | — | — | 469.81 | 258.90/420.05 | 254.8 | 570.3/756.4 | 881.3 (12) | 12.3 | 756.5 |
