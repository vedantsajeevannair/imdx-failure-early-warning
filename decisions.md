# Decisions

All numbers below come from `make run` (they are also in `reports/results.md` and
`reports/metrics.json`). Validation design used everywhere unless stated:

* **Fit:** 1 January to 31 March 2026, 48 tenants (15,981 jobs)
* **Calibration and tuning check:** April 2026, the same 48 tenants (5,307 jobs)
* **Validation:** 1 May to 30 June 2026, all 60 tenants (13,423 jobs). The 12 tenants
  held out of training (chosen at random with seed 42) are the "unseen customers".

## Summary in five lines

1. The honest model reaches **AUC 0.616** on later dates and unseen tenants. The signal in
   this data is weak: quota warnings, sftp, high concurrency and queue depth, very large files.
2. With the post-job columns included, the same model scores **AUC 1.000**. That number is fake.
3. Under the 20 : 2 : 4 costs the alert threshold is **p > 0.0909**. The lowest calibrated
   probability on validation is about 0.12, so the cost-optimal action is **alert on every
   job**. No model beats "always alert" at these costs, and I report that rather than hide it.
4. The model starts to pay off when false alarms cost more. At a false-alarm cost of 4 it
   alerts on 69% of jobs and costs **2.90 per job versus 3.19** for always-alert (9% cheaper).
5. Calibration was already good (ECE 0.011). Re-calibrating did not improve it, and I say so.

---

## Q1. Which columns did I exclude as leakage, and why? Which was least obvious?

| Column | Why it is excluded (one sentence) | AUC on its own |
|---|---|---|
| `actual_duration_s` | The duration is only known when the job has finished. | 0.918 |
| `retry_count` | Retries happen while the job runs; every job with a retry failed in this data. | 1.000 |
| `partial_bytes_transferred` | It is the outcome: it equals the full file size when the job succeeds and is smaller when it fails. | 0.403 (1.000 as a ratio) |
| `error_code` | It is only filled in for failed jobs, so it is the label written another way. | 1.000 |

I also chose not to use three columns that *are* known at job start:

| Column | Why not used |
|---|---|
| `job_id` | A row counter. It carries no information about the job (failure rate is 0.205 in every fifth of ids). |
| `tenant_id` | Future data has tenants we have never seen. In a quick test, adding it changed the honest AUC only from 0.612 to 0.615 (within noise), and it would teach the model to memorise customers it will not see again. It is still used by the abstain rule. |
| `job_start_ts` | A raw date lets a model learn "which month", which does not carry over to the future. `hour_of_day` and `day_of_week` are kept. |

**Damage shown:** an XGBoost model trained with `actual_duration_s`, `retry_count` and
`partial_bytes_transferred` scores **AUC 1.000 and expected cost 0.00** on the May-June
validation period. On a random split it also scores 1.000. It looks perfect and is useless
at job start, because none of those values exist yet.

**Least obvious: `partial_bytes_transferred`.** On its own it scores AUC 0.40, *below* random,
so a quick "single-feature AUC" check would call it harmless. It only leaks once it is
compared with `size_mb`: the ratio is exactly 1.0 for every successful job and at most 0.9
for every failed job, which gives AUC 1.000. A tree model finds that ratio by itself.

## Q2. Why did the random split flatter me, and by how much?

| Split | What it tests | AUC |
|---|---|---|
| Random 75 / 25 split, all columns known at start | Same tenants, same weeks on both sides | **0.632** |
| Honest: train Jan-Mar, test May-Jun, 12 tenants held out | Later dates and new customers | **0.616** |
| ...of which seen tenants | | 0.616 |
| ...of which unseen tenants | | 0.616 |
| Random split *with* leaky columns | | 1.000 |

The random split adds **+0.015 AUC** for the clean model, about 10% of the model's real lift
above random (0.116). Reasons:

* A shuffled split puts jobs from the same days and weeks in train and test. The model is
  tested on the "present", not on the future it will face.
* Every test row's tenant also appears in training (100% of rows), so anything
  tenant-specific is rewarded.
* Part of the gap is simply more training data (30,000 rows versus 15,981). I cannot
  fully separate that part, and I say so.

The flattery is small here because the inputs are very stable over the six months (see the
drift report: apart from the new tenants, every feature has PSI below 0.02 week to week). The large, dangerous flattery in
this dataset comes from leakage (1.000), not from the split. The honest split matters most for
what it shows about new tenants: the model works equally well for them (0.616 vs 0.616),
which is the evidence behind Q4.

## Q3. How is the alert threshold derived? What if the false-alarm cost doubles?

For one job with calibrated failure probability *p*:

* Stay quiet (decision 0): expected cost = p x 20 (we miss it if it fails)
* Alert (decision 1): expected cost = (1 - p) x 2 (a false alarm if it succeeds)

Alert when the quiet option costs more:

```
20p > 2(1 - p)
20p + 2p > 2
p > 2 / 22 = 0.0909
```

In general the threshold is `cost_false_alarm / (cost_miss + cost_false_alarm)`. This only works
if *p* is a real probability, which is why calibration matters (Q4 in the brief).

**What happens on validation:** the calibrated probabilities run from 0.12 (1st percentile) to
0.42 (99th). None are below 0.0909, so every job gets an alert, and the cost is 1.595 per job.
That is the same as the trivial "always alert" policy, and much better than "never alert"
(4.047). The model does not hurt, but at these costs it does not help either. I did not move
the threshold to make the model look busier: that would raise the real cost.

**If the false-alarm cost doubles (2 to 4):** threshold = 4 / 24 = **0.1667**.

| False-alarm cost | Threshold | Model alerts on | Model cost / job | Always-alert cost / job |
|---|---|---|---|---|
| 1 | 0.048 | 100% | 0.80 | 0.80 |
| 2 (brief) | 0.091 | 100% | 1.60 | 1.60 |
| 4 | 0.167 | 69% | **2.90** | 3.19 |
| 8 | 0.286 | 14% | **3.88** | 6.38 |

So doubling the false-alarm cost is the point where the model starts paying for itself.

## Q4. How does the abstain rule decide? What share goes to review, and is that the right trade-off?

A job is sent to review (decision -1) if any of these is true (`imdx/decision.py`):

1. its `tenant_id` was not in the training data;
2. a category (`file_type`, `protocol`, `source`, `region`) has a value never seen in training;
3. `chunk_size_mb` is not one of the 5 sizes seen in training;
4. `size_mb`, `concurrent_jobs`, `queue_depth` or `dest_latency_ms` is outside the training
   minimum-maximum range;
5. a feature is missing or unreadable.

The API returns the reason first in `reasons`, e.g. `unseen tenant 'tenant_077'`.

**Share sent to review on validation: 19.5%.** Almost all of it is the 12 unseen tenants (100% of
their jobs). Only 0.02% of seen-tenant jobs were out of range.

**Is it the right trade-off? Honestly, not at these costs.** Under 20 : 2 : 4, review is
*always* more expensive than alerting: an alert costs at most 2 (if the job succeeds), and
review costs 4. So the abstain rule raises the validation cost from **1.595 to 2.069 per job**.
For unseen tenants alone, review costs 4.00 per job, while letting the model decide costs 1.58.

I kept the rule on by default because:

* the brief asks for unseen inputs to go to review rather than get a confident guess, and
* the cost matrix does not price what a human reviewer adds (for example noticing a
  misconfigured new tenant before many jobs fail).

The data says something different, so it is one switch: `REVIEW_UNSEEN_TENANTS=0` keeps review
for genuinely odd inputs (new category, out-of-range size, missing values) and lets the model
decide for new tenants. The evidence for that: the model's AUC on unseen tenants (0.616)
equals its AUC on seen tenants (0.616), because it does not use `tenant_id`. My recommendation
to an operator would be to switch it off after a short trial.

## Q5. Which change in future data would hurt most, and what would I monitor?

**Most harmful: a change in the failure rate or in what causes failures, with the inputs
looking the same.** Examples: the sftp gateway is fixed, quota handling changes, a new
destination region is flaky. The drift report would see nothing, because it only looks at
inputs. Two concrete risks:

* If the failure rate falls below about 9%, "alert on everything" stops being cheapest, and a
  model whose probabilities are still tuned to 20% would alert far too often.
* If the rate rises, probabilities are too low, and at a higher false-alarm cost we would start
  missing failures (each costs 20).

**What I would monitor:**

1. Weekly `drift_report.py` on inputs: PSI per feature, KS test, and unseen tenants and categories.
2. The share of jobs sent to review, and the alert rate: sudden jumps mean the inputs moved.
3. Once outcomes arrive: the average predicted probability against the observed failure rate per
   week (calibration drift), and the realised cost per job against always-alert.
4. Failure rate per tenant for new tenants during their first weeks.

**What the drift report found on May-June:** I ran it on each full week of May-June against
Jan-April (`reports/drift_validation_weeks.md`). Every numeric and category feature is stable
(PSI at most 0.013, far below the 0.1 warning level; no KS p-value below 0.05). The only flag every week is `tenant_id`: 12 unseen
tenants, about 20% of jobs, which is exactly the hold-out. So the inputs did not move, and the
honest AUC did not fall between seen and unseen tenants.

My first version of the report also flagged `day_of_week` with PSI above 4. That was a bug, not
drift: two "weeks" were partial (only 1-3 May and 29-30 June), so they held only 2-3 weekdays.
The report now uses only complete Monday-Sunday weeks (see the AI log).

## Q6. What can this dataset simply not tell me?

* **Why jobs fail.** It shows associations (sftp, quota warning, load), not causes.
* **Whether alerting helps.** There is no record of what an operator did after a warning, or
  whether the job was saved. The cost matrix assumes an alert prevents the 20-point loss; the
  data cannot confirm that.
* **What a review is worth.** The 4-point review cost and what a reviewer actually achieves are
  assumptions from the brief.
* **Anything seasonal or long-term.** Six months only: no year-end, holiday or annual patterns.
* **How a brand-new tenant behaves.** The 60 tenants are very similar to each other. A truly
  different new customer (huge files, a new protocol) has no precedent.
* **Destination-side health beyond one latency number**, network incidents, or deployments on our side.
* **Which kind of failure is coming.** `error_code` is only known after the job, so the model
  predicts "will fail", not "will time out".

---

## What I left out, and why

| Left out | Why |
|---|---|
| Choosing the calibration method on validation data | That would leak validation into the model. Sigmoid (Platt) was fixed in advance; isotonic is reported for comparison. |
| Per-tenant failure rate as a feature | It would need careful time-ordered target encoding, and new tenants would not have it. Measured gain from `tenant_id` was within noise. |
| Hyperparameter search for LightGBM and logistic regression | Time. Only XGBoost (the required "tuned" model) was tuned, with a 24-combination grid on Jan-Feb versus March. |
| Resampling or class weights | The brief says not to resample without a reason, and resampling would distort the probabilities that the threshold depends on. |
| Feature interactions by hand | The tree models find them. Logistic regression is kept simple as the baseline. |
| A frontend | Not asked for. The API has automatic docs at `/docs`. |

---

## AI log

I used an AI coding assistant to help write the code, run experiments and draft these
documents. I reviewed every output, re-ran the numbers, and changed the parts below.

**Main things I asked:** set up the project structure; check the dataset for traps; write the
validation split, model comparison and calibration code; write the API with input checks;
write the drift report; draft the README tables.

**Times the AI output was wrong, incomplete or unsafe:**

1. **Wrong drift result (wrong).** The first `drift_report.py` grouped validation into weeks
   that included two partial weeks (1-3 May and 29-30 June). It reported `day_of_week` as a
   "MAJOR" shift with PSI 4.7 and 6.1. *How I noticed:* the day of the week cannot really drift
   between weeks, and only the first and last weeks were flagged. *What I did:* kept only full
   Monday-Sunday weeks. After the fix, `day_of_week` PSI is below 0.01 in every week.
2. **Model chosen by noise (wrong reasoning).** The first training script picked the final model
   by the lowest expected cost, which chose LightGBM because it cost 1.5952 per job against
   XGBoost's 1.5953: a difference of one job in 13,423. *How I noticed:* all three models alert on
   almost 100% of jobs, so their costs could not differ meaningfully. *What I did:* treated
   costs within 0.01 per job as a tie and broke the tie by log loss (probability quality). This
   picks XGBoost.
3. **Crash and silent mistake on bad input (incomplete).** The first `make predict` crashed
   when a number column held text, and a row with a missing value was not sent to review: the
   range check compares numbers, and a missing value fails every comparison, so it looked
   "in range". *How I noticed:* I fed the script a test file with `size_mb = "abc"` and an empty
   `region`. *What I did:* text in number columns now becomes "missing", and any missing feature
   sends the row to review with the reason "missing or unreadable value".
4. **Outdated API code (incomplete).** The first API loaded the model with
   `@app.on_event("startup")`, which is deprecated in the installed FastAPI version (the test run
   printed a deprecation warning). *What I did:* switched to the `lifespan` handler.

**Things I did not run or test** (as the brief asks):

* The Docker image was not built on my laptop (Docker is not installed on it). GitHub Actions
  builds it, starts it and calls the API on every push (`.github/workflows/ci.yml`).
* The API is not deployed to a public URL.
* `make predict` was tested on a stand-in "future" file I made from June rows shifted by 4 weeks,
  with fake unseen tenants and protocols. The real hidden file has not been seen.
