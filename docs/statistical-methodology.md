# Statistical Comparison Methodology

Tameshi uses paired statistical comparisons to estimate whether adding a skill improves an agent's end-to-end benchmark success rate.

The statistical comparison is calculated for controlled experiments and is included in experiment reports and exports.

This document explains the outcome being measured, the comparison method, confidence intervals, exclusions, and interpretation of results.

## 1. What Is Measured?

The primary outcome is **end-to-end task success**.

Each valid observation is binary:

- `1`: The agent completed execution successfully and passed the task evaluation.
- `0`: The agent did not achieve both successful execution and a passing evaluation.

Tameshi uses the recorded `end_to_end_success` value when available. Otherwise, it derives the outcome from successful agent execution and a passing evaluation.

Invalid observations are excluded rather than treated as failures.

## 2. Experimental Conditions

A controlled experiment compares three conditions:

| Condition | Context |
|---|---|
| Baseline | Task instructions without an additional skill or control document |
| Skill | Task instructions with the selected skill |
| Control | Task instructions with the selected control document |

Tameshi calculates two comparisons independently:

| Comparison | Priority | Purpose |
|---|---|---|
| Skill vs Control | Primary | Estimates the effect of the skill relative to the control |
| Skill vs Baseline | Secondary | Estimates the effect of the skill relative to the unmodified baseline |

The primary comparison is skill versus control. The baseline comparison provides additional context.

## 3. Paired Observations

Comparisons are paired by task and repetition.

For each task \(t\) and repetition \(r\), Tameshi compares the skill outcome with the corresponding comparator outcome.

The paired difference is:

\[
D_{t,r} = Y_{\text{skill},t,r} - Y_{\text{comparator},t,r}
\]

where each outcome \(Y\) is either zero or one.

The possible differences are:

| Difference | Interpretation |
|---:|---|
| +1 | Skill succeeds; comparator fails |
| 0 | Both conditions have the same outcome |
| -1 | Skill fails; comparator succeeds |

Pairing ensures that the comparison uses observations from the same task and repetition rather than comparing unrelated groups of runs.

## 4. Effect Size and Task Weighting

For each task, Tameshi calculates the mean of its valid paired differences.

The overall effect is the arithmetic mean of the contributing task means:

\[
\widehat{\Delta}
=
\frac{1}{T}
\sum_{t=1}^{T}
\left(
\frac{1}{R_t}
\sum_{r=1}^{R_t}D_{t,r}
\right)
\]

The reported effect is converted into percentage points:

\[
\text{Effect}_{pp} = 100 \times \widehat{\Delta}
\]

**Tasks receive equal weight.**

A task with more valid repetitions does not automatically contribute more to the overall effect than a task with fewer valid repetitions.

This prevents tasks with more observations from dominating the comparison.

## 5. Hierarchical Paired Bootstrap

Tameshi estimates uncertainty using a hierarchical paired bootstrap.

The default configuration is:

| Setting | Value |
|---|---:|
| Confidence level | 95% |
| Bootstrap resamples | 10,000 |
| Minimum contributing tasks | 10 |
| Sampling unit | Task |
| Task weighting | Equal |

Each bootstrap resample follows these steps:

1. Sample contributing tasks with replacement, keeping the number of sampled tasks equal to the original number of contributing tasks.
2. For each sampled task, sample its valid paired repetitions with replacement, keeping the number of sampled repetitions equal to that task's matched repetition count.
3. Calculate the mean paired difference for each sampled task.
4. Calculate the equally weighted mean across sampled tasks.
5. Repeat the process for the configured number of bootstrap resamples.

The 2.5th and 97.5th percentiles of the bootstrap estimates form the 95% percentile confidence interval.

The interval is reported in percentage points.

## 6. Minimum Evidence and Inference Status

Tameshi requires at least 10 contributing tasks before producing an inferential confidence interval.

The comparison has three possible inference states:

| Status | Meaning |
|---|---|
| `no_matched_pairs` | No valid paired observations are available. No effect estimate or confidence interval is produced. |
| `insufficient_tasks` | Valid pairs exist, but fewer than 10 contributing tasks are available. The effect is reported, but no confidence interval is produced. |
| `estimated` | At least 10 contributing tasks are available, and bootstrap inference is performed. |

The minimum-task threshold is a methodological safeguard. Having many repetitions on a small number of tasks does not replace having sufficient task-level evidence.

## 7. Interpreting the Verdict

For comparisons with an estimated confidence interval, Tameshi uses the following rules:

| Verdict | Rule | Interpretation |
|---|---|---|
| `helped` | Lower confidence bound is greater than zero | Evidence of a positive effect |
| `hurt` | Upper confidence bound is less than zero | Evidence of a negative effect |
| `inconclusive` | Confidence interval includes zero | The direction of the effect is not established |

A comparison with insufficient evidence is also reported as inconclusive.

**Inconclusive does not mean equivalent.**

A confidence interval containing zero does not establish that the skill and comparator perform equally well. Tameshi does not currently apply a predefined equivalence margin.

## 8. Excluded Observations

Only valid paired observations contribute to the effect estimate and bootstrap.

Tameshi tracks scheduled observations and excludes pairs affected by conditions such as:

| Exclusion | Meaning |
|---|---|
| Missing observation | One or both conditions have no corresponding observation |
| Invalid observation | An observation is present but is not valid for statistical comparison |
| Duplicate observation | Multiple observations occupy the same task, repetition, and condition slot |
| Infrastructure failure | The scheduled run encountered an infrastructure failure |
| Metadata conflict | Run metadata conflicts with the experiment's execution schedule |

Missing observations are not automatically classified as infrastructure failures.

Similarly, invalid observations are not automatically treated as unsuccessful outcomes.

The comparison reports exclusions by reason so that users can assess data quality and understand how much scheduled evidence contributed to the result.

## 9. Pair and Observation Coverage

Tameshi reports coverage information for each condition and comparison.

Condition coverage distinguishes:

- Scheduled observations.
- Observed observations.
- Valid observations.
- Invalid observations.
- Duplicate observations.
- Infrastructure failures.
- Metadata conflicts.
- Missing observations.

Pair coverage is calculated as:

\[
\text{Pair coverage}
=
\frac{\text{Matched pairs}}{\text{Scheduled pairs}}
\]

Pair accounting follows:

\[
\text{Matched pairs}+\text{Excluded pairs}
=
\text{Scheduled pairs}
\]

Exclusion reasons must also account for all excluded pairs:

\[
\sum \text{Exclusions by reason}
=
\text{Excluded pairs}
\]

These accounting rules make it possible to audit how every scheduled comparison was classified.

## 10. Multi-Task Experiments

Tameshi supports experiments over task suites.

A suite contains multiple task directories. Each task is evaluated under the same experimental conditions and repetition schedule.

Task-level results are retained so that statistical comparisons can treat tasks as the sampling unit.

Suite loading also records a SHA-256 hash for each task. The hash is calculated from sorted relative file paths and file contents.

This helps identify the exact task contents used in an experiment and supports reproducibility.

Tasks are discovered from immediate, non-hidden subdirectories of the suite directory. Duplicate task IDs and symlinks are rejected.

## 11. Reproducibility

Tameshi records experiment metadata, including:

- Experiment ID and status.
- Task IDs and task hashes.
- Provider and model.
- Number of repetitions.
- Random seed.
- Experimental conditions.
- Execution order and run IDs.
- Individual run outcomes and artifacts.

The default experiment random seed is `42`.

The statistical bootstrap is deterministic for a fixed experiment and seed. Its seed defaults to the experiment seed, or `42` when no valid experiment seed is available.

Determinism allows the same recorded experiment to reproduce the same bootstrap interval when the inputs and configuration are unchanged.

## 12. Statistical Validation

The statistical comparison tests include deterministic and simulation-based checks.

### Deterministic tests

The test suite checks:

- Detection of a clear positive effect.
- Behaviour when fewer than 10 tasks contribute.
- Exclusion of invalid, missing, duplicate, and infrastructure-failed observations.
- Reconstruction of legacy repetition metadata from execution order.
- Handling of conflicting metadata.
- Equal task weighting when valid repetition counts differ.
- Complete pair and exclusion accounting.
- Deterministic bootstrap output.

### Simulation-based checks

The test suite also evaluates the bootstrap using simulated experiments.

**Confidence interval coverage**

- 100 simulated experiments.
- 20 tasks and 8 repetitions per experiment.
- A known average effect of 15 percentage points.
- 400 bootstrap resamples per simulation.
- At least 80% of intervals must contain the known effect.

**False-positive behaviour**

- 100 simulated experiments under a null effect.
- Equal probabilities of skill-only and control-only success.
- 400 bootstrap resamples per simulation.
- The observed false-positive rate must not exceed 15%.

These are broad reliability sanity checks. They are not proof of exact 95% confidence interval coverage or a precisely calibrated 5% false-positive rate.

## 13. Limitations and Interpretation

Statistical results should be interpreted alongside experiment design and data quality.

Important limitations include:

- The inference depends on having enough contributing tasks, not merely many repetitions.
- Invalid, missing, duplicate, infrastructure-failed, and metadata-conflicted observations reduce usable evidence.
- The confidence interval describes uncertainty under the implemented task-level and repetition-level resampling procedure.
- The two comparisons are calculated independently; the current methodology does not apply a multiple-comparison correction.
- An inconclusive result does not establish equivalence.
- Simulation tests provide useful implementation checks but do not guarantee statistical calibration for every possible task distribution or experiment design.

For meaningful comparisons, use representative tasks, consistent task contents, sufficient repetitions, and inspect pair coverage and exclusions alongside the effect estimate.

## 14. Where to Find Results

Statistical comparisons are included in experiment reports and supported exports.

For usage instructions, see:

- [Benchmarking](benchmarking.md)
- [Reports](reports.md)
- [CLI Reference](cli-reference.md)