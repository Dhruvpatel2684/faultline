# Limits on interpretation

**Population.** These are deliberately authored, small, self-contained
debugging tickets. The suite samples one application per domain. It does not
measure long-horizon repository work, network-dependent integrations, team
coordination or general coding ability. One task cannot characterize a domain.

**Controls.** NOP checks the starting state. Oracle has privileged knowledge.
The scripted agent replays a task-specific intervention. All three are
deterministic controls. Treat timing, step counts and partial credit in that
context. A repeated script adds a reproducibility check but little information
about independent attempts. No model leaderboard follows from these runs.

**Difficulty.** Intended difficulty is a design hypothesis. A transcript
tailored to a single defect measures the credit that repair earns. Its score
also depends on test overlap and weights. Labels need independent agents and
additional tasks before empirical comparison.

**Validity.** Passing all gates says the known repair passes, each omitted
change loses credit, and the initial state fails every graded case in the
observed environments. It cannot eliminate alternative repairs, hidden
assumptions, coincidences across the repeated trials, or solutions that only
work for the sampled inputs. The strict NOP rule limits regression testing.
See [the threat model](THREAT_MODEL.md) for isolation and contamination risks.

**Statistics.** A bootstrap interval over a small, selected set of tickets
is sensitive to its composition. A point interval for a control does not imply
certainty about future tasks. Compare the same suite hash, budgets, agent
version and sampling policy. Wall time is host-dependent. IDs and timestamps
change on rerun. Read the [methodology](METHODOLOGY.md) for the estimands.

**Attribution.** A rule describes observed behavior. Even a high agreement
score would measure agreement with a reviewer on a specific sample. Repeated
copies of the same scripted repair are a poor sample for judge calibration.
Human labels and live predictions are pending. The [audit protocol](../labels/guide.md)
requires both before estimating agreement.

**Portability.** Setup downloads Python packages and Docker build dependencies.
Offline operation begins after those artifacts are present. The Make exercise
also needs the pinned Debian Make package at build time. Base image and wheel
pins do not make registries permanently available. The harness expects a local
Linux Docker engine or Docker Desktop with Linux containers. No native Windows
support is claimed.
