"""Execute independent attempts, retaining the observations behind each summary."""

import hashlib
import json
import os
import shlex
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Timer
from time import monotonic
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from . import sandbox
from .agents.base import Agent, AgentResult, Budget, remaining
from .agents.human import Human
from .agents.llm import LLM, chat_text
from .agents.nop import Nop
from .agents.oracle import Oracle
from .agents.scripted import Scripted
from .integrity import Tampering, digest, task_identity
from .metrics import summarize
from .spec import load_spec
from .taxonomy import classify
from .trajectory import Session
from .transfer import test_mount

Record = dict[str, Any]
AGENTS = ("nop", "oracle", "scripted", "human", "llm")


@dataclass(frozen=True)
class Options:
    agent: str
    attempts: int = 3
    workers: int = 2
    seed: int = 42
    max_steps: int = 30
    max_tokens: int = 16000
    max_cost_usd: float = 1.0
    judge: bool = False
    demo: bool = False
    transcript: Path | None = None

    def __post_init__(self) -> None:
        if self.agent not in AGENTS or self.attempts < 1 or not 1 <= self.workers <= 32:
            raise ValueError("choose an agent, positive attempts and 1..32 workers")
        if self.agent == "human" and (self.workers, self.attempts) != (1, 1):
            raise ValueError("human requires --workers 1 --attempts 1")
        if self.transcript and self.agent != "scripted":
            raise ValueError("--transcript requires scripted")
        Budget(1, self.max_steps, self.max_tokens, self.max_cost_usd)


def adapter(options: Options, folder: Path, app: Path) -> Agent:
    if options.agent == "scripted":
        path = options.transcript or folder / "scripted.txt"
        return Scripted([line for line in path.read_text().splitlines() if line.strip()])
    if options.agent == "oracle":
        return Oracle(lambda: sandbox.apply_oracle(folder, app))
    if options.agent == "llm":
        return LLM()
    if options.agent == "human":
        return Human()
    return Nop()


def write(path: Path, obj: Record) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def trusted_hash(folder: Path) -> str:
    return hashlib.sha256(
        (digest(folder) + digest(Path(__file__).parent / "grader")).encode()
    ).hexdigest()


def attempt(
    folder: Path,
    run: Path,
    index: int,
    options: Options,
    images: sandbox.Images,
    mount: str,
    baseline: Record,
) -> Record:
    spec = load_spec(folder)
    directory = run / spec.slug / str(index)
    directory.mkdir(parents=True)
    budget = Budget(spec.timeout_sec, options.max_steps, options.max_tokens, options.max_cost_usd)
    ticket = (folder / "instruction.md").read_text()
    before = trusted_hash(folder)
    seed = options.seed + index - 1
    record: Record = {
        "run_id": run.name,
        "agent": options.agent,
        "task": spec.slug,
        "domain": spec.domain,
        "difficulty": spec.difficulty,
        "version": spec.version,
        "attempt": index,
        "seed": seed,
        "budget": asdict(budget),
        "instruction": ticket,
        "baseline_passes": [t["name"] for t in baseline["nop"] if t["passed"]],
        "status": "ok",
        "reward": 0.0,
        "solved": False,
        "tests": [],
        "sha256_before": before,
        "images": asdict(images),
        "identity": baseline["identity"],
    }
    outcome = AgentResult(cost_usd=None if options.agent == "llm" else 0.0)
    with TemporaryDirectory() as tmp:
        app = Path(tmp) / "app"
        with sandbox.agent_container(images.agent, spec, seed) as name:
            if not sandbox.isolated(name):
                raise RuntimeError(f"{spec.slug}: failed isolation check")
            # The trusted oracle is the only adapter permitted to edit a frozen copy.
            if options.agent == "oracle":
                sandbox.snapshot(name, app)
            agent = adapter(options, folder, app)
            shell = Session(name, ticket, budget, directory / "trajectory.jsonl")
            started = monotonic()
            watchdog = Timer(budget.wall_sec, sandbox.remove, args=[name])
            watchdog.start()
            try:
                outcome = agent.run(spec, shell, budget)
                remaining(shell.deadline)
            except Exception as exc:
                expired = isinstance(exc, TimeoutError) or monotonic() >= shell.deadline
                record.update(status="timeout" if expired else "crash", error=type(exc).__name__)
                if isinstance(exc, ValueError) and options.agent == "llm":
                    raise
            finally:
                watchdog.cancel()
                record["wall_sec"] = round(monotonic() - started, 6)
            if record["status"] == "ok" and options.agent != "oracle":
                try:
                    sandbox.snapshot(name, app)
                except Tampering as exc:
                    record.update(status="tampering", error=str(exc))
        record["sha256_after"] = trusted_hash(folder)
        if record["sha256_after"] != before:
            record.update(status="tampering", error="trusted input digest changed")
        if record["status"] == "ok":
            try:
                score = sandbox.grade(app, spec, images.grader, mount)
                record.update(
                    tests=score.tests,
                    solved=score.solved,
                    reward=score.reward,
                    workspace_sha256=digest(app),
                )
            except TimeoutError:
                record.update(status="timeout", error="grading timeout")
            except Tampering as exc:
                record.update(status="tampering", error=str(exc))
    record.update(asdict(outcome), steps=len(shell.events))
    record.update(classify(record, shell.events, chat_text if options.judge else None))
    write(directory / "result.json", record)
    return record


def reproduction(options: Options, tasks: list[str]) -> str:
    argv = [
        "faultline",
        "run",
        "--agent",
        options.agent,
        "--tasks",
        ",".join(tasks),
        "--attempts",
        str(options.attempts),
        "--seed",
        str(options.seed),
        "--workers",
        str(options.workers),
        "--max-steps",
        str(options.max_steps),
        "--max-tokens",
        str(options.max_tokens),
        "--max-cost-usd",
        str(options.max_cost_usd),
    ]
    if options.judge:
        argv.append("--judge")
    if options.transcript:
        argv += ["--transcript", str(options.transcript)]
    return shlex.join(argv)


def run_suite(
    folders: list[Path],
    options: Options,
    results: Path = Path("results"),
    validation: Path | None = None,
) -> Record:
    if not folders or (options.transcript and len(folders) != 1):
        raise ValueError("select tasks, or one task for a custom transcript")
    path = validation or results / "validation.json"
    if not path.is_file():
        raise ValueError("run make validate first")
    checks = json.loads(path.read_text())["tasks"]
    for folder in folders:
        entry = checks.get(folder.name, {})
        if not entry.get("valid") or task_identity(folder) != entry.get("identity"):
            raise ValueError(f"{folder.name} needs current passing validation. Run make validate")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run = results / "runs" / f"{stamp}-{options.agent}-{uuid4().hex[:8]}"
    run.mkdir(parents=True)
    print(f"Run {run.name}", flush=True)

    def evaluate(folder: Path) -> list[Record]:
        images = sandbox.build(folder)
        entry = checks[folder.name]
        with test_mount(folder / "tests", images.grader) as mount:
            rows = [
                attempt(folder, run, i + 1, options, images, mount, entry)
                for i in range(options.attempts)
            ]
        if options.agent in {"nop", "oracle"}:
            expected = 0 if options.agent == "nop" else 1
            if any(r["reward"] != expected or r["status"] != "ok" for r in rows):
                raise RuntimeError(
                    f"{folder.name}: {options.agent} control diverged from validation"
                )
        print(
            f"{folder.name:30} " + " ".join(f"{r['reward']:.3f} ({r['status']})" for r in rows),
            flush=True,
        )
        return rows

    with ThreadPoolExecutor(max_workers=options.workers) as pool:
        records = [row for rows in pool.map(evaluate, folders) for row in rows]
    tasks = [p.name for p in folders]
    if len(records) != len(tasks) * options.attempts:
        raise RuntimeError("incomplete run")
    metrics = summarize(records, options.seed)
    suite = hashlib.sha256(
        "".join(checks[t]["identity"] for t in sorted(tasks)).encode()
    ).hexdigest()
    summary: Record = {
        **asdict(options),
        "transcript": str(options.transcript) if options.transcript else None,
        "run_id": run.name,
        "tasks": tasks,
        "metrics": metrics,
        "suite_hash": suite,
        "command": reproduction(options, tasks),
        "failures": dict(
            Counter(r["category"] or "unclassified" for r in records if not r["solved"])
        ),
    }
    if options.agent == "scripted":
        summary["script_sha256"] = {
            folder.name: hashlib.sha256(
                (options.transcript or folder / "scripted.txt").read_bytes()
            ).hexdigest()
            for folder in folders
        }
    if options.agent == "llm" or options.judge:
        summary["provider_host"] = urlsplit(os.getenv("FAULTLINE_BASE_URL", "")).hostname
        summary["prices_per_million_usd"] = {
            k: os.getenv("FAULTLINE_" + k.upper() + "_USD_PER_MILLION") for k in ("input", "output")
        }
        summary["model"] = os.environ.get("FAULTLINE_MODEL")
    write(run / "summary.json", summary)
    solves = f"pass@1={metrics['pass_at_1']:.3f}"
    if metrics["k"] > 1:
        solves += f" pass@{metrics['k']}={metrics['pass_at_k']:.3f}"
    low, high = metrics["ci95"]
    print(f"{solves} mean reward={metrics['mean_reward']:.4f} CI95=[{low:.4f}, {high:.4f}]")
    return summary
