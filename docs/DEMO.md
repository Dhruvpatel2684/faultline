# Screen recording script

Use a fresh checkout with dependencies and image layers cached. Open the
[report](../results/report/index.html) in a browser and the repository in an
editor. Run `make negative` in another terminal before recording so you can
show its actual output. Use cuts between commands if a build takes longer
than the narration. Leave run IDs visible.

## 0:00–0:15 · What a score leaves out

*Show the README and open the ledger ticket.*

“An agent gets a debugging ticket and a terminal. When I see its score, I
want to know what was broken, how we knew it was solvable and what the agent
actually changed. Faultline keeps that evidence with every run.”

## 0:15–0:45 · Try to break the benchmark

*Run `make validate`. Zoom in on the ledger. Switch to the negative checks.*

“The untouched app earns zero. The reference repair earns full credit. I
repeat that repair on fresh copies and compare the individual test outcomes.
Then I leave out each change in turn. See how different cases fail when we
leave out the quantity calculation or the tie-breaking rule. Here's a damaged
copy with a useless fourth change. Removing it costs nothing, so the validator
rejects the task.”

## 0:45–1:15 · Compare two agents

*Show `make eval AGENT=oracle` and `make eval AGENT=scripted`. Open the ledger
trajectory and its neighboring result file.*

“The oracle applies the independent reference edits. The scripted agent gets
the same command interface a model would use. On the ledger it only changes
the rounding mode. Here's its command, exit status and observation. It earns
credit for a subset of cases and still misses the overall ticket. I can
inspect exactly which assertions passed.”

## 1:15–2:00 · Inspect the evidence

*Run `make report`. Open the scripted row, domain breakdown, failure examples
and audit section.*

“Pass at one asks how often one attempt succeeds. Pass at k asks whether at
least one succeeds across those tries. Partial credit distinguishes progress
even where both solve rates are zero. I resample whole tasks to estimate
sensitivity to the mix of tickets. Repeating this deterministic script does
not give us independent evidence about a model.

“The classifier marks the incomplete repairs as partial fixes. When direct
signals run out it can abstain or consult an optional judge. This audit is
still unmeasured. It needs blind human labels and recorded predictions before
I can show agreement, confusion by category, order sensitivity, length effects
and repeatability.”

## 2:00–2:20 · Isolation and authoring

*Show the Docker stages and `docs/TASK_AUTHORING.md`.*

“The agent edits a disposable workspace offline. After it exits, a fresh
grader mounts the checks read-only and launches the submission without
permission to read them. To add a ticket, scaffold a task, write its checks,
separate each reference edit and run the gates.”

## 2:20–2:30 · Close

*Show the repository address after publishing. Until then, show the local
checkout and quickstart.*

“You can audit the commands, replay the controls and inspect the report in
the Faultline repository. Start with the ledger and follow one attempt from
ticket to score.”

Planned repository address after publication — `github.com/Dhruvpatel2684/faultline`.
