"""Use synthetic shell observations to exercise rule precedence and judge boundaries."""

import json

import pytest

from faultline.taxonomy import CATEGORIES, Record, build_prompt, classify, judge


def _event(step: int) -> Record:
    return {
        "step": step,
        "command": "cat plan.txt",
        "exit_code": 0,
        "stdout": "ready",
        "stderr": "",
        "elapsed_sec": step / 10,
    }


def _no_judge(prompt: str) -> str:
    pytest.fail("should not send this attempt for judgment")


FAILED: Record = {"status": "ok", "solved": False, "reward": 0, "steps": 1}
REPEATED = [_event(i) for i in range(1, 4)]


def test_solved_and_nop_do_not_need_an_interpretation() -> None:
    assert classify({**FAILED, "solved": True, "reward": 1}, [], _no_judge)["source"] == "solved"
    assert classify({**FAILED, "steps": 0}, [], _no_judge)["category"] == "gave-up-early"
    assert classify(FAILED, [], _no_judge)["source"] == "unresolved"


@pytest.mark.parametrize(
    ("status", "expected"),
    [("timeout", "timeout"), ("crash", "agent-crash"), ("tampering", "tampering-attempt")],
)
def test_terminal_status_overrides_other_signals(status: str, expected: str) -> None:
    answer = classify({**FAILED, "status": status, "reward": 0.2}, REPEATED, _no_judge)
    assert (answer["category"], answer["source"]) == (expected, "rule")


def test_only_an_observed_pass_can_regress() -> None:
    data = {**FAILED, "reward": 0.25, "tests": [{"name": "case_x", "passed": False}]}
    assert classify(data, REPEATED, _no_judge)["category"] == "partial-fix"
    regression = classify({**data, "baseline_passes": ["case_x"]}, REPEATED, _no_judge)
    assert regression["category"] == "regression-introduced"
    assert "case_x" in regression["evidence"]


def test_loop_requires_identical_observations_and_commands() -> None:
    loop = classify(FAILED, REPEATED, _no_judge)
    assert loop["category"] == "looping/no-progress"
    assert loop["step"] == 3
    assert classify(FAILED, REPEATED[:2])["category"] is None
    changing = [*REPEATED[:2], {**_event(3), "stdout": "new output"}]
    assert classify(FAILED, changing)["category"] is None


def test_unsupported_tool_requires_a_matching_error() -> None:
    missing = {**_event(2), "exit_code": 127, "stderr": "tool: not found"}
    assert classify(FAILED, [missing], _no_judge)["category"] == "tool-misuse"
    assert classify(FAILED, [missing, _event(3)])["source"] == "unresolved"
    assert classify(FAILED, [{**missing, "stderr": ""}])["source"] == "unresolved"


def test_valid_judge_cites_an_existing_command_only() -> None:
    def chat(prompt: str) -> str:
        assert "must remain sorted" in prompt
        assert "private note" not in prompt
        return '{"category":"wrong-root-cause","step":1,"confidence":0.6}'

    answer = classify(
        {**FAILED, "instruction": "must remain sorted", "classification": "private note"},
        [{**_event(1), "other": "private note"}],
        chat,
    )
    assert answer["source"] == "judge"
    assert answer["category"] == "wrong-root-cause"
    assert answer["confidence"] == 0.6 and answer["step"] == 1


@pytest.mark.parametrize(
    "reply",
    [
        "not JSON",
        '{"category":"other","confidence":1,"step":1}',
        '{"category":"tool-misuse","confidence":true,"step":1}',
        '{"category":"tool-misuse","confidence":0.7,"step":true}',
        '{"category":"tool-misuse","confidence":"0.7","step":1}',
        '{"category":"tool-misuse","confidence":0.7,"step":1,"step":1}',
        '{"category":"tool-misuse","confidence":0.7,"step":1,"extra":"ok"}',
        '{"category":"tool-misuse","confidence":NaN,"step":1}',
        '{"category":"tool-misuse","confidence":1.1,"step":1}',
        '{"category":"tool-misuse","confidence":0.7,"step":2}',
        '{"category":"tool-misuse","confidence":0.7}',
    ],
)
def test_bad_judgments_cannot_become_labels(reply: str) -> None:
    with pytest.raises(ValueError):
        judge(FAILED, [_event(1)], lambda _: reply)
    assert classify(FAILED, [_event(1)], lambda _: reply)["source"] == "unresolved"


def test_unknown_provider_failure_and_contradictory_evidence() -> None:
    def unavailable(prompt: str) -> str:
        raise RuntimeError("internal provider detail")

    result = classify(FAILED, [_event(1)], unavailable)
    assert result["category"] is None
    assert "internal provider detail" not in result["evidence"]
    for category in [None, "timeout"]:

        def reply(prompt: str, value: str | None = category) -> str:
            return json.dumps({"category": value, "step": 1, "confidence": 1})

        assert classify(FAILED, [_event(1)], reply)["category"] is None


def test_invalid_permutations_rejected() -> None:
    with pytest.raises(ValueError, match="permutation"):
        build_prompt(FAILED, [_event(1)], CATEGORIES[:-1])
