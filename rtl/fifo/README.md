# When a full FIFO loses a byte

This AI-assisted hardware exercise contains one deliberately seeded RTL defect.
[Start with the ticket](instruction.md) to solve it before reading the analysis.
The exercise is separate from Faultline's scored Docker suite and does not
change its leaderboard.

## Reproduce the failure

Use Python 3.11+, Make, patch, Icarus Verilog (`iverilog` and `vvp`) and, for
the synthesis check, Yosys. Run from the repository root.

```sh
make rtl
make rtl-synth
python3 rtl/fifo/check.py --waves /tmp/fifo-failure.vcd
```

The last command writes the failing starter trace to a new file. Open it in
GTKWave and examine `tb.dut.wr_ptr`, `rd_ptr`, `count`, `push`, `pop`,
`tb.exp_data` and `tb.out_data`. The commands compile trusted sources on the
host in a temporary directory. The tests are public and provide no sandbox.

## The failure at depth four

The first cycle resets the FIFO. Cycles 2–5 load bytes `11 22 33 44` in hex.
On cycles 6 and 7 the downstream consumer is ready and the producer offers
two more bytes. Both interfaces transfer on each edge.

| Cycle | Input | Expected head | Observed head | Write pointer after edge, starter / repaired |
| --- | --- | --- | --- | --- |
| 6 | 55 | 11 | 11 | 0 / 1 |
| 7 | 66 | 22 | 22 | 0 / 2 |
| 8 | — | 33 | 33 | 0 / 2 |
| 9 | — | 44 | 44 | 0 / 2 |
| 10 | — | 55 | 66 | Simulation stops before the edge |

The first bad state appears at 55 ns, when the read pointer advances but the
write pointer stays at slot zero. The first visible mismatch comes at 94 ns.
The [starter](starter/fifo.sv) writes memory on every accepted enqueue but
advances the write pointer only if the old occupancy is below capacity.
The second exchange overwrites `55` with `66`. The [repair](solution/repair.patch)
advances the write pointer on every accepted enqueue. The read pointer already
advances on every dequeue. Occupancy stays constant when both happen.

## What distinguishes a working repair

With only one exchange followed by a drain, the bad pointer never gets used
for another write. The starter passes that control. A second exchange exposes
the overwrite. A different workaround could simply refuse an incoming byte
whenever the queue is full, wasting a transfer opportunity.

The [Python model](check.py) computes the entire sequence from a deque before
simulation. The [testbench](tests/tb.sv) checks both handshake outputs and every
valid byte, including stalled cycles, one nanosecond before the rising edge.
A design cannot shrink the expected input stream by withholding ready. Each
simulation must finish with the expected cycle count. Directed tests cover reset,
empty and full queues, stalls and wraparound. Each depth also gets 4,096 cycles
of seeded traffic (`0xF1F0 + depth`) followed by a drain.

## Recorded check

Icarus Verilog 12.0 and Yosys 0.52 produced these results with `make rtl-synth`.
Yosys runs generic synthesis with `synth -noabc`, then `check -assert`. Icarus
replays the same vectors on the emitted netlist. The check covers functional
behavior without timing delays or target-specific memory mapping.

| Depth | Cycles per simulation | Repaired RTL | Synthesized netlist |
| ---: | ---: | --- | --- |
| 2 | 4,125 | Pass | Pass |
| 3 | 4,133 | Pass | Pass |
| 4 | 4,143 | Pass | Pass |
| 5 | 4,146 | Pass | Pass |
| 8 | 4,174 | Pass | Pass |
| **Total** | **20,721** | **Pass** | **Pass** |

The runner also applies four independent mutations to the repaired source. It
requires a specific testbench rejection for each. A compile error or timeout
fails the run.

| Deliberate error | First failing check |
| --- | --- |
| Refuse a full-queue exchange | Input ready |
| Wrap a depth-three pointer by binary overflow | Output byte |
| Decrement occupancy during exchange | Output valid |
| Write while the input is stalled | Output byte |
