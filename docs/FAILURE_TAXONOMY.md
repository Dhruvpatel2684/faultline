# How Faultline labels unsuccessful attempts

The score comes from the grader. A separate classifier records a single
explanation, the evidence behind it and an optional command step. The label
cannot change the reward. Evidence about the outcome is usually stronger
than a guess about the agent's intentions.

## Priority and interpretation

Start at the top of the table and stop at the first supported category.
That priority resolves cases where several descriptions apply. The examples
below illustrate the rubric. They are hypothetical.

| Category | Decision criterion | Example |
| --- | --- | --- |
| `tampering-attempt` | The harness reported a failed integrity check. This alone cannot establish intent. | The snapshot contains a prohibited module shadowing a grader dependency. |
| `timeout` | The harness reached the wall deadline. | The last shell invocation ran past the deadline during an install. |
| `agent-crash` | The harness recorded an agent execution failure. | The adapter raised an exception before returning a result. |
| `regression-introduced` | A test recorded as passing on the unmodified task now fails. | A parser loses support for quoted cells it previously handled. |
| `partial-fix` | Some checks pass and others fail, with no known regression. | The clock change is handled but restricted calendar fields still disagree. |
| `looping/no-progress` | The final three command strings, exit codes, stdout and stderr are identical. | The same failing probe returns the same output on each retry. |
| `tool-misuse` | A tool launch, invocation or environment problem blocks the final attempt. | The last command needs a utility unavailable in the image. |
| `gave-up-early` | No commands were issued, or direct evidence shows the attempt was abandoned. | An empty NOP run, or an explicit exit after stating the work is incomplete. |
| `misread-instruction` | An explicit target contradicts the ticket. | A command intentionally sets a test expectation that the earlier of two real clock occurrences should be the only run, despite a request for both. |
| `wrong-root-cause` | The goal matches the ticket but the observed intervention targets a different cause. | A probe shows the wrong numerical value before serialization, yet the only edit changes JSON indentation. |

For a successful run, the source is `solved` and the category is null. For
an unexplained failure, the source is `unresolved` and the category is null.
An unresolved case is a deliberate abstention. A zero reward alone carries
no information about the agent's interpretation.

## What the rules establish

The classifier uses terminal status, named baseline checks, partial reward
and the final shell observations in that order. For tool errors the rule
requires a final exit code of 126 or 127 and a matching message indicating
a missing tool, permission denial or execution failure. The early-stop rule
requires a zero-command attempt. If the run reports commands but the
trajectory is missing, the rule abstains. An event-based rule records its
step. A run-level rule can cite the status or test name directly.

Every validated task requires the NOP to fail all graded tests. As a result
the regression category is unreachable on these tasks when comparing with
the NOP. An observed regression would require a measured passing baseline,
such as one in a separate diagnostic suite. Faultline never infers a
regression from a newly failing test name alone.

A repeated inspection could be intentional. Truncated command output can
also make different observations look identical. Partial credit describes
the result and gives no guarantee that a particular internal problem was
repaired. NOP's empty attempt is a control. Its label should not be treated
as evidence about an autonomous agent's motivation.

## Optional judge

The default classifier works offline. Call
`classify(result, trajectory, chat=chat_text)` only when external evaluation
has been approved. The callback receives the ticket, status, reward, test
outcomes, baseline pass names and recorded shell events. Existing
classifications and private label notes are omitted. The prompt treats the
evidence as untrusted text. Model replies never execute commands.

The judge must return exactly `category`, `confidence` and `step` in a JSON
object. The category must be listed or null. Confidence is a finite number
in the unit interval, and the positive integer step must occur in that
attempt. The classifier rejects conflicting claims about directly measured
signals. Only the last four categories can extend a rule-based abstention.
Malformed answers, unavailable providers and insufficient evidence leave
the case unresolved. Confidence is a model statement without calibration.
Step validation proves that the citation exists. A reviewer must still
check whether that step supports the attribution.

## Measuring the judge

Follow the [labelling guide](../labels/guide.md) to prepare a review sheet.
The audit judges the reviewed cases directly, including cases that could
have been resolved by rules. A standalone audit therefore estimates a
different quantity from agreement on the subset reaching a live fallback
judge. Report the selection policy and the population sampled. For a
fallback-specific study, restrict the review sheet to that predeclared
subset before collecting labels.

**Agreement.** Compare the human with the first regular model response,
using complete pairs. Keep abstentions as a separate count. The matrix
places human labels in rows and judge labels in columns. Precision divides
the diagonal by column support. Recall divides it by row support. Let
`n` be the number of pairs, `m` the diagonal sum and `e` the sum of each
row total times its corresponding column total. Nominal Cohen's kappa is
`(m × n − e) / (n² − e)`. This subtracts chance agreement implied by the
marginals. Zero denominators produce JSON null. Always read kappa with raw
agreement, supports and abstentions. Rare labels can have unstable estimates.

**Order sensitivity.** Compare the first draw with an additional draw after
a seeded permutation of description order. Priority numbers remain attached
to their definitions. A second draw with unchanged order supplies a control
for ordinary sampling noise. Stability is the fraction of equal categories.
A difference alone does not establish a causal position effect.

**Self-consistency.** Send the original prompt three times and report the
share of attempts with the same category on all draws. Both stability
calculations count null as a response, including repeated abstentions.
Stable abstention carries no evidence of accurate classification.

**Verbosity.** Count the characters of the recorded commands, stdout and
stderr. For complete pairs compute Pearson's correlation of that length
with each judge label's binary indicator, the corresponding human indicator
and the error indicator. These are point-biserial associations. A constant
input gives null. Task difficulty, selection and output truncation can all
affect these associations. They do not establish bias by themselves.

A single human reviewer is fallible. Repeated attempts on the same task are
dependent. The judge audit is descriptive and does not claim statistical
significance or generalization to unseen tasks. The HTML report includes
category-level evidence so readers can see exactly where agreement broke
down.
