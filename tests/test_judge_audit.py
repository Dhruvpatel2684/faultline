"""Use synthetic judgements only. No human labels, model keys or network are needed."""

import json
from pathlib import Path

import pytest

from faultline import judge_audit as module
from faultline.judge_audit import Case, Trials, agreement, audit, load_cases, main, prepare, sample
from faultline.taxonomy import CATEGORIES

A, B = "wrong-root-cause", "misread-instruction"


def _case(key: str, human: str, size: int) -> Case:
    event = {"step": 1, "command": "inspect", "stdout": "x" * size, "stderr": "", "exit_code": 0}
    return Case(key, human, {"solved": False, "status": "ok", "steps": 1}, [event])


def _reply(category: str | None) -> str:
    return json.dumps({"category": category, "confidence": 0.61, "step": 1})


def _draws(case: Case, *labels: str | None) -> Trials:
    sequence = iter(labels)
    return sample(case, lambda _: _reply(next(sequence)), "stub", 10)


def test_nominal_agreement_by_hand() -> None:
    # Marginals (2, 2) and (3, 1) imply chance agreement of one half.
    answer = agreement([A, A, B, B], [A, A, A, B])
    assert answer["kappa"] == 0.5 and answer["agreement"] == 0.75
    assert answer["confusion"][B][A] == 1 and answer["confusion"][A][B] == 0
    assert answer["per_category"][A] == {"precision": 2 / 3, "recall": 1, "support": 2}
    assert answer["per_category"][B]["recall"] == 0.5
    assert answer["per_category"]["timeout"]["precision"] is None
    assert agreement([A, B], [B, A])["kappa"] == -1


def test_undefined_metrics_and_invalid_pairs() -> None:
    assert agreement([A], [A])["kappa"] is None
    assert agreement([], [])["agreement"] is None
    with pytest.raises(ValueError):
        agreement([A], [])
    with pytest.raises(ValueError):
        agreement(["novel"], [B])


def test_rubric_shuffle_does_not_change_evidence_or_priorities() -> None:
    case = _case("attempt", A, 20)
    prompts: list[str] = []

    def chat(prompt: str) -> str:
        prompts.append(prompt)
        return _reply(A)

    trial = sample(case, chat, "stub", 8)
    trial.verify(case)
    assert len(prompts) == 4 and prompts[0] == prompts[1] == prompts[2]
    assert prompts[0] != prompts[3]
    assert sorted(prompts[0].splitlines()) == sorted(prompts[3].splitlines())
    assert case.order(8) == case.order(8) != CATEGORIES


def test_bias_probes_and_first_draw_scoring() -> None:
    left, right = _case("first", A, 5), _case("second", A, 100)
    # A majority vote would conceal the disagreement in the longer attempt.
    result = audit(
        [left, right],
        [_draws(right, B, A, A, A), _draws(left, A, A, A, A)],
    )
    assert result["agreement"] == 0.5 and result["n"] == 2
    assert result["position_bias"] == {"stability": 0.5, "n": 2, "control": 0.5}
    assert result["self_consistency"]["stability"] == 0.5
    assert result["verbosity_bias"]["by_category"][B] == pytest.approx(1)
    assert result["verbosity_bias"]["human_by_category"][B] is None
    assert result["verbosity_bias"]["error_correlation"] == pytest.approx(1)
    assert any(A in note for note in result["limitations"])


def test_abstentions_are_explicit() -> None:
    case = _case("none", A, 1)
    data = audit([case], [_draws(case, None, None, None, A)])
    assert data["n"] == 0 and data["abstentions"] == 1
    assert data["kappa"] is None
    assert data["position_bias"]["stability"] == 0
    assert data["self_consistency"]["stability"] == 1


def test_reject_unpaired_duplicate_mixed_or_changed_attempts() -> None:
    a, b = _case("a", A, 1), _case("b", B, 1)
    trial = _draws(a, A, A, A, A)
    with pytest.raises(ValueError, match="only once"):
        audit([a, a], [trial, trial])
    with pytest.raises(ValueError, match="exactly one"):
        audit([a, b], [trial, trial])
    with pytest.raises(ValueError, match="do not pool"):
        audit([a, b], [trial, sample(b, lambda _: _reply(B), "other", 10)])
    with pytest.raises(ValueError, match="match"):
        audit([_case("a", A, 2)], [trial])
    trial.shuffled.step = 99
    with pytest.raises(ValueError, match="missing command"):
        audit([a], [trial])


def _record_case() -> Path:
    folder = module.RUNS / "run-A" / "tile" / "1"
    folder.mkdir(parents=True)
    case = _case("run-A/tile/1", A, 4)
    (folder / "result.json").write_text(json.dumps(case.result))
    (folder / "trajectory.jsonl").write_text(json.dumps(case.events[0]) + "\n")
    return folder


def test_live_mode_with_stub_then_exact_offline_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    _record_case()
    Path("labels").mkdir()
    assert main(["--prepare", "run-A"]) == 0
    labels = Path("labels/review.csv")
    assert "run-A,tile,1,,," in labels.read_text()
    with pytest.raises(FileExistsError):
        prepare("run-A", labels)
    labels.write_text(labels.read_text().replace("1,,,", f"1,{A},1,private note"))
    monkeypatch.setenv("FAULTLINE_MODEL", "stub")
    prompts: list[str] = []

    def chat(prompt: str) -> str:
        prompts.append(prompt)
        return _reply(B)

    monkeypatch.setattr(module, "chat_text", chat)
    assert main(["--judge"]) == 0
    first = module.REPORT.read_bytes()
    assert all("private note" not in text for text in prompts)
    assert main(["--predictions", "results/judge_predictions.jsonl"]) == 0
    assert first == module.REPORT.read_bytes()
    with pytest.raises(SystemExit):
        main(["--judge"])
    assert len(prompts) == 4


def test_label_sheet_rejects_missing_invalid_and_duplicate_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    folder = _record_case()
    labels = Path("sheet.csv")
    prepare("run-A", labels)
    with pytest.raises(ValueError, match="labelled failure"):
        load_cases(labels)
    header, empty = labels.read_text().splitlines()
    labels.write_text(header + "\n" + empty.replace("1,,,", f"1,{B},2,"))
    with pytest.raises(ValueError, match="cite"):
        load_cases(labels)
    valid = empty.replace("1,,,", f"1,{B},1,")
    labels.write_text("\n".join((header, valid, valid)))
    with pytest.raises(ValueError, match="distinct"):
        load_cases(labels)
    labels.write_text("field\n")
    with pytest.raises(ValueError, match="columns"):
        load_cases(labels)
    (folder / "result.json").write_text('{"solved":true}')
    with pytest.raises(ValueError, match="no failed"):
        prepare("run-A", labels)
    with pytest.raises(ValueError, match="path"):
        prepare("..", labels)
    (module.RUNS / "alias").symlink_to(tmp_path)
    with pytest.raises(ValueError, match="escapes"):
        prepare("alias", labels)
