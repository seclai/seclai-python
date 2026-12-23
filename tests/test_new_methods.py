"""Tests for all new convenience methods added to Seclai / AsyncSeclai.

Each group covers one resource area. Tests verify the correct HTTP method, path,
query parameters, and JSON body are sent via ``MockTransport``.
"""

from __future__ import annotations

import asyncio
import json
import pathlib
import time
from collections.abc import Callable
from typing import Any

import httpx
import pytest

import seclai
from seclai import AgentRunStreamRequest, AsyncSeclai, Seclai
from seclai import versions as seclai_versions
from seclai._generated.models import (
    AcceptedAttachmentsResponse,
    AgentRunRequest,
    ContentAttachmentDetailResponse,
    ContentAttachmentsListResponse,
    ContentEmbeddingsListResponse,
    EmailSourceRejectionListResponse,
    EvaluationStatus,
    InsufficientCreditsResponse,
    KnowledgeBaseMetadataKeyStats,
    MetadataKeysResponse,
    MetadataOrigin,
    NonManualEvaluationSummaryResponse,
)
from seclai._generated.models import (
    TestDraftEvaluationResponse as DraftEvaluationResponse,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sync_client(handler, **options: Any) -> Seclai:
    """A client wired to a MockTransport, with teardown.

    Takes **options so a test needing `api_version` or
    `allow_unknown_api_version` does not have to hand-build a client — three
    that did leaked their httpx client, and one reached the live base URL
    because it passed no transport at all.
    """
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(base_url="https://example.invalid", transport=transport)
    client = Seclai(api_key="test", http_client=http_client, **options)
    # Ensure the externally-provided httpx client is closed when the SDK client closes.
    client._owns_client = True
    return client


def _async_client(handler, **options: Any) -> AsyncSeclai:
    transport = httpx.MockTransport(handler)
    http_client = httpx.AsyncClient(
        base_url="https://example.invalid", transport=transport
    )
    client = AsyncSeclai(api_key="test", http_client=http_client, **options)
    client._owns_client = True
    return client


def _json_response(body: Any = None, status: int = 200) -> httpx.Response:
    if body is None:
        return httpx.Response(status_code=status)
    return httpx.Response(status_code=status, json=body)


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------


class TestAgents:
    def test_list_agents(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["page"] = req.url.params.get("page")
            return _json_response({"items": [], "total": 0})

        client = _sync_client(handler)
        result = client.list_agents(page=2, limit=10)
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents"
        assert seen["page"] == "2"
        assert result == {"items": [], "total": 0}

    def test_create_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response({"id": "a1", "name": "Test"})

        client = _sync_client(handler)
        result = client.create_agent({"name": "Test"})
        assert seen == {"method": "POST", "path": "/agents", "body": {"name": "Test"}}
        assert result["id"] == "a1"

    def test_get_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "a1"})

        client = _sync_client(handler)
        result = client.get_agent("a1")
        assert seen == {"method": "GET", "path": "/agents/a1"}
        assert result["id"] == "a1"

    def test_update_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response({"id": "a1", "name": "Updated"})

        client = _sync_client(handler)
        result = client.update_agent("a1", {"name": "Updated"})
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/a1"
        assert result["name"] == "Updated"

    def test_delete_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_agent("a1")
        assert seen == {"method": "DELETE", "path": "/agents/a1"}

    def test_preview_import_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {
                    "ok": True,
                    "agent_name": "n",
                    "description": None,
                    "step_count": 0,
                    "schedules": 0,
                    "alert_configs": 0,
                    "evaluation_criteria": 0,
                    "governance_policies": 0,
                }
            )

        client = _sync_client(handler)
        result = client.preview_import_agent(
            {"agent_definition": {"agent": {"name": "n"}}}
        )
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/preview-import"
        assert seen["body"] == {"agent_definition": {"agent": {"name": "n"}}}
        assert result["ok"] is True


# ---------------------------------------------------------------------------
# Agent Definitions
# ---------------------------------------------------------------------------


class TestAgentDefinitions:
    def test_get_agent_definition(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"steps": []})

        client = _sync_client(handler)
        result = client.get_agent_definition("a1")
        assert seen == {"method": "GET", "path": "/agents/a1/definition"}
        assert result == {"steps": []}

    def test_update_agent_definition(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response({"steps": [{"type": "llm"}]})

        client = _sync_client(handler)
        body = {
            "expected_change_id": "c1",
            "definition": {"steps": []},
            "auto_promote": False,
        }
        client.update_agent_definition("a1", body)
        assert seen["body"] == body
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/a1/definition"


# ---------------------------------------------------------------------------
# Agent Runs (additional)
# ---------------------------------------------------------------------------


class TestAgentRunsAdditional:
    def test_search_agent_runs(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response({"results": []})

        client = _sync_client(handler)
        client.search_agent_runs({"query": "test"})
        assert seen == {
            "method": "POST",
            "path": "/agents/runs/search",
            "body": {"query": "test"},
        }

    def test_cancel_agent_run(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"run_id": "r1", "status": "cancelled"})

        client = _sync_client(handler)
        client.cancel_agent_run("r1")
        # Cancellation is DELETE on the run resource. This asserted
        # POST /agents/runs/{id}/cancel, a path the API has never had, so it
        # confirmed a 404-ing method rather than catching it.
        assert seen == {"method": "DELETE", "path": "/agents/runs/r1"}


# ---------------------------------------------------------------------------
# Agent Input Uploads
# ---------------------------------------------------------------------------


class TestAgentInputUploads:
    def test_upload_agent_input(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            ct = req.headers.get("content-type", "")
            seen["has_multipart"] = "multipart/form-data" in ct
            return _json_response({"upload_id": "u1"})

        client = _sync_client(handler)
        result = client.upload_agent_input("a1", file=b"hello", file_name="test.txt")
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/a1/upload-input"
        assert seen["has_multipart"] is True
        assert result["upload_id"] == "u1"

    def test_get_agent_input_upload_status(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"upload_id": "u1", "status": "completed"})

        client = _sync_client(handler)
        client.get_agent_input_upload_status("a1", "u1")
        assert seen == {"method": "GET", "path": "/agents/a1/input-uploads/u1"}

    def test_get_agent_attachment_references(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"requires_uploads": False})

        client = _sync_client(handler)
        result = client.get_agent_attachment_references("a1")
        assert seen == {"method": "GET", "path": "/agents/a1/attachment-references"}
        assert result["requires_uploads"] is False

    def test_download_agent_run_attachment(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["download_name"] = req.url.params.get("download_name")
            return httpx.Response(status_code=200, content=b"file-bytes")

        client = _sync_client(handler)
        resp = client.download_agent_run_attachment(
            "r1", "att1", download_name="report.pdf"
        )
        assert seen == {
            "method": "GET",
            "path": "/v2/agent-runs/r1/attachments/att1",
            "download_name": "report.pdf",
        }
        resp.read()
        assert resp.content == b"file-bytes"
        resp.close()

    def test_download_agent_run_attachment_error_closes_stream(self) -> None:
        """On an error status the streaming response is closed before raising."""
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=404, content=b"not found")
            captured["resp"] = resp
            return resp

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            client.download_agent_run_attachment("r1", "missing")
        # Body was read so the error carries detail, and the stream is released.
        assert exc.value.status_code == 404
        assert captured["resp"].is_closed


# ---------------------------------------------------------------------------
# Agent AI Assistant
# ---------------------------------------------------------------------------


class TestAgentAIAssistant:
    def test_generate_agent_steps(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"steps": []})

        client = _sync_client(handler)
        client.generate_agent_steps("a1", {"user_input": "Build a chatbot"})
        assert seen == {
            "method": "POST",
            "path": "/agents/a1/ai-assistant/generate-steps",
        }

    def test_generate_step_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"config": {}})

        client = _sync_client(handler)
        client.generate_step_config("a1", {"step_type": "llm"})
        assert seen == {"method": "POST", "path": "/agents/a1/ai-assistant/step-config"}

    def test_get_agent_ai_conversation_history(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            seen["query"] = dict(req.url.params)
            return _json_response({"conversations": []})

        client = _sync_client(handler)
        client.get_agent_ai_conversation_history("a1", step_type="llm", limit=5)
        assert seen["path"] == "/agents/a1/ai-assistant/conversations"
        # The API marks step_type required; asserting only the path is what let
        # this method ship unable to send it.
        assert seen["query"] == {"step_type": "llm", "limit": "5"}

    def test_get_agent_ai_conversation_history_requires_step_type(self) -> None:
        client = _sync_client(lambda req: _json_response({"conversations": []}))
        with pytest.raises(ValueError, match="step_type is required"):
            client.get_agent_ai_conversation_history("a1")

    def test_mark_agent_ai_suggestion(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.mark_agent_ai_suggestion("a1", "c1", {"accepted": True})
        assert seen == {"method": "PATCH", "path": "/agents/a1/ai-assistant/c1"}


# ---------------------------------------------------------------------------
# Agent Evaluations
# ---------------------------------------------------------------------------


class TestAgentEvaluations:
    def test_list_evaluation_criteria(self) -> None:
        # Asserting only the path let the 2026-07 change through: the endpoint
        # started returning a paginated envelope instead of a bare list and this
        # test, which discarded the body, stayed green while callers broke.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            seen["query"] = dict(req.url.params)
            return _json_response(
                {
                    "data": [{"id": "ec1"}],
                    "pagination": {
                        "page": 2,
                        "limit": 25,
                        "total": 7,
                        "pages": 1,
                        "has_next": False,
                        "has_prev": True,
                    },
                }
            )

        client = _sync_client(handler)
        result = client.list_evaluation_criteria("a1", page=2, limit=25)
        assert seen["path"] == "/agents/a1/evaluation-criteria"
        assert seen["query"] == {"page": "2", "limit": "25"}
        assert result == [{"id": "ec1"}]

    def test_list_evaluation_criteria_accepts_a_bare_list(self) -> None:
        # The endpoint answered with a bare array before 2026-07 and that change
        # is not deployed yet, so both shapes are live. Decoding only one breaks
        # the client the day the other ships.
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response([{"id": "ec1"}])

        client = _sync_client(handler)
        assert client.list_evaluation_criteria("a1") == [{"id": "ec1"}]

    def test_list_evaluation_criteria_page_exposes_metadata(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response(
                {
                    "data": [{"id": "ec1"}],
                    "pagination": {
                        "page": 2,
                        "limit": 25,
                        "total": 7,
                        "pages": 1,
                        "has_next": False,
                        "has_prev": True,
                    },
                }
            )

        client = _sync_client(handler)
        page = client.list_evaluation_criteria_page("a1", page=2, limit=25)
        assert page["data"] == [{"id": "ec1"}]
        assert page["pagination"]["total"] == 7

    def test_create_evaluation_criteria(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "ec1"})

        client = _sync_client(handler)
        client.create_evaluation_criteria("a1", {"name": "accuracy"})
        assert seen == {"method": "POST", "path": "/agents/a1/evaluation-criteria"}

    def test_get_evaluation_criteria(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "ec1"})

        client = _sync_client(handler)
        client.get_evaluation_criteria("ec1")
        assert seen["path"] == "/agents/evaluation-criteria/ec1"

    def test_update_evaluation_criteria(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "ec1"})

        client = _sync_client(handler)
        client.update_evaluation_criteria("ec1", {"name": "updated"})
        assert seen == {"method": "PATCH", "path": "/agents/evaluation-criteria/ec1"}

    def test_delete_evaluation_criteria(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_evaluation_criteria("ec1")
        assert seen == {"method": "DELETE", "path": "/agents/evaluation-criteria/ec1"}

    def test_get_evaluation_criteria_summary(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"total": 5})

        client = _sync_client(handler)
        client.get_evaluation_criteria_summary("ec1")
        assert seen["path"] == "/agents/evaluation-criteria/ec1/summary"

    def test_list_evaluation_results(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"data": [], "total": 0, "page": 1, "limit": 50})

        client = _sync_client(handler)
        client.list_evaluation_results("ec1")
        assert seen["path"] == "/agents/evaluation-criteria/ec1/results"

    def test_create_evaluation_result(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "er1"})

        client = _sync_client(handler)
        client.create_evaluation_result("ec1", {"run_id": "r1", "score": 0.9})
        assert seen == {
            "method": "POST",
            "path": "/agents/evaluation-criteria/ec1/results",
        }

    def test_list_compatible_runs(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"data": [], "total": 0, "page": 1, "limit": 50})

        client = _sync_client(handler)
        client.list_compatible_runs("ec1")
        assert seen["path"] == "/agents/evaluation-criteria/ec1/compatible-runs"

    def test_test_draft_evaluation(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"score": 0.8})

        client = _sync_client(handler)
        client.test_draft_evaluation("a1", {"criteria": {}, "run_id": "r1"})
        assert seen == {
            "method": "POST",
            "path": "/agents/a1/evaluation-criteria/test-draft",
        }

    def test_list_agent_evaluation_results(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"data": [], "total": 0, "page": 1, "limit": 50})

        client = _sync_client(handler)
        client.list_agent_evaluation_results("a1")
        assert seen["path"] == "/agents/a1/evaluation-results"

    def test_list_run_evaluation_results(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            # A bare array: the legacy shape this endpoint actually returns. The
            # previous fixture used `{"items": []}`, a shape the API never sends,
            # and passed only because the unwrap helper failed open.
            return _json_response([{"id": "er1"}])

        client = _sync_client(handler)
        result = client.list_run_evaluation_results("a1", "r1")
        assert seen["path"] == "/agents/a1/runs/r1/evaluation-results"
        assert result == [{"id": "er1"}]

    def test_list_evaluation_runs(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"data": [], "total": 0, "page": 1, "limit": 50})

        client = _sync_client(handler)
        client.list_evaluation_runs("a1")
        assert seen["path"] == "/agents/a1/evaluation-runs"

    def test_get_non_manual_evaluation_summary(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            seen["agent_id"] = req.url.params.get("agent_id")
            return _json_response({"total": 0})

        client = _sync_client(handler)
        client.get_non_manual_evaluation_summary("a1")
        assert seen["path"] == "/agents/evaluation-results/non-manual-summary"
        assert seen["agent_id"] == "a1"


# ---------------------------------------------------------------------------
# Knowledge Bases
# ---------------------------------------------------------------------------


class TestKnowledgeBases:
    def test_list_knowledge_bases(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"knowledge_bases": [], "total": 0, "page": 1, "limit": 50}
            )

        client = _sync_client(handler)
        client.list_knowledge_bases()
        assert seen == {"method": "GET", "path": "/knowledge_bases"}

    def test_create_knowledge_base(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "kb1"})

        client = _sync_client(handler)
        client.create_knowledge_base({"name": "KB"})
        assert seen == {"method": "POST", "path": "/knowledge_bases"}

    def test_get_knowledge_base(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "kb1"})

        client = _sync_client(handler)
        client.get_knowledge_base("kb1")
        assert seen["path"] == "/knowledge_bases/kb1"

    def test_update_knowledge_base(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "kb1"})

        client = _sync_client(handler)
        client.update_knowledge_base("kb1", {"name": "Updated"})
        assert seen == {"method": "PUT", "path": "/knowledge_bases/kb1"}

    def test_delete_knowledge_base(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_knowledge_base("kb1")
        assert seen == {"method": "DELETE", "path": "/knowledge_bases/kb1"}


# ---------------------------------------------------------------------------
# Memory Banks
# ---------------------------------------------------------------------------


class TestMemoryBanks:
    def test_list_memory_banks(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response(
                {"memory_banks": [], "total": 0, "page": 1, "limit": 50}
            )

        client = _sync_client(handler)
        client.list_memory_banks()
        assert seen["path"] == "/memory_banks"

    def test_create_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "mb1"})

        client = _sync_client(handler)
        client.create_memory_bank({"name": "MB", "type": "conversation"})
        assert seen == {"method": "POST", "path": "/memory_banks"}

    def test_get_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "mb1"})

        client = _sync_client(handler)
        client.get_memory_bank("mb1")
        assert seen["path"] == "/memory_banks/mb1"

    def test_update_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "mb1"})

        client = _sync_client(handler)
        client.update_memory_bank("mb1", {"name": "Updated"})
        assert seen == {"method": "PUT", "path": "/memory_banks/mb1"}

    def test_delete_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_memory_bank("mb1")
        assert seen == {"method": "DELETE", "path": "/memory_banks/mb1"}

    def test_get_agents_using_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response([])

        client = _sync_client(handler)
        client.get_agents_using_memory_bank("mb1")
        assert seen["path"] == "/memory_banks/mb1/agents"

    def test_get_memory_bank_stats(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"entries": 0})

        client = _sync_client(handler)
        client.get_memory_bank_stats("mb1")
        assert seen["path"] == "/memory_banks/mb1/stats"

    def test_compact_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.compact_memory_bank("mb1")
        assert seen == {"method": "POST", "path": "/memory_banks/mb1/compact"}

    def test_delete_memory_bank_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_memory_bank_source("mb1")
        assert seen == {"method": "DELETE", "path": "/memory_banks/mb1/source"}

    def test_test_memory_bank_compaction(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"result": "ok"})

        client = _sync_client(handler)
        client.test_memory_bank_compaction("mb1", {"entries": []})
        assert seen == {"method": "POST", "path": "/memory_banks/mb1/test-compaction"}

    def test_test_compaction_prompt_standalone(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"result": "ok"})

        client = _sync_client(handler)
        client.test_compaction_prompt_standalone({"prompt": "test"})
        assert seen == {"method": "POST", "path": "/memory_banks/test-compaction"}

    def test_list_memory_bank_templates(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response([])

        client = _sync_client(handler)
        client.list_memory_bank_templates()
        assert seen["path"] == "/memory_banks/templates"

    def test_generate_memory_bank_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"config": {}})

        client = _sync_client(handler)
        client.generate_memory_bank_config({"user_input": "Create a bank"})
        assert seen == {"method": "POST", "path": "/memory_banks/ai-assistant"}


# ---------------------------------------------------------------------------
# Sources (additional)
# ---------------------------------------------------------------------------


class TestSourcesAdditional:
    def test_create_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "s1"})

        client = _sync_client(handler)
        client.create_source({"name": "S1"})
        assert seen == {"method": "POST", "path": "/sources"}

    def test_get_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "s1"})

        client = _sync_client(handler)
        client.get_source("s1")
        assert seen["path"] == "/sources/s1"

    def test_update_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "s1"})

        client = _sync_client(handler)
        client.update_source("s1", {"name": "Updated"})
        assert seen == {"method": "PUT", "path": "/sources/s1"}

    def test_delete_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_source("s1")
        assert seen == {"method": "DELETE", "path": "/sources/s1"}

    def test_upload_inline_text_to_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "c1"})

        client = _sync_client(handler)
        client.upload_inline_text_to_source("sc1", {"title": "T", "content": "C"})
        assert seen == {"method": "POST", "path": "/sources/sc1"}


# ---------------------------------------------------------------------------
# Source Exports
# ---------------------------------------------------------------------------


class TestSourceExports:
    def test_list_source_exports(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"items": []})

        client = _sync_client(handler)
        client.list_source_exports("s1")
        assert seen["path"] == "/sources/s1/exports"

    def test_create_source_export(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "e1"})

        client = _sync_client(handler)
        client.create_source_export("s1", {"format": "json"})
        assert seen == {"method": "POST", "path": "/sources/s1/exports"}

    def test_get_source_export(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "e1"})

        client = _sync_client(handler)
        client.get_source_export("s1", "e1")
        assert seen["path"] == "/sources/s1/exports/e1"

    def test_cancel_source_export(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "e1", "status": "cancelled"})

        client = _sync_client(handler)
        client.cancel_source_export("s1", "e1")
        assert seen == {"method": "POST", "path": "/sources/s1/exports/e1/cancel"}

    def test_delete_source_export(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_source_export("s1", "e1")
        assert seen == {"method": "DELETE", "path": "/sources/s1/exports/e1"}

    def test_download_source_export(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=200, content=b"csv-data")

        client = _sync_client(handler)
        resp = client.download_source_export("s1", "e1")
        assert seen == {"method": "GET", "path": "/sources/s1/exports/e1/download"}
        resp.read()
        assert resp.content == b"csv-data"
        resp.close()

    def test_estimate_source_export(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"estimated_bytes": 1024})

        client = _sync_client(handler)
        client.estimate_source_export("s1", {"format": "json"})
        assert seen == {"method": "POST", "path": "/sources/s1/exports/estimate"}


# ---------------------------------------------------------------------------
# Source Embedding Migrations
# ---------------------------------------------------------------------------


class TestSourceEmbeddingMigrations:
    def test_get_source_embedding_migration(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"status": "idle"})

        client = _sync_client(handler)
        client.get_source_embedding_migration("s1")
        assert seen["path"] == "/sources/s1/embedding-migration"

    def test_start_source_embedding_migration(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"status": "in_progress"})

        client = _sync_client(handler)
        client.start_source_embedding_migration("s1", {"target_model": "v2"})
        assert seen == {"method": "POST", "path": "/sources/s1/embedding-migration"}

    def test_cancel_source_embedding_migration(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"status": "cancelled"})

        client = _sync_client(handler)
        client.cancel_source_embedding_migration("s1")
        assert seen == {
            "method": "POST",
            "path": "/sources/s1/embedding-migration/cancel",
        }


# ---------------------------------------------------------------------------
# Content (additional)
# ---------------------------------------------------------------------------


class TestContentAdditional:
    def test_replace_content_with_inline_text(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "cv1"})

        client = _sync_client(handler)
        client.replace_content_with_inline_text("cv1", {"title": "T", "content": "C"})
        assert seen == {"method": "PUT", "path": "/contents/cv1"}


# ---------------------------------------------------------------------------
# Solutions
# ---------------------------------------------------------------------------


class TestSolutions:
    def test_list_solutions(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"items": []})

        client = _sync_client(handler)
        client.list_solutions()
        assert seen["path"] == "/solutions"

    def test_create_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.create_solution({"name": "Sol"})
        assert seen == {"method": "POST", "path": "/solutions"}

    def test_get_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.get_solution("sol1")
        assert seen["path"] == "/solutions/sol1"

    def test_update_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.update_solution("sol1", {"name": "Updated"})
        assert seen == {"method": "PATCH", "path": "/solutions/sol1"}

    def test_delete_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_solution("sol1")
        assert seen == {"method": "DELETE", "path": "/solutions/sol1"}

    def test_link_agents_to_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.link_agents_to_solution("sol1", {"agent_ids": ["a1"]})
        assert seen == {"method": "POST", "path": "/solutions/sol1/agents"}

    def test_unlink_agents_from_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.unlink_agents_from_solution("sol1", {"agent_ids": ["a1"]})
        assert seen == {"method": "DELETE", "path": "/solutions/sol1/agents"}

    def test_link_knowledge_bases_to_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.link_knowledge_bases_to_solution("sol1", {"kb_ids": ["kb1"]})
        assert seen == {"method": "POST", "path": "/solutions/sol1/knowledge-bases"}

    def test_unlink_knowledge_bases_from_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.unlink_knowledge_bases_from_solution("sol1", {"kb_ids": ["kb1"]})
        assert seen == {"method": "DELETE", "path": "/solutions/sol1/knowledge-bases"}

    def test_link_source_connections_to_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _sync_client(handler)
        client.link_source_connections_to_solution("sol1", {"sc_ids": ["sc1"]})
        assert seen == {"method": "POST", "path": "/solutions/sol1/source-connections"}

    def test_generate_solution_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _sync_client(handler)
        client.generate_solution_ai_plan("sol1", {"user_input": "Build it"})
        assert seen == {
            "method": "POST",
            "path": "/solutions/sol1/ai-assistant/generate",
        }

    def test_accept_solution_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"result": "applied"})

        client = _sync_client(handler)
        client.accept_solution_ai_plan("sol1", "c1", {})
        assert seen == {
            "method": "POST",
            "path": "/solutions/sol1/ai-assistant/c1/accept",
        }

    def test_decline_solution_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.decline_solution_ai_plan("sol1", "c1")
        assert seen == {
            "method": "POST",
            "path": "/solutions/sol1/ai-assistant/c1/decline",
        }


# ---------------------------------------------------------------------------
# Governance AI
# ---------------------------------------------------------------------------


class TestGovernanceAI:
    def test_generate_governance_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _sync_client(handler)
        client.generate_governance_ai_plan({"user_input": "Create a policy"})
        assert seen == {"method": "POST", "path": "/governance/ai-assistant"}

    def test_list_governance_ai_conversations(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response([])

        client = _sync_client(handler)
        client.list_governance_ai_conversations()
        assert seen["path"] == "/governance/ai-assistant/conversations"

    def test_accept_governance_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"result": "applied"})

        client = _sync_client(handler)
        client.accept_governance_ai_plan("c1")
        assert seen == {"method": "POST", "path": "/governance/ai-assistant/c1/accept"}

    def test_decline_governance_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.decline_governance_ai_plan("c1")
        assert seen == {"method": "POST", "path": "/governance/ai-assistant/c1/decline"}


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------


class TestAlerts:
    def test_list_alerts(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"items": []})

        client = _sync_client(handler)
        client.list_alerts()
        assert seen["path"] == "/alerts"

    def test_get_alert(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "al1"})

        client = _sync_client(handler)
        client.get_alert("al1")
        assert seen["path"] == "/alerts/al1"

    def test_change_alert_status(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "al1"})

        client = _sync_client(handler)
        client.change_alert_status("al1", {"status": "resolved"})
        assert seen == {"method": "POST", "path": "/alerts/al1/status"}

    def test_add_alert_comment(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "co1"})

        client = _sync_client(handler)
        client.add_alert_comment("al1", {"text": "Looking into it"})
        assert seen == {"method": "POST", "path": "/alerts/al1/comments"}

    def test_subscribe_to_alert(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"ok": True})

        client = _sync_client(handler)
        client.subscribe_to_alert("al1")
        assert seen == {"method": "POST", "path": "/alerts/al1/subscribe"}

    def test_unsubscribe_from_alert(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"ok": True})

        client = _sync_client(handler)
        client.unsubscribe_from_alert("al1")
        assert seen == {"method": "POST", "path": "/alerts/al1/unsubscribe"}


# ---------------------------------------------------------------------------
# Alert Configs
# ---------------------------------------------------------------------------


class TestAlertConfigs:
    def test_list_alert_configs(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"configs": [], "total": 0})

        client = _sync_client(handler)
        client.list_alert_configs()
        assert seen["path"] == "/alerts/configs"

    def test_create_alert_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "ac1"})

        client = _sync_client(handler)
        client.create_alert_config({"name": "Config"})
        assert seen == {"method": "POST", "path": "/alerts/configs"}

    def test_get_alert_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"id": "ac1"})

        client = _sync_client(handler)
        client.get_alert_config("ac1")
        assert seen["path"] == "/alerts/configs/ac1"

    def test_update_alert_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "ac1"})

        client = _sync_client(handler)
        client.update_alert_config("ac1", {"name": "Updated"})
        assert seen == {"method": "PATCH", "path": "/alerts/configs/ac1"}

    def test_delete_alert_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_alert_config("ac1")
        assert seen == {"method": "DELETE", "path": "/alerts/configs/ac1"}


# ---------------------------------------------------------------------------
# Alert Preferences
# ---------------------------------------------------------------------------


class TestAlertPreferences:
    def test_list_organization_alert_preferences(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"preferences": []})

        client = _sync_client(handler)
        client.list_organization_alert_preferences()
        assert seen["path"] == "/alerts/organization-preferences/list"

    def test_update_organization_alert_preference(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"ok": True})

        client = _sync_client(handler)
        client.update_organization_alert_preference(
            "org1", "anomaly", {"enabled": True}
        )
        assert seen == {
            "method": "PATCH",
            "path": "/alerts/organization-preferences/org1/anomaly",
        }


# ---------------------------------------------------------------------------
# Model Alerts
# ---------------------------------------------------------------------------


class TestModelAlerts:
    def test_list_model_alerts(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"alerts": [], "total": 0})

        client = _sync_client(handler)
        client.list_model_alerts()
        assert seen["path"] == "/models/alerts"

    def test_mark_all_model_alerts_read(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.mark_all_model_alerts_read()
        assert seen == {"method": "POST", "path": "/models/alerts/mark-all-read"}

    def test_get_unread_model_alert_count(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"count": 3})

        client = _sync_client(handler)
        client.get_unread_model_alert_count()
        assert seen["path"] == "/models/alerts/unread-count"

    def test_mark_model_alert_read(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.mark_model_alert_read("ma1")
        assert seen == {"method": "PATCH", "path": "/models/alerts/ma1/read"}


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class TestModels:
    def test_get_model_recommendations(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"models": []})

        client = _sync_client(handler)
        client.get_model_recommendations("m1")
        assert seen["path"] == "/models/m1/recommendations"

    def test_delete_experiment(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.delete_experiment("exp1")
        assert seen == {
            "method": "DELETE",
            "path": "/models/playground/experiments/exp1",
        }


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


class TestSearch:
    def test_search(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            seen["q"] = req.url.params.get("q")
            seen["query"] = req.url.params.get("query")
            return _json_response({"results": []})

        client = _sync_client(handler)
        client.search(query="hello")
        assert seen["path"] == "/search"
        # The spec names this parameter `q` and marks it required; sending
        # `query` instead produced a 422 on every call.
        assert seen["q"] == "hello"
        assert seen["query"] is None


# ---------------------------------------------------------------------------
# High-level: run_streaming_agent (new generator)
# ---------------------------------------------------------------------------


class TestRunStreamingAgent:
    def test_run_streaming_agent_generator(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            assert req.url.path == "/agents/a1/runs/stream"
            init_data = json.dumps({"run_id": "r1", "status": "processing"})
            done_data = json.dumps(
                {"run_id": "r1", "status": "completed", "output": "ok"}
            )
            content = (
                f"event: init\ndata: {init_data}\n\n"
                f"event: done\ndata: {done_data}\n\n"
            ).encode()
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/event-stream"},
                content=content,
            )

        client = _sync_client(handler)
        from seclai import AgentRunStreamRequest

        events = list(
            client.run_streaming_agent(
                "a1", AgentRunStreamRequest(input="hi", metadata={})
            )
        )
        assert len(events) == 2
        assert events[0][0] == "init"
        assert events[1][0] == "done"
        assert events[1][1]["output"] == "ok"


# ---------------------------------------------------------------------------
# Async counterparts (spot-check a few resource areas)
# ---------------------------------------------------------------------------


class TestAsyncMethods:
    @pytest.mark.asyncio
    async def test_async_list_agents(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"items": []})

        client = _async_client(handler)
        result = await client.list_agents()
        assert seen == {"method": "GET", "path": "/agents"}
        assert result == {"items": []}

    @pytest.mark.asyncio
    async def test_async_create_agent(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "a1"})

        client = _async_client(handler)
        result = await client.create_agent({"name": "Test"})
        assert seen == {"method": "POST", "path": "/agents"}
        assert result["id"] == "a1"

    @pytest.mark.asyncio
    async def test_async_preview_import_agent(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response({"ok": True})

        client = _async_client(handler)
        await client.preview_import_agent(
            {"agent_definition": {"agent": {"name": "n"}}}
        )
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/preview-import"
        assert seen["body"] == {"agent_definition": {"agent": {"name": "n"}}}

    @pytest.mark.asyncio
    async def test_async_delete_agent(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _async_client(handler)
        await client.delete_agent("a1")
        assert seen == {"method": "DELETE", "path": "/agents/a1"}

    @pytest.mark.asyncio
    async def test_async_list_knowledge_bases(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response(
                {"knowledge_bases": [], "total": 0, "page": 1, "limit": 50}
            )

        client = _async_client(handler)
        await client.list_knowledge_bases()
        assert seen["path"] == "/knowledge_bases"

    @pytest.mark.asyncio
    async def test_async_create_solution(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "sol1"})

        client = _async_client(handler)
        await client.create_solution({"name": "Sol"})
        assert seen == {"method": "POST", "path": "/solutions"}

    @pytest.mark.asyncio
    async def test_async_list_alerts(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"items": []})

        client = _async_client(handler)
        await client.list_alerts()
        assert seen["path"] == "/alerts"

    @pytest.mark.asyncio
    async def test_async_search(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            seen["q"] = req.url.params.get("q")
            seen["query"] = req.url.params.get("query")
            return _json_response({"results": []})

        client = _async_client(handler)
        await client.search(query="test")
        assert seen["path"] == "/search"
        assert seen["q"] == "test"
        assert seen["query"] is None

    @pytest.mark.asyncio
    async def test_async_create_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "mb1"})

        client = _async_client(handler)
        await client.create_memory_bank({"name": "MB", "type": "general"})
        assert seen == {"method": "POST", "path": "/memory_banks"}

    @pytest.mark.asyncio
    async def test_async_generate_governance_ai_plan(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _async_client(handler)
        await client.generate_governance_ai_plan({"user_input": "Create policy"})
        assert seen == {"method": "POST", "path": "/governance/ai-assistant"}

    @pytest.mark.asyncio
    async def test_async_cancel_agent_run(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"status": "cancelled"})

        client = _async_client(handler)
        await client.cancel_agent_run("r1")
        assert seen == {"method": "DELETE", "path": "/agents/runs/r1"}

    @pytest.mark.asyncio
    async def test_async_get_agent_attachment_references(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"requires_uploads": True})

        client = _async_client(handler)
        result = await client.get_agent_attachment_references("a1")
        assert seen == {"method": "GET", "path": "/agents/a1/attachment-references"}
        assert result["requires_uploads"] is True

    @pytest.mark.asyncio
    async def test_async_download_agent_run_attachment(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=200, content=b"file-bytes")

        client = _async_client(handler)
        resp = await client.download_agent_run_attachment("r1", "att1")
        assert seen == {
            "method": "GET",
            "path": "/v2/agent-runs/r1/attachments/att1",
        }
        await resp.aread()
        assert resp.content == b"file-bytes"
        await resp.aclose()

    @pytest.mark.asyncio
    async def test_async_delete_experiment(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _async_client(handler)
        await client.delete_experiment("exp1")
        assert seen == {
            "method": "DELETE",
            "path": "/models/playground/experiments/exp1",
        }

    @pytest.mark.asyncio
    async def test_async_run_streaming_agent(self) -> None:
        async def handler(req: httpx.Request) -> httpx.Response:
            init_data = json.dumps({"run_id": "r1", "status": "processing"})
            done_data = json.dumps({"run_id": "r1", "status": "completed"})
            content = (
                f"event: init\ndata: {init_data}\n\n"
                f"event: done\ndata: {done_data}\n\n"
            ).encode()
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/event-stream"},
                content=content,
            )

        client = _async_client(handler)
        from seclai import AgentRunStreamRequest

        events = [
            ev
            async for ev in client.run_streaming_agent(
                "a1", AgentRunStreamRequest(input="hi", metadata={})
            )
        ]
        assert len(events) == 2
        assert events[0][0] == "init"
        assert events[1][0] == "done"

    @pytest.mark.asyncio
    async def test_async_download_source_export(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["has_api_key"] = "x-api-key" in req.headers
            return httpx.Response(status_code=200, content=b"csv-data")

        client = _async_client(handler)
        resp = await client.download_source_export("s1", "e1")
        assert seen == {
            "method": "GET",
            "path": "/sources/s1/exports/e1/download",
            "has_api_key": True,
        }
        await resp.aread()
        assert resp.content == b"csv-data"
        await resp.aclose()


# ---------------------------------------------------------------------------
# Top-level AI Assistant
# ---------------------------------------------------------------------------


class TestTopLevelAIAssistant:
    def test_submit_ai_feedback(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"ok": True})

        client = _sync_client(handler)
        client.submit_ai_feedback({"rating": 5, "comment": "Great!"})
        assert seen == {"method": "POST", "path": "/ai-assistant/feedback"}

    def test_ai_assistant_knowledge_base(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _sync_client(handler)
        client.ai_assistant_knowledge_base({"user_input": "Create a KB"})
        assert seen == {"method": "POST", "path": "/ai-assistant/knowledge-base"}

    def test_ai_assistant_source(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _sync_client(handler)
        client.ai_assistant_source({"user_input": "Create a source"})
        assert seen == {"method": "POST", "path": "/ai-assistant/source"}

    def test_ai_assistant_solution(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _sync_client(handler)
        client.ai_assistant_solution({"user_input": "Create a solution"})
        assert seen == {"method": "POST", "path": "/ai-assistant/solution"}

    def test_ai_assistant_memory_bank(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _sync_client(handler)
        client.ai_assistant_memory_bank({"user_input": "Create a bank"})
        assert seen == {"method": "POST", "path": "/ai-assistant/memory-bank"}

    def test_get_ai_assistant_memory_bank_history(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"conversations": []})

        client = _sync_client(handler)
        client.get_ai_assistant_memory_bank_history()
        assert seen["path"] == "/ai-assistant/memory-bank/last-conversation"

    def test_accept_ai_assistant_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"result": "applied"})

        client = _sync_client(handler)
        client.accept_ai_assistant_plan("c1", {"accepted": True})
        assert seen == {"method": "POST", "path": "/ai-assistant/c1/accept"}

    def test_decline_ai_assistant_plan(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        client.decline_ai_assistant_plan("c1")
        assert seen == {"method": "POST", "path": "/ai-assistant/c1/decline"}

    def test_accept_ai_memory_bank_suggestion(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"ok": True})

        client = _sync_client(handler)
        client.accept_ai_memory_bank_suggestion("c1", {"accepted": True})
        assert seen == {"method": "PATCH", "path": "/ai-assistant/memory-bank/c1"}


# ---------------------------------------------------------------------------
# Top-level AI Assistant (async)
# ---------------------------------------------------------------------------


class TestAsyncTopLevelAIAssistant:
    @pytest.mark.asyncio
    async def test_async_submit_ai_feedback(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"ok": True})

        client = _async_client(handler)
        await client.submit_ai_feedback({"rating": 5})
        assert seen == {"method": "POST", "path": "/ai-assistant/feedback"}

    @pytest.mark.asyncio
    async def test_async_ai_assistant_knowledge_base(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            return _json_response({"plan": {}})

        client = _async_client(handler)
        await client.ai_assistant_knowledge_base({"user_input": "Create"})
        assert seen["path"] == "/ai-assistant/knowledge-base"

    @pytest.mark.asyncio
    async def test_async_accept_ai_assistant_plan(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"result": "applied"})

        client = _async_client(handler)
        await client.accept_ai_assistant_plan("c1", {"accepted": True})
        assert seen == {"method": "POST", "path": "/ai-assistant/c1/accept"}

    @pytest.mark.asyncio
    async def test_async_decline_ai_assistant_plan(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=204)

        client = _async_client(handler)
        await client.decline_ai_assistant_plan("c1")
        assert seen == {"method": "POST", "path": "/ai-assistant/c1/decline"}


# ---------------------------------------------------------------------------
# Pagination helper
# ---------------------------------------------------------------------------


class TestPagination:
    def test_paginate_single_page(self) -> None:
        call_count = 0

        def handler(req: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            # Return fewer items than limit → single page
            return _json_response({"data": [{"id": "1"}, {"id": "2"}]})

        client = _sync_client(handler)
        items = list(client.paginate("GET", "/agents", limit=50))
        assert len(items) == 2
        assert items[0]["id"] == "1"
        assert call_count == 1

    def test_paginate_multiple_pages(self) -> None:
        call_count = 0

        def handler(req: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            page = int(req.url.params.get("page", "1"))
            if page == 1:
                return _json_response({"data": [{"id": "1"}, {"id": "2"}]})
            elif page == 2:
                return _json_response({"data": [{"id": "3"}]})
            return _json_response({"data": []})

        client = _sync_client(handler)
        items = list(client.paginate("GET", "/agents", limit=2))
        assert len(items) == 3
        assert [i["id"] for i in items] == ["1", "2", "3"]
        assert call_count == 2

    def test_paginate_empty_first_page(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response({"data": []})

        client = _sync_client(handler)
        items = list(client.paginate("GET", "/agents"))
        assert items == []

    def test_paginate_custom_items_key(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response({"items": [{"id": "1"}]})

        client = _sync_client(handler)
        items = list(client.paginate("GET", "/alerts", items_key="items"))
        assert len(items) == 1

    @pytest.mark.asyncio
    async def test_async_paginate_single_page(self) -> None:
        async def handler(req: httpx.Request) -> httpx.Response:
            return _json_response({"data": [{"id": "1"}, {"id": "2"}]})

        client = _async_client(handler)
        items = [item async for item in client.paginate("GET", "/agents", limit=50)]
        assert len(items) == 2

    @pytest.mark.asyncio
    async def test_async_paginate_multiple_pages(self) -> None:
        async def handler(req: httpx.Request) -> httpx.Response:
            page = int(req.url.params.get("page", "1"))
            if page == 1:
                return _json_response({"data": [{"id": "1"}, {"id": "2"}]})
            return _json_response({"data": [{"id": "3"}]})

        client = _async_client(handler)
        items = [item async for item in client.paginate("GET", "/agents", limit=2)]
        assert len(items) == 3


# ---------------------------------------------------------------------------
# Error edge cases
# ---------------------------------------------------------------------------


class TestErrorEdgeCases:
    def test_non_json_error_response(self) -> None:
        """Non-JSON 500 response should still raise SeclaiAPIStatusError."""
        from seclai import SeclaiAPIStatusError

        def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(status_code=500, text="Internal Server Error")

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            client.list_agents()
        assert exc.value.status_code == 500

    def test_empty_204_returns_none(self) -> None:
        """A 204 No Content should return None from request()."""

        def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(status_code=204)

        client = _sync_client(handler)
        result = client.request("DELETE", "/agents/a1")
        assert result is None

    def test_text_response_returned_as_string(self) -> None:
        """Non-JSON 200 should return text content."""

        def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/plain"},
                content=b"hello text",
            )

        client = _sync_client(handler)
        result = client.request("GET", "/some/text")
        assert result == "hello text"

    def test_strip_none_removes_none_values(self) -> None:
        """_strip_none should remove None values but keep others."""
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["params"] = dict(req.url.params)
            return _json_response({"items": []})

        # Uses `status`, which the endpoint declares. This previously asserted
        # that `severity` reached the wire — a parameter GET /alerts has never
        # accepted — so the test confirmed the defect instead of catching it.
        client = _sync_client(handler)
        client.list_alerts(status=None)
        assert "status" not in seen["params"]

        client.list_alerts(status="triggered")
        assert seen["params"]["status"] == "triggered"

    def test_request_passes_custom_headers(self) -> None:
        """Per-request headers should be merged."""
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["x-custom"] = req.headers.get("x-custom")
            return _json_response({"ok": True})

        client = _sync_client(handler)
        client.request("GET", "/ping", headers={"x-custom": "val"})
        assert seen["x-custom"] == "val"

    @pytest.mark.asyncio
    async def test_async_non_json_error(self) -> None:
        from seclai import SeclaiAPIStatusError

        async def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(status_code=502, text="Bad Gateway")

        client = _async_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            await client.list_agents()
        assert exc.value.status_code == 502


# ---------------------------------------------------------------------------
# New in this sync: identity, agent pause, email governance, email domains,
# generation tiers, docs search
# ---------------------------------------------------------------------------


class TestIdentity:
    """Identity."""

    def test_get_me(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"account_id": "acct_1", "organizations": []}, status=200
            )

        client = _sync_client(handler)
        result = client.get_me()
        assert seen["method"] == "GET"
        assert seen["path"] == "/me"
        assert result == {"account_id": "acct_1", "organizations": []}

    @pytest.mark.asyncio
    async def test_async_get_me(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"account_id": "acct_1", "organizations": []}, status=200
            )

        client = _async_client(handler)
        result = await client.get_me()
        assert seen["method"] == "GET"
        assert seen["path"] == "/me"
        assert result == {"account_id": "acct_1", "organizations": []}


class TestAgentEnableDisable:
    """Agents — enable / disable."""

    def test_disable_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "a1", "disabled": True}, status=200)

        client = _sync_client(handler)
        result = client.disable_agent("a1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/a1/disable"
        assert result == {"id": "a1", "disabled": True}

    def test_enable_agent(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "a1", "disabled": False}, status=200)

        client = _sync_client(handler)
        result = client.enable_agent("a1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/a1/enable"
        assert result == {"id": "a1", "disabled": False}

    def test_get_agent_callers(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                [{"id": "a2", "name": "Caller", "disabled": False}], status=200
            )

        client = _sync_client(handler)
        result = client.get_agent_callers("a1")
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/a1/callers"
        assert result == [{"id": "a2", "name": "Caller", "disabled": False}]

    @pytest.mark.asyncio
    async def test_async_disable_agent(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "a1", "disabled": True}, status=200)

        client = _async_client(handler)
        result = await client.disable_agent("a1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/a1/disable"
        assert result == {"id": "a1", "disabled": True}

    @pytest.mark.asyncio
    async def test_async_enable_agent(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "a1", "disabled": False}, status=200)

        client = _async_client(handler)
        result = await client.enable_agent("a1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/a1/enable"
        assert result == {"id": "a1", "disabled": False}

    @pytest.mark.asyncio
    async def test_async_get_agent_callers(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                [{"id": "a2", "name": "Caller", "disabled": False}], status=200
            )

        client = _async_client(handler)
        result = await client.get_agent_callers("a1")
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/a1/callers"
        assert result == [{"id": "a2", "name": "Caller", "disabled": False}]


class TestAgentEmailTriggers:
    """Agent email triggers."""

    def test_set_email_trigger_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {
                    "trigger_id": "t1",
                    "agent_id": "a1",
                    "email_addresses": ["support.acct@agent.seclai.com"],
                },
                status=200,
            )

        client = _sync_client(handler)
        result = client.set_email_trigger_config("a1", "t1", {"alias": "support"})
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/a1/triggers/t1/email-config"
        assert seen["body"] == {"alias": "support"}
        assert result == {
            "trigger_id": "t1",
            "agent_id": "a1",
            "email_addresses": ["support.acct@agent.seclai.com"],
        }

    @pytest.mark.asyncio
    async def test_async_set_email_trigger_config(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {
                    "trigger_id": "t1",
                    "agent_id": "a1",
                    "email_addresses": ["support.acct@agent.seclai.com"],
                },
                status=200,
            )

        client = _async_client(handler)
        result = await client.set_email_trigger_config("a1", "t1", {"alias": "support"})
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/a1/triggers/t1/email-config"
        assert seen["body"] == {"alias": "support"}
        assert result == {
            "trigger_id": "t1",
            "agent_id": "a1",
            "email_addresses": ["support.acct@agent.seclai.com"],
        }


class TestAgentEmailGovernance:
    """Agent email governance."""

    def test_list_agent_email_optouts(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"items": [], "total": 0}, status=200)

        client = _sync_client(handler)
        result = client.list_agent_email_optouts(agent_id="a1", limit=25, offset=50)
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/agent-email-optouts"
        assert seen["params"] == {"agent_id": "a1", "limit": "25", "offset": "50"}
        assert result == {"items": [], "total": 0}

    def test_list_agent_email_optouts_omits_unset(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"items": [], "total": 0}, status=200)

        client = _sync_client(handler)
        result = client.list_agent_email_optouts()
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/agent-email-optouts"
        assert seen["params"] == {}
        assert result == {"items": [], "total": 0}

    def test_remove_agent_email_optout(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(None, status=204)

        client = _sync_client(handler)
        client.remove_agent_email_optout("oo1")
        assert seen["method"] == "DELETE"
        assert seen["path"] == "/agents/agent-email-optouts/oo1"

    def test_list_blocked_email_senders(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response(
                {"items": [], "total": 0, "auto_block_mode": "disabled"}, status=200
            )

        client = _sync_client(handler)
        result = client.list_blocked_email_senders(limit=10)
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/blocked-email-senders"
        assert seen["params"] == {"limit": "10"}
        assert result == {"items": [], "total": 0, "auto_block_mode": "disabled"}

    def test_block_email_sender(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {
                    "id": "b1",
                    "sender_email": "spam@example.com",
                    "match_type": "domain",
                },
                status=201,
            )

        client = _sync_client(handler)
        result = client.block_email_sender(
            {"sender_email": "spam@example.com", "match_type": "domain"}
        )
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/blocked-email-senders"
        assert seen["body"]["match_type"] == "domain"
        assert result == {
            "id": "b1",
            "sender_email": "spam@example.com",
            "match_type": "domain",
        }

    def test_unblock_email_sender(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(None, status=204)

        client = _sync_client(handler)
        client.unblock_email_sender("b1")
        assert seen["method"] == "DELETE"
        assert seen["path"] == "/agents/blocked-email-senders/b1"

    def test_set_auto_block_mode(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {"items": [], "total": 0, "auto_block_mode": "input_and_output"},
                status=200,
            )

        client = _sync_client(handler)
        result = client.set_auto_block_mode({"mode": "input_and_output"})
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/blocked-email-senders/mode"
        assert seen["body"] == {"mode": "input_and_output"}
        assert result == {
            "items": [],
            "total": 0,
            "auto_block_mode": "input_and_output",
        }

    def test_list_inbound_email_rejections(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response(
                [{"id": "r1", "reason": "unauthorized_sender"}], status=200
            )

        client = _sync_client(handler)
        result = client.list_inbound_email_rejections(agent_id="a1", limit=5)
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/inbound-email-rejections"
        assert seen["params"] == {"agent_id": "a1", "limit": "5"}
        assert result == [{"id": "r1", "reason": "unauthorized_sender"}]

    def test_get_inbound_email_status(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"paused": True, "queued_backlog": 42}, status=200)

        client = _sync_client(handler)
        result = client.get_inbound_email_status()
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/inbound-email-status"
        assert result == {"paused": True, "queued_backlog": 42}

    def test_cancel_queued_email_runs(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"cancelled": 7}, status=200)

        client = _sync_client(handler)
        result = client.cancel_queued_email_runs()
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/inbound-email-status/cancel-queued"
        assert result == {"cancelled": 7}

    def test_resume_inbound_email(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"resumed": True}, status=200)

        client = _sync_client(handler)
        result = client.resume_inbound_email()
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/inbound-email-status/resume"
        assert result == {"resumed": True}

    @pytest.mark.asyncio
    async def test_async_list_agent_email_optouts(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"items": [], "total": 0}, status=200)

        client = _async_client(handler)
        result = await client.list_agent_email_optouts(
            agent_id="a1", limit=25, offset=50
        )
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/agent-email-optouts"
        assert seen["params"] == {"agent_id": "a1", "limit": "25", "offset": "50"}
        assert result == {"items": [], "total": 0}

    @pytest.mark.asyncio
    async def test_async_list_agent_email_optouts_omits_unset(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"items": [], "total": 0}, status=200)

        client = _async_client(handler)
        result = await client.list_agent_email_optouts()
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/agent-email-optouts"
        assert seen["params"] == {}
        assert result == {"items": [], "total": 0}

    @pytest.mark.asyncio
    async def test_async_remove_agent_email_optout(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(None, status=204)

        client = _async_client(handler)
        await client.remove_agent_email_optout("oo1")
        assert seen["method"] == "DELETE"
        assert seen["path"] == "/agents/agent-email-optouts/oo1"

    @pytest.mark.asyncio
    async def test_async_list_blocked_email_senders(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response(
                {"items": [], "total": 0, "auto_block_mode": "disabled"}, status=200
            )

        client = _async_client(handler)
        result = await client.list_blocked_email_senders(limit=10)
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/blocked-email-senders"
        assert seen["params"] == {"limit": "10"}
        assert result == {"items": [], "total": 0, "auto_block_mode": "disabled"}

    @pytest.mark.asyncio
    async def test_async_block_email_sender(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {
                    "id": "b1",
                    "sender_email": "spam@example.com",
                    "match_type": "domain",
                },
                status=201,
            )

        client = _async_client(handler)
        result = await client.block_email_sender(
            {"sender_email": "spam@example.com", "match_type": "domain"}
        )
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/blocked-email-senders"
        assert seen["body"]["match_type"] == "domain"
        assert result == {
            "id": "b1",
            "sender_email": "spam@example.com",
            "match_type": "domain",
        }

    @pytest.mark.asyncio
    async def test_async_unblock_email_sender(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(None, status=204)

        client = _async_client(handler)
        await client.unblock_email_sender("b1")
        assert seen["method"] == "DELETE"
        assert seen["path"] == "/agents/blocked-email-senders/b1"

    @pytest.mark.asyncio
    async def test_async_set_auto_block_mode(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {"items": [], "total": 0, "auto_block_mode": "input_and_output"},
                status=200,
            )

        client = _async_client(handler)
        result = await client.set_auto_block_mode({"mode": "input_and_output"})
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/blocked-email-senders/mode"
        assert seen["body"] == {"mode": "input_and_output"}
        assert result == {
            "items": [],
            "total": 0,
            "auto_block_mode": "input_and_output",
        }

    @pytest.mark.asyncio
    async def test_async_list_inbound_email_rejections(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response(
                [{"id": "r1", "reason": "unauthorized_sender"}], status=200
            )

        client = _async_client(handler)
        result = await client.list_inbound_email_rejections(agent_id="a1", limit=5)
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/inbound-email-rejections"
        assert seen["params"] == {"agent_id": "a1", "limit": "5"}
        assert result == [{"id": "r1", "reason": "unauthorized_sender"}]

    @pytest.mark.asyncio
    async def test_async_get_inbound_email_status(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"paused": True, "queued_backlog": 42}, status=200)

        client = _async_client(handler)
        result = await client.get_inbound_email_status()
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/inbound-email-status"
        assert result == {"paused": True, "queued_backlog": 42}

    @pytest.mark.asyncio
    async def test_async_cancel_queued_email_runs(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"cancelled": 7}, status=200)

        client = _async_client(handler)
        result = await client.cancel_queued_email_runs()
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/inbound-email-status/cancel-queued"
        assert result == {"cancelled": 7}

    @pytest.mark.asyncio
    async def test_async_resume_inbound_email(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"resumed": True}, status=200)

        client = _async_client(handler)
        result = await client.resume_inbound_email()
        assert seen["method"] == "POST"
        assert seen["path"] == "/agents/inbound-email-status/resume"
        assert result == {"resumed": True}


class TestEmailDomains:
    """Email domains."""

    def test_list_email_domains(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"domains": [], "can_add_vanity": True}, status=200)

        client = _sync_client(handler)
        result = client.list_email_domains()
        assert seen["method"] == "GET"
        assert seen["path"] == "/email-domains"
        assert result == {"domains": [], "can_add_vanity": True}

    def test_add_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {"id": "d1", "domain": "agent.example.com", "kind": "custom"},
                status=200,
            )

        client = _sync_client(handler)
        result = client.add_email_domain(
            {"kind": "custom", "value": "agent.example.com", "delegated": True}
        )
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains"
        assert seen["body"]["delegated"] is True
        assert result == {"id": "d1", "domain": "agent.example.com", "kind": "custom"}

    def test_add_email_domain_vanity_without_delegated(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {"id": "d2", "domain": "acme.seclai.com", "kind": "vanity"}, status=200
            )

        client = _sync_client(handler)
        result = client.add_email_domain({"kind": "vanity", "value": "acme"})
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains"
        assert "delegated" not in seen["body"]
        assert result == {"id": "d2", "domain": "acme.seclai.com", "kind": "vanity"}

    def test_remove_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"removed": True, "cleanup_note": "Delete the NS record"}, status=200
            )

        client = _sync_client(handler)
        result = client.remove_email_domain("d1")
        assert seen["method"] == "DELETE"
        assert seen["path"] == "/email-domains/d1"
        assert result == {"removed": True, "cleanup_note": "Delete the NS record"}

    def test_verify_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"id": "d1", "status": "verified", "verified": True}, status=200
            )

        client = _sync_client(handler)
        result = client.verify_email_domain("d1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/d1/verify"
        assert result == {"id": "d1", "status": "verified", "verified": True}

    def test_set_primary_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "d1", "is_primary": True}, status=200)

        client = _sync_client(handler)
        result = client.set_primary_email_domain("d1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/d1/primary"
        assert result == {"id": "d1", "is_primary": True}

    def test_use_shared_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(None, status=204)

        client = _sync_client(handler)
        client.use_shared_email_domain()
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/use-shared-domain"

    def test_send_email_domain_test_email(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"sent": True}, status=200)

        client = _sync_client(handler)
        result = client.send_email_domain_test_email("d1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/d1/test-email"
        assert result == {"sent": True}

    def test_get_dmarc_summary(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response(
                {"window_days": 7, "report_count": 2, "total_messages": 100}, status=200
            )

        client = _sync_client(handler)
        result = client.get_dmarc_summary("d1", days=7, top_sources=3)
        assert seen["method"] == "GET"
        assert seen["path"] == "/email-domains/d1/dmarc"
        assert seen["params"] == {"days": "7", "top_sources": "3"}
        assert result == {"window_days": 7, "report_count": 2, "total_messages": 100}

    @pytest.mark.asyncio
    async def test_async_list_email_domains(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"domains": [], "can_add_vanity": True}, status=200)

        client = _async_client(handler)
        result = await client.list_email_domains()
        assert seen["method"] == "GET"
        assert seen["path"] == "/email-domains"
        assert result == {"domains": [], "can_add_vanity": True}

    @pytest.mark.asyncio
    async def test_async_add_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {"id": "d1", "domain": "agent.example.com", "kind": "custom"},
                status=200,
            )

        client = _async_client(handler)
        result = await client.add_email_domain(
            {"kind": "custom", "value": "agent.example.com", "delegated": True}
        )
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains"
        assert seen["body"]["delegated"] is True
        assert result == {"id": "d1", "domain": "agent.example.com", "kind": "custom"}

    @pytest.mark.asyncio
    async def test_async_add_email_domain_vanity_without_delegated(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(
                {"id": "d2", "domain": "acme.seclai.com", "kind": "vanity"}, status=200
            )

        client = _async_client(handler)
        result = await client.add_email_domain({"kind": "vanity", "value": "acme"})
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains"
        assert "delegated" not in seen["body"]
        assert result == {"id": "d2", "domain": "acme.seclai.com", "kind": "vanity"}

    @pytest.mark.asyncio
    async def test_async_remove_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"removed": True, "cleanup_note": "Delete the NS record"}, status=200
            )

        client = _async_client(handler)
        result = await client.remove_email_domain("d1")
        assert seen["method"] == "DELETE"
        assert seen["path"] == "/email-domains/d1"
        assert result == {"removed": True, "cleanup_note": "Delete the NS record"}

    @pytest.mark.asyncio
    async def test_async_verify_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"id": "d1", "status": "verified", "verified": True}, status=200
            )

        client = _async_client(handler)
        result = await client.verify_email_domain("d1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/d1/verify"
        assert result == {"id": "d1", "status": "verified", "verified": True}

    @pytest.mark.asyncio
    async def test_async_set_primary_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"id": "d1", "is_primary": True}, status=200)

        client = _async_client(handler)
        result = await client.set_primary_email_domain("d1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/d1/primary"
        assert result == {"id": "d1", "is_primary": True}

    @pytest.mark.asyncio
    async def test_async_use_shared_email_domain(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(None, status=204)

        client = _async_client(handler)
        await client.use_shared_email_domain()
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/use-shared-domain"

    @pytest.mark.asyncio
    async def test_async_send_email_domain_test_email(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response({"sent": True}, status=200)

        client = _async_client(handler)
        result = await client.send_email_domain_test_email("d1")
        assert seen["method"] == "POST"
        assert seen["path"] == "/email-domains/d1/test-email"
        assert result == {"sent": True}

    @pytest.mark.asyncio
    async def test_async_get_dmarc_summary(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response(
                {"window_days": 7, "report_count": 2, "total_messages": 100}, status=200
            )

        client = _async_client(handler)
        result = await client.get_dmarc_summary("d1", days=7, top_sources=3)
        assert seen["method"] == "GET"
        assert seen["path"] == "/email-domains/d1/dmarc"
        assert seen["params"] == {"days": "7", "top_sources": "3"}
        assert result == {"window_days": 7, "report_count": 2, "total_messages": 100}


class TestGenerationTiersAndDocsSearch:
    """Generation tiers + docs search."""

    def test_get_generation_tiers(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            # The legacy shape the endpoint actually serves. The previous
            # fixture used a nested modality->tier mapping the API never sends,
            # which the documented `unwrap_items(..., "tiers")` cannot read.
            return _json_response(
                {"tiers": [{"modality": "image", "tier": "fast"}]}, status=200
            )

        client = _sync_client(handler)
        result = client.get_generation_tiers()
        assert seen["method"] == "GET"
        assert seen["path"] == "/models/generation-tiers"
        assert seclai.unwrap_items(result, "tiers") == [
            {"modality": "image", "tier": "fast"}
        ]

    def test_search_docs(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"results": []}, status=200)

        client = _sync_client(handler)
        result = client.search_docs("email triggers", mode="semantic", limit=3)
        assert seen["method"] == "GET"
        assert seen["path"] == "/docs-search"
        assert seen["params"] == {
            "q": "email triggers",
            "mode": "semantic",
            "limit": "3",
        }
        assert result == {"results": []}

    def test_search_docs_omits_unset(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"results": []}, status=200)

        client = _sync_client(handler)
        result = client.search_docs("webhooks")
        assert seen["method"] == "GET"
        assert seen["path"] == "/docs-search"
        assert seen["params"] == {"q": "webhooks"}
        assert result == {"results": []}

    @pytest.mark.asyncio
    async def test_async_get_generation_tiers(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return _json_response(
                {"tiers": [{"modality": "image", "tier": "fast"}]}, status=200
            )

        client = _async_client(handler)
        result = await client.get_generation_tiers()
        assert seen["method"] == "GET"
        assert seen["path"] == "/models/generation-tiers"
        assert result == {"tiers": [{"modality": "image", "tier": "fast"}]}

    @pytest.mark.asyncio
    async def test_async_search_docs(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"results": []}, status=200)

        client = _async_client(handler)
        result = await client.search_docs("email triggers", mode="semantic", limit=3)
        assert seen["method"] == "GET"
        assert seen["path"] == "/docs-search"
        assert seen["params"] == {
            "q": "email triggers",
            "mode": "semantic",
            "limit": "3",
        }
        assert result == {"results": []}

    @pytest.mark.asyncio
    async def test_async_search_docs_omits_unset(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"results": []}, status=200)

        client = _async_client(handler)
        result = await client.search_docs("webhooks")
        assert seen["method"] == "GET"
        assert seen["path"] == "/docs-search"
        assert seen["params"] == {"q": "webhooks"}
        assert result == {"results": []}


class TestApiVersion:
    def test_version_header_omitted_unless_opted_in(self) -> None:
        # The point of the option: upgrading the SDK must not silently move an
        # account onto a newer API version and change response shapes.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["headers"] = dict(req.headers)
            return _json_response({"data": []})

        client = _sync_client(handler)
        client.list_agents()
        assert "seclai-version" not in seen["headers"]

    def test_version_header_sent_when_set(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["headers"] = dict(req.headers)
            return _json_response({"data": []})

        client = _sync_client(handler, api_version="2026-07-27")
        client.list_agents()
        assert seen["headers"]["seclai-version"] == "2026-07-27"

    def test_caller_supplied_version_header_overrides_rather_than_duplicates(
        self,
    ) -> None:
        # httpx emits both keys if the cases differ, and the server then picks
        # one arbitrarily.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        client = _sync_client(
            handler,
            api_version="2026-07-01",
            default_headers={"Seclai-Version": "2026-07-27"},
        )
        client.list_agents()
        assert seen["values"] == ["2026-07-27"]

    def test_get_api_version(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["path"] = req.url.path
            seen["method"] = req.method
            # All five fields the spec marks required, using versions the server
            # actually knows. The previous fixture omitted `default_version` and
            # invented `2026-01-01`, modelling a state no server can produce.
            return _json_response(
                {
                    "pinned_version": None,
                    "effective_version": "2026-07-01",
                    "default_version": "2026-07-01",
                    "latest_version": "2026-07-27",
                    "known_versions": ["2026-07-01", "2026-07-27"],
                }
            )

        client = _sync_client(handler)
        result = client.get_api_version()
        assert seen["method"] == "GET"
        assert seen["path"] == "/version"
        assert result["latest_version"] == "2026-07-27"
        assert result["default_version"] == "2026-07-01"

    def test_update_api_version_sends_explicit_null_to_clear(self) -> None:
        # null is the documented way to clear the pin, so it must reach the wire
        # rather than being dropped as an unset value.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response({"pinned_version": None})

        client = _sync_client(handler)
        client.update_api_version(None)
        assert seen["method"] == "PUT"
        assert seen["path"] == "/version"
        assert seen["body"] == {"version": None}


class TestVersionGatedListShapes:
    """Endpoints whose response shape depends on the Seclai-Version header.

    The legacy shape is a bare, unpaginated array; opting in yields the canonical
    {data, pagination} envelope. Both are live, so each accessor must read both.
    """

    def test_run_evaluation_results_accepts_a_bare_array(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response([{"id": "er1"}])

        client = _sync_client(handler)
        assert client.list_run_evaluation_results("a1", "r1") == [{"id": "er1"}]

    def test_run_evaluation_results_unwraps_the_canonical_envelope(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response(
                {
                    "data": [{"id": "er1"}],
                    "pagination": {
                        "page": 1,
                        "limit": 50,
                        "total": 1,
                        "pages": 1,
                        "has_next": False,
                        "has_prev": False,
                    },
                }
            )

        client = _sync_client(handler)
        assert client.list_run_evaluation_results("a1", "r1") == [{"id": "er1"}]

    def test_run_evaluation_results_page_exposes_pagination(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response(
                {
                    "data": [{"id": "er1"}],
                    "pagination": {
                        "page": 2,
                        "limit": 25,
                        "total": 7,
                        "pages": 1,
                        "has_next": False,
                        "has_prev": True,
                    },
                }
            )

        client = _sync_client(handler)
        page = client.list_run_evaluation_results_page("a1", "r1", page=2, limit=25)
        assert page["pagination"]["total"] == 7

    def test_run_evaluation_results_page_omits_pagination_on_legacy(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            return _json_response([{"id": "er1"}])

        client = _sync_client(handler)
        page = client.list_run_evaluation_results_page("a1", "r1")
        assert page == {"data": [{"id": "er1"}]}
        assert "pagination" not in page


class TestUndeclaredQueryParams:
    """Params the endpoint does not declare become 422s once a caller opts in."""

    def test_list_alerts_does_not_send_severity(self) -> None:
        # GET /alerts declares no severity filter. It never filtered anything,
        # and sending it is a hard 422 under api_version 2026-07-27+.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["query"] = dict(req.url.params)
            return _json_response({"data": []})

        client = _sync_client(handler)
        client.list_alerts(severity="high")
        assert "severity" not in seen["query"]

    def test_list_model_alerts_translates_page_to_offset(self) -> None:
        # /models/alerts declares limit/offset, not page, so page 2 used to
        # return page 1.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["query"] = dict(req.url.params)
            return _json_response({"data": []})

        client = _sync_client(handler)
        client.list_model_alerts(page=3, limit=25)
        assert seen["query"] == {"offset": "50", "limit": "25"}
        assert "page" not in seen["query"]


class TestApiVersionConstants:
    def test_members_are_plain_strings(self) -> None:
        # StrEnum members must be usable anywhere a str is, since api_version is
        # typed `str | None` and lands straight in a header. Compared through a
        # str-typed variable: mypy rejects a direct literal comparison as
        # non-overlapping, which is a quirk of enum narrowing rather than a
        # runtime difference.
        member = seclai_versions.ApiVersion.V2026_07_27
        raw: str = "2026-07-27"
        assert member == raw
        assert member.value == raw
        assert isinstance(member, str)

    def test_default_and_latest_track_the_spec(self) -> None:
        spec = json.loads(
            (
                pathlib.Path(__file__).parent.parent / "openapi" / "seclai.openapi.json"
            ).read_text()
        )["x-seclai-versions"]
        assert seclai_versions.DEFAULT_API_VERSION == spec["default"]
        assert seclai_versions.LATEST_API_VERSION == spec["latest"]
        assert [v.value for v in seclai_versions.ApiVersion] == spec["known"]

    def test_an_unknown_version_is_rejected(self) -> None:
        # A newer server version can reshape responses, and the client would
        # mis-decode them silently rather than error. Fail closed at construction.
        with pytest.raises(seclai.SeclaiConfigurationError) as exc:
            Seclai(api_key="k", api_version="2099-01-01")
        assert "2099-01-01" in str(exc.value)
        assert "allow_unknown_api_version" in str(exc.value)

    def test_an_unknown_version_is_allowed_when_asked(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["headers"] = dict(req.headers)
            return _json_response({"data": []})

        client = _sync_client(
            handler, api_version="2099-01-01", allow_unknown_api_version=True
        )
        client.list_agents()
        assert seen["headers"]["seclai-version"] == "2099-01-01"

    def test_a_known_version_needs_no_escape_hatch(self) -> None:
        # Constructed through the helper: building a bare Seclai() here made a
        # real httpx.Client against the live base URL, inert only because the
        # test never issued a request.
        client = _sync_client(
            lambda req: _json_response({"data": []}),
            api_version=seclai_versions.LATEST_API_VERSION,
        )
        assert client._options.api_version == seclai_versions.LATEST_API_VERSION

    def test_update_api_version_rejects_an_unknown_pin(self) -> None:
        # The account pin is sticky and applies to every header-less caller on
        # the account, so it needs the guard at least as much as the header does.
        client = _sync_client(lambda req: _json_response({"pinned_version": None}))
        with pytest.raises(seclai.SeclaiConfigurationError) as exc:
            client.update_api_version("2099-01-01")
        assert "2099-01-01" in str(exc.value)

    def test_update_api_version_honours_the_escape_hatch(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return _json_response({"pinned_version": "2099-01-01"})

        client = _sync_client(handler, allow_unknown_api_version=True)
        client.update_api_version("2099-01-01")
        assert seen["body"] == {"version": "2099-01-01"}


_ENVELOPE_PAGINATION = {
    "page": 1,
    "limit": 1,
    "total": 1,
    "pages": 1,
    "has_next": False,
    "has_prev": False,
}

# (method, args, kwargs, verb, path, query, body) for every 2026-10 endpoint.
# One table drives the sync and async tests, so the two classes cannot be
# asserted against different expectations.
_SYNC_2026_10_CALLS: list[
    tuple[str, tuple[Any, ...], dict[str, Any], str, str, list[tuple[str, str]], Any]
] = [
    ("list_cloud_drive_providers", (), {}, "GET", "/cloud-drives/providers", [], None),
    ("list_cloud_drives", (), {}, "GET", "/cloud-drives", [], None),
    ("get_cloud_drive", ("c1",), {}, "GET", "/cloud-drives/c1", [], None),
    (
        "update_cloud_drive",
        ("c1", {"name": "Contracts"}),
        {},
        "PATCH",
        "/cloud-drives/c1",
        [],
        {"name": "Contracts"},
    ),
    (
        "disconnect_cloud_drive",
        ("c1",),
        {},
        "POST",
        "/cloud-drives/c1/disconnect",
        [],
        None,
    ),
    ("delete_cloud_drive", ("c1",), {}, "DELETE", "/cloud-drives/c1", [], None),
    (
        "get_agents_using_cloud_drive",
        ("c1",),
        {},
        "GET",
        "/cloud-drives/c1/agents",
        [],
        None,
    ),
    (
        "list_cloud_drive_rejections",
        ("c1",),
        {"limit": 20},
        "GET",
        "/cloud-drives/c1/rejections",
        [("limit", "20")],
        None,
    ),
    (
        "list_cloud_drive_rejections",
        ("c1",),
        {},
        "GET",
        "/cloud-drives/c1/rejections",
        [],
        None,
    ),
    (
        "list_embedding_models",
        (),
        {"supports_input_media": "image"},
        "GET",
        "/models/embedders",
        [("supports_input_media", "image")],
        None,
    ),
    ("list_reranker_models", (), {}, "GET", "/models/rerankers", [], None),
    (
        "list_source_contents",
        ("s1",),
        {
            "page": 2,
            "limit": 10,
            "sort": "title",
            "order": "asc",
            "status": "failed",
            "content_version_ids": ["cv1", "cv2"],
        },
        "GET",
        "/sources/s1/contents",
        [
            ("page", "2"),
            ("limit", "10"),
            ("sort", "title"),
            ("order", "asc"),
            ("status", "failed"),
            ("content_version_id", "cv1"),
            ("content_version_id", "cv2"),
        ],
        None,
    ),
    ("list_source_contents", ("s1",), {}, "GET", "/sources/s1/contents", [], None),
    (
        "get_source_content_status",
        ("s1", "cv1"),
        {},
        "GET",
        "/sources/s1/contents/cv1",
        [],
        None,
    ),
]

# Methods that return the items of a version-gated list, and so must read both
# the legacy bare array and the canonical envelope.
_LIST_2026_10_METHODS = [
    ("list_cloud_drive_providers", ()),
    ("list_cloud_drives", ()),
    ("get_agents_using_cloud_drive", ("c1",)),
    ("list_cloud_drive_rejections", ("c1",)),
]


def _recording_handler(seen: dict[str, Any], body: Any) -> Any:
    def handler(req: httpx.Request) -> httpx.Response:
        seen["method"] = req.method
        seen["path"] = req.url.path
        seen["query"] = list(req.url.params.multi_items())
        seen["body"] = json.loads(req.content) if req.content else None
        return _json_response(body)

    return handler


class TestCloudDrivesModelsAndSourceContents:
    @pytest.mark.parametrize(
        ("name", "args", "kwargs", "verb", "path", "query", "body"),
        _SYNC_2026_10_CALLS,
    )
    def test_request(
        self,
        name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        verb: str,
        path: str,
        query: list[tuple[str, str]],
        body: Any,
    ) -> None:
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, {"data": []}))
        getattr(client, name)(*args, **kwargs)
        assert seen == {"method": verb, "path": path, "query": query, "body": body}

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("name", "args", "kwargs", "verb", "path", "query", "body"),
        _SYNC_2026_10_CALLS,
    )
    async def test_request_async(
        self,
        name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        verb: str,
        path: str,
        query: list[tuple[str, str]],
        body: Any,
    ) -> None:
        seen: dict[str, Any] = {}
        client = _async_client(_recording_handler(seen, {"data": []}))
        await getattr(client, name)(*args, **kwargs)
        assert seen == {"method": verb, "path": path, "query": query, "body": body}

    @pytest.mark.parametrize(("name", "args"), _LIST_2026_10_METHODS)
    @pytest.mark.parametrize(
        "payload",
        [[{"id": "x1"}], {"data": [{"id": "x1"}], "pagination": _ENVELOPE_PAGINATION}],
        ids=["legacy-array", "envelope"],
    )
    def test_list_reads_both_shapes(
        self, name: str, args: tuple[Any, ...], payload: Any
    ) -> None:
        client = _sync_client(lambda req: _json_response(payload))
        assert getattr(client, name)(*args) == [{"id": "x1"}]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("name", "args"), _LIST_2026_10_METHODS)
    @pytest.mark.parametrize(
        "payload",
        [[{"id": "x1"}], {"data": [{"id": "x1"}], "pagination": _ENVELOPE_PAGINATION}],
        ids=["legacy-array", "envelope"],
    )
    async def test_list_reads_both_shapes_async(
        self, name: str, args: tuple[Any, ...], payload: Any
    ) -> None:
        client = _async_client(lambda req: _json_response(payload))
        assert await getattr(client, name)(*args) == [{"id": "x1"}]

    @pytest.mark.parametrize("name", ["list_embedding_models", "list_reranker_models"])
    @pytest.mark.parametrize(
        "payload",
        [
            {"models": [{"model_type": "m1"}], "default_model_type": "m1"},
            {
                "data": [{"model_type": "m1"}],
                "pagination": _ENVELOPE_PAGINATION,
                "default_model_type": "m1",
            },
        ],
        ids=["legacy-key", "envelope"],
    )
    def test_model_listing_keeps_pricing_beside_the_items(
        self, name: str, payload: Any
    ) -> None:
        client = _sync_client(lambda req: _json_response(payload))
        result = getattr(client, name)()
        assert seclai.unwrap_items(result, "models") == [{"model_type": "m1"}]
        assert result["default_model_type"] == "m1"

    def test_an_empty_content_version_filter_matches_nothing(self) -> None:
        # An empty list encodes as no parameter at all, which the API reads as
        # "no filter" and answers with every item in the source.
        requests: list[httpx.Request] = []

        def handler(req: httpx.Request) -> httpx.Response:
            requests.append(req)
            return _json_response({"data": [{"id": "x1"}]})

        client = _sync_client(handler)
        result = client.list_source_contents(
            "s1", page=3, limit=50, content_version_ids=[]
        )
        assert requests == []
        assert result == {
            "data": [],
            "pagination": {**_ENVELOPE_PAGINATION, "page": 3, "limit": 50}
            | {"total": 0, "pages": 0},
        }

    @pytest.mark.asyncio
    async def test_an_empty_content_version_filter_matches_nothing_async(
        self,
    ) -> None:
        requests: list[httpx.Request] = []

        def handler(req: httpx.Request) -> httpx.Response:
            requests.append(req)
            return _json_response({"data": [{"id": "x1"}]})

        client = _async_client(handler)
        result = await client.list_source_contents("s1", content_version_ids=[])
        assert requests == []
        assert result["data"] == []
        assert result["pagination"]["page"] == 1
        assert result["pagination"]["limit"] == 20
        assert result["pagination"]["total"] == 0


def _unread_validation_error(req: httpx.Request) -> httpx.Response:
    """A 422 whose body is still a stream, as it is on a real connection."""

    def body() -> Any:
        yield json.dumps(
            {"detail": [{"loc": ["body", "input"], "msg": "required", "type": "x"}]}
        ).encode()

    return httpx.Response(
        422, headers={"content-type": "application/json"}, content=body()
    )


class TestStreamingErrorBodies:
    def test_a_422_from_run_and_wait_keeps_its_field_detail(self) -> None:
        client = _sync_client(_unread_validation_error)
        with pytest.raises(seclai.SeclaiAPIValidationError) as exc:
            client.run_streaming_agent_and_wait(
                "a1", AgentRunStreamRequest(input="hi", metadata={})
            )
        assert exc.value.response_text
        assert exc.value.validation_error is not None

    def test_a_422_from_the_event_stream_keeps_its_field_detail(self) -> None:
        client = _sync_client(_unread_validation_error)
        events = client.run_streaming_agent(
            "a1", AgentRunStreamRequest(input="hi", metadata={})
        )
        with pytest.raises(seclai.SeclaiAPIValidationError) as exc:
            next(events)
        assert exc.value.response_text
        assert exc.value.validation_error is not None


class TestAsyncParityForNewBehaviour:
    """AsyncSeclai hand-duplicates every method, so nothing in the sync tests
    proves the async copy behaves the same. Each case here mirrors a sync test
    of behaviour added or changed in this release; a typo in one async body
    would otherwise ship green."""

    @pytest.mark.asyncio
    async def test_version_header_omitted_unless_opted_in(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["headers"] = dict(req.headers)
            return _json_response({"data": []})

        client = _async_client(handler)
        await client.list_agents()
        assert "seclai-version" not in seen["headers"]

    @pytest.mark.asyncio
    async def test_version_header_sent_when_set(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["headers"] = dict(req.headers)
            return _json_response({"data": []})

        client = _async_client(handler, api_version="2026-07-27")
        await client.list_agents()
        assert seen["headers"]["seclai-version"] == "2026-07-27"

    @pytest.mark.asyncio
    async def test_get_and_update_api_version(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen.setdefault("calls", []).append((req.method, req.url.path))
            if req.method == "PUT":
                seen["body"] = json.loads(req.content)
            return _json_response({"pinned_version": None})

        client = _async_client(handler)
        await client.get_api_version()
        await client.update_api_version(None)
        assert seen["calls"] == [("GET", "/version"), ("PUT", "/version")]
        assert seen["body"] == {"version": None}

    @pytest.mark.asyncio
    async def test_update_api_version_rejects_an_unknown_pin(self) -> None:
        client = _async_client(lambda req: _json_response({"pinned_version": None}))
        with pytest.raises(seclai.SeclaiConfigurationError):
            await client.update_api_version("2099-01-01")

    @pytest.mark.asyncio
    async def test_list_alerts_does_not_send_severity(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["query"] = dict(req.url.params)
            return _json_response({"data": []})

        client = _async_client(handler)
        await client.list_alerts(severity="high")
        assert "severity" not in seen["query"]

    @pytest.mark.asyncio
    async def test_list_model_alerts_translates_page_to_offset(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["query"] = dict(req.url.params)
            return _json_response({"alerts": []})

        client = _async_client(handler)
        await client.list_model_alerts(page=3, limit=25)
        assert seen["query"] == {"offset": "50", "limit": "25"}

    @pytest.mark.asyncio
    async def test_list_model_alerts_never_sends_a_negative_offset(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["query"] = dict(req.url.params)
            return _json_response({"alerts": []})

        client = _async_client(handler)
        await client.list_model_alerts(page=0, limit=25)
        assert seen["query"]["offset"] == "0"

    @pytest.mark.asyncio
    async def test_evaluation_criteria_accepts_either_wire_shape(self) -> None:
        legacy = _async_client(lambda req: _json_response([{"id": "ec1"}]))
        assert await legacy.list_evaluation_criteria("a1") == [{"id": "ec1"}]

        canonical = _async_client(
            lambda req: _json_response(
                {"data": [{"id": "ec1"}], "pagination": {"total": 1}}
            )
        )
        assert await canonical.list_evaluation_criteria("a1") == [{"id": "ec1"}]
        page = await canonical.list_evaluation_criteria_page("a1")
        assert page["pagination"]["total"] == 1

    @pytest.mark.asyncio
    async def test_run_evaluation_results_accepts_either_wire_shape(self) -> None:
        legacy = _async_client(lambda req: _json_response([{"id": "er1"}]))
        assert await legacy.list_run_evaluation_results("a1", "r1") == [{"id": "er1"}]

        canonical = _async_client(lambda req: _json_response({"data": [{"id": "er1"}]}))
        assert await canonical.list_run_evaluation_results("a1", "r1") == [
            {"id": "er1"}
        ]

    @pytest.mark.asyncio
    async def test_conversation_history_requires_step_type(self) -> None:
        client = _async_client(lambda req: _json_response({"conversations": []}))
        with pytest.raises(ValueError, match="step_type is required"):
            await client.get_agent_ai_conversation_history("a1")

    @pytest.mark.asyncio
    async def test_conversation_history_sends_step_type(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["query"] = dict(req.url.params)
            return _json_response({"conversations": []})

        client = _async_client(handler)
        await client.get_agent_ai_conversation_history("a1", step_type="llm")
        assert seen["query"] == {"step_type": "llm"}


class TestVersionGuardCannotBeBypassed:
    """`default_headers` is applied last so it wins, which means it can carry a
    Seclai-Version. Validating only the argument left the guard one header away
    from being bypassed."""

    def test_unknown_version_in_default_headers_is_rejected(self) -> None:
        with pytest.raises(seclai.SeclaiConfigurationError) as exc:
            Seclai(api_key="k", default_headers={"Seclai-Version": "2099-01-01"})
        assert "2099-01-01" in str(exc.value)
        assert "default_headers" in str(exc.value)

    def test_a_lowercase_header_key_is_caught_too(self) -> None:
        with pytest.raises(seclai.SeclaiConfigurationError):
            Seclai(api_key="k", default_headers={"seclai-version": "2099-01-01"})

    def test_the_escape_hatch_still_covers_the_header_form(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        client = _sync_client(
            handler,
            default_headers={"Seclai-Version": "2099-01-01"},
            allow_unknown_api_version=True,
        )
        client.list_agents()
        assert seen["values"] == ["2099-01-01"]

    def test_a_known_version_in_default_headers_needs_no_escape_hatch(self) -> None:
        # Asserting only that construction succeeded would pass even if the
        # header were dropped on the way to the wire, so check the wire.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        client = _sync_client(
            handler,
            default_headers={"Seclai-Version": seclai_versions.LATEST_API_VERSION},
        )
        client.list_agents()
        assert seen["values"] == [seclai_versions.LATEST_API_VERSION]

    def test_an_empty_version_header_is_rejected(self) -> None:
        # An empty `Seclai-Version` still reaches the wire and still suppresses
        # the `api_version` opt-in, so reading it as "no header supplied" let a
        # client silently send a version it never validated.
        with pytest.raises(seclai.SeclaiConfigurationError) as exc:
            Seclai(
                api_key="k",
                api_version=seclai_versions.LATEST_API_VERSION,
                default_headers={"Seclai-Version": ""},
            )
        assert "default_headers" in str(exc.value)

    def test_default_headers_are_snapshotted(self) -> None:
        # `_build_default_headers` re-reads this mapping on every request, so
        # holding the caller's dict let a later mutation put an unvalidated
        # version on the wire.
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        headers: dict[str, str] = {
            "Seclai-Version": seclai_versions.DEFAULT_API_VERSION
        }
        client = _sync_client(handler, default_headers=headers)
        headers["Seclai-Version"] = "2099-01-01"
        client.list_agents()
        assert seen["values"] == [seclai_versions.DEFAULT_API_VERSION]


class TestDuplicateVersionHeaderSpellings:
    """`default_headers` can carry two spellings of one header. The guard must
    approve the value that survives the merge, and the merge must leave one."""

    def test_a_second_spelling_cannot_slip_past_the_guard(self) -> None:
        with pytest.raises(seclai.SeclaiConfigurationError) as exc:
            Seclai(
                api_key="k",
                default_headers={
                    "Seclai-Version": seclai_versions.LATEST_API_VERSION,
                    "seclai-version": "2099-01-01",
                },
            )
        assert "2099-01-01" in str(exc.value)

    def test_only_one_value_reaches_the_wire(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        client = _sync_client(
            handler,
            default_headers={
                "Seclai-Version": seclai_versions.DEFAULT_API_VERSION,
                "seclai-version": seclai_versions.LATEST_API_VERSION,
            },
        )
        client.list_agents()
        assert seen["values"] == [seclai_versions.LATEST_API_VERSION]


class TestValidationErrorsFromTheRequestPath:
    """A 422 through `request()` must always surface as a SeclaiError.

    `HTTPValidationError.from_dict` assumes `detail` is a list of
    `{loc, msg, type}` objects. A hand-raised `HTTPException(422, detail="...")`
    is not, and parsing it unguarded turned an API failure into a ValueError /
    TypeError / KeyError that no `except SeclaiError` handler catches.
    """

    def test_a_well_formed_detail_becomes_a_validation_error(self) -> None:
        body = {
            "detail": [{"loc": ["query", "q"], "msg": "field required", "type": "x"}]
        }
        client = _sync_client(lambda req: _json_response(body, status=422))
        with pytest.raises(seclai.SeclaiAPIValidationError) as exc:
            client.get_me()
        assert exc.value.status_code == 422
        assert exc.value.validation_error is not None

    @pytest.mark.parametrize(
        "body",
        [
            {"detail": "insufficient credits"},
            {"detail": None},
            {"detail": [{"msg": "bad", "type": "x"}]},
            {"detail": {"msg": "bad"}},
            {"errors": []},
        ],
    )
    def test_an_unparseable_detail_still_raises_a_status_error(self, body: Any) -> None:
        client = _sync_client(lambda req: _json_response(body, status=422))
        with pytest.raises(seclai.SeclaiAPIStatusError) as exc:
            client.get_me()
        assert exc.value.status_code == 422

    def test_a_non_json_422_still_raises_a_status_error(self) -> None:
        client = _sync_client(
            lambda req: httpx.Response(status_code=422, text="<html>gateway</html>")
        )
        with pytest.raises(seclai.SeclaiAPIStatusError):
            client.get_me()

    @pytest.mark.asyncio
    async def test_async_parity(self) -> None:
        client = _async_client(
            lambda req: _json_response({"detail": "nope"}, status=422)
        )
        with pytest.raises(seclai.SeclaiAPIStatusError):
            await client.get_me()


class TestPerRequestHeaderMerge:
    """Per-request `headers=` must replace a default case-insensitively.

    Header names are case-insensitive on the wire but dict keys are not, so a
    plain `dict.update` left two spellings in the mapping and httpx put both on
    the wire for the server to choose between.
    """

    def test_a_per_request_version_replaces_the_client_default(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        client = _sync_client(handler, api_version="2026-07-01")
        client.request("GET", "/agents", headers={"Seclai-Version": "2026-07-27"})
        assert seen["values"] == ["2026-07-27"]

    def test_a_per_request_api_key_replaces_the_client_default(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("x-api-key")
            return _json_response({"data": []})

        client = _sync_client(handler)
        client.request("GET", "/agents", headers={"X-Api-Key": "override"})
        assert seen["values"] == ["override"]

    @pytest.mark.asyncio
    async def test_async_parity(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("seclai-version")
            return _json_response({"data": []})

        client = _async_client(handler, api_version="2026-07-01")
        await client.request("GET", "/agents", headers={"Seclai-Version": "2026-07-27"})
        assert seen["values"] == ["2026-07-27"]

    def test_a_caller_supplied_accept_replaces_the_streaming_default(self) -> None:
        seen: dict[str, Any] = {}

        done = json.dumps(
            {
                "attempts": [],
                "credits": None,
                "error_count": 0,
                "input": None,
                "output": "ok",
                "priority": False,
                "run_id": "r1",
                "status": "completed",
            }
        )

        def handler(req: httpx.Request) -> httpx.Response:
            seen["values"] = req.headers.get_list("accept")
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/event-stream"},
                content=f"event: done\ndata: {done}\n\n".encode(),
            )

        client = _sync_client(handler)
        client.run_streaming_agent_and_wait(
            "a1",
            AgentRunStreamRequest(input="x", metadata={}),
            headers={"Accept": "text/event-stream"},
        )
        assert seen["values"] == ["text/event-stream"]


class TestUnwrapItems:
    """`unwrap_items` is the documented entry point for the version-gated
    endpoints that keep a per-resource key, but nothing exercised that path."""

    def test_reads_a_bare_array(self) -> None:
        assert seclai.unwrap_items([{"id": "a"}], "configs") == [{"id": "a"}]

    def test_prefers_data_over_the_legacy_key(self) -> None:
        payload = {"data": [{"id": "new"}], "configs": [{"id": "old"}]}
        assert seclai.unwrap_items(payload, "configs") == [{"id": "new"}]

    def test_reads_the_legacy_key(self) -> None:
        payload = {"configs": [{"id": "a"}], "total": 1}
        assert seclai.unwrap_items(payload, "configs") == [{"id": "a"}]

    def test_an_explicit_null_is_an_empty_page(self) -> None:
        assert seclai.unwrap_items({"data": None}, "configs") == []

    def test_an_unrecognised_envelope_raises(self) -> None:
        with pytest.raises(seclai.SeclaiError):
            seclai.unwrap_items({"widgets": []}, "configs")

    def test_a_non_list_under_a_known_key_raises(self) -> None:
        with pytest.raises(seclai.SeclaiError):
            seclai.unwrap_items({"data": {"id": "a"}}, "configs")


class TestPaginateShapes:
    """`paginate()` predates the version-gated shapes and the offset-only
    endpoints, so it sent `page` everywhere and could not read a bare array."""

    def test_a_bare_array_yields_its_items_and_stops(self) -> None:
        calls: list[int] = []

        def handler(req: httpx.Request) -> httpx.Response:
            calls.append(1)
            return _json_response([{"id": "ec1"}, {"id": "ec2"}])

        client = _sync_client(handler)
        items = list(client.paginate("GET", "/agents/a1/evaluation-criteria"))
        assert items == [{"id": "ec1"}, {"id": "ec2"}]
        assert len(calls) == 1

    def test_offset_style_sends_offset_not_page(self) -> None:
        seen: list[dict[str, str]] = []

        def handler(req: httpx.Request) -> httpx.Response:
            seen.append(dict(req.url.params))
            return _json_response({"alerts": []})

        client = _sync_client(handler)
        list(
            client.paginate(
                "GET",
                "/models/alerts",
                items_key="alerts",
                limit=25,
                param_style="offset",
            )
        )
        assert seen == [{"offset": "0", "limit": "25"}]

    @pytest.mark.asyncio
    async def test_async_parity(self) -> None:
        client = _async_client(lambda req: _json_response([{"id": "ec1"}]))
        items = [
            item
            async for item in client.paginate("GET", "/agents/a1/evaluation-criteria")
        ]
        assert items == [{"id": "ec1"}]


# ---------------------------------------------------------------------------
# 2026-10-19: content attachments, accepted attachments, email-source refusals
# ---------------------------------------------------------------------------

_SLOTS = [
    {"name": "invoice", "content_types": ["application/pdf"], "min": 1, "max": 1},
    {"name": "photos", "content_types": ["image/*"], "name_pattern": "*.jpg"},
]

# (method, args, kwargs, verb, path, query, body). One table drives the sync and
# async tests, so the two classes cannot be asserted against different
# expectations.
_SYNC_2026_10_19_CALLS: list[
    tuple[str, tuple[Any, ...], dict[str, Any], str, str, list[tuple[str, str]], Any]
] = [
    (
        "list_content_attachments",
        ("cv1",),
        {"page": 2, "limit": 5},
        "GET",
        "/contents/cv1/attachments",
        [("page", "2"), ("limit", "5")],
        None,
    ),
    (
        "list_content_attachments",
        ("cv1",),
        {},
        "GET",
        "/contents/cv1/attachments",
        [],
        None,
    ),
    (
        "get_content_attachment",
        ("cv1", "att1"),
        {"start": 100, "end": 200},
        "GET",
        "/contents/cv1/attachments/att1",
        [("start", "100"), ("end", "200")],
        None,
    ),
    (
        "get_content_attachment",
        ("cv1", "att1"),
        {},
        "GET",
        "/contents/cv1/attachments/att1",
        [],
        None,
    ),
    (
        # 0 is the spec's minimum for both, so it must be sent, not dropped.
        "get_content_attachment",
        ("cv1", "att1"),
        {"start": 0, "end": 0},
        "GET",
        "/contents/cv1/attachments/att1",
        [("start", "0"), ("end", "0")],
        None,
    ),
    (
        "list_content_attachment_embeddings",
        ("cv1", "att1"),
        {"page": 3, "limit": 50},
        "GET",
        "/contents/cv1/attachments/att1/embeddings",
        [("page", "3"), ("limit", "50")],
        None,
    ),
    (
        "list_content_attachment_embeddings",
        ("cv1", "att1"),
        {},
        "GET",
        "/contents/cv1/attachments/att1/embeddings",
        [],
        None,
    ),
    (
        "set_accepted_attachments",
        ("a1", "t1", _SLOTS),
        {},
        "PUT",
        "/agents/a1/triggers/t1/accepted-attachments",
        [],
        {"accepted_attachments": _SLOTS},
    ),
    (
        # None means "accept any files" and must reach the API as an explicit null.
        "set_accepted_attachments",
        ("a1", "t1", None),
        {},
        "PUT",
        "/agents/a1/triggers/t1/accepted-attachments",
        [],
        {"accepted_attachments": None},
    ),
    (
        "list_email_source_rejections",
        ("s1",),
        {"page": 2, "limit": 100},
        "GET",
        "/sources/s1/email-rejections",
        [("page", "2"), ("limit", "100")],
        None,
    ),
    (
        "list_email_source_rejections",
        ("s1",),
        {},
        "GET",
        "/sources/s1/email-rejections",
        [],
        None,
    ),
]

_ATTACHMENT = {
    "id": "att1",
    "key": "invoice.pdf",
    "content_type": "application/pdf",
    "size_bytes": 1024,
    "indexed": True,
    "indexing_status": "completed",
    "indexing_error": None,
    "created_at": "2026-10-19T00:00:00Z",
    "updated_at": "2026-10-19T00:00:00Z",
    "metadata": {"page_count": 2},
}

# A schema-valid 200 body for each method, and the generated model it decodes
# into. Bodies use only fields and values the spec defines.
_2026_10_19_RESPONSES: dict[str, tuple[dict[str, Any], type[Any]]] = {
    "list_content_attachments": (
        {"data": [_ATTACHMENT], "pagination": _ENVELOPE_PAGINATION},
        ContentAttachmentsListResponse,
    ),
    "get_content_attachment": (
        {
            **_ATTACHMENT,
            "file_withheld": None,
            "text_content": "Invoice 42",
            "text_content_start": 0,
            "text_content_end": 10,
            "text_content_total_length": 10,
        },
        ContentAttachmentDetailResponse,
    ),
    "list_content_attachment_embeddings": (
        {
            "data": [
                {
                    "id": "e1",
                    "text_start": 0,
                    "text_end": 10,
                    "text": "Invoice 42",
                    "vector": [0.1, 0.2],
                    "batch_size": 1,
                    "batch_duration": 0.5,
                }
            ],
            "pagination": _ENVELOPE_PAGINATION,
        },
        ContentEmbeddingsListResponse,
    ),
    "set_accepted_attachments": (
        {
            "agent_id": "0b6f2a4e-3c1d-4e5f-8a9b-1c2d3e4f5a6b",
            "trigger_id": "7d8e9f0a-1b2c-4d3e-9f4a-5b6c7d8e9f0a",
            "accepted_attachments": [
                {
                    "name": "invoice",
                    "label": None,
                    "content_types": ["application/pdf"],
                    "name_pattern": None,
                    "min": 1,
                    "max": 1,
                }
            ],
        },
        AcceptedAttachmentsResponse,
    ),
    "list_email_source_rejections": (
        {
            "data": [
                {
                    "id": "r1",
                    "created_at": "2026-10-19T00:00:00Z",
                    "recipient": "inbox@example.com",
                    "sender": "bounce@mailer.example.net",
                    "from_address": "alice@example.org",
                    "sender_ip": "192.0.2.1",
                    "reason": "sender_not_allowed",
                    "authenticated": True,
                    "auth_verdicts": {"spf": "pass", "dmarc": "pass"},
                }
            ],
            "pagination": _ENVELOPE_PAGINATION,
        },
        EmailSourceRejectionListResponse,
    ),
}


class TestAttachmentsAndEmailSourceRejections:
    @pytest.mark.parametrize(
        ("name", "args", "kwargs", "verb", "path", "query", "body"),
        _SYNC_2026_10_19_CALLS,
    )
    def test_request(
        self,
        name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        verb: str,
        path: str,
        query: list[tuple[str, str]],
        body: Any,
    ) -> None:
        seen: dict[str, Any] = {}
        response, model = _2026_10_19_RESPONSES[name]
        client = _sync_client(_recording_handler(seen, response))
        result = getattr(client, name)(*args, **kwargs)
        assert seen == {"method": verb, "path": path, "query": query, "body": body}
        assert isinstance(result, model)
        assert result.to_dict() == response

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("name", "args", "kwargs", "verb", "path", "query", "body"),
        _SYNC_2026_10_19_CALLS,
    )
    async def test_request_async(
        self,
        name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        verb: str,
        path: str,
        query: list[tuple[str, str]],
        body: Any,
    ) -> None:
        seen: dict[str, Any] = {}
        response, model = _2026_10_19_RESPONSES[name]
        client = _async_client(_recording_handler(seen, response))
        result = await getattr(client, name)(*args, **kwargs)
        assert seen == {"method": verb, "path": path, "query": query, "body": body}
        assert isinstance(result, model)
        assert result.to_dict() == response

    def test_download_content_attachment(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["query"] = list(req.url.params.multi_items())
            return httpx.Response(
                status_code=200,
                content=b"%PDF-bytes",
                headers={"content-type": "application/pdf"},
            )

        client = _sync_client(handler)
        resp = client.download_content_attachment("cv1", "att1")
        assert seen == {
            "method": "GET",
            "path": "/contents/cv1/attachments/att1/file",
            "query": [],
        }
        try:
            assert resp.read() == b"%PDF-bytes"
        finally:
            resp.close()
        assert resp.headers["content-type"] == "application/pdf"

    def test_download_content_attachment_withheld_closes_stream(self) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=403, json={"detail": "withheld"})
            captured["resp"] = resp
            return resp

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            client.download_content_attachment("cv1", "att1")
        assert exc.value.status_code == 403
        assert "withheld" in (exc.value.response_text or "")
        assert captured["resp"].is_closed

    @pytest.mark.asyncio
    async def test_async_download_content_attachment(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            return httpx.Response(status_code=200, content=b"img")

        client = _async_client(handler)
        resp = await client.download_content_attachment("cv1", "att1")
        assert seen == {
            "method": "GET",
            "path": "/contents/cv1/attachments/att1/file",
        }
        await resp.aread()
        assert resp.content == b"img"
        await resp.aclose()

    @pytest.mark.asyncio
    async def test_async_download_content_attachment_error_closes_stream(
        self,
    ) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=404, content=b"not found")
            captured["resp"] = resp
            return resp

        client = _async_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            await client.download_content_attachment("cv1", "missing")
        assert exc.value.status_code == 404
        assert captured["resp"].is_closed

    def test_stream_request_sends_include_reasoning(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=b'event: stream_reasoning\ndata: {"text": "hmm"}\n\n'
                b'event: done\ndata: {"run_id": "r1"}\n\n',
                headers={"content-type": "text/event-stream"},
            )

        client = _sync_client(handler)
        events = list(
            client.run_streaming_agent(
                "a1",
                AgentRunStreamRequest(input="hi", metadata={}, include_reasoning=True),
            )
        )
        assert seen["body"] == {
            "input": "hi",
            "metadata": {},
            "include_reasoning": True,
        }
        assert events == [
            ("stream_reasoning", {"text": "hmm"}),
            ("done", {"run_id": "r1"}),
        ]


class TestStreamAndWaitDropsReasoning:
    _DONE = (
        b'event: done\ndata: {"run_id": "r1", "status": "completed", '
        b'"attempts": [], "credits": null, "error_count": 0, "priority": false, '
        b'"input": null, "output": null}\n\n'
    )

    def test_sync_drops_include_reasoning(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=self._DONE,
                headers={"content-type": "text/event-stream"},
            )

        client = _sync_client(handler)
        body = AgentRunStreamRequest(input="hi", include_reasoning=True)
        run = client.run_streaming_agent_and_wait("a1", body)
        assert run.run_id == "r1"
        assert seen["body"] == {"input": "hi"}
        # The caller's dict is left as given.
        assert body["include_reasoning"] is True

    @pytest.mark.asyncio
    async def test_async_drops_include_reasoning(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=self._DONE,
                headers={"content-type": "text/event-stream"},
            )

        client = _async_client(handler)
        body = AgentRunStreamRequest(input="hi", include_reasoning=True)
        run = await client.run_streaming_agent_and_wait("a1", body)
        assert run.run_id == "r1"
        assert seen["body"] == {"input": "hi"}
        # The caller's dict is left as given.
        assert body["include_reasoning"] is True


class _BrokenStream(httpx.SyncByteStream):
    def __iter__(self) -> Any:
        raise httpx.ReadError("connection reset")


class _AsyncBrokenStream(httpx.AsyncByteStream):
    async def __aiter__(self) -> Any:
        raise httpx.ReadError("connection reset")
        yield b""  # pragma: no cover - makes this an async generator


# Every streaming download goes through one helper; cover each entry point so
# none can drift back to its own copy.
_DOWNLOADS: list[tuple[str, tuple[str, ...]]] = [
    ("download_content_attachment", ("cv1", "att1")),
    ("download_agent_run_attachment", ("run1", "att1")),
    ("download_source_export", ("s1", "exp1")),
]


class TestStreamingDownloadErrors:
    @pytest.mark.parametrize(("name", "args"), _DOWNLOADS)
    def test_error_body_read_failure_still_closes_and_raises_status(
        self, name: str, args: tuple[str, ...]
    ) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=502, stream=_BrokenStream())
            captured["resp"] = resp
            return resp

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            getattr(client, name)(*args)
        assert exc.value.status_code == 502
        assert captured["resp"].is_closed
        assert isinstance(exc.value.__cause__, httpx.ReadError)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("name", "args"), _DOWNLOADS)
    async def test_async_error_body_read_failure_still_closes_and_raises_status(
        self, name: str, args: tuple[str, ...]
    ) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=502, stream=_AsyncBrokenStream())
            captured["resp"] = resp
            return resp

        client = _async_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            await getattr(client, name)(*args)
        assert exc.value.status_code == 502
        assert captured["resp"].is_closed
        assert isinstance(exc.value.__cause__, httpx.ReadError)

    @pytest.mark.parametrize(
        "name", ["run_streaming_agent", "run_streaming_agent_and_wait"]
    )
    def test_streaming_run_error_body_read_failure_raises_status(
        self, name: str
    ) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=502, stream=_BrokenStream())
            captured["resp"] = resp
            return resp

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            result = getattr(client, name)("a1", AgentRunStreamRequest(input="hi"))
            if name == "run_streaming_agent":
                list(result)
        assert exc.value.status_code == 502
        assert exc.value.response_text is None
        assert isinstance(exc.value.__cause__, httpx.ReadError)
        assert captured["resp"].is_closed

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "name", ["run_streaming_agent", "run_streaming_agent_and_wait"]
    )
    async def test_async_streaming_run_error_body_read_failure_raises_status(
        self, name: str
    ) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=502, stream=_AsyncBrokenStream())
            captured["resp"] = resp
            return resp

        client = _async_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            if name == "run_streaming_agent":
                async for _ in client.run_streaming_agent(
                    "a1", AgentRunStreamRequest(input="hi")
                ):
                    pass
            else:
                await client.run_streaming_agent_and_wait(
                    "a1", AgentRunStreamRequest(input="hi")
                )
        assert exc.value.status_code == 502
        assert exc.value.response_text is None
        assert isinstance(exc.value.__cause__, httpx.ReadError)
        assert captured["resp"].is_closed

    @pytest.mark.parametrize(("name", "args"), _DOWNLOADS)
    def test_error_closes_and_keeps_body_text(
        self, name: str, args: tuple[str, ...]
    ) -> None:
        from seclai import SeclaiAPIStatusError

        captured: dict[str, httpx.Response] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            resp = httpx.Response(status_code=402, json={"detail": "no credits"})
            captured["resp"] = resp
            return resp

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            getattr(client, name)(*args)
        assert exc.value.status_code == 402
        assert "no credits" in (exc.value.response_text or "")
        assert captured["resp"].is_closed


class TestAttachmentModelDecoding:
    @pytest.mark.parametrize(
        "bad",
        [
            [_ATTACHMENT],  # not an object
            "oops",  # text body
            {"data": [{"id": "att1"}], "pagination": _ENVELOPE_PAGINATION},
        ],
    )
    def test_undecodable_body_raises_seclai_error(self, bad: Any) -> None:
        from seclai import SeclaiError

        def handler(req: httpx.Request) -> httpx.Response:
            if isinstance(bad, str):
                return httpx.Response(status_code=200, text=bad)
            return _json_response(bad)

        client = _sync_client(handler)
        with pytest.raises(SeclaiError):
            client.list_content_attachments("cv1")

    @pytest.mark.asyncio
    async def test_async_undecodable_body_raises_seclai_error(self) -> None:
        from seclai import SeclaiError

        async def handler(req: httpx.Request) -> httpx.Response:
            return _json_response({"agent_id": "a1"})

        client = _async_client(handler)
        with pytest.raises(SeclaiError):
            await client.set_accepted_attachments("a1", "t1", None)

    def test_typed_fields(self) -> None:
        response, _ = _2026_10_19_RESPONSES["list_email_source_rejections"]
        client = _sync_client(lambda req: _json_response(response))
        refused = client.list_email_source_rejections("s1")
        assert refused.data[0].from_address == "alice@example.org"
        assert refused.data[0].authenticated is True
        assert refused.pagination.total == 1


class TestAgentRunStreamRequestOptionalKeys:
    def test_upload_only_body(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=b'event: done\ndata: {"run_id": "r1"}\n\n',
                headers={"content-type": "text/event-stream"},
            )

        client = _sync_client(handler)
        # input and metadata are optional in the spec, so a run on an upload
        # needs neither.
        body = AgentRunStreamRequest(input_upload_id="up1")
        events = list(client.run_streaming_agent("a1", body))
        assert seen["body"] == {"input_upload_id": "up1"}
        assert events == [("done", {"run_id": "r1"})]

    def test_null_metadata_is_accepted(self) -> None:
        body = AgentRunStreamRequest(input="hi", metadata=None)
        assert body == {"input": "hi", "metadata": None}


# ---------------------------------------------------------------------------
# 2026-10-21: evaluation `error` results, the 402 body's wire shape
# ---------------------------------------------------------------------------

_INSUFFICIENT_CREDITS_402 = {
    "error": {
        "code": "insufficient_credits",
        "message": "Out of credits.",
        "account_id": "acct-1",
    }
}


class TestLatestApiVersion20261205:
    def test_latest_is_2026_12_05(self) -> None:
        assert (
            seclai_versions.LATEST_API_VERSION is seclai_versions.ApiVersion.V2026_12_05
        )

    def test_latest_is_sent_as_the_header(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["version"] = req.headers.get("seclai-version")
            return _json_response({"data": []})

        client = _sync_client(handler, api_version=seclai_versions.LATEST_API_VERSION)
        client.list_agents()
        assert seen["version"] == "2026-12-05"


class TestInsufficientCredits402:
    def test_generated_model_reads_the_wire_shape(self) -> None:
        parsed = InsufficientCreditsResponse.from_dict(_INSUFFICIENT_CREDITS_402)
        assert parsed.error.code == "insufficient_credits"
        assert parsed.error.account_id == "acct-1"
        assert parsed.to_dict() == _INSUFFICIENT_CREDITS_402


_TEST_DRAFT_ERROR = {
    "status": "error",
    "score": None,
    "passed": None,
    "explanation": "The evaluator returned no verdict.",
}


class TestTestDraftErrorVerdict:
    def test_generated_model_decodes_null_score_and_passed(self) -> None:
        # The spec types score and passed as non-null, the legacy shape;
        # 2026-10-21 sends null for an error result.
        parsed = DraftEvaluationResponse.from_dict(_TEST_DRAFT_ERROR)
        assert parsed.status is EvaluationStatus.ERROR
        assert parsed.score is None
        assert parsed.passed is None


_NON_MANUAL_SUMMARY = {
    "total": 10,
    "passed": 6,
    "failed": 2,
    "error": 2,
    "flagged": 1,
    "pass_rate": 0.75,
    "failure_rate": 0.25,
    "by_mode": [
        {
            "mode": "eval_and_retry",
            "total": 10,
            "passed": 6,
            "failed": 2,
            "error": 2,
            "flagged": 1,
            "pass_rate": 0.75,
            "failure_rate": 0.25,
        }
    ],
}


class TestNonManualSummaryErrorCount:
    def test_generated_model_reads_error_counts(self) -> None:
        parsed = NonManualEvaluationSummaryResponse.from_dict(_NON_MANUAL_SUMMARY)
        assert parsed.error == 2
        assert parsed.by_mode[0].error == 2


# ---------------------------------------------------------------------------
# 2026-10-31 sync: agent examples, Slack triggers, declared query filters
# ---------------------------------------------------------------------------


class TestAgentExamples:
    """The agent gallery."""

    def test_list_agent_examples(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"data": [{"key": "triage"}], "pagination": {}})

        client = _sync_client(handler)
        result = client.list_agent_examples(
            query="support inbox", use_case="support", page=2, limit=10
        )
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/examples"
        assert seen["params"] == {
            "query": "support inbox",
            "use_case": "support",
            "page": "2",
            "limit": "10",
        }
        assert result["data"] == [{"key": "triage"}]

    def test_list_agent_examples_omits_unset_filters(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["params"] = dict(req.url.params)
            return _json_response({"data": [], "pagination": {}})

        _sync_client(handler).list_agent_examples()
        assert seen["params"] == {"page": "1", "limit": "20"}

    @pytest.mark.asyncio
    async def test_async_list_agent_examples(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["params"] = dict(req.url.params)
            return _json_response({"data": [{"key": "triage"}], "pagination": {}})

        client = _async_client(handler)
        result = await client.list_agent_examples(query="support", use_case="support")
        assert seen["method"] == "GET"
        assert seen["path"] == "/agents/examples"
        assert seen["params"] == {
            "query": "support",
            "use_case": "support",
            "page": "1",
            "limit": "20",
        }
        assert result["data"] == [{"key": "triage"}]


_SLACK_CONFIG = {
    "trigger_id": "t1",
    "agent_id": "a1",
    "mcp_client_id": "m1",
    "alias": "support-bot",
    "slack_team_id": "T1",
    "form": [],
    "scope": "selected_channels",
    "allow_dms": False,
    "activation": "channel_opt_in",
    "visibility": "private",
    "start_without_form": False,
    "turns_enabled": True,
    "turns_anyone": False,
    "max_turns": 5,
    "include_invoker_email": False,
    "notify_failure_after_answer": True,
    "channel_ids": ["C1"],
    "missing_scopes": [],
}


class TestAgentSlackTriggers:
    """Agent Slack triggers."""

    def test_set_slack_trigger_config(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(_SLACK_CONFIG)

        client = _sync_client(handler)
        body = {
            "alias": "support-bot",
            "channel_ids": ["C1"],
            "visibility": "private",
            "max_turns": 5,
        }
        result = client.set_slack_trigger_config("a1", "t1", body)
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/a1/triggers/t1/slack-config"
        assert seen["body"] == body
        assert result == _SLACK_CONFIG

    @pytest.mark.asyncio
    async def test_async_set_slack_trigger_config(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["method"] = req.method
            seen["path"] = req.url.path
            seen["body"] = json.loads(req.content)
            return _json_response(_SLACK_CONFIG)

        client = _async_client(handler)
        result = await client.set_slack_trigger_config("a1", "t1", {"allow_dms": True})
        assert seen["method"] == "PUT"
        assert seen["path"] == "/agents/a1/triggers/t1/slack-config"
        assert seen["body"] == {"allow_dms": True}
        assert result == _SLACK_CONFIG

    def test_deprecated_input_is_still_sent(self) -> None:
        # `input` was dropped from the API, which now ignores it. The method
        # passes the body through untouched, so a caller that still sets it
        # keeps working rather than failing client-side.
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, _SLACK_CONFIG))
        client.set_slack_trigger_config("a1", "t1", {"input": "{{metadata.q}}"})
        assert seen["body"] == {"input": "{{metadata.q}}"}


# ---------------------------------------------------------------------------
# 2026-11-04 sync: trigger metadata keys, knowledge-base metadata-key stats
# ---------------------------------------------------------------------------

_METADATA_KEYS = [
    {"key": "topic", "origin": "custom", "required": True},
    {"key": "trigger_type", "origin": "system", "required": False},
]

_METADATA_KEYS_RESPONSE = {
    "agent_id": "0b6f2a4e-3c1d-4e5f-8a9b-1c2d3e4f5a6b",
    "trigger_id": "7d8e9f0a-1b2c-4d3e-9f4a-5b6c7d8e9f0a",
    "metadata_keys": _METADATA_KEYS,
    "declarable_keys": [
        {"key": "trigger_type", "origin": "system", "always_present": True}
    ],
    "accepts_any_source_key": False,
    "warnings": [],
}

_KB_METADATA_KEY_STATS = {
    "knowledge_base_id": "kb1",
    "windows": [
        {
            "window": "all_time",
            "since": None,
            "total_items": 12,
            "keys": [
                {
                    "key": "author",
                    "items": 10,
                    "distinct_values": 2,
                    "top_values": [{"value": "Ada", "items": 7}],
                }
            ],
        },
        {
            "window": "last_7_days",
            "since": "2026-10-29T00:00:00+00:00",
            "total_items": 0,
            "keys": [],
        },
    ],
}

_METADATA_KEY_CALLS: list[
    tuple[str, tuple[Any, ...], str, str, Any, dict[str, Any], type[Any]]
] = [
    (
        "get_metadata_keys",
        ("a1", "t1"),
        "GET",
        "/agents/a1/triggers/t1/metadata-keys",
        None,
        _METADATA_KEYS_RESPONSE,
        MetadataKeysResponse,
    ),
    (
        "set_metadata_keys",
        ("a1", "t1", _METADATA_KEYS),
        "PUT",
        "/agents/a1/triggers/t1/metadata-keys",
        {"metadata_keys": _METADATA_KEYS},
        _METADATA_KEYS_RESPONSE,
        MetadataKeysResponse,
    ),
    (
        # An empty declaration is sent as an empty list, not dropped.
        "set_metadata_keys",
        ("a1", "t1", []),
        "PUT",
        "/agents/a1/triggers/t1/metadata-keys",
        {"metadata_keys": []},
        {**_METADATA_KEYS_RESPONSE, "metadata_keys": []},
        MetadataKeysResponse,
    ),
    (
        "get_knowledge_base_metadata_key_stats",
        ("kb1",),
        "GET",
        "/knowledge_bases/kb1/metadata-key-stats",
        None,
        _KB_METADATA_KEY_STATS,
        KnowledgeBaseMetadataKeyStats,
    ),
]


class TestMetadataKeys:
    @pytest.mark.parametrize(
        ("name", "args", "verb", "path", "body", "response", "model"),
        _METADATA_KEY_CALLS,
    )
    def test_request(
        self,
        name: str,
        args: tuple[Any, ...],
        verb: str,
        path: str,
        body: Any,
        response: dict[str, Any],
        model: type[Any],
    ) -> None:
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, response))
        result = getattr(client, name)(*args)
        assert seen == {"method": verb, "path": path, "query": [], "body": body}
        assert isinstance(result, model)
        assert result.to_dict() == response

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("name", "args", "verb", "path", "body", "response", "model"),
        _METADATA_KEY_CALLS,
    )
    async def test_request_async(
        self,
        name: str,
        args: tuple[Any, ...],
        verb: str,
        path: str,
        body: Any,
        response: dict[str, Any],
        model: type[Any],
    ) -> None:
        seen: dict[str, Any] = {}
        client = _async_client(_recording_handler(seen, response))
        result = await getattr(client, name)(*args)
        assert seen == {"method": verb, "path": path, "query": [], "body": body}
        assert isinstance(result, model)
        assert result.to_dict() == response

    def test_typed_fields(self) -> None:
        client = _sync_client(lambda req: _json_response(_METADATA_KEYS_RESPONSE))
        keys = client.get_metadata_keys("a1", "t1")
        assert keys.metadata_keys[0].key == "topic"
        assert keys.metadata_keys[0].origin == MetadataOrigin.CUSTOM
        assert keys.metadata_keys[0].required is True
        assert keys.declarable_keys[0].always_present is True

        client = _sync_client(lambda req: _json_response(_KB_METADATA_KEY_STATS))
        stats = client.get_knowledge_base_metadata_key_stats("kb1")
        assert stats.windows[0].since is None
        assert stats.windows[0].keys[0].top_values[0].value == "Ada"
        assert stats.windows[1].since is not None

    @pytest.mark.asyncio
    async def test_async_undecodable_body_raises_seclai_error(self) -> None:
        from seclai import SeclaiError

        client = _async_client(lambda req: _json_response({"agent_id": "a1"}))
        with pytest.raises(SeclaiError):
            await client.set_metadata_keys("a1", "t1", [])


# Each declared query filter: (method, positional args, kwargs, path, the query
# the kwargs add, and the query the call sends when none of them is passed).
_QUERY_FILTERS: list[
    tuple[str, tuple[str, ...], dict[str, Any], str, dict[str, str], dict[str, str]]
] = [
    (
        "list_evaluation_results",
        ("c1",),
        {
            "status": "failed",
            "flagged_only": True,
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        "/agents/evaluation-criteria/c1/results",
        {
            "status": "failed",
            "flagged_only": "true",
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        {"page": "1", "limit": "50"},
    ),
    (
        "list_compatible_runs",
        ("c1",),
        {"started_after": "2026-10-01T00:00:00Z"},
        "/agents/evaluation-criteria/c1/compatible-runs",
        {"started_after": "2026-10-01T00:00:00Z"},
        {"page": "1", "limit": "50"},
    ),
    (
        "list_agent_evaluation_results",
        ("a1",),
        {
            "status": "passed",
            "step": "s1",
            "flagged_only": False,
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        "/agents/a1/evaluation-results",
        {
            "status": "passed",
            "step": "s1",
            "flagged_only": "false",
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        {"page": "1", "limit": "50"},
    ),
    (
        "list_evaluation_runs",
        ("a1",),
        {
            "status": "completed",
            "step": "s1",
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        "/agents/a1/evaluation-runs",
        {
            "status": "completed",
            "step": "s1",
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        {"page": "1", "limit": "50"},
    ),
    (
        "get_non_manual_evaluation_summary",
        ("a1",),
        {"days": 7, "start_date": "2026-10-01", "end_date": "2026-10-07"},
        "/agents/evaluation-results/non-manual-summary",
        {"days": "7", "start_date": "2026-10-01", "end_date": "2026-10-07"},
        {"agent_id": "a1"},
    ),
    (
        "get_ai_assistant_memory_bank_history",
        (),
        {"limit": 10, "offset": 5},
        "/ai-assistant/memory-bank/last-conversation",
        {"limit": "10", "offset": "5"},
        {},
    ),
    (
        "get_memory_bank_ai_last_conversation",
        (),
        {"limit": 10, "offset": 5},
        "/memory_banks/ai-assistant/last-conversation",
        {"limit": "10", "offset": "5"},
        {},
    ),
    (
        "list_governance_ai_conversations",
        (),
        {"limit": 3},
        "/governance/ai-assistant/conversations",
        {"limit": "3"},
        {},
    ),
    (
        "list_alerts",
        (),
        {
            "agent_id": "a1",
            "source_connection_id": "s1",
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        "/alerts",
        {
            "agent_id": "a1",
            "source_connection_id": "s1",
            "time_from": "2026-10-01T00:00:00Z",
            "time_to": "2026-10-31T00:00:00Z",
        },
        {"page": "1", "limit": "50"},
    ),
    (
        "list_alert_configs",
        (),
        {"agent_id": "a1", "source_connection_id": "s1", "scope": "source"},
        "/alerts/configs",
        {"agent_id": "a1", "source_connection_id": "s1", "scope": "source"},
        {"page": "1", "limit": "50"},
    ),
    (
        "list_organization_alert_preferences",
        (),
        {"organization_id": "o1", "include_defaults": True},
        "/alerts/organization-preferences/list",
        {"organization_id": "o1", "include_defaults": "true"},
        {},
    ),
    (
        "list_model_alerts",
        (),
        {"agent_id": "a1", "unread_only": True},
        "/models/alerts",
        {"agent_id": "a1", "unread_only": "true"},
        {"offset": "0", "limit": "50"},
    ),
    (
        "list_memory_banks",
        (),
        {"type": "conversation"},
        "/memory_banks",
        {"type": "conversation"},
        {"page": "1", "limit": "50", "sort": "created_at", "order": "desc"},
    ),
    (
        "get_memory_bank_stats",
        ("mb1",),
        {"days": 14, "start_date": "2026-10-01", "end_date": "2026-10-14"},
        "/memory_banks/mb1/stats",
        {"days": "14", "start_date": "2026-10-01", "end_date": "2026-10-14"},
        {},
    ),
    (
        "get_model_recommendations",
        ("m1",),
        {
            "require_tool_use": True,
            "require_structured_output": False,
            "require_thinking": True,
            "min_context_tokens": 100000,
            "min_output_tokens": 8000,
        },
        "/models/m1/recommendations",
        {
            "require_tool_use": "true",
            "require_structured_output": "false",
            "require_thinking": "true",
            "min_context_tokens": "100000",
            "min_output_tokens": "8000",
        },
        {},
    ),
    (
        "list_models",
        (),
        {"supports_input_media": "image", "supports_output_media": "audio/mpeg"},
        "/models",
        {"supports_input_media": "image", "supports_output_media": "audio/mpeg"},
        {},
    ),
    (
        "list_solutions",
        (),
        {"search": "billing"},
        "/solutions",
        {"search": "billing"},
        {"page": "1", "limit": "50", "sort": "created_at", "order": "desc"},
    ),
]

_FILTER_IDS = [case[0] for case in _QUERY_FILTERS]


class TestDeclaredQueryFilters:
    """Every query param the spec declares on these endpoints is sent as given."""

    @pytest.mark.parametrize(
        "name,args,kwargs,path,added,default", _QUERY_FILTERS, ids=_FILTER_IDS
    )
    def test_sends_filters(
        self,
        name: str,
        args: tuple[str, ...],
        kwargs: dict[str, Any],
        path: str,
        added: dict[str, str],
        default: dict[str, str],
    ) -> None:
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, {"data": []}))
        getattr(client, name)(*args, **kwargs)
        assert seen["method"] == "GET"
        assert seen["path"] == path
        assert dict(seen["query"]) == {**default, **added}

    @pytest.mark.parametrize(
        "name,args,kwargs,path,added,default", _QUERY_FILTERS, ids=_FILTER_IDS
    )
    def test_unset_filters_leave_the_request_unchanged(
        self,
        name: str,
        args: tuple[str, ...],
        kwargs: dict[str, Any],
        path: str,
        added: dict[str, str],
        default: dict[str, str],
    ) -> None:
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, {"data": []}))
        getattr(client, name)(*args)
        assert seen["path"] == path
        assert dict(seen["query"]) == default

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "name,args,kwargs,path,added,default", _QUERY_FILTERS, ids=_FILTER_IDS
    )
    async def test_async_sends_filters(
        self,
        name: str,
        args: tuple[str, ...],
        kwargs: dict[str, Any],
        path: str,
        added: dict[str, str],
        default: dict[str, str],
    ) -> None:
        seen: dict[str, Any] = {}
        sync_handler: Callable[[httpx.Request], httpx.Response] = _recording_handler(
            seen, {"data": []}
        )

        async def handler(req: httpx.Request) -> httpx.Response:
            return sync_handler(req)

        client = _async_client(handler)
        await getattr(client, name)(*args, **kwargs)
        assert seen["method"] == "GET"
        assert seen["path"] == path
        assert dict(seen["query"]) == {**default, **added}

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "name,args,kwargs,path,added,default", _QUERY_FILTERS, ids=_FILTER_IDS
    )
    async def test_async_unset_filters_leave_the_request_unchanged(
        self,
        name: str,
        args: tuple[str, ...],
        kwargs: dict[str, Any],
        path: str,
        added: dict[str, str],
        default: dict[str, str],
    ) -> None:
        seen: dict[str, Any] = {}
        sync_handler: Callable[[httpx.Request], httpx.Response] = _recording_handler(
            seen, {"data": []}
        )

        async def handler(req: httpx.Request) -> httpx.Response:
            return sync_handler(req)

        client = _async_client(handler)
        await getattr(client, name)(*args)
        assert seen["path"] == path
        assert dict(seen["query"]) == default

    def test_non_manual_summary_without_agent_is_account_wide(self) -> None:
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, {}))
        client.get_non_manual_evaluation_summary(days=7)
        assert seen["path"] == "/agents/evaluation-results/non-manual-summary"
        assert dict(seen["query"]) == {"days": "7"}

    @pytest.mark.asyncio
    async def test_async_non_manual_summary_without_agent_is_account_wide(
        self,
    ) -> None:
        seen: dict[str, Any] = {}
        sync_handler: Callable[[httpx.Request], httpx.Response] = _recording_handler(
            seen, {}
        )

        async def handler(req: httpx.Request) -> httpx.Response:
            return sync_handler(req)

        client = _async_client(handler)
        await client.get_non_manual_evaluation_summary()
        assert seen["path"] == "/agents/evaluation-results/non-manual-summary"
        assert dict(seen["query"]) == {}


# ---------------------------------------------------------------------------
# Read-modify-write: the setters take the models their getters return
# ---------------------------------------------------------------------------


class TestSettersAcceptModels:
    def test_set_metadata_keys_round_trip(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            if req.method == "GET":
                return _json_response(_METADATA_KEYS_RESPONSE)
            response: httpx.Response = _recording_handler(
                seen, _METADATA_KEYS_RESPONSE
            )(req)
            return response

        client = _sync_client(handler)
        keys = client.get_metadata_keys("a1", "t1")
        keys.metadata_keys[0].required = False
        updated = client.set_metadata_keys("a1", "t1", keys.metadata_keys)
        # The README's check, with `Unset` from the public package.
        assert {"Unset", "UNSET"} <= set(seclai.__all__)
        assert not isinstance(updated.warnings, seclai.Unset)
        assert seen["body"] == {
            "metadata_keys": [
                {"key": "topic", "origin": "custom", "required": False},
                {"key": "trigger_type", "origin": "system", "required": False},
            ]
        }

    @pytest.mark.asyncio
    async def test_set_metadata_keys_round_trip_async(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            if req.method == "GET":
                return _json_response(_METADATA_KEYS_RESPONSE)
            response: httpx.Response = _recording_handler(
                seen, _METADATA_KEYS_RESPONSE
            )(req)
            return response

        client = _async_client(handler)
        keys = await client.get_metadata_keys("a1", "t1")
        await client.set_metadata_keys("a1", "t1", keys.metadata_keys)
        assert seen["body"] == {"metadata_keys": _METADATA_KEYS}

    def test_set_accepted_attachments_round_trip(self) -> None:
        response = {
            "agent_id": "0b6f2a4e-3c1d-4e5f-8a9b-1c2d3e4f5a6b",
            "trigger_id": "7d8e9f0a-1b2c-4d3e-9f4a-5b6c7d8e9f0a",
            "accepted_attachments": [{"name": "invoice", "min": 1}],
        }
        seen: dict[str, Any] = {}
        client = _sync_client(_recording_handler(seen, response))
        first = client.set_accepted_attachments("a1", "t1", [{"name": "invoice"}])
        client.set_accepted_attachments("a1", "t1", first.accepted_attachments)
        assert seen["body"] == {
            "accepted_attachments": [
                first.accepted_attachments[0].to_dict(),
            ]
        }
        assert seen["body"]["accepted_attachments"][0]["name"] == "invoice"

    @pytest.mark.asyncio
    async def test_set_accepted_attachments_round_trip_async(self) -> None:
        response = {
            "agent_id": "0b6f2a4e-3c1d-4e5f-8a9b-1c2d3e4f5a6b",
            "trigger_id": "7d8e9f0a-1b2c-4d3e-9f4a-5b6c7d8e9f0a",
            "accepted_attachments": [{"name": "invoice", "min": 1}],
        }
        seen: dict[str, Any] = {}
        client = _async_client(_recording_handler(seen, response))
        first = await client.set_accepted_attachments("a1", "t1", [{"name": "invoice"}])
        await client.set_accepted_attachments("a1", "t1", first.accepted_attachments)
        assert seen["body"]["accepted_attachments"][0]["name"] == "invoice"


# ---------------------------------------------------------------------------
# run_agent_and_poll(return_on_result=...)
# ---------------------------------------------------------------------------


def _run(status: str, *, reported: bool) -> dict[str, Any]:
    return {
        "attempts": [],
        "credits": None,
        "error_count": 0,
        "input": None,
        "output": "answer" if reported else None,
        "priority": False,
        "run_id": "run_1",
        "status": status,
        "result_reported_at": "2026-11-05T00:00:00Z" if reported else None,
    }


def _poll_handler(polls: list[dict[str, Any]], seen: list[str]) -> Any:
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(f"{req.method} {req.url.path}")
        if req.method == "POST":
            return _json_response(_run("pending", reported=False))
        return _json_response(polls.pop(0))

    return handler


_POLLS = [
    _run("processing", reported=True),
    _run("completed", reported=True),
]


class TestRunAgentAndPollReturnOnResult:
    def test_returns_on_result(self) -> None:
        seen: list[str] = []
        client = _sync_client(_poll_handler(list(_POLLS), seen))
        run = client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), poll_interval=0, return_on_result=True
        )
        assert run.status == "processing"
        assert run.output == "answer"
        assert seen == ["POST /agents/a1/runs", "GET /agents/runs/run_1"]

    def test_default_waits_for_terminal_status(self) -> None:
        seen: list[str] = []
        client = _sync_client(_poll_handler(list(_POLLS), seen))
        run = client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), poll_interval=0
        )
        assert run.status == "completed"
        assert len(seen) == 3

    @staticmethod
    def _terminal_at_once(seen: list[str]) -> Any:
        def handler(req: httpx.Request) -> httpx.Response:
            seen.append(f"{req.method} {req.url.path}?{req.url.query.decode()}")
            run = _run("completed", reported=True)
            if req.method == "GET":
                run["output"] = "with steps"
            return _json_response(run)

        return handler

    @pytest.mark.parametrize("return_on_result", [False, True])
    def test_step_outputs_fetch_the_run_even_if_the_start_is_terminal(
        self, return_on_result: bool
    ) -> None:
        seen: list[str] = []
        client = _sync_client(self._terminal_at_once(seen))
        run = client.run_agent_and_poll(
            "a1",
            AgentRunRequest(input_="hi"),
            poll_interval=0,
            include_step_outputs=True,
            return_on_result=return_on_result,
        )
        assert run.output == "with steps"
        assert seen == [
            "POST /agents/a1/runs?",
            "GET /agents/runs/run_1?include_step_outputs=true",
        ]

    def test_without_step_outputs_a_terminal_start_ends_the_poll(self) -> None:
        seen: list[str] = []
        client = _sync_client(self._terminal_at_once(seen))
        run = client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), poll_interval=0
        )
        assert run.output == "answer"
        assert seen == ["POST /agents/a1/runs?"]

    @staticmethod
    def _pending_start(seen: list[str]) -> Any:
        def handler(req: httpx.Request) -> httpx.Response:
            seen.append(f"{req.method} {req.url.path}?{req.url.query.decode()}")
            if req.method == "POST":
                return _json_response(_run("pending", reported=False))
            return _json_response(_run("completed", reported=True))

        return handler

    def test_step_outputs_add_no_fetch_when_the_start_is_pending(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[str] = []
        monkeypatch.setattr(time, "sleep", lambda s: seen.append("sleep"))
        client = _sync_client(self._pending_start(seen))
        run = client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), include_step_outputs=True
        )
        assert run.status == "completed"
        # The loop's own fetch, after the first interval; none before it.
        assert seen == [
            "POST /agents/a1/runs?",
            "sleep",
            "GET /agents/runs/run_1?include_step_outputs=true",
        ]

    @pytest.mark.asyncio
    async def test_step_outputs_add_no_fetch_when_the_start_is_pending_async(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[str] = []

        async def fake_sleep(seconds: float) -> None:
            seen.append("sleep")

        monkeypatch.setattr(asyncio, "sleep", fake_sleep)
        client = _async_client(self._pending_start(seen))
        run = await client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), include_step_outputs=True
        )
        assert run.status == "completed"
        assert seen == [
            "POST /agents/a1/runs?",
            "sleep",
            "GET /agents/runs/run_1?include_step_outputs=true",
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("return_on_result", [False, True])
    async def test_step_outputs_fetch_the_run_even_if_the_start_is_terminal_async(
        self, return_on_result: bool
    ) -> None:
        seen: list[str] = []
        client = _async_client(self._terminal_at_once(seen))
        run = await client.run_agent_and_poll(
            "a1",
            AgentRunRequest(input_="hi"),
            poll_interval=0,
            include_step_outputs=True,
            return_on_result=return_on_result,
        )
        assert run.output == "with steps"
        assert seen == [
            "POST /agents/a1/runs?",
            "GET /agents/runs/run_1?include_step_outputs=true",
        ]

    @pytest.mark.asyncio
    async def test_returns_on_result_async(self) -> None:
        seen: list[str] = []
        client = _async_client(_poll_handler(list(_POLLS), seen))
        run = await client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), poll_interval=0, return_on_result=True
        )
        assert run.status == "processing"
        assert seen == ["POST /agents/a1/runs", "GET /agents/runs/run_1"]


# ---------------------------------------------------------------------------
# 2026-11-19 sync: include_commentary, and the cancelled run status
# ---------------------------------------------------------------------------


class TestIncludeCommentary:
    def test_stream_request_sends_include_commentary(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=b"event: stream_commentary\n"
                b'data: {"phase": "commentary", "message": 1, "text": "Looking"}\n\n'
                b'event: done\ndata: {"run_id": "r1"}\n\n',
                headers={"content-type": "text/event-stream"},
            )

        client = _sync_client(handler)
        events = list(
            client.run_streaming_agent(
                "a1", AgentRunStreamRequest(input="hi", include_commentary=True)
            )
        )
        assert seen["body"] == {"input": "hi", "include_commentary": True}
        assert events == [
            (
                "stream_commentary",
                {"phase": "commentary", "message": 1, "text": "Looking"},
            ),
            ("done", {"run_id": "r1"}),
        ]

    def test_sync_wait_drops_include_commentary(self) -> None:
        seen: dict[str, Any] = {}

        def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=TestStreamAndWaitDropsReasoning._DONE,
                headers={"content-type": "text/event-stream"},
            )

        client = _sync_client(handler)
        body = AgentRunStreamRequest(
            input="hi", include_commentary=True, include_reasoning=True
        )
        run = client.run_streaming_agent_and_wait("a1", body)
        assert run.run_id == "r1"
        assert seen["body"] == {"input": "hi"}
        assert body["include_commentary"] is True

    @pytest.mark.asyncio
    async def test_async_wait_drops_include_commentary(self) -> None:
        seen: dict[str, Any] = {}

        async def handler(req: httpx.Request) -> httpx.Response:
            seen["body"] = json.loads(req.content)
            return httpx.Response(
                status_code=200,
                content=TestStreamAndWaitDropsReasoning._DONE,
                headers={"content-type": "text/event-stream"},
            )

        client = _async_client(handler)
        body = AgentRunStreamRequest(
            input="hi", include_commentary=True, include_reasoning=True
        )
        run = await client.run_streaming_agent_and_wait("a1", body)
        assert run.run_id == "r1"
        assert seen["body"] == {"input": "hi"}
        assert body["include_commentary"] is True


class TestRunAgentAndPollCancelled:
    # A second GET would pop from an empty list and fail the test, so these
    # also prove the poll stops at "cancelled" rather than polling on.
    def test_cancelled_ends_the_poll(self) -> None:
        seen: list[str] = []
        client = _sync_client(_poll_handler([_run("cancelled", reported=False)], seen))
        run = client.run_agent_and_poll(
            "a1", AgentRunRequest(input_="hi"), poll_interval=0
        )
        assert run.status == "cancelled"
        assert seen == ["POST /agents/a1/runs", "GET /agents/runs/run_1"]

    @pytest.mark.asyncio
    async def test_cancelled_ends_the_poll_async(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async def fake_sleep(seconds: float) -> None:
            return None

        monkeypatch.setattr(asyncio, "sleep", fake_sleep)
        seen: list[str] = []
        client = _async_client(_poll_handler([_run("cancelled", reported=False)], seen))
        run = await client.run_agent_and_poll("a1", AgentRunRequest(input_="hi"))
        assert run.status == "cancelled"
        assert seen == ["POST /agents/a1/runs", "GET /agents/runs/run_1"]

    @pytest.mark.parametrize("return_on_result", [False, True])
    def test_a_cancelled_start_with_step_outputs_is_fetched_once(
        self, return_on_result: bool
    ) -> None:
        seen: list[str] = []

        def handler(req: httpx.Request) -> httpx.Response:
            seen.append(f"{req.method} {req.url.path}")
            # Fail rather than loop if the poll does not stop at "cancelled".
            assert len(seen) <= 2, seen
            return _json_response(_run("cancelled", reported=False))

        client = _sync_client(handler)
        run = client.run_agent_and_poll(
            "a1",
            AgentRunRequest(input_="hi"),
            poll_interval=0,
            include_step_outputs=True,
            return_on_result=return_on_result,
        )
        assert run.status == "cancelled"
        assert seen == ["POST /agents/a1/runs", "GET /agents/runs/run_1"]


# ---------------------------------------------------------------------------
# download_agent_run_attachment byte ranges
# ---------------------------------------------------------------------------

_RANGE_FORMS = [
    ({"range_start": 0, "range_end": 1023}, "bytes=0-1023"),
    ({"range_start": 5, "range_end": 5}, "bytes=5-5"),
    ({"range_start": 1024}, "bytes=1024-"),
    ({"range_suffix": 500}, "bytes=-500"),
]

_BAD_RANGES = [
    {"range_end": 10},
    {"range_start": 10, "range_end": 9},
    {"range_start": -1},
    {"range_suffix": 0},
    {"range_suffix": -5},
    {"range_suffix": 5, "range_start": 0},
    {"range_suffix": 5, "range_end": 9},
    {"range_start": True},
    {"range_start": 1.5},
]


def _range_handler(seen: list[httpx.Request], status: int = 206) -> Any:
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if status == 416:
            return httpx.Response(
                416, headers={"content-range": "bytes */10"}, content=b""
            )
        headers = {"accept-ranges": "bytes"}
        if status == 206:
            headers["content-range"] = "bytes 0-3/10"
        return httpx.Response(status, headers=headers, content=b"abcd")

    return handler


class TestDownloadAgentRunAttachmentRange:
    @pytest.mark.parametrize(("kwargs", "header"), _RANGE_FORMS)
    def test_sends_one_byte_range(
        self, kwargs: dict[str, Any], header: str | None
    ) -> None:
        seen: list[httpx.Request] = []
        client = _sync_client(_range_handler(seen))
        resp = client.download_agent_run_attachment("r1", "att1", **kwargs)
        try:
            assert resp.status_code == 206
            assert resp.read() == b"abcd"
        finally:
            resp.close()
        assert seen[0].url.path == "/v2/agent-runs/r1/attachments/att1"
        assert seen[0].headers.get("range") == header

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("kwargs", "header"), _RANGE_FORMS)
    async def test_sends_one_byte_range_async(
        self, kwargs: dict[str, Any], header: str | None
    ) -> None:
        seen: list[httpx.Request] = []
        client = _async_client(_range_handler(seen))
        resp = await client.download_agent_run_attachment("r1", "att1", **kwargs)
        try:
            assert resp.status_code == 206
            assert await resp.aread() == b"abcd"
        finally:
            await resp.aclose()
        assert seen[0].headers.get("range") == header

    @pytest.mark.parametrize("kwargs", _BAD_RANGES)
    def test_refuses_an_invalid_range_without_sending(
        self, kwargs: dict[str, Any]
    ) -> None:
        seen: list[httpx.Request] = []
        client = _sync_client(_range_handler(seen))
        with pytest.raises(ValueError):
            client.download_agent_run_attachment("r1", "att1", **kwargs)
        assert seen == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize("kwargs", _BAD_RANGES)
    async def test_refuses_an_invalid_range_without_sending_async(
        self, kwargs: dict[str, Any]
    ) -> None:
        seen: list[httpx.Request] = []
        client = _async_client(_range_handler(seen))
        with pytest.raises(ValueError):
            await client.download_agent_run_attachment("r1", "att1", **kwargs)
        assert seen == []

    def test_unsatisfiable_range_raises_416(self) -> None:
        from seclai import SeclaiAPIStatusError

        seen: list[httpx.Request] = []
        client = _sync_client(_range_handler(seen, status=416))
        with pytest.raises(SeclaiAPIStatusError) as exc:
            client.download_agent_run_attachment("r1", "att1", range_start=10)
        assert exc.value.status_code == 416
        assert exc.value.headers["Content-Range"] == "bytes */10"

    @pytest.mark.asyncio
    async def test_unsatisfiable_range_raises_416_async(self) -> None:
        from seclai import SeclaiAPIStatusError

        seen: list[httpx.Request] = []
        client = _async_client(_range_handler(seen, status=416))
        with pytest.raises(SeclaiAPIStatusError) as exc:
            await client.download_agent_run_attachment("r1", "att1", range_start=10)
        assert exc.value.status_code == 416
        assert exc.value.headers["content-range"] == "bytes */10"

    def test_no_range_arguments_add_no_range_header(self) -> None:
        seen: list[httpx.Request] = []
        client = _sync_client(_range_handler(seen, status=200))
        resp = client.download_agent_run_attachment("r1", "att1")
        resp.close()
        assert resp.status_code == 200
        assert "range" not in seen[0].headers

    @pytest.mark.asyncio
    async def test_no_range_arguments_add_no_range_header_async(self) -> None:
        seen: list[httpx.Request] = []
        client = _async_client(_range_handler(seen, status=200))
        resp = await client.download_agent_run_attachment("r1", "att1")
        await resp.aclose()
        assert resp.status_code == 200
        assert "range" not in seen[0].headers

    def test_range_is_sent_with_download_name(self) -> None:
        seen: list[httpx.Request] = []
        client = _sync_client(_range_handler(seen))
        client.download_agent_run_attachment(
            "r1", "att1", download_name="a.mp4", range_start=0, range_end=3
        ).close()
        assert seen[0].url.params["download_name"] == "a.mp4"
        assert seen[0].headers["range"] == "bytes=0-3"


# ---------------------------------------------------------------------------
# Response headers on status errors
# ---------------------------------------------------------------------------

_VALIDATION_422 = {
    "detail": [{"loc": ["query", "x"], "msg": "bad", "type": "value_error"}]
}


class TestStatusErrorHeaders:
    def test_json_request_error_carries_headers(self) -> None:
        from seclai import SeclaiAPIStatusError

        def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(
                503,
                headers={"Retry-After": "30"},
                json={"error": {"code": "database_unavailable"}},
            )

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            client.list_agents()
        assert exc.value.status_code == 503
        assert exc.value.headers["retry-after"] == "30"

    @pytest.mark.asyncio
    async def test_json_request_error_carries_headers_async(self) -> None:
        from seclai import SeclaiAPIStatusError

        async def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(
                503,
                headers={"Retry-After": "30"},
                json={"error": {"code": "database_unavailable"}},
            )

        client = _async_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            await client.list_agents()
        assert exc.value.headers["Retry-After"] == "30"

    def test_validation_error_carries_headers(self) -> None:
        from seclai import SeclaiAPIValidationError

        def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(
                422, headers={"X-Request-Id": "req-1"}, json=_VALIDATION_422
            )

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIValidationError) as exc:
            client.list_agents()
        assert exc.value.headers["x-request-id"] == "req-1"

    def test_streaming_run_error_carries_headers(self) -> None:
        from seclai import SeclaiAPIStatusError

        def handler(req: httpx.Request) -> httpx.Response:
            return httpx.Response(
                409, headers={"X-Request-Id": "req-2"}, json={"detail": "invalid"}
            )

        client = _sync_client(handler)
        with pytest.raises(SeclaiAPIStatusError) as exc:
            client.run_streaming_agent_and_wait("a1", AgentRunStreamRequest(input="x"))
        assert exc.value.status_code == 409
        assert exc.value.headers["x-request-id"] == "req-2"

    def test_headers_default_to_empty(self) -> None:
        from seclai import SeclaiAPIStatusError

        err = SeclaiAPIStatusError(
            message="m", status_code=500, method="GET", url="u", response_text=None
        )
        assert len(err.headers) == 0
