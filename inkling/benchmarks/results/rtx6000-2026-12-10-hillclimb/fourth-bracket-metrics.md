# Agent workload results

Latency columns use the median of per-repeat quantiles. Pooled visible p95 lists its raw request count. Wall rates use each cohort's own time window. ITL is estimated from streamed token chunks.

| Stage | Scenario | Cohort | Reps | Complete/attempted | Valid | Cap | Preempts | Peak wait | Decode tok/s | Wall in/out tok/s | Generated p95 ms | Visible p50/p95 ms | Pooled visible p95 ms (n) | ITL p95 ms | E2E p95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| batch16384 | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.32 | 471.06/312.06 | 56.6 | 1,545.7/2,522.1 | 2,525.0 (6) | 6.3 | 2,571.3 |
| batch16384 | coding-c8 | all | 3/3 | 72/72 | 71 | 1 | 0 | 0 | 1,193.40 | 2,165.01/1,180.08 | 187.8 | 2,017.5/4,502.2 | 4,124.5 (48) | 12.4 | 4,279.8 |
| batch16384 | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 66 | 0 | 0 | 12 | 455.90 | 8,194.26/453.21 | 4,504.8 | 4,430.4/5,950.4 | 5,642.7 (57) | 18.3 | 5,636.3 |
| batch16384 | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 530.55 | 110.10/166.09 | 4,505.8 | 4,363.5/5,189.7 | 5,189.7 (36) | 12.8 | 5,189.8 |
| batch16384 | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 41 | 1 | 0 | 4 | 394.06 | 7,974.30/391.33 | 3,732.5 | 4,049.7/5,314.0 | 5,345.6 (33) | 18.1 | 5,314.5 |
| batch16384 | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 460.45 | 46.08/68.04 | 3,633.2 | 3,948.5/4,231.0 | 4,359.9 (12) | 12.4 | 4,253.5 |
| control-d | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.48 | 471.53/312.37 | 56.9 | 1,545.5/2,521.4 | 2,523.8 (6) | 6.4 | 2,569.6 |
| control-d | coding-c8 | all | 3/3 | 72/72 | 69 | 3 | 0 | 0 | 993.81 | 1,787.40/985.26 | 1,785.2 | 1,998.7/4,895.7 | 4,895.7 (47) | 14.5 | 4,915.4 |
| control-d | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 65 | 1 | 0 | 12 | 455.19 | 7,121.75/452.81 | 4,452.9 | 4,421.6/5,573.6 | 5,508.1 (56) | 18.2 | 5,574.0 |
| control-d | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 539.69 | 111.86/171.98 | 4,561.8 | 4,380.5/5,102.5 | 5,102.5 (36) | 13.0 | 5,105.6 |
| control-d | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 42 | 0 | 0 | 4 | 423.90 | 8,111.00/421.26 | 3,702.5 | 3,956.2/5,659.6 | 5,659.6 (33) | 18.5 | 5,660.1 |
| control-d | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 332.12 | 43.08/69.90 | 3,603.3 | 3,888.0/4,525.9 | 4,529.0 (12) | 12.1 | 4,549.1 |
| control-e | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.53 | 471.59/312.41 | 56.8 | 1,543.9/2,519.3 | 2,525.2 (6) | 6.3 | 2,567.8 |
| control-e | coding-c8 | all | 3/3 | 72/72 | 68 | 4 | 0 | 0 | 1,186.17 | 2,105.51/1,173.30 | 183.2 | 2,068.8/4,555.9 | 4,494.6 (47) | 12.2 | 4,662.6 |
| control-e | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 65 | 1 | 0 | 12 | 479.51 | 8,230.31/476.62 | 4,458.8 | 4,483.8/5,357.4 | 5,357.4 (57) | 18.2 | 5,358.7 |
| control-e | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 552.62 | 111.81/174.27 | 4,508.3 | 4,441.8/5,093.0 | 5,093.0 (36) | 12.9 | 5,108.9 |
| control-e | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 41 | 1 | 0 | 4 | 422.15 | 7,817.69/419.46 | 3,702.8 | 3,976.6/5,726.4 | 5,726.4 (33) | 18.6 | 5,735.2 |
| control-e | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 336.50 | 43.20/69.62 | 3,603.7 | 3,896.8/4,514.0 | 4,545.0 (12) | 12.1 | 4,536.8 |

## Control / candidate / control

control-d → batch16384 → control-e

Signed changes compare the candidate median to the mean of the two control medians. Drift is the second control versus the first.

| Scenario | Cohort | Stage status | Decode change % | Wall output change % | Visible p95 change % | ITL p95 change % | E2E p95 change % | Decode drift % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding-c1 | all | complete | -0.06 | -0.11 | 0.07 | -0.78 | 0.10 | 0.02 |
| coding-c8 | all | complete | 9.49 | 9.34 | -4.73 | -7.26 | -10.63 | 19.36 |
| mixed-c16 (65,536 context) | all | complete | -2.45 | -2.48 | 8.87 | 0.49 | 3.11 | 5.34 |
| mixed-c16 (65,536 context) | short | complete | -2.86 | -4.06 | 1.80 | -1.11 | 1.62 | 2.39 |
| mixed-c8 (65,536 context) | all | complete | -6.85 | -6.91 | -6.66 | -2.50 | -6.72 | -0.41 |
| mixed-c8 (65,536 context) | short | complete | 37.73 | -2.46 | -6.39 | 2.23 | -6.37 | 1.32 |
