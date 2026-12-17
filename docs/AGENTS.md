# Running an agent

The runner creates a fresh workspace per attempt. An adapter receives a
`TaskSpec`, the ticket at `shell.instruction` and a `Budget`. Calling
`shell.exec(command, timeout)` yields the exit code, stdout and stderr.
Commands run in the isolated task environment. The runner records them in
a trajectory and grades the resulting files after the session ends.

| Adapter | Behavior | Use |
| --- | --- | --- |
| `nop` | Leaves the initial files untouched. | Check whether the grading cases detect the original defects. |
| `oracle` | Invokes a trusted callback that applies the reference changes. | Check that a known repair passes the suite. |
| `scripted` | Runs the task's `scripted.txt` in order, one command per line. | Replay a recorded attempt, including recovery after a nonzero exit. |
| `human` | Reads commands from a terminal and displays their results. | Work through a ticket manually. Type `:done` or send EOF to submit. |
| `llm` | Requests one command at a time from a configured model endpoint. | Run an optional model evaluation. This can incur charges. |

For a local trial, run `make eval AGENT=scripted TASKS=ledger-rounding-drift ATTEMPTS=1`.
For an interactive attempt, use a single worker and a single task in a terminal.

```sh
make eval AGENT=human TASKS=ledger-rounding-drift WORKERS=1 ATTEMPTS=1
```

Each command launches a new shell in `/app`. Files persist across steps. A
working-directory change or an exported environment variable lasts for that
command only. A human's reading and typing time counts against the same
wall-clock budget as the program's execution time.

## Optional chat endpoint

Offline baselines and rule-based classification need no credentials. To opt
in to online generation, configure all of the following in the **host**
process before selecting `llm`. Use a provider approved to receive the
ticket and recent shell observations. An optional judge receives the
classification rubric, trajectory and relevant grading evidence. Review
that material before enabling any remote judge.

| Variable | Required value |
| --- | --- |
| `FAULTLINE_BASE_URL` | HTTPS API root, including its version path when needed. The client appends `/chat/completions`. |
| `FAULTLINE_MODEL` | Provider-specific model identifier. |
| `FAULTLINE_API_KEY` | Bearer token injected by your secret manager. Keep it out of source files, command transcripts and generated artifacts. |
| `FAULTLINE_INPUT_USD_PER_MILLION` | Positive decimal input price in USD per million tokens. |
| `FAULTLINE_OUTPUT_USD_PER_MILLION` | Positive decimal output price in the same units. |

The adapter sends a single user message with `temperature=0` and a
`max_tokens` cap. It expects `choices[0].message.content` and integer
`usage.prompt_tokens` and `usage.completion_tokens`. It checks the total if
provided. Choose an endpoint with this exact contract and flat per-token
pricing. The adapter uses direct HTTPS, rejects redirects and performs
no retries. It limits request starts across workers to one per second,
caps the socket timeout at 30 seconds or the remaining wall time, and
accepts at most 256 KiB of response data. A socket timeout limits each
blocking operation. DNS resolution and a slow stream can introduce delay
before the next deadline check.

The prompt includes the ticket and up to three recent commands with at most
2,000 characters from each output stream per command. An accepted action
contains a single `command` string or `{"done": true}`. A malformed action
ends the loop without executing it. Model commands use the same isolated
shell as a scripted attempt. The client does not pass its credentials to
that shell. A provider can still see any private information in the data
you choose to send.

## Interpreting the budget

The default `Budget` permits 30 shell steps, 16,000 model tokens and USD 1
per attempt. Wall time is supplied by the runner. Before each request, the
client reserves one input token per UTF-8 prompt byte plus 256 tokens for
the chat template. It caps the reply at the smallest of 512 tokens, the
remaining token allowance and the amount affordable after reserving the
input. It deducts reported usage at the configured rates using exact
fractions. A conservative reservation can end an attempt early.

This bound assumes the provider's tokenizer and template fit the reservation,
the endpoint honors the reply cap, and the quoted prices cover all billed
tokens. If usage is missing or exceeds the reservation, the adapter stops
with an error. A charge may already have occurred. Set a provider-side
spending cap before live use. A judge invocation through `chat_text` has its
own request budget, separate from the agent's spend. Repeated calls in an
audit each incur independent usage.

A token, cost or step stop leaves the current workspace available for grading.
A wall timeout is recorded separately. Preserve the model name, endpoint,
prices, task versions, budgets and seed when comparing runs. Deterministic
request settings cannot guarantee reproducible hosted-model responses.

## Writing an adapter

Implement `Agent.run(task, shell, budget) -> AgentResult` and set a short
`name`. Use the runner's shell for every task command and report consumed
tokens, estimated cost and any early stop reason. Keep reference access
exclusive to the oracle callback. Adapter code executes in the trusted host
process. Review it before registering it with the runner.

The offline tests in [test_agents.py](../tests/test_agents.py) substitute a
recording shell and a simulated transport. They check accounting and protocol
handling without exercising a live provider.
