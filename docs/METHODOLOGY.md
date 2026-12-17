# What Faultline measures

A trial gives an agent a ticket, the initial application and a bounded shell
session. The question is whether the agent can restore the specified behavior
within that budget. The unit of comparison is a **task**. Several attempts on
one task share the same ticket, fixtures and tests.

## Task eligibility

Run `make validate` before evaluating an agent. Interpret scores only for the
same task versions and environment that passed validation. Check the individual
gate records in `results/validation.json`.

| Check | Why it matters |
| --- | --- |
| Schema and build | A task has a complete contract, a fixed base image and a runnable environment. |
| Test collection | An unexpected test count can change both the numerator and the denominator. |
| NOP | The untouched app must earn zero and fail medium and hard cases. Every scored case must expose a symptom. |
| Oracle and repeatability | The reference changes must satisfy every case on repeated runs with identical outcomes. |
| Omission of each individual change | At least one test must fail whenever a single reference change is left out. |
| Isolation and leak scan | Keep reference edits and tests out of the agent's workspace. Check for accidental disclosures. |
| Instruction alignment | Review asserted literals that cannot be traced to the ticket or application. |

The omission check establishes that every change in this reference repair
affects a tested outcome. A different repair may satisfy the contract. Literal
scans can miss semantic requirements, so an author must also walk through the
ticket and each assertion. NOP's strict zero rule gives the suite limited
coverage of behavior that already works in the initial application. See the
[threat model](THREAT_MODEL.md) and [limitations](LIMITATIONS.md).

## Scoring an attempt

Every graded case has one marker. Easy cases carry weight 1, medium cases 2
and hard cases 3. Simple symptoms provide an entry point for partial credit.
Cases covering interactions, boundaries or recovery receive more weight.
These are design weights. They do not estimate the amount of effort required.
The task's overall difficulty label has no effect on reward.

For a completed attempt, let $w_i$ be the weight of case $i$ and $x_i$ be 1
when it passes and 0 otherwise.

$$
R = \frac{\sum_i w_i x_i}{\sum_i w_i}
$$

Full credit requires every graded case to pass. The binary `solved` flag uses
the unrounded result. A timeout, crash or flagged tampering attempt receives
zero credit and remains in the denominator. The failure classifier and any
judge labels have no influence on reward.

## Solve probability

For one task let $n$ be the number of attempts, $c$ the number fully solved,
and $1 \leq k \leq n$ the number of tries under consideration. Equally likely
subsets of $k$ attempts give the following estimate of success at least once.

$$
\widehat{p}_k = 1 - \frac{\binom{n-c}{k}}{\binom{n}{k}}
$$

The numerator counts subsets made entirely of failures. If $n-c < k$ it is
zero. The implementation subtracts integer counts before dividing. Under
independent attempts from a fixed policy, this is an unbiased estimator of
the chance of at least one solve in $k$ attempts. See [Chen et al.,
*Evaluating Large Language Models Trained on Code*, equation 1 and appendix A](https://arxiv.org/pdf/2107.03374#page=3).

Faultline reports the average of the task estimates. `pass_at_1` uses all
attempts through $c/n$. `pass_at_k` uses $k=n$, giving the fraction of tasks
solved at least once. Compare runs with matching budgets and the same $k$.
Repeated deterministic scripts provide a reproducibility check. Shared
state between attempts, policy changes or repeated identical samples
undermine a probabilistic interpretation.

## Partial credit and uncertainty

Average rewards within each task, then take the arithmetic mean across tasks.
This keeps a task with more tests from having more influence on the suite.
`ci95` is a percentile bootstrap interval for that mean.

1. Sort tasks by slug and compute each task's mean reward.
2. For each of 10,000 replicates, draw as many task means as there are tasks,
   with replacement, using a local `Random(seed)`. Take their mean.
3. Return the 2.5th and 97.5th percentiles with linear interpolation between
   ordered replicates (`statistics.quantiles` with `method="inclusive"`).

Resampling entire tasks preserves dependence between attempts on the same
ticket. The interval describes sensitivity to the observed mix of tasks,
under the assumption that tasks are exchangeable. A deliberately curated,
small suite cannot establish population coverage. The interval omits
uncertainty from future model revisions, repeat sampling on a given ticket
and hardware variation. With a single task or equal means, the endpoints
coincide. This says little about how an agent would perform on new work.

## Reading a run

The same calculations apply separately to each domain and difficulty group.
`tasks` counts distinct slugs, `attempts` counts all result records and `k`
counts attempts per task. The summarizer checks for one agent and run,
consistent task metadata and a balanced grid of unique, consecutive attempts
beginning at 1. Check the requested task list and attempt budget against the
run artifacts, since records alone cannot reveal an entirely missing task or
a final attempt missing from every task.

Resource statistics are per-attempt medians over all outcomes. They cover
steps, wall time in seconds, tokens and cost in US dollars. Any unknown cost
makes the group's median cost unavailable. Each status rate divides the
number of records with that status by all attempts in the group. Status
describes execution, while the [failure taxonomy](FAILURE_TAXONOMY.md)
describes evidence for why an attempt fell short.

## Difficulty and calibration

Assign intended difficulty before observing scores. Easy tickets emphasize a
local behavior, medium tickets require reconciling several rules, and hard
tickets involve interactions across stages, persistent state or edge cases.
Keep run IDs and interpretation in `[calibration]` in each `task.toml`. Leave
it empty when no evidence exists.

A scripted transcript probes the credit available for one chosen approach.
It can reveal an over-rewarded shortcut or an uninformative case. Scripts
are tailored to individual tasks, so their scores cannot establish a
difficulty ranking across tasks. For empirical calibration, compare several
independent agents under fixed budgets on identical versions. Record the
evidence, justify any label revision and retain the original run artifacts.
