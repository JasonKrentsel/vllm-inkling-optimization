# Agent workload results

Latency columns use the median of per-repeat quantiles. Pooled visible p95 lists its raw request count. Wall rates use each cohort's own time window. ITL is estimated from streamed token chunks.

| Stage | Scenario | Cohort | Reps | Complete/attempted | Valid | Cap | Preempts | Peak wait | Decode tok/s | Wall in/out tok/s | Generated p95 ms | Visible p50/p95 ms | Pooled visible p95 ms (n) | ITL p95 ms | E2E p95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| batch4096 | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 317.17 | 473.88/313.93 | 57.3 | 1,535.2/2,503.4 | 2,505.8 (6) | 6.3 | 2,552.8 |
| batch4096 | coding-c8 | all | 3/3 | 72/72 | 68 | 4 | 0 | 0 | 939.67 | 1,700.63/931.57 | 191.8 | 1,881.4/4,213.8 | 4,213.8 (46) | 12.0 | 3,935.0 |
| batch4096 | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 63 | 3 | 0 | 12 | 447.89 | 7,821.25/445.76 | 4,519.2 | 4,569.2/5,540.1 | 5,525.5 (57) | 24.2 | 5,453.2 |
| batch4096 | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 637.99 | 109.85/173.00 | 4,622.8 | 4,666.5/5,202.1 | 5,243.4 (36) | 12.8 | 5,202.2 |
| batch4096 | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 41 | 1 | 0 | 4 | 387.06 | 7,972.58/383.96 | 4,018.2 | 4,270.3/5,383.1 | 5,383.1 (33) | 24.1 | 5,383.6 |
| batch4096 | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 373.64 | 42.08/60.33 | 3,918.9 | 4,176.1/4,634.1 | 4,690.7 (12) | 12.5 | 4,657.5 |
| control-a | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.43 | 471.01/312.03 | 57.5 | 1,545.3/2,519.4 | 2,520.0 (6) | 6.3 | 2,567.9 |
| control-a | coding-c8 | all | 3/3 | 72/72 | 69 | 3 | 0 | 0 | 639.14 | 1,187.23/635.80 | 3,529.4 | 3,297.3/8,534.6 | 9,182.8 (47) | 16.2 | 8,319.2 |
| control-a | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 65 | 1 | 0 | 12 | 492.39 | 7,689.78/489.68 | 4,483.5 | 4,508.8/5,610.7 | 5,528.2 (56) | 17.4 | 5,632.6 |
| control-a | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 572.88 | 113.39/172.16 | 4,576.7 | 4,509.0/5,035.5 | 5,035.5 (36) | 12.9 | 5,035.6 |
| control-a | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 42 | 0 | 0 | 4 | 357.77 | 7,146.43/343.17 | 3,702.0 | 4,094.0/7,458.0 | 7,458.0 (33) | 18.0 | 7,544.0 |
| control-a | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 337.34 | 43.27/65.11 | 3,602.3 | 3,895.1/4,507.6 | 6,383.7 (12) | 12.1 | 4,530.0 |
| control-b | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.53 | 471.42/312.30 | 56.8 | 1,544.1/2,517.7 | 2,519.1 (6) | 6.4 | 2,566.9 |
| control-b | coding-c8 | all | 3/3 | 72/72 | 71 | 1 | 0 | 0 | 1,175.67 | 2,063.37/1,163.65 | 184.7 | 2,242.8/4,554.9 | 4,122.9 (48) | 11.9 | 4,056.8 |
| control-b | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 66 | 0 | 0 | 12 | 480.70 | 8,117.33/478.25 | 4,414.2 | 4,427.3/5,754.1 | 5,544.1 (57) | 18.1 | 5,254.6 |
| control-b | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 554.62 | 112.76/173.35 | 4,493.0 | 4,393.0/5,033.4 | 5,033.4 (36) | 12.7 | 5,064.5 |
| control-b | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 42 | 0 | 0 | 4 | 417.88 | 8,333.12/415.36 | 3,705.0 | 3,975.9/5,566.2 | 5,566.2 (33) | 17.7 | 5,566.7 |
| control-b | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 335.33 | 43.08/69.89 | 3,605.6 | 3,899.4/4,526.6 | 4,537.7 (12) | 12.0 | 4,549.8 |

## Control / candidate / control

control-a → batch4096 → control-b

Signed changes compare the candidate median to the mean of the two control medians. Drift is the second control versus the first.

| Scenario | Cohort | Stage status | Decode change % | Wall output change % | Visible p95 change % | ITL p95 change % | E2E p95 change % | Decode drift % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding-c1 | all | complete | 0.54 | 0.57 | -0.60 | -0.95 | -0.57 | 0.03 |
| coding-c8 | all | complete | 3.56 | 3.54 | -35.62 | -14.33 | -36.41 | 83.95 |
| mixed-c16 (65,536 context) | all | complete | -7.94 | -7.89 | -2.50 | 36.63 | 0.18 | -2.37 |
| mixed-c16 (65,536 context) | short | complete | 13.17 | 0.14 | 3.33 | 0.24 | 3.01 | -3.19 |
| mixed-c8 (65,536 context) | all | complete | -0.20 | 1.24 | -17.34 | 35.28 | -17.87 | 16.80 |
| mixed-c8 (65,536 context) | short | complete | 11.09 | -10.62 | 2.59 | 3.84 | 2.59 | -0.60 |
