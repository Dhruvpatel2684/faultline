# Ticket · A byte disappears during sustained traffic

A producer reports successful writes to a small synchronous FIFO. A consumer
sometimes sees a later byte in place of an earlier one. The usual fill, exchange
one item and drain check passes. Find the first divergence, explain it and repair
[the RTL](starter/fifo.sv) without changing the port list or adding latency.

## Contract

- One rising-edge clock, 8-bit words and a parameterized depth of at least two.
  The depth can be a non-power of two.
- A high `rst` suppresses both `in_ready` and `out_valid` immediately. A rising
  edge with reset high discards the queue. Storage contents are unspecified
  whenever the output is invalid.
- Each interface transfers one byte on an edge with both valid and ready high.
  The producer holds a pending input until acceptance or reset. While stalled,
  a valid output must retain its data.
- Outside reset, `out_valid` indicates a nonempty queue. An empty queue can
  accept an input but cannot send it until the next cycle.
- Outside reset, `in_ready` must be high whenever there is space or a transfer
  frees a slot on this edge. A simultaneous read and write returns the old
  head, appends the new input and preserves occupancy.

## Check a repair

Work on a copy of the starter. From the repository root, run the following with
Python 3.11+, Icarus Verilog and Yosys installed.

```sh
cp rtl/fifo/starter/fifo.sv /tmp/my-fifo.sv
# Edit the copy, then check both RTL and synthesized behavior.
python3 rtl/fifo/check.py --candidate /tmp/my-fifo.sv --synth
```

Use a fresh path if that copy already exists. Describe the shortest failing
sequence you found, the responsible state transition and one additional test
that distinguishes your repair from a workaround that lowers throughput.
