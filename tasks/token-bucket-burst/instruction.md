# Enforce the rendering budget across bursts and clock changes

The map team's tile worker sometimes admits several large jobs at once after
an idle period. Other workers reject small jobs indefinitely during quick
retries, or change their decisions when the system clock is adjusted. The
local planning tool should give the same decisions as our quota policy.

Update the application under `/app`. Preview an example workload with

```sh
python -I /app/main.py < /app/city.json
```

Each invocation starts in `/app`, reads one valid JSON object from stdin and
must exit 0 within five seconds, with empty stderr and only one JSON object
on stdout. The grader checks parsed values and types, including the order of
decisions. Object key order and whitespace do not matter. No invalid requests
are graded.

## Quota policy

- Start with a full bucket at elapsed time 0. Both `capacity` in whole tokens
  and `tokens_per_second` are positive integers.
- Process `jobs` in the given order, including ties. Each job has a nonempty
  string `tile`, an integer `cost` from 1 to capacity, and two readings in
  integer milliseconds. Only `elapsed_ms` measures time since startup. It is
  nonnegative and nondecreasing. The worker's `opened_at_ms` and each job's
  `utc_ms` are nonnegative wall-clock readings for display. The wall clock
  can drift, jump or run backwards without changing the budget.
- Credits accrue continuously at the given rate up to capacity. Keep fractional
  credit across requests. Discard all excess at capacity, even fractions.
  Apply refill before each decision.
- Admit when the current balance covers the cost and deduct the full amount.
  A refusal spends nothing. There is no automatic retry or advance during a
  wait. A later job always uses its own arrival time.
- Return only `decisions`, with one object per job. Preserve the exact `tile`.
  Report `accepted` as a JSON boolean and `remaining` as whole available tokens
  rounded down **after** the decision. On acceptance `wait_ms` is integer 0.
  Otherwise report the smallest positive integer milliseconds until this same
  cost could be paid, assuming no intervening requests.

For example, a worker refilling at three tokens per second cannot pay a token
at 333 ms after spending its last one.

```json
{
  "capacity": 2, "tokens_per_second": 3, "opened_at_ms": 1000,
  "jobs": [
    {"tile": "north", "cost": 2, "elapsed_ms": 0, "utc_ms": 1000},
    {"tile": "east", "cost": 1, "elapsed_ms": 333, "utc_ms": 1333}
  ]
}
```

```json
{
  "decisions": [
    {"tile": "north", "accepted": true, "remaining": 0, "wait_ms": 0},
    {"tile": "east", "accepted": false, "remaining": 0, "wait_ms": 1}
  ]
}
```
