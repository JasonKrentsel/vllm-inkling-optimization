# Agent workload results

Latency columns use the median of per-repeat quantiles. Pooled visible p95 lists its raw request count. Wall rates use each cohort's own time window. ITL is estimated from streamed token chunks.

| Stage | Scenario | Cohort | Reps | Complete/attempted | Valid | Cap | Preempts | Peak wait | Decode tok/s | Wall in/out tok/s | Generated p95 ms | Visible p50/p95 ms | Pooled visible p95 ms (n) | ITL p95 ms | E2E p95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| control-c | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.72 | 471.62/312.43 | 56.7 | 1,543.2/2,516.8 | 2,517.0 (6) | 6.4 | 2,566.2 |
| control-c | coding-c8 | all | 3/3 | 72/72 | 69 | 3 | 0 | 0 | 1,200.62 | 2,150.30/1,185.74 | 193.0 | 2,035.4/4,450.2 | 4,241.4 (47) | 12.1 | 4,362.0 |
| control-c | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 64 | 2 | 0 | 12 | 473.13 | 7,779.49/471.51 | 4,457.0 | 4,517.6/5,290.5 | 5,238.3 (56) | 17.8 | 5,291.1 |
| control-c | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 545.89 | 113.60/167.89 | 4,535.8 | 4,487.2/5,002.3 | 5,002.3 (36) | 12.8 | 5,025.4 |
| control-c | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 40 | 2 | 0 | 4 | 433.28 | 8,061.74/430.30 | 3,706.0 | 4,000.8/5,411.0 | 5,411.0 (31) | 18.1 | 5,573.0 |
| control-c | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 484.56 | 47.20/65.06 | 3,606.5 | 3,887.2/4,129.3 | 4,551.0 (12) | 12.1 | 4,152.0 |
| control-d | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.48 | 471.53/312.37 | 56.9 | 1,545.5/2,521.4 | 2,523.8 (6) | 6.4 | 2,569.6 |
| control-d | coding-c8 | all | 3/3 | 72/72 | 69 | 3 | 0 | 0 | 993.81 | 1,787.40/985.26 | 1,785.2 | 1,998.7/4,895.7 | 4,895.7 (47) | 14.5 | 4,915.4 |
| control-d | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 65 | 1 | 0 | 12 | 455.19 | 7,121.75/452.81 | 4,452.9 | 4,421.6/5,573.6 | 5,508.1 (56) | 18.2 | 5,574.0 |
| control-d | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 539.69 | 111.86/171.98 | 4,561.8 | 4,380.5/5,102.5 | 5,102.5 (36) | 13.0 | 5,105.6 |
| control-d | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 42 | 0 | 0 | 4 | 423.90 | 8,111.00/421.26 | 3,702.5 | 3,956.2/5,659.6 | 5,659.6 (33) | 18.5 | 5,660.1 |
| control-d | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 332.12 | 43.08/69.90 | 3,603.3 | 3,888.0/4,525.9 | 4,529.0 (12) | 12.1 | 4,549.1 |
| greedy7 | coding-c1 | all | 3/3 | 9/9 | 9 | 0 | 0 | 0 | 296.08 | 476.24/293.15 | 63.6 | 1,614.5/2,513.9 | 2,515.3 (6) | 11.6 | 2,657.1 |
| greedy7 | coding-c8 | all | 3/3 | 72/72 | 67 | 5 | 0 | 0 | 1,058.23 | 1,801.90/1,048.53 | 186.6 | 1,905.8/5,330.8 | 5,005.8 (45) | 20.8 | 5,159.9 |
| greedy7 | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 65 | 1 | 0 | 12 | 441.24 | 7,476.09/439.46 | 4,272.9 | 4,338.1/6,056.9 | 5,552.7 (56) | 20.5 | 5,349.9 |
| greedy7 | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 519.27 | 115.22/157.07 | 4,405.7 | 4,325.6/4,952.6 | 4,952.6 (36) | 21.3 | 4,952.8 |
| greedy7 | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 40 | 2 | 0 | 4 | 398.23 | 7,573.24/396.01 | 3,702.4 | 4,154.8/5,607.2 | 5,607.2 (31) | 20.4 | 5,627.7 |
| greedy7 | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 380.71 | 45.49/63.36 | 3,603.0 | 3,905.6/4,308.6 | 4,308.8 (12) | 22.9 | 4,308.7 |

## Control / candidate / control

control-c → greedy7 → control-d

Signed changes compare the candidate median to the mean of the two control medians. Drift is the second control versus the first.

| Scenario | Cohort | Stage status | Decode change % | Wall output change % | Visible p95 change % | ITL p95 change % | E2E p95 change % | Decode drift % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding-c1 | all | complete | -6.19 | -6.16 | -0.21 | 80.58 | 3.48 | -0.08 |
| coding-c8 | all | complete | -3.55 | -3.41 | 14.08 | 56.46 | 11.24 | -17.23 |
| mixed-c16 (65,536 context) | all | complete | -4.94 | -4.91 | 11.50 | 13.81 | -1.52 | -3.79 |
| mixed-c16 (65,536 context) | short | complete | -4.33 | -7.57 | -1.97 | 65.41 | -2.23 | -1.14 |
| mixed-c8 (65,536 context) | all | complete | -7.08 | -6.99 | 1.30 | 11.27 | 0.20 | -2.16 |
| mixed-c8 (65,536 context) | short | complete | -6.77 | -6.11 | -0.44 | 88.67 | -0.96 | -31.46 |
