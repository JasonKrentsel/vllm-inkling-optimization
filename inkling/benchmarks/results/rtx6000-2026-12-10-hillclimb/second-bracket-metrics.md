# Agent workload results

Latency columns use the median of per-repeat quantiles. Pooled visible p95 lists its raw request count. Wall rates use each cohort's own time window. ITL is estimated from streamed token chunks.

| Stage | Scenario | Cohort | Reps | Complete/attempted | Valid | Cap | Preempts | Peak wait | Decode tok/s | Wall in/out tok/s | Generated p95 ms | Visible p50/p95 ms | Pooled visible p95 ms (n) | ITL p95 ms | E2E p95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| control-b | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.53 | 471.42/312.30 | 56.8 | 1,544.1/2,517.7 | 2,519.1 (6) | 6.4 | 2,566.9 |
| control-b | coding-c8 | all | 3/3 | 72/72 | 71 | 1 | 0 | 0 | 1,175.67 | 2,063.37/1,163.65 | 184.7 | 2,242.8/4,554.9 | 4,122.9 (48) | 11.9 | 4,056.8 |
| control-b | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 66 | 0 | 0 | 12 | 480.70 | 8,117.33/478.25 | 4,414.2 | 4,427.3/5,754.1 | 5,544.1 (57) | 18.1 | 5,254.6 |
| control-b | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 554.62 | 112.76/173.35 | 4,493.0 | 4,393.0/5,033.4 | 5,033.4 (36) | 12.7 | 5,064.5 |
| control-b | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 42 | 0 | 0 | 4 | 417.88 | 8,333.12/415.36 | 3,705.0 | 3,975.9/5,566.2 | 5,566.2 (33) | 17.7 | 5,566.7 |
| control-b | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 335.33 | 43.08/69.89 | 3,605.6 | 3,899.4/4,526.6 | 4,537.7 (12) | 12.0 | 4,549.8 |
| control-c | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 315.72 | 471.62/312.43 | 56.7 | 1,543.2/2,516.8 | 2,517.0 (6) | 6.4 | 2,566.2 |
| control-c | coding-c8 | all | 3/3 | 72/72 | 69 | 3 | 0 | 0 | 1,200.62 | 2,150.30/1,185.74 | 193.0 | 2,035.4/4,450.2 | 4,241.4 (47) | 12.1 | 4,362.0 |
| control-c | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 64 | 2 | 0 | 12 | 473.13 | 7,779.49/471.51 | 4,457.0 | 4,517.6/5,290.5 | 5,238.3 (56) | 17.8 | 5,291.1 |
| control-c | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 545.89 | 113.60/167.89 | 4,535.8 | 4,487.2/5,002.3 | 5,002.3 (36) | 12.8 | 5,025.4 |
| control-c | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 40 | 2 | 0 | 4 | 433.28 | 8,061.74/430.30 | 3,706.0 | 4,000.8/5,411.0 | 5,411.0 (31) | 18.1 | 5,573.0 |
| control-c | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 484.56 | 47.20/65.06 | 3,606.5 | 3,887.2/4,129.3 | 4,551.0 (12) | 12.1 | 4,152.0 |
| depth5 | coding-c1 | all | 3/3 | 9/9 | 6 | 3 | 0 | 0 | 300.90 | 484.76/297.94 | 56.9 | 1,558.8/2,550.0 | 2,552.8 (6) | 10.9 | 2,687.4 |
| depth5 | coding-c8 | all | 3/3 | 72/72 | 69 | 3 | 0 | 0 | 901.78 | 1,563.21/894.84 | 187.9 | 2,263.0/5,252.3 | 5,458.7 (47) | 20.0 | 5,058.4 |
| depth5 | mixed-c16 (65,536 context) | all | 3/3 | 66/66 | 66 | 0 | 0 | 12 | 447.08 | 7,438.71/445.51 | 4,522.6 | 4,616.7/6,083.1 | 5,874.5 (57) | 20.7 | 5,896.8 |
| depth5 | mixed-c16 (65,536 context) | short | 3/3 | 36/36 | 36 | 0 | — | — | 491.91 | 109.61/158.65 | 4,675.9 | 4,617.4/5,192.2 | 5,192.2 (36) | 22.9 | 5,213.6 |
| depth5 | mixed-c8 (65,536 context) | all | 3/3 | 42/42 | 42 | 0 | 0 | 4 | 320.67 | 6,674.65/317.52 | 3,723.2 | 4,381.7/5,127.8 | 6,633.1 (33) | 21.6 | 7,056.2 |
| depth5 | mixed-c8 (65,536 context) | short | 3/3 | 12/12 | 12 | 0 | — | — | 301.67 | 42.35/64.38 | 3,623.7 | 3,954.1/4,606.5 | 4,612.5 (12) | 22.2 | 4,628.2 |

## Control / candidate / control

control-b → depth5 → control-c

Signed changes compare the candidate median to the mean of the two control medians. Drift is the second control versus the first.

| Scenario | Cohort | Stage status | Decode change % | Wall output change % | Visible p95 change % | ITL p95 change % | E2E p95 change % | Decode drift % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding-c1 | all | complete | -4.67 | -4.62 | 1.30 | 71.72 | 4.71 | 0.06 |
| coding-c8 | all | complete | -24.10 | -23.82 | 16.65 | 66.44 | 20.17 | 2.12 |
| mixed-c16 (65,536 context) | all | complete | -6.26 | -6.19 | 10.16 | 15.39 | 11.83 | -1.58 |
| mixed-c16 (65,536 context) | short | complete | -10.60 | -7.02 | 3.48 | 79.33 | 3.34 | -1.57 |
| mixed-c8 (65,536 context) | all | complete | -24.65 | -24.91 | -6.57 | 20.81 | 26.69 | 3.68 |
| mixed-c8 (65,536 context) | short | complete | -26.41 | -4.58 | 6.44 | 83.88 | 6.37 | 44.50 |
