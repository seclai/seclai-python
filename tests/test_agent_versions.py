"""Agent versions: the version endpoints, filters and save options, on both clients."""

from __future__ import annotations

import asyncio
import inspect
import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

import httpx
import pytest

from seclai import AsyncSeclai, Seclai
from seclai._generated.models.agent_run_request import AgentRunRequest

VERSION = "7d3f3a52-6f0e-4a53-9d0a-3f0f6a2b1c11"
OLDER = "0b8a1f6e-2f57-4a3e-8a3c-5a4f0d9e7b22"
MOVED_AT = "2026-12-20T10:00:00+00:00"
PAGINATION = {
    "page": 1,
    "limit": 20,
    "total": 1,
    "pages": 1,
    "has_next": False,
    "has_prev": False,
}
RUN = {
    "run_id": "r1",
    "status": "completed",
    "attempts": [],
    "error_count": 0,
    "credits": None,
    "input": "hi",
    "output": "ok",
    "priority": False,
    "version_id": VERSION,
    "version_named": True,
    "version_tag": "prod",
    "version_was_live": False,
}


class Recorder:
    """Calls a method on the sync or async client and records its requests."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.requests: list[httpx.Request] = []

    def call(
        self, use: Callable[[Any], Any], body: Any = None, status: int = 200
    ) -> Any:
        def handler(req: httpx.Request) -> httpx.Response:
            self.requests.append(req)
            return httpx.Response(status, json=body)

        transport = httpx.MockTransport(handler)
        if self.kind == "sync":
            with httpx.Client(transport=transport, base_url="https://x.test") as http:
                return use(Seclai(api_key="k", http_client=http))

        async def run() -> Any:
            async with httpx.AsyncClient(
                transport=transport, base_url="https://x.test"
            ) as http:
                return await use(AsyncSeclai(api_key="k", http_client=http))

        return asyncio.run(run())

    @property
    def sent(self) -> tuple[str, str, dict[str, str], Any]:
        """Verb, raw path, query and JSON body of the only request."""
        (req,) = self.requests
        path = req.url.raw_path.decode().partition("?")[0]
        body = json.loads(req.content) if req.content else None
        return req.method, path, dict(req.url.params), body


@pytest.fixture(params=["sync", "async"])
def rec(request: pytest.FixtureRequest) -> Recorder:
    return Recorder(request.param)


def test_list_agent_versions(rec: Recorder) -> None:
    promotion: dict[str, Any] = {
        "api_key_id": None,
        "from_version_id": OLDER,
        "promoted_at": MOVED_AT,
        "source": "user",
        "to_version_id": VERSION,
        "user_id": "u1",
        "warnings": [],
    }
    version = {
        "id": VERSION,
        "is_latest": True,
        "is_live": True,
        "parent_id": OLDER,
        "saved_at": MOVED_AT,
        "saved_by_name": "Ada",
        "saved_by_system": None,
        "saved_by_user_id": "u1",
        "tags": ["prod"],
    }
    result = rec.call(
        lambda c: c.list_agent_versions("a1", page=2, limit=5),
        {"data": [version], "live_promotion": promotion, "pagination": PAGINATION},
    )
    assert rec.sent == ("GET", "/agents/a1/versions", {"page": "2", "limit": "5"}, None)
    assert result.data[0].tags == ["prod"]
    assert result.live_promotion.from_version_id == OLDER
    assert result.pagination.total == 1


def test_list_agent_version_history(rec: Recorder) -> None:
    entry = {
        "api_key_id": None,
        "from_version_id": None,
        "id": "e1",
        "moved_at": MOVED_AT,
        "source": "user",
        "tag": "prod",
        "to_version_id": VERSION,
        "user_id": None,
        "user_name": None,
        "warnings": [{"kind": "x"}],
    }
    result = rec.call(
        lambda c: c.list_agent_version_history("a1"),
        {"data": [entry], "pagination": PAGINATION},
    )
    assert rec.sent == (
        "GET",
        "/agents/a1/version-history",
        {"page": "1", "limit": "20"},
        None,
    )
    assert result.data[0].tag == "prod"
    assert result.data[0].warnings[0].to_dict() == {"kind": "x"}


def test_promote_agent_version(rec: Recorder) -> None:
    result = rec.call(
        lambda c: c.promote_agent_version("a1", VERSION),
        {"latest_version_id": VERSION, "live_version_id": VERSION, "warnings": []},
    )
    assert rec.sent == ("POST", f"/agents/a1/versions/{VERSION}/promote", {}, None)
    assert result.live_version_id == VERSION


def test_set_agent_version_tag(rec: Recorder) -> None:
    result = rec.call(
        lambda c: c.set_agent_version_tag("a1", "prod", VERSION),
        {
            "tag": "prod",
            "version_id": VERSION,
            "previous_version_id": OLDER,
            "warnings": [],
        },
    )
    assert rec.sent == (
        "PUT",
        "/agents/a1/version-tags/prod",
        {},
        {"version_id": VERSION},
    )
    assert result.previous_version_id == OLDER


@pytest.mark.parametrize(
    ("tag", "segment"),
    [
        ("v1.2_rc-1", "v1.2_rc-1"),
        ("a/b", "a%2Fb"),
        ("a?b#c", "a%3Fb%23c"),
        ("a%2Fb", "a%252Fb"),
    ],
)
def test_remove_agent_version_tag_escapes_the_tag(
    rec: Recorder, tag: str, segment: str
) -> None:
    result = rec.call(
        lambda c: c.remove_agent_version_tag("a1", tag),
        {
            "tag": tag,
            "version_id": None,
            "previous_version_id": VERSION,
            "warnings": [],
        },
    )
    assert rec.sent == ("DELETE", f"/agents/a1/version-tags/{segment}", {}, None)
    assert result.version_id is None


@pytest.mark.parametrize("tag", ["", "  ", ".", ".."])
def test_a_blank_or_dot_tag_raises_and_sends_nothing(rec: Recorder, tag: str) -> None:
    with pytest.raises(ValueError, match="path segment"):
        rec.call(lambda c: c.remove_agent_version_tag("a1", tag))
    with pytest.raises(ValueError, match="path segment"):
        rec.call(lambda c: c.set_agent_version_tag("a1", tag, VERSION))
    assert rec.requests == []


def test_list_version_tag_names(rec: Recorder) -> None:
    result = rec.call(
        lambda c: c.list_version_tag_names(),
        {"data": [{"name": "prod"}], "pagination": PAGINATION},
    )
    assert rec.sent == (
        "GET",
        "/agents/version-tags",
        {"page": "1", "limit": "50"},
        None,
    )
    assert [n.name for n in result.data] == ["prod"]


LIST_BODY = {"data": [], "pagination": PAGINATION}


@pytest.mark.parametrize(
    ("method", "args", "path"),
    [
        ("get_agent_definition", ("a1",), "/agents/a1/definition"),
        ("list_agent_runs", ("a1",), "/agents/a1/runs"),
        (
            "list_evaluation_results",
            ("c1",),
            "/agents/evaluation-criteria/c1/results",
        ),
        ("list_agent_evaluation_results", ("a1",), "/agents/a1/evaluation-results"),
        ("list_evaluation_runs", ("a1",), "/agents/a1/evaluation-runs"),
        ("list_alerts", (), "/alerts"),
    ],
)
def test_version_id_query(
    rec: Recorder, method: str, args: tuple[str, ...], path: str
) -> None:
    rec.call(lambda c: getattr(c, method)(*args), LIST_BODY)
    verb, sent_path, query, _ = rec.sent
    assert (verb, sent_path) == ("GET", path)
    assert "version_id" not in query

    rec.requests.clear()
    rec.call(lambda c: getattr(c, method)(*args, version_id=VERSION), LIST_BODY)
    assert rec.sent == ("GET", path, {**query, "version_id": VERSION}, None)

    rec.requests.clear()
    rec.call(lambda c: getattr(c, method)(*args, version_id=UUID(VERSION)), LIST_BODY)
    assert rec.sent == ("GET", path, {**query, "version_id": VERSION}, None)


@pytest.mark.parametrize(
    ("method", "path", "key", "response"),
    [
        (
            "set_accepted_attachments",
            "/agents/a1/triggers/t1/accepted-attachments",
            "accepted_attachments",
            {"accepted_attachments": []},
        ),
        (
            "set_metadata_keys",
            "/agents/a1/triggers/t1/metadata-keys",
            "metadata_keys",
            {
                "metadata_keys": [],
                "declarable_keys": [],
                "accepts_any_source_key": False,
            },
        ),
    ],
)
def test_trigger_settings_save_options(
    rec: Recorder, method: str, path: str, key: str, response: dict[str, Any]
) -> None:
    response = {
        "agent_id": OLDER,
        "trigger_id": OLDER,
        "change_id": VERSION,
        "live_change_id": OLDER,
        "version_warnings": ["w"],
        **response,
    }
    rec.call(lambda c: getattr(c, method)("a1", "t1", []), response)
    assert rec.sent == ("PUT", path, {}, {key: []})

    rec.requests.clear()
    result = rec.call(
        lambda c: getattr(c, method)(
            "a1", "t1", [], auto_promote=False, expected_change_id=OLDER
        ),
        response,
    )
    assert rec.sent == (
        "PUT",
        path,
        {},
        {key: [], "auto_promote": False, "expected_change_id": OLDER},
    )
    assert isinstance(result.change_id, UUID)

    # The ID a response holds is a UUID; the next request takes it as it is.
    rec.requests.clear()
    rec.call(
        lambda c: getattr(c, method)(
            "a1", "t1", [], expected_change_id=result.change_id
        ),
        response,
    )
    assert rec.sent == ("PUT", path, {}, {key: [], "expected_change_id": VERSION})

    rec.requests.clear()
    rec.call(
        lambda c: c.set_agent_version_tag("a1", "prod", result.change_id),
        {
            "tag": "prod",
            "version_id": VERSION,
            "previous_version_id": None,
            "warnings": [],
        },
    )
    assert rec.sent[3] == {"version_id": VERSION}

    rec.requests.clear()
    rec.call(
        lambda c: c.promote_agent_version("a1", result.change_id),
        {"latest_version_id": VERSION, "live_version_id": VERSION, "warnings": []},
    )
    assert rec.sent[1] == f"/agents/a1/versions/{VERSION}/promote"
    assert str(result.change_id) == VERSION
    assert str(result.live_change_id) == OLDER
    assert result.version_warnings == ["w"]


@pytest.mark.parametrize("helper", ["run_agent", "run_agent_and_poll"])
def test_run_a_version(rec: Recorder, helper: str) -> None:
    run = rec.call(
        lambda c: getattr(c, helper)(
            "a1", AgentRunRequest(input_="hi", version_id="prod")
        ),
        RUN,
    )
    assert json.loads(rec.requests[0].content)["version_id"] == "prod"
    assert (run.version_id, run.version_tag) == (VERSION, "prod")
    assert (run.version_named, run.version_was_live) == (True, False)

    rec.requests.clear()
    rec.call(lambda c: getattr(c, helper)("a1", AgentRunRequest(input_="hi")), RUN)
    assert "version_id" not in json.loads(rec.requests[0].content)


@pytest.mark.parametrize(
    "helper", ["run_streaming_agent", "run_streaming_agent_and_wait"]
)
def test_stream_a_version(rec: Recorder, helper: str) -> None:
    def use(client: Any) -> Any:
        result = getattr(client, helper)("a1", {"input": "hi", "version_id": "prod"})
        if inspect.isasyncgen(result):

            async def drain() -> list[Any]:
                return [event async for event in result]

            return drain()
        return list(result) if inspect.isgenerator(result) else result

    rec.call(use, RUN)
    assert rec.sent == (
        "POST",
        "/agents/a1/runs/stream",
        {},
        {"input": "hi", "version_id": "prod"},
    )


@pytest.mark.parametrize(
    ("use", "verb", "path"),
    [
        (lambda c, b: c.update_agent("a1", b), "PUT", "/agents/a1"),
        (
            lambda c, b: c.set_slack_trigger_config("a1", "t1", b),
            "PUT",
            "/agents/a1/triggers/t1/slack-config",
        ),
        (lambda c, b: c.search_agent_runs(b), "POST", "/agents/runs/search"),
    ],
)
def test_dict_bodies_are_sent_as_given(
    rec: Recorder, use: Any, verb: str, path: str
) -> None:
    body = {"auto_promote": False, "expected_change_id": OLDER, "version_id": VERSION}
    rec.call(lambda c: use(c, body), {})
    assert rec.sent == (verb, path, {}, body)
