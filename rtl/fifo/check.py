"""Run the FIFO exercise against a queue model using Icarus Verilog."""

import argparse
import random
import shutil
import subprocess
import tempfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
START = ROOT / "starter/fifo.sv"
DEPTHS = (2, 3, 4, 5, 8)
SEED = 0xF1F0


def cycles(depth: int, mode: str) -> list[str]:
    """Compute expected handshakes and bytes before the simulator starts."""
    queue: deque[int] = deque()
    rows = []

    def step(value: int | None = None, ready: bool = False, reset: bool = False) -> bool:
        valid = bool(queue) and not reset
        take = valid and ready
        accept = not reset and (len(queue) < depth or take)
        head = queue[0] if valid else 0
        rows.append(
            f"{int(reset)} {int(value is not None)} {int(ready)} {value or 0:02x} "
            f"{int(accept)} {int(valid)} {head:02x}"
        )
        if reset:
            queue.clear()
        if take:
            queue.popleft()
        if value is not None and accept:
            queue.append(value)
        return accept

    def drain() -> None:
        while queue:
            step(ready=True)
        step(ready=True)  # Check that the last word disappeared.

    step(reset=True)
    for i in range(1, depth + 1):
        step(0x11 * i)
    step(0x11 * (depth + 1), ready=True)
    if mode != "single":
        step(0x11 * (depth + 2), ready=True)
    drain()
    if mode != "full":
        return rows

    # Hold data steady while the sink stalls. Reset a nonempty FIFO.
    step(0xAA, ready=True)
    step(0xBB)
    step(0xCC, ready=True, reset=True)
    step(ready=True)
    for i in range(depth):
        step(i)
    for _ in range(3):
        step(0xFE)
    step(0xFE, ready=True)
    for i in range(3 * depth):
        step(0x80 + i, ready=True)
    drain()

    rng = random.Random(SEED + depth)
    pending = None
    for i in range(4096):
        if i in (1023, 3071):
            step(pending, ready=True, reset=True)
            pending = None
            continue
        if pending is None and rng.random() < 0.72:
            pending = rng.randrange(256)
        if step(pending, ready=rng.random() < 0.61):
            pending = None
    if pending is not None:
        step(pending, ready=True)
    drain()
    return rows


def run(directory: Path, *command: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=directory,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=20,
    )
    if check and result.returncode:
        raise RuntimeError(f"{command[0]} failed\n{result.stdout}")
    return result


def simulate(
    directory: Path,
    source: str,
    depth: int,
    mode: str = "full",
    *,
    fault: str | None = None,
    netlist: bool = False,
    waves: Path | None = None,
) -> int:
    rows = cycles(depth, mode)
    (directory / "cycles.txt").write_text("\n".join(rows) + "\n")
    (directory / "fifo.sv").write_text(source)
    flags = []
    design = "fifo.sv"
    if netlist:
        run(
            directory,
            "yosys",
            "-q",
            "-p",
            f"read_verilog -sv fifo.sv; chparam -set DEPTH {depth} fifo; "
            "synth -noabc -top fifo; check -assert; write_verilog -noattr gates.v",
        )
        design = "gates.v"
        flags.append("-DNETLIST")
    run(
        directory,
        "iverilog",
        "-g2012",
        "-Wall",
        "-s",
        "tb",
        f"-Ptb.DEPTH={depth}",
        *flags,
        "-o",
        "sim",
        str(ROOT / "tests/tb.sv"),
        design,
    )
    result = run(
        directory,
        "vvp",
        "-N",
        "sim",
        f"+cycles={len(rows)}",
        *(["+waves"] if waves else []),
        check=False,
    )
    if waves:
        shutil.copyfile(directory / "fifo.vcd", waves)
    if fault:
        # Compilation failures, timeout, early finish and unrelated errors give no credit.
        rejected = any(
            line.startswith("FATAL: ") and "tb.sv:" in line and fault in line
            for line in result.stdout.splitlines()
        )
        if result.returncode != 1 or not rejected:
            raise RuntimeError(f"Expected testbench rejection ({fault})\n{result.stdout}")
    elif result.returncode or result.stdout.strip() != f"PASS depth={depth} cycles={len(rows)}":
        raise RuntimeError(f"Simulation failed at depth {depth}\n{result.stdout}")
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synth", action="store_true", help="also simulate the Yosys netlist")
    parser.add_argument("--candidate", type=Path, help="test a trusted replacement fifo.sv")
    parser.add_argument("--waves", type=Path, help="save the starter counterexample as VCD")
    args = parser.parse_args()
    if args.candidate and args.waves:
        parser.error("--waves records the starter only")
    if args.waves and args.waves.exists():
        parser.error("choose a new VCD file")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if args.candidate:
            source = args.candidate.read_text()
        else:
            starter = START.read_text()
            simulate(work, starter, 4, "single")
            print("Single exchange then drain: starter passes the weak test")
            witness = "cycle=10 out_data expected=55 got=66"
            simulate(work, starter, 4, "double", fault=witness, waves=args.waves)
            print(f"Two exchanges: starter rejected, {witness}")
            run(
                work,
                "patch",
                "-s",
                "-o",
                "reference.sv",
                str(START),
                "-i",
                str(ROOT / "solution/repair.patch"),
            )
            source = (work / "reference.sv").read_text()
            mutations = [
                ("bubble on full", "count < DEPTH || pop", "count < DEPTH", 4, "in_ready"),
                ("binary wrap", "(ptr == DEPTH-1) ? 0 : ", "", 3, "out_data"),
                (
                    "lost occupancy",
                    "default: count <= count;",
                    "default: count <= push ? count - 1'b1 : count;",
                    4,
                    "out_valid",
                ),
                ("write on stall", "if (push) begin", "if (in_valid) begin", 4, "out_data"),
            ]
            for label, old, new, depth, signal in mutations:
                if source.count(old) != 1:
                    raise RuntimeError(f"Mutation no longer applies: {label}")
                simulate(work, source.replace(old, new), depth, fault=f"{signal} expected=")
                print(f"Rejected mutant: {label} ({signal})")

        for depth in DEPTHS:
            n = simulate(work, source, depth)
            if args.synth:
                simulate(work, source, depth, netlist=True)
            print(f"PASS depth={depth} cycles={n} " + ("RTL + netlist" if args.synth else "RTL"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error
