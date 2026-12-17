# Drift report: each May-June week vs Jan-April training data

Reference: 21,288 jobs (Jan-Apr, 48 tenants). The 12 held-out tenants appear only in the weekly batches.

## Summary

| week | jobs | max PSI | feature | flagged |
|---|---|---|---|---|
| 2026-05-04 | 1492 | 1.0822 | tenant_id | tenant_id |
| 2026-05-11 | 1524 | 0.9722 | tenant_id | tenant_id |
| 2026-05-18 | 1495 | 1.0750 | tenant_id | tenant_id |
| 2026-05-25 | 1520 | 1.1028 | tenant_id | tenant_id |
| 2026-06-01 | 1556 | 1.1034 | tenant_id | tenant_id |
| 2026-06-08 | 1529 | 1.0395 | tenant_id | tenant_id |
| 2026-06-15 | 1531 | 1.0257 | tenant_id | tenant_id |
| 2026-06-22 | 1697 | 1.1342 | tenant_id | tenant_id |

## Week of 2026-05-04 (1,492 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0054 | stable | 0.018 | 0.75 | 54.52 | 55.31 |  |
| concurrent_jobs | 0.0065 | stable | 0.018 | 0.749 | 10.0 | 10.0 |  |
| queue_depth | 0.0055 | stable | 0.0183 | 0.735 | 75.0 | 74.0 |  |
| dest_latency_ms | 0.0077 | stable | 0.0158 | 0.874 | 55.0 | 57.0 |  |
| hour_of_day | 0.0044 | stable | 0.0184 | 0.726 | 12.0 | 11.5 |  |
| **tenant_id** | 1.0822 | MAJOR + 12 unseen (19.6% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0016 | stable |  |  |  |  |  |
| protocol | 0.0042 | stable |  |  |  |  |  |
| source | 0.0009 | stable |  |  |  |  |  |
| region | 0.0019 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0027 | stable |  |  |  |  |  |
| quota_warning | 0.0002 | stable |  |  |  |  |  |
| day_of_week | 0.0026 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-05-11 (1,524 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.006 | stable | 0.0165 | 0.829 | 54.52 | 53.88 |  |
| concurrent_jobs | 0.0012 | stable | 0.0099 | 0.999 | 10.0 | 10.0 |  |
| queue_depth | 0.0025 | stable | 0.0256 | 0.303 | 75.0 | 72.0 |  |
| dest_latency_ms | 0.0051 | stable | 0.0192 | 0.665 | 55.0 | 52.0 |  |
| hour_of_day | 0.0062 | stable | 0.0223 | 0.472 | 12.0 | 11.0 |  |
| **tenant_id** | 0.9722 | MAJOR + 12 unseen (18.0% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0062 | stable |  |  |  |  |  |
| protocol | 0.0003 | stable |  |  |  |  |  |
| source | 0.0016 | stable |  |  |  |  |  |
| region | 0.0016 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0073 | stable |  |  |  |  |  |
| quota_warning | 0.0 | stable |  |  |  |  |  |
| day_of_week | 0.0016 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-05-18 (1,495 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0053 | stable | 0.0238 | 0.399 | 54.52 | 54.95 |  |
| concurrent_jobs | 0.0029 | stable | 0.0143 | 0.934 | 10.0 | 10.0 |  |
| queue_depth | 0.0082 | stable | 0.0346 | 0.069 | 75.0 | 79.0 |  |
| dest_latency_ms | 0.0088 | stable | 0.0201 | 0.617 | 55.0 | 52.0 |  |
| hour_of_day | 0.0057 | stable | 0.0181 | 0.743 | 12.0 | 12.0 |  |
| **tenant_id** | 1.075 | MAJOR + 12 unseen (19.7% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0019 | stable |  |  |  |  |  |
| protocol | 0.0029 | stable |  |  |  |  |  |
| source | 0.0053 | stable |  |  |  |  |  |
| region | 0.0023 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0014 | stable |  |  |  |  |  |
| quota_warning | 0.0007 | stable |  |  |  |  |  |
| day_of_week | 0.0015 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-05-25 (1,520 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0094 | stable | 0.025 | 0.332 | 54.52 | 50.23 |  |
| concurrent_jobs | 0.0126 | stable | 0.0154 | 0.885 | 10.0 | 10.0 |  |
| queue_depth | 0.005 | stable | 0.0146 | 0.917 | 75.0 | 74.0 |  |
| dest_latency_ms | 0.0017 | stable | 0.0137 | 0.949 | 55.0 | 53.0 |  |
| hour_of_day | 0.0026 | stable | 0.0106 | 0.997 | 12.0 | 12.0 |  |
| **tenant_id** | 1.1028 | MAJOR + 12 unseen (20.2% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0083 | stable |  |  |  |  |  |
| protocol | 0.0013 | stable |  |  |  |  |  |
| source | 0.0065 | stable |  |  |  |  |  |
| region | 0.0069 | stable |  |  |  |  |  |
| chunk_size_mb | 0.006 | stable |  |  |  |  |  |
| quota_warning | 0.0008 | stable |  |  |  |  |  |
| day_of_week | 0.0009 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-06-01 (1,556 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0071 | stable | 0.0182 | 0.715 | 54.52 | 55.27 |  |
| concurrent_jobs | 0.0083 | stable | 0.0249 | 0.326 | 10.0 | 10.0 |  |
| queue_depth | 0.0018 | stable | 0.0172 | 0.777 | 75.0 | 74.0 |  |
| dest_latency_ms | 0.0094 | stable | 0.0253 | 0.306 | 55.0 | 52.0 |  |
| hour_of_day | 0.0019 | stable | 0.017 | 0.787 | 12.0 | 11.0 |  |
| **tenant_id** | 1.1034 | MAJOR + 12 unseen (20.1% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0011 | stable |  |  |  |  |  |
| protocol | 0.0012 | stable |  |  |  |  |  |
| source | 0.0025 | stable |  |  |  |  |  |
| region | 0.0051 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0009 | stable |  |  |  |  |  |
| quota_warning | 0.0 | stable |  |  |  |  |  |
| day_of_week | 0.0014 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-06-08 (1,529 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0071 | stable | 0.033 | 0.0866 | 54.52 | 64.44 |  |
| concurrent_jobs | 0.0055 | stable | 0.0176 | 0.764 | 10.0 | 10.0 |  |
| queue_depth | 0.0078 | stable | 0.0139 | 0.942 | 75.0 | 74.0 |  |
| dest_latency_ms | 0.0061 | stable | 0.0193 | 0.654 | 55.0 | 55.0 |  |
| hour_of_day | 0.0093 | stable | 0.0253 | 0.314 | 12.0 | 12.0 |  |
| **tenant_id** | 1.0395 | MAJOR + 12 unseen (18.8% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0055 | stable |  |  |  |  |  |
| protocol | 0.0022 | stable |  |  |  |  |  |
| source | 0.0006 | stable |  |  |  |  |  |
| region | 0.0033 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0018 | stable |  |  |  |  |  |
| quota_warning | 0.0004 | stable |  |  |  |  |  |
| day_of_week | 0.0028 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-06-15 (1,531 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0058 | stable | 0.0263 | 0.273 | 54.52 | 58.15 |  |
| concurrent_jobs | 0.0047 | stable | 0.0145 | 0.921 | 10.0 | 10.0 |  |
| queue_depth | 0.0057 | stable | 0.0204 | 0.584 | 75.0 | 76.0 |  |
| dest_latency_ms | 0.0034 | stable | 0.021 | 0.545 | 55.0 | 53.0 |  |
| hour_of_day | 0.0097 | stable | 0.0151 | 0.894 | 12.0 | 12.0 |  |
| **tenant_id** | 1.0257 | MAJOR + 12 unseen (19.0% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0083 | stable |  |  |  |  |  |
| protocol | 0.0016 | stable |  |  |  |  |  |
| source | 0.0003 | stable |  |  |  |  |  |
| region | 0.002 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0015 | stable |  |  |  |  |  |
| quota_warning | 0.0016 | stable |  |  |  |  |  |
| day_of_week | 0.0017 | stable |  |  |  |  |  |

Flagged: tenant_id

## Week of 2026-06-22 (1,697 jobs)

| feature | psi | status | ks_stat | ks_p | ref_median | batch_median | unseen_values |
|---|---|---|---|---|---|---|---|
| size_mb | 0.0058 | stable | 0.0204 | 0.525 | 54.52 | 50.03 |  |
| concurrent_jobs | 0.0048 | stable | 0.0106 | 0.993 | 10.0 | 10.0 |  |
| queue_depth | 0.0031 | stable | 0.0182 | 0.665 | 75.0 | 73.0 |  |
| dest_latency_ms | 0.0075 | stable | 0.0118 | 0.979 | 55.0 | 56.0 |  |
| hour_of_day | 0.0093 | stable | 0.0339 | 0.0528 | 12.0 | 12.0 |  |
| **tenant_id** | 1.1342 | MAJOR + 12 unseen (20.6% of rows) |  |  |  |  | tenant_001, tenant_006, tenant_013, tenant_014, tenant_034, tenant_037, tenant_046, tenant_047 ... |
| file_type | 0.0025 | stable |  |  |  |  |  |
| protocol | 0.0024 | stable |  |  |  |  |  |
| source | 0.0041 | stable |  |  |  |  |  |
| region | 0.0033 | stable |  |  |  |  |  |
| chunk_size_mb | 0.0006 | stable |  |  |  |  |  |
| quota_warning | 0.0017 | stable |  |  |  |  |  |
| day_of_week | 0.0058 | stable |  |  |  |  |  |

Flagged: tenant_id
