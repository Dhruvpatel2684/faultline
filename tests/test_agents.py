"""Exercise adapters with a recording shell and an offline, simulated model provider."""

import io
import json
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import Mock

import pytest

from faultline.agents import llm
from faultline.agents.base import Agent, AgentResult, Budget, remaining
from faultline.agents.human import Human
from faultline.agents.llm import LLM, chat_text
from faultline.agents.nop import Nop
from faultline.agents.oracle import Oracle
from faultline.agents.scripted import Scripted
from faultline.spec import load_spec

TASK = load_spec(Path("tasks/ledger-rounding-drift"))


class Shell:
    instruction = "Repair the invoice."

    def __init__(self) -> None:
        self.commands: list[str] = []

    def exec(self, cmd: str, timeout: float) -> tuple[int, str, str]:
        assert 0 < timeout <= 60
        self.commands.append(cmd)
        if cmd == "bad":
            return 2, "", "bad request"
        return 0, "ready\n", ""


def test_adapters_share_the_protocol_and_only_oracle_receives_reference() -> None:
    shell = Shell()
    apply = Mock()
    agents: list[Agent] = [Nop(), Oracle(apply), Scripted([]), Human(), LLM()]
    assert [agent.name for agent in agents] == ["nop", "oracle", "scripted", "human", "llm"]
    assert agents[0].run(TASK, shell, Budget(2)) == AgentResult()
    apply.assert_not_called()
    assert agents[1].run(TASK, shell, Budget(2)) == AgentResult()
    apply.assert_called_once_with()
    assert shell.commands == []


@pytest.mark.parametrize("steps,reason", [(0, "step_budget"), (2, "step_budget"), (3, None)])
def test_script_replays_after_error_with_step_cap(steps: int, reason: str | None) -> None:
    shell = Shell()
    commands = ["bad", "echo recovery", "cat example.txt"]
    result = Scripted(commands).run(TASK, shell, Budget(3, max_steps=steps))
    assert shell.commands == commands[:steps]
    assert result.stop_reason == reason


@pytest.mark.parametrize(
    "settings",
    [{"wall_sec": 0}, {"max_tokens": -1}, {"max_steps": -1}, {"max_cost_usd": float("nan")}],
)
def test_invalid_budget(settings: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        Budget(**{"wall_sec": 3, **settings})


def test_expired_deadline() -> None:
    with pytest.raises(TimeoutError):
        remaining(monotonic() - 1)


@pytest.mark.parametrize(
    "commands,reason",
    [("bad\nhelp\n:done\n", None), ("bad\nhelp\n", None), ("bad\nhelp\nls\n", "step_budget")],
)
def test_human_reads_commands_until_submission(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    commands: str,
    reason: str | None,
) -> None:
    shell = Shell()
    shell.instruction = "Hello\x1b[2J"
    monkeypatch.setattr("faultline.agents.human.sys.stdin", io.StringIO(commands))
    monkeypatch.setattr("faultline.agents.human.select.select", lambda *_: ([True], [], []))
    result = Human().run(TASK, shell, Budget(5, max_steps=3))
    assert result.stop_reason == reason
    assert shell.commands[:2] == ["bad", "help"]
    captured = capsys.readouterr()
    assert "ready" in captured.out and "bad request" in captured.err
    assert "\x1b" not in captured.out


def test_human_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("faultline.agents.human.select.select", lambda *_: ([], [], []))
    with pytest.raises(TimeoutError):
        Human().run(TASK, Shell(), Budget(5))


def _reply(text: str, inputs: int = 10, outputs: int = 4) -> bytes:
    return json.dumps(
        {
            "choices": [{"message": {"content": text}}],
            "usage": {
                "prompt_tokens": inputs,
                "completion_tokens": outputs,
                "total_tokens": inputs + outputs,
            },
        }
    ).encode()


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Intercept transport before creating a provider session. Never use the host key."""
    monkeypatch.setenv("FAULTLINE_BASE_URL", "https://provider.invalid/v1/")
    monkeypatch.setenv("FAULTLINE_API_KEY", "dummy-for-tests")
    monkeypatch.setenv("FAULTLINE_MODEL", "chat-test")
    monkeypatch.setenv("FAULTLINE_INPUT_USD_PER_MILLION", "2.5")
    monkeypatch.setenv("FAULTLINE_OUTPUT_USD_PER_MILLION", "5")
    connection = Mock()
    response = connection.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = _reply('{"done": true}')
    monkeypatch.setattr(llm, "HTTPSConnection", connection)
    monkeypatch.setattr(llm, "sleep", Mock())
    monkeypatch.setattr(llm, "_last_start", float("-inf"))
    return connection


def test_model_iteration_cost_and_observations(provider: Mock) -> None:
    connection = provider.return_value
    connection.getresponse.return_value.read.side_effect = [
        _reply('{"command":"bad"}'),
        _reply('{"done":true}'),
    ]
    shell = Shell()
    result = LLM().run(TASK, shell, Budget(60))
    assert shell.commands == ["bad"]
    assert result == AgentResult(tokens=28, cost_usd=0.00009)
    assert connection.close.call_count == 2
    first, second = connection.request.call_args_list
    assert first.args == ("POST", "/v1/chat/completions")
    assert first.kwargs["headers"]["Authorization"] == "Bearer dummy-for-tests"
    assert b"dummy-for-tests" not in first.kwargs["body"]
    request = json.loads(second.kwargs["body"])
    assert "bad request" in request["messages"][0]["content"]
    assert shell.instruction in request["messages"][0]["content"]
    assert request["model"] == "chat-test"
    assert request["max_tokens"] == llm.MAX_REPLY
    assert provider.call_args.kwargs["timeout"] == llm.REQUEST_TIMEOUT


def test_model_step_limit(provider: Mock) -> None:
    provider.return_value.getresponse.return_value.read.return_value = _reply('{"command":"ls"}')
    shell = Shell()
    result = LLM().run(TASK, shell, Budget(5, max_steps=1))
    assert result.stop_reason == "step_budget"
    assert shell.commands == ["ls"]


@pytest.mark.parametrize(
    "reply", ["markdown", "null", '{"command":""}', '{"done":1}', '{"command":"ls","extra":1}']
)
def test_malformed_response_never_runs_a_command(provider: Mock, reply: str) -> None:
    provider.return_value.getresponse.return_value.read.return_value = _reply(reply)
    shell = Shell()
    result = LLM().run(TASK, shell, Budget(5))
    assert result.stop_reason == "invalid_reply"
    assert result.tokens == 14
    assert shell.commands == []


@pytest.mark.parametrize(
    "budget,reason",
    [(Budget(5, max_tokens=1), "token_budget"), (Budget(5, max_cost_usd=0), "cost_budget")],
)
def test_model_preflight_insufficient_budget(provider: Mock, budget: Budget, reason: str) -> None:
    result = LLM().run(TASK, Shell(), budget)
    assert result == AgentResult(stop_reason=reason)
    provider.assert_not_called()


@pytest.mark.parametrize("budget", [Budget(2, max_tokens=262), Budget(2, max_cost_usd=0.000665)])
def test_reserve_utf8_prompt_and_clip_reply_before_sending(provider: Mock, budget: Budget) -> None:
    session = llm._Session(budget, monotonic() + 2)
    assert session.ask("é") is not None
    body = json.loads(provider.return_value.request.call_args.kwargs["body"])
    assert body["max_tokens"] == 4
    assert session.ask("é") is None
    assert provider.call_count == 1


@pytest.mark.parametrize("price", ["", "0", "elevated", "-0.01", "NaN", "1e5"])
def test_bad_price_cannot_trigger_request(
    provider: Mock, monkeypatch: pytest.MonkeyPatch, price: str
) -> None:
    monkeypatch.setenv("FAULTLINE_INPUT_USD_PER_MILLION", price)
    with pytest.raises(ValueError, match="FAULTLINE_INPUT"):
        chat_text("judge")
    provider.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "http://provider.invalid",
        "https://name@provider.invalid",
        "https://provider.invalid/?key=secret",
    ],
)
def test_unsafe_endpoint_rejected(
    provider: Mock, monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    monkeypatch.setenv("FAULTLINE_BASE_URL", url)
    with pytest.raises(ValueError, match="HTTPS"):
        chat_text("judge")
    provider.assert_not_called()


def test_judge_preflight_and_single_accepted_response(provider: Mock) -> None:
    with pytest.raises(ValueError, match="budget"):
        chat_text("x" * 20_000)
    with pytest.raises(ValueError, match="API key"):
        chat_text("dummy-for-tests")
    provider.assert_not_called()
    assert chat_text("judge") == '{"done": true}'


def test_no_redirect_or_retry(provider: Mock) -> None:
    provider.return_value.getresponse.return_value.status = 307
    with pytest.raises(RuntimeError, match="HTTP 307"):
        chat_text("judge")
    provider.assert_called_once()
    provider.return_value.close.assert_called_once()


@pytest.mark.parametrize(
    "payload",
    [
        b"{}",
        _reply("dummy-for-tests"),
        b"a" * (llm.MAX_BYTES + 1),
        _reply("x", outputs=600),
        _reply("x", inputs=9999),
    ],
)
def test_reject_invalid_content_or_usage(provider: Mock, payload: bytes) -> None:
    provider.return_value.getresponse.return_value.read.return_value = payload
    with pytest.raises(RuntimeError) as caught:
        chat_text("judge")
    assert "dummy-for-tests" not in str(caught.value)


def test_provider_timeout_never_echoes_exception_contents(provider: Mock) -> None:
    provider.return_value.request.side_effect = TimeoutError("dummy-for-tests")
    with pytest.raises(TimeoutError, match="chat request timed out") as caught:
        chat_text("judge")
    assert "dummy-for-tests" not in str(caught.value)
    provider.return_value.close.assert_called_once()


def test_request_queue_respects_deadline(provider: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    lock = Mock()
    lock.acquire.return_value = False
    monkeypatch.setattr(llm, "_lock", lock)
    with pytest.raises(TimeoutError, match="queue"):
        chat_text("judge")
    provider.assert_not_called()
