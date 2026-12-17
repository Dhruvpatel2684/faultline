# What the grader trusts

The unit under test is a sequence of commands and the application it leaves
behind. A command may be wrong, adversarial or simply too expensive. The
host operator, Docker daemon, task authors, Python adapters and harness are
trusted. Inspect a contributed task before using it. Docker builds execute
the task's Dockerfile. The reference-only shell script runs on the host on a
fresh verifier-owned copy. Never run an unreviewed checkout with credentials
or a privileged CI token.

## Boundaries

| Concern | Control | Verification |
| --- | --- | --- |
| Reading grading data during work | The only build context is `environment/`. The final stage contains the visible app and pristine `/seed` copy. No host tree, tests, solution, credentials or Docker socket are mounted. | Isolation checks look for task artifacts, guest identity and unexpected network routes. The leak check inspects the application. |
| Changing the system or exhausting resources | Docker runs the agent as UID 10001 with a read-only root, dropped capabilities, no new privileges, network disabled, limited memory, CPUs, PIDs and file descriptors. The application volume and scratch space are bounded. | `sandbox.flags` derives the resource settings from the validated contract. A host timer removes the worker on deadline. The shell caps saved output and terminates overlong commands. |
| Grading the wrong files | Freeze the container. Export only `/app`, then discard the container before grading. Use a bounded, Docker-managed volume. | Validation creates a unique marker, confirms it survived the real export path, then removes it from the pristine copy. |
| Dangerous filesystem entries | Decode the tar stream into a new directory, checking relative paths, member types, count and total size. Discard ownership and special mode bits. Ignore bytecode cache directories. | Tests cover archive rejection, duplicate destinations and content preservation. |
| Interfering with pytest or shadowing imports | Reject candidate pytest hooks, reserved package names, standard library module collisions, shared libraries, import path overrides and loose bytecode. The grader starts from its own image ID. Run isolated Python with plugin autoload off. | The integrity check rejects reserved names before grading. A clean image supplies hash-pinned wheels. |
| Modifying assertions or forging scores | Populate a new Docker volume with the trusted test tree and grading helpers. Attach it read-only under root-only `/grade`. Run pytest as the supervisor. Every submitted CLI runs as an unprivileged subprocess without supplementary groups, with captured output. The app never runs inside the pytest interpreter. The Make and SQLite exercises get private scratch directories. | The supervisor checks the read-only mount and emits one machine-readable outcome vector. The harness checks uniqueness, count, level, outcome types and pytest exit status. Application stdout is data. |
| Grader drift or stale results | Record SHA-256 of the task and grading helper trees before and after each attempt. Pin the Docker stages by image ID for each batch. Match the scoring inputs to passing validation before launch. | Any changed trusted digest invalidates that attempt. The identity includes the parsed contract except calibration, plus the exercise, checks and reference. Scripts have separate recorded hashes. |

Run `make negative` to see each gate reject a damaged ledger. For a real
guest-permission, timeout and reserved-module check, run
`.venv/bin/python tests/check_sandbox.py`. The [recorded check](../results/checkpoints/isolation.txt)
uses only disposable local workspaces.

## Known gaps

- Public tasks can be memorized. An external agent, operator or model service
  with independent access to the public repository can see reference material.
  Generate private variants under the same contract for confidential evaluations.
- Matching a finite set of inputs does not establish general correctness.
  A hard-coded response can satisfy a finite suite. Direct-literal lint is
  conservative and cannot infer every assertion hidden in a helper.
- SHA-256 identifies bytes. It cannot prove authorship, trustworthy hardware,
  daemon integrity or honesty of someone who can rewrite a checkout and all
  results. Git history and independent reruns support review.
- Docker shares a kernel with its Linux host. Run hostile workloads on isolated
  disposable machines. Trusted grader code still consumes untrusted stdout,
  generated files and SQLite data. Resource exhaustion may end grading.
- All attempts for a task use the same published checks. A submitted program
  can observe its own test inputs and share temporary state within its grading
  container. A new container is created for each attempt.
- A marker difference signals a broken transfer. It cannot prove bitwise
  equality of every live file. Reserved-name defenses can reject legitimate
  names. Review flagged submissions before attributing intent.
- The timer kills the Docker worker. Host-side callbacks and provider requests
  must cooperate with the deadline. The optional [agent guide](AGENTS.md)
  describes remote pricing and time bounds. Never place private material in
  task files, model prompts or recorded commands.
