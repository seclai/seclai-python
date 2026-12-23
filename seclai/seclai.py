"""Seclai Python SDK.

This package provides two primary clients:

- `Seclai`: synchronous client (uses `httpx.Client`)
- `AsyncSeclai`: asynchronous client (uses `httpx.AsyncClient`)

Authentication
--------------
Pass `api_key=...` when constructing a client, or set `SECLAI_API_KEY`.

Configuration
-------------
Set `SECLAI_API_URL` to override the API base URL.

Errors
------
Convenience endpoint methods raise SDK exceptions instead of returning “error models”:

- `SeclaiAPIStatusError`: non-success HTTP status codes
- `SeclaiAPIValidationError`: validation error payloads (typically HTTP 422)

Quickstart
----------
Sync:

    from seclai import Seclai

    client = Seclai(api_key="...")
    run = client.run_agent("agent_123", body=...)

Async:

    from seclai import AsyncSeclai

    async with AsyncSeclai(api_key="...") as client:
        run = await client.run_agent("agent_123", body=...)
"""

import json
import logging
import mimetypes
import os
import re
import time
from collections.abc import (
    AsyncGenerator,
    Awaitable,
    Callable,
    Generator,
    Mapping,
    Sequence,
)
from dataclasses import dataclass
from http import HTTPStatus
from io import BytesIO
from pathlib import Path
from typing import (
    Any,
    BinaryIO,
    Literal,
    NotRequired,
    Self,
    TypedDict,
    TypeVar,
    cast,
    overload,
)
from urllib.parse import quote
from uuid import UUID

import httpx

from seclai._generated.client import Client as GeneratedClient
from seclai._generated.models.accepted_attachment_slot import AcceptedAttachmentSlot
from seclai._generated.models.accepted_attachments_response import (
    AcceptedAttachmentsResponse,
)
from seclai._generated.models.agent_run_list_response import AgentRunListResponse
from seclai._generated.models.agent_run_request import AgentRunRequest
from seclai._generated.models.agent_run_response import AgentRunResponse
from seclai._generated.models.agent_version_ledger_response import (
    AgentVersionLedgerResponse,
)
from seclai._generated.models.agent_version_list_response import (
    AgentVersionListResponse,
)
from seclai._generated.models.agent_version_promote_response import (
    AgentVersionPromoteResponse,
)
from seclai._generated.models.agent_version_tag_response import AgentVersionTagResponse
from seclai._generated.models.content_attachment_detail_response import (
    ContentAttachmentDetailResponse,
)
from seclai._generated.models.content_attachments_list_response import (
    ContentAttachmentsListResponse,
)
from seclai._generated.models.content_detail_response import ContentDetailResponse
from seclai._generated.models.content_embeddings_list_response import (
    ContentEmbeddingsListResponse,
)
from seclai._generated.models.email_source_rejection_list_response import (
    EmailSourceRejectionListResponse,
)
from seclai._generated.models.file_upload_response import FileUploadResponse
from seclai._generated.models.http_validation_error import HTTPValidationError
from seclai._generated.models.knowledge_base_metadata_key_stats import (
    KnowledgeBaseMetadataKeyStats,
)
from seclai._generated.models.metadata_key_declaration import MetadataKeyDeclaration
from seclai._generated.models.metadata_keys_response import MetadataKeysResponse
from seclai._generated.models.source_list_response import SourceListResponse
from seclai._generated.models.version_tag_name_list_response import (
    VersionTagNameListResponse,
)
from seclai._generated.types import UNSET, Unset
from seclai._generated.types import Response as OpenAPIResponse
from seclai.auth import (
    AuthState,
    resolve_auth_headers_async,
    resolve_auth_headers_sync,
    resolve_credential_chain,
)
from seclai.versions import validate_api_version

logger = logging.getLogger(__name__)


#: Recursive type alias for JSON-serializable values.
#: Used as the return type for methods that return raw JSON payloads.
JSONValue = dict[str, "JSONValue"] | list["JSONValue"] | str | int | float | bool | None


class AgentRunStreamRequest(TypedDict):
    """Request body for streaming agent runs.

    This matches the API schema for POST /agents/{agent_id}/runs/stream. Every
    key is optional, as in the schema: a run on an uploaded file can send only
    ``input_upload_id``.
    """

    input: NotRequired[str | None]
    metadata: NotRequired[dict[str, JSONValue] | None]
    #: Receive ``stream_reasoning`` events carrying the model's reasoning, for a
    #: ``prompt_call`` whose ``run_result`` enables ``show_reasoning``. Only
    #: :meth:`Seclai.run_streaming_agent` yields them;
    #: :meth:`Seclai.run_streaming_agent_and_wait` removes this key before
    #: sending, since it keeps only the ``init``, ``result`` and ``done`` events.
    include_reasoning: NotRequired[bool]
    #: Receive ``stream_commentary`` events (with ``phase``, ``message`` and
    #: ``text``) carrying the text a model on OpenAI's Responses API writes
    #: outside its final answer, for a ``prompt_call`` whose ``run_result``
    #: enables ``show_commentary``. Only :meth:`Seclai.run_streaming_agent`
    #: yields them; :meth:`Seclai.run_streaming_agent_and_wait` removes this key
    #: before sending, as it does ``include_reasoning``.
    include_commentary: NotRequired[bool]
    input_upload_id: NotRequired[str | None]
    input_upload_ids: NotRequired[list[str] | None]
    replay_of_run_id: NotRequired[str | None]
    #: The version of the agent to run instead of the live one: a version ID, a
    #: version tag, ``latest``, or ``live``. Anything but ``live`` requires a
    #: plan with agent versioning. Pass a ``UUID`` from a response as ``str()``.
    version_id: NotRequired[str | None]


#: Default API base URL. Override via the ``SECLAI_API_URL`` environment variable.
SECLAI_API_URL = os.getenv("SECLAI_API_URL", "https://seclai.com")


def unwrap_items(payload: Any, *legacy_keys: str) -> list[dict[str, Any]]:
    """Return the items of a version-gated list endpoint, whichever shape it used.

    Some endpoints key their list differently depending on the ``Seclai-Version``
    the request resolves to. On the legacy baseline it is a bare JSON array or a
    per-resource key (``configs``, ``alerts``, ``models`` and the like); from
    ``2026-07-27`` it is the canonical
    ``{"data": [...], "pagination": {...}}`` envelope. Both are live during the
    rollout, so reading only one breaks the day the other arrives.

    Args:
        payload: The decoded response body.
        legacy_keys: Per-resource keys this endpoint uses before ``2026-07-27``,
            tried in order after ``data``.

    Returns:
        The items. Never ``None`` — an explicit ``{"data": null}`` yields ``[]``.

    Raises:
        SeclaiError: If the payload is neither a list nor an object carrying one
            of the expected keys. Returning ``[]`` for an unrecognised envelope
            would report "no results" for what is really a shape the client
            cannot read, which is indistinguishable from a genuinely empty page.
    """
    if isinstance(payload, list):
        return cast(list[dict[str, Any]], payload)
    if isinstance(payload, dict):
        for key in ("data", *legacy_keys):
            if key in payload:
                items = payload[key]
                if items is None:
                    return []
                if isinstance(items, list):
                    return cast(list[dict[str, Any]], items)
                raise SeclaiError(
                    f"Expected a list under {key!r}, got {type(items).__name__}."
                )
        expected = ", ".join(repr(k) for k in ("data", *legacy_keys))
        raise SeclaiError(
            f"Unrecognised list response: expected a bare array or an object "
            f"with one of {expected}, got keys {sorted(payload)}."
        )
    raise SeclaiError(
        f"Unrecognised list response: expected a list or object, "
        f"got {type(payload).__name__}."
    )


#: The flat counters of a list that documents ``total``, ``page`` and ``limit``.
_PAGE_COUNTERS = ("total", "page", "limit")


def _keyed_list(payload: Any, key: str, flat: tuple[str, ...] = ()) -> dict[str, Any]:
    """Return a version-gated list as the object its method documents.

    The items sit under ``key`` on either shape and a ``flat`` counter the body
    lacks is filled from ``pagination``; ``data`` and ``pagination`` stay when
    the API sent them. Raises `SeclaiError` for a body that is not a list.
    """
    if isinstance(payload, list):
        return {key: payload}
    if not isinstance(payload, dict):
        raise SeclaiError(
            f"Unrecognised list response: expected a list or object, "
            f"got {type(payload).__name__}."
        )
    if isinstance(payload.get("data"), list):
        items = payload["data"]
    elif isinstance(payload.get(key), list):
        items = payload[key]
    elif "data" in payload and payload["data"] is None:
        items = []
    else:
        expected = ", ".join(repr(k) for k in dict.fromkeys(("data", key)))
        raise SeclaiError(
            f"Unrecognised list response: expected a bare array or an object "
            f"with a list under one of {expected}, got keys {sorted(payload)}."
        )
    body: dict[str, Any] = {**payload, key: items}
    pagination = body.get("pagination")
    if isinstance(pagination, dict):
        for counter in flat:
            if counter not in body and counter in pagination:
                body[counter] = pagination[counter]
    return body


class _PageWalk:
    """The stopping rule of ``paginate()``, fed one response at a time."""

    def __init__(self, *, limit: int, param_style: str) -> None:
        if param_style not in ("page", "offset"):
            raise ValueError(
                f"param_style must be 'page' or 'offset', not {param_style!r}"
            )
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError(f"limit must be a positive integer, not {limit!r}")
        self.finished = False
        self._limit = limit
        self._param_style = param_style
        self._page = 1
        self._yielded = 0
        self._previous: str | None = None

    def _next_params(self) -> dict[str, int]:
        """The query parameters that ask for the next page."""
        if self._param_style == "offset":
            # Items consumed, not pages × limit: they differ when the endpoint
            # returns more than `limit` per page.
            return {"offset": self._yielded, "limit": self._limit}
        return {"page": self._page, "limit": self._limit}

    def _accept(self, result: Any, items_key: str) -> list[dict[str, Any]] | None:
        """Return the page's items to yield, or ``None`` for a repeated page.

        Raises `SeclaiError` when a repeated page says more items exist.
        """
        items = unwrap_items(result, items_key)
        # Serialised before the caller sees the items, so mutating them later
        # cannot change what the next page is compared with.
        snapshot = json.dumps(items, sort_keys=True, default=repr)
        pagination = result.get("pagination") if isinstance(result, dict) else None
        if not isinstance(pagination, dict):
            pagination = {}
        has_next = pagination.get("has_next")
        flat_total = result.get("total") if isinstance(result, dict) else None
        total = next(
            (
                value
                for value in (pagination.get("total"), flat_total)
                # `bool` is an `int`; a `True` total would read as 1.
                if isinstance(value, int) and not isinstance(value, bool)
            ),
            None,
        )
        if snapshot == self._previous:
            if has_next is True or (total is not None and total > self._yielded):
                other = "offset" if self._param_style == "page" else "page"
                raise SeclaiError(
                    f"The endpoint returned the same page for a different "
                    f"{self._param_style!r} value while reporting more items. It "
                    f"probably pages by {other!r}: pass param_style={other!r}."
                )
            return None
        end = (self._page - 1) * self._limit + len(items)
        self._yielded += len(items)
        more_reported = has_next is True or (
            total is not None and total > self._yielded
        )
        self.finished = (
            isinstance(result, list)
            or len(items) < self._limit
            # Longer than asked: the endpoint ignored `limit`. That is the whole
            # collection unless the body itself says more exist.
            or (len(items) > self._limit and not more_reported)
            or has_next is False
            or (total is not None and end >= total)
        )
        self._previous = snapshot
        self._page += 1
        return items


def _empty_page(*, page: int, limit: int) -> dict[str, Any]:
    """The canonical envelope for a listing that matched nothing."""
    return {
        "data": [],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": 0,
            "pages": 0,
            "has_next": False,
            "has_prev": False,
        },
    }


#: Request keys that only ask for events ``run_streaming_agent_and_wait`` discards.
_DISCARDED_EVENT_KEYS = frozenset({"include_reasoning", "include_commentary"})

#: Agent run statuses that never change again. ``cancelled`` is reported from
#: ``Seclai-Version`` 2026-11-08; earlier versions show a cancelled run as ``failed``.
_TERMINAL_RUN_STATUSES = ("completed", "failed", "cancelled")


def _without_discarded_events(body: AgentRunStreamRequest) -> dict[str, Any]:
    """Return ``body`` without the keys that ask for reasoning or commentary events."""
    return {k: v for k, v in body.items() if k not in _DISCARDED_EVENT_KEYS}


#: One server-sent event: its name, its data decoded from JSON (``{"raw": ...}``
#: when that fails) and the data as sent.
_StreamEvent = tuple[str, dict[str, Any], str]

#: The run-snapshot events ``run_streaming_agent_and_wait`` reads, as released.
_WAIT_EVENTS = frozenset({"init", "result", "done"})


def _stream_deadline(timeout_seconds: float | None) -> float:
    """The ``time.monotonic()`` value a stream may be read until.

    ``None``, from ``Seclai(timeout=None)``, means no limit.
    """
    if timeout_seconds is None:
        return float("inf")
    return time.monotonic() + timeout_seconds


class _StreamDeadline(Exception):
    """The ``timeout`` of a streaming method passed while its stream was read."""


def _decode_event(event: str, raw: str) -> _StreamEvent:
    """Pair an event name with its data, decoded from JSON when it can be."""
    try:
        data = cast(dict[str, Any], json.loads(raw))
    except Exception:
        data = {"raw": raw}
    return (event, data, raw)


def _field_value(line: str, field: str) -> str:
    """The value of an SSE data line: one space after the colon is dropped."""
    value = line[len(field) :]
    return value[1:] if value.startswith(" ") else value


class _SseParser:
    """The one SSE parser of the agent-run streams, fed a line at a time.

    ``run_streaming_agent`` and ``run_streaming_agent_and_wait``, sync and
    async, all read their stream through it.
    """

    def __init__(self) -> None:
        self._event: str | None = None
        self._data: list[str] = []
        #: A field line of an event has been read and its blank line has not.
        self.in_event = False

    def feed(self, line: str) -> _StreamEvent | None:
        """Take one line; return the event a blank line completes, if any."""
        if line == "":
            return self.flush()
        if line.startswith(":"):
            return None  # a comment, such as a keepalive
        self.in_event = True
        if line.startswith("event:"):
            # Trimmed both sides, as released, so `event: done ` is `done`.
            self._event = line[len("event:") :].strip() or None
        elif line == "event":
            self._event = None  # no colon: the field with an empty value
        elif line.startswith("data:"):
            self._data.append(_field_value(line, "data:"))
        elif line == "data":
            self._data.append("")
        return None

    def flush(self) -> _StreamEvent | None:
        """Return the event read so far, if it has a name and data, and reset."""
        event, data = self._event, self._data
        self._event, self._data = None, []
        self.in_event = False
        if event is None or not data:
            return None
        return _decode_event(event, "\n".join(data))


_NEWLINE = re.compile(r"\r\n|\r|\n")


class _LineSplitter:
    """Split decoded text chunks into SSE lines, ended by CRLF, CR or LF."""

    def __init__(self) -> None:
        self._buffer = ""
        self._after_cr = False
        self._started = False

    def decode(self, text: str) -> list[str]:
        """Return the lines ``text`` completes; keep the partial last one."""
        if self._after_cr:
            self._after_cr = False
            if text.startswith("\n"):
                text = text[1:]  # the LF of a CRLF split across chunks
        if not self._started and text:
            self._started = True
            if text.startswith("\ufeff"):
                text = text[1:]  # a byte order mark opening the stream
        if not text:
            return []
        self._after_cr = text.endswith("\r")
        lines = _NEWLINE.split(self._buffer + text)
        self._buffer = lines.pop()
        return lines

    @property
    def empty(self) -> bool:
        """Whether no partial line is buffered."""
        return not self._buffer

    def flush(self) -> list[str]:
        """Return the final line, which had no line ending, if any."""
        line, self._buffer = self._buffer, ""
        return [line] if line else []


def _is_json_reply(response: httpx.Response) -> bool:
    """Whether a stream request was answered with plain JSON rather than SSE."""
    return "application/json" in response.headers.get("content-type", "")


def _iter_stream_events(
    response: httpx.Response, deadline: float, grace: float | None
) -> Generator[_StreamEvent]:
    """Yield the events of an open agent-run stream.

    A plain JSON reply is one ``done`` event carrying the run (the wait helper
    reads one that has neither finished nor, with ``return_on_result``,
    reported its result as a snapshot).

    The deadline (a ``time.monotonic()`` value) is checked after each chunk
    of the body is handled, against the time that chunk arrived, and only at
    an event boundary: no partial line is buffered and no event has begun
    (after a dispatched event or a comment such as a keepalive, or before any
    line). Passing it there raises :class:`_StreamDeadline`. So an event that
    has begun arriving, including in the first chunk after the deadline, is
    read to its end; one that starts after a chunk that ended at a boundary
    past the deadline is not read. An event in progress extends the read by
    at most ``grace`` (the call's timeout) past the deadline: after that the
    deadline fires whatever the parser holds. Time the caller spends
    handling a yielded event does not count: the clock stops from each yield
    until the generator resumes.

    At a transport error or the deadline, the event read so far, with the
    line read so far, is yielded (a cut JSON object shows as
    ``{"raw": ...}``), and the error is raised after it. At the end of the
    stream an event whose closing blank line never came is yielded too.
    """
    if _is_json_reply(response):
        response.read()
        yield _decode_event("done", response.text)
        return
    parser = _SseParser()
    lines = _LineSplitter()
    held_total = 0.0  # seconds the caller has held yielded events
    try:
        for text in response.iter_text():
            # The stream's own clock: time the caller holds an event is left out.
            arrived = time.monotonic() - held_total
            for line in lines.decode(text):
                event = parser.feed(line)
                if event is not None:
                    held = time.monotonic()
                    yield event
                    held_total += time.monotonic() - held
            if arrived > deadline and (
                (lines.empty and not parser.in_event)
                or arrived > deadline + (grace or 0.0)
            ):
                raise _StreamDeadline
        for line in lines.flush():
            event = parser.feed(line)
            if event is not None:
                yield event
    except (httpx.TransportError, _StreamDeadline):
        # The line read so far is fed in, and the event read so far yielded,
        # before the error is raised.
        for line in lines.flush():
            parser.feed(line)
        event = parser.flush()
        if event is not None:
            yield event
        raise
    event = parser.flush()
    if event is not None:
        yield event


async def _aiter_stream_events(
    response: httpx.Response, deadline: float, grace: float | None
) -> AsyncGenerator[_StreamEvent]:
    """Async twin of :func:`_iter_stream_events`."""
    if _is_json_reply(response):
        await response.aread()
        yield _decode_event("done", response.text)
        return
    parser = _SseParser()
    lines = _LineSplitter()
    held_total = 0.0  # seconds the caller has held yielded events
    # Closed here, not left to the event loop, when the caller stops early.
    chunks = cast(AsyncGenerator[str], response.aiter_text())
    try:
        async for text in chunks:
            # The stream's own clock: time the caller holds an event is left out.
            arrived = time.monotonic() - held_total
            for line in lines.decode(text):
                event = parser.feed(line)
                if event is not None:
                    held = time.monotonic()
                    yield event
                    held_total += time.monotonic() - held
            if arrived > deadline and (
                (lines.empty and not parser.in_event)
                or arrived > deadline + (grace or 0.0)
            ):
                raise _StreamDeadline
        for line in lines.flush():
            event = parser.feed(line)
            if event is not None:
                yield event
    except (httpx.TransportError, _StreamDeadline):
        # The line read so far is fed in, and the event read so far yielded,
        # before the error is raised.
        for line in lines.flush():
            parser.feed(line)
        event = parser.flush()
        if event is not None:
            yield event
        raise
    finally:
        await chunks.aclose()
    event = parser.flush()
    if event is not None:
        yield event


def _stream_error_text(data: dict[str, Any], raw: str) -> str:
    """The message of an ``error`` event: its ``message`` or ``error``, else its data."""
    if isinstance(data, dict):
        for key in ("message", "error"):
            value = data.get(key)
            if isinstance(value, str):
                return value
    return raw


def _event_run_id(data: dict[str, Any]) -> str | None:
    """The ``run_id`` an event carries, if any."""
    run_id = data.get("run_id") if isinstance(data, dict) else None
    return run_id if isinstance(run_id, str) else None


class _RunWait:
    """What ``run_streaming_agent_and_wait`` (sync and async) keeps of a stream."""

    def __init__(self, *, return_on_result: bool) -> None:
        self.return_on_result = return_on_result
        #: The ``init`` snapshot.
        self.latest: AgentRunResponse | None = None
        self.result: AgentRunResponse | None = None
        self.run_id: str | None = None
        #: Why the stream stopped before ``done``; ``None`` when it just ended.
        self.ending: str | None = None
        self.cause: BaseException | None = None
        #: Whether the server answered with plain JSON rather than SSE.
        self.json_reply = False
        #: A JSON reply carried a run that has not finished.
        self.json_unfinished = False

    def take(self, event: _StreamEvent) -> AgentRunResponse | None:
        """Handle one event; return the run to return, if any.

        An ``error`` or ``timeout`` event sets :attr:`ending`, after which the
        caller stops reading.
        """
        name, data, raw = event
        if name == "error":
            self.run_id = _event_run_id(data) or self.run_id
            self.ending = (
                f"The stream failed on the server ({_stream_error_text(data, raw)})"
            )
            return None
        if name == "timeout":
            self.run_id = _event_run_id(data) or self.run_id
            self.ending = "The server timed out the stream"
            return None
        if name not in _WAIT_EVENTS:
            return None
        try:
            run = AgentRunResponse.from_dict(data)
        except Exception:
            return None
        if name == "done":
            if self.json_reply and not (
                run.status in _TERMINAL_RUN_STATUSES
                or (self.return_on_result and run.result_reported_at)
            ):
                # A JSON reply is the run as it stands, not a final event.
                self.json_unfinished = True
                if run.result_reported_at:
                    self.result = run
                else:
                    self.latest = run
                return None
            return run
        if name == "result":
            self.result = run
            return run if self.return_on_result else None
        self.latest = run
        return None

    def finish(self, *, raise_on_incomplete: bool) -> AgentRunResponse:
        """Return the latest snapshot as released, or raise :class:`SeclaiStreamingError`."""
        snapshot = self.result if self.result is not None else self.latest
        if self.ending is None and not raise_on_incomplete and snapshot is not None:
            return snapshot  # as released
        outcome = (
            "the run had reported its result; read it from the error's `run`"
            if self.result is not None
            else "the run had not reported a result"
        )
        message = (
            f"The server answered with JSON for a run that has not finished: {outcome}."
            if self.ending is None and self.json_unfinished
            else f"{self.ending or 'The stream ended'} before the 'done' event: {outcome}."
        )
        raise SeclaiStreamingError(
            message,
            run_id=snapshot.run_id if snapshot is not None else self.run_id,
            run=snapshot,
        ) from self.cause


def _byte_range_headers(
    start: int | None, end: int | None, suffix: int | None
) -> dict[str, str] | None:
    """Build the ``Range`` header for one byte range, or ``None`` for the whole file.

    An invalid combination raises ``ValueError`` here, before anything is sent.
    """
    for name, value in (
        ("range_start", start),
        ("range_end", end),
        ("range_suffix", suffix),
    ):
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int)
        ):
            raise ValueError(f"{name} must be an int, not {value!r}")
    if suffix is not None:
        if start is not None or end is not None:
            raise ValueError(
                "range_suffix cannot be combined with range_start or range_end"
            )
        if suffix <= 0:
            raise ValueError(f"range_suffix must be positive, not {suffix}")
        return {"Range": f"bytes=-{suffix}"}
    if start is None:
        if end is not None:
            raise ValueError(
                "range_end needs range_start; use range_suffix for the last bytes"
            )
        return None
    if start < 0:
        raise ValueError(f"range_start must not be negative, not {start}")
    if end is None:
        return {"Range": f"bytes={start}-"}
    if end < start:
        raise ValueError(
            f"range_end ({end}) must not be less than range_start ({start})"
        )
    return {"Range": f"bytes={start}-{end}"}


def _path_segment(name: str) -> str:
    """Escape a caller-chosen name so it stays one segment of a request path.

    Raises `ValueError` for ``..``, which httpx resolves into a request for the
    parent resource, and for ``.`` and a blank name, which address the collection.
    """
    if name.strip() in ("", ".", ".."):
        raise ValueError(f"Not usable as a path segment: {name!r}.")
    return quote(name, safe="")


def _id_text(value: str | UUID | None) -> str | None:
    """A version ID as text: generated models hold some as ``UUID``."""
    return None if value is None else str(value)


def _version_options(
    *, auto_promote: bool | None, expected_change_id: str | UUID | None
) -> dict[str, Any]:
    """The version fields of a trigger-settings body, without the unset ones."""
    return _strip_none(
        {
            "auto_promote": auto_promote,
            "expected_change_id": _id_text(expected_change_id),
        }
    )


def _strip_none(params: dict[str, Any]) -> dict[str, Any]:
    """Remove keys with ``None`` values from a parameter dictionary."""
    return {k: v for k, v in params.items() if v is not None}


_ModelT = TypeVar("_ModelT")


def _expect_model(parsed: object, model: type[_ModelT]) -> _ModelT:
    """Narrow a generated-client result to the success model its caller declares.

    The generated union also carries each documented error body, which the
    status check before this call has already raised on.
    """
    if not isinstance(parsed, model):
        raise SeclaiError(
            f"Expected {model.__name__} in the response, got {type(parsed).__name__}."
        )
    return parsed


def _parse_model(payload: object, model: type[_ModelT]) -> _ModelT:
    """Decode a JSON response body returned by ``request`` into ``model``.

    A body that is not a JSON object, or does not fit the model, raises
    `SeclaiError` rather than the ``KeyError``/``TypeError`` the generated
    ``from_dict`` would, so ``except SeclaiError`` handlers still catch it.
    Its callers use ``request`` rather than the generated ``sync_detailed`` for
    that reason.
    """
    if not isinstance(payload, dict):
        raise SeclaiError(
            f"Expected a JSON object for {model.__name__}, got {type(payload).__name__}."
        )
    try:
        # Every generated model has a ``from_dict`` classmethod.
        return cast(_ModelT, cast(Any, model).from_dict(payload))
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise SeclaiError(f"Could not decode {model.__name__}: {e!r}") from e


class SeclaiError(Exception):
    """Base error for the Seclai SDK."""


class SeclaiConfigurationError(SeclaiError):
    """Raised when the client is misconfigured (e.g., missing API key)."""


class SeclaiAPIStatusError(SeclaiError):
    """Raised when the Seclai API returns a non-success status code.

    Attributes:
        status_code: HTTP status code returned by the API.
        method: HTTP method used for the request.
        url: Full request URL.
        response_text: Best-effort response body text, if available.
        headers: The response headers, matched case-insensitively; empty when
            unknown. A 416 from a ranged download carries the file size in
            ``Content-Range`` (``bytes */<size>``).
    """

    def __init__(
        self,
        *,
        message: str,
        status_code: int,
        method: str,
        url: str,
        response_text: str | None,
        headers: httpx.Headers | Mapping[str, str] | None = None,
    ) -> None:
        """Create a status error for a non-2xx API response."""
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.method = method
        self.url = url
        self.response_text = response_text
        self.headers = httpx.Headers(headers)


class SeclaiAPIValidationError(SeclaiAPIStatusError):
    """Raised when the API returns a validation error response (typically HTTP 422).

    Attributes:
        validation_error: Parsed validation details returned by the API.
    """

    def __init__(
        self,
        *,
        message: str,
        status_code: int,
        method: str,
        url: str,
        response_text: str | None,
        validation_error: HTTPValidationError,
        headers: httpx.Headers | Mapping[str, str] | None = None,
    ) -> None:
        """Initialize with validation error details."""
        super().__init__(
            message=message,
            status_code=status_code,
            method=method,
            url=url,
            response_text=response_text,
            headers=headers,
        )
        self.validation_error = validation_error


class SeclaiStreamingError(SeclaiError):
    """Raised when an error event is received during a streaming agent run.

    ``run_streaming_agent_and_wait`` also raises it when the run did not
    finish: on its timeout, on an ``error`` or ``timeout`` event from the
    server, and with ``raise_on_incomplete`` when the stream ends or is cut
    before the ``done`` event. ``run`` then holds the latest snapshot.

    Attributes:
        message: Human-readable error message from the stream.
        run_id: Agent run identifier, if available.
        run: The latest run snapshot received before the stream stopped: the
            ``result`` one if it arrived (its ``output`` is the answer), else
            the ``init`` one, else ``None``. Set only by
            ``run_streaming_agent_and_wait``.
    """

    def __init__(
        self,
        message: str,
        *,
        run_id: str | None = None,
        run: AgentRunResponse | None = None,
    ) -> None:
        """Initialize with stream error message, optional run ID and snapshot."""
        super().__init__(message)
        self.message = message
        self.run_id = run_id
        self.run = run


def _guess_mime_type(file_name: str | None) -> str | None:
    """Guess the MIME type from a filename, or return ``None``."""
    if not file_name:
        return None
    guessed, _ = mimetypes.guess_type(file_name)
    return guessed


def _resolve_api_key(api_key: str | None) -> str:
    """Resolve the API key from an explicit value or `SECLAI_API_KEY`.

    Raises:
        SeclaiConfigurationError: If no API key is provided or present in the environment.
    """
    resolved = (api_key or os.getenv("SECLAI_API_KEY") or "").strip()
    if not resolved:
        raise SeclaiConfigurationError(
            "Missing API key. Pass api_key=... or set SECLAI_API_KEY."
        )
    return resolved


@dataclass(frozen=True, slots=True)
class ClientOptions:
    """Resolved client configuration options.

    All values are resolved at construction time and immutable thereafter.

    Attributes:
        auth_state: Resolved authentication state.
        timeout: Request timeout in seconds.
        api_key_header: HTTP header name used to transmit the API key.
        default_headers: Extra headers included on every request.
        api_version: Dated API version sent as ``Seclai-Version``, or ``None``.
        allow_unknown_api_version: Whether a version this release was not built
            against is permitted, for the header and for ``update_api_version``.
    """

    auth_state: AuthState
    timeout: float
    api_key_header: str
    default_headers: Mapping[str, str]
    api_version: str | None = None
    allow_unknown_api_version: bool = False
    #: The timeout the caller passed, or ``UNSET`` if they left the default.
    explicit_timeout: float | None | Unset = UNSET


def _merge_headers(
    base: dict[str, str], overrides: Mapping[str, str] | None
) -> dict[str, str]:
    """Apply ``overrides`` onto ``base`` case-insensitively, in place.

    Header names are case-insensitive on the wire but dict keys are not, so a
    plain ``dict.update`` leaves two spellings of one header in the mapping;
    httpx then emits both and the server picks one arbitrarily.

    The match is recomputed per key rather than once up front: ``overrides`` may
    itself carry two spellings of one header, and a snapshot taken before the
    loop would not see the first of them being added.
    """
    if not overrides:
        return base
    for key, value in overrides.items():
        lowered = key.lower()
        for existing in [k for k in base if k.lower() == lowered]:
            del base[existing]
        base[key] = value
    return base


def _setdefault_header(headers: dict[str, str], name: str, value: str) -> None:
    """Set ``name`` only when no spelling of it is already present.

    ``dict.setdefault`` is case-sensitive, so a caller-supplied ``Accept`` would
    not stop the SDK adding its own lowercase ``accept`` and both would go out.
    """
    lowered = name.lower()
    if not any(k.lower() == lowered for k in headers):
        headers[name] = value


def _build_default_headers(
    *,
    auth_state: AuthState,
    default_headers: Mapping[str, str] | None,
    api_version: str | None = None,
) -> dict[str, str]:
    """Build default request headers including auth and user-agent."""
    headers: dict[str, str] = {
        "user-agent": "seclai-python",
    }
    # Add static auth headers (for api_key and bearer_static modes).
    # Dynamic modes (bearer_provider, sso) are resolved per-request.
    if auth_state.mode == "api_key":
        headers[auth_state.api_key_header] = auth_state.api_key  # type: ignore[assignment]
    elif auth_state.mode == "bearer_static":
        headers["authorization"] = f"Bearer {auth_state.access_token}"
    # X-Account-Id is only meaningful for bearer/SSO modes.
    # For api_key mode the key's account is always used.
    if auth_state.account_id and auth_state.mode in (
        "bearer_static",
        "bearer_provider",
        "sso",
    ):
        headers["x-account-id"] = auth_state.account_id
    # Omitted unless the caller opts in: with no header the account's pinned
    # baseline applies and responses keep the shapes this release was built
    # against, so upgrading the SDK alone never changes the wire contract.
    if api_version:
        headers["seclai-version"] = api_version
    return _merge_headers(headers, default_headers)


def _merge_request_headers(
    *,
    options: ClientOptions,
    request_headers: Mapping[str, str] | None,
    client_headers: httpx.Headers | None = None,
) -> dict[str, str]:
    """Merge client default headers with per-request overrides including dynamic auth."""
    merged = _build_default_headers(
        auth_state=options.auth_state,
        default_headers=options.default_headers,
        api_version=options.api_version,
    )
    # For dynamic auth modes, resolve per-request headers
    if options.auth_state.mode in ("bearer_provider", "sso"):
        try:
            auth_headers = resolve_auth_headers_sync(options.auth_state)
        except (RuntimeError, TypeError) as exc:
            raise SeclaiConfigurationError(str(exc)) from exc
        except Exception as exc:
            raise SeclaiConfigurationError(f"Auth resolution failed: {exc}") from exc
        _merge_headers(merged, auth_headers)
    _validate_request_version(options, request_headers)
    _merge_headers(merged, request_headers)
    _validate_client_version(options, merged, client_headers)
    return merged


async def _merge_request_headers_async(
    *,
    options: ClientOptions,
    request_headers: Mapping[str, str] | None,
    client_headers: httpx.Headers | None = None,
) -> dict[str, str]:
    """Merge client default headers with per-request overrides including dynamic auth (async)."""
    merged = _build_default_headers(
        auth_state=options.auth_state,
        default_headers=options.default_headers,
        api_version=options.api_version,
    )
    # For dynamic auth modes, resolve per-request headers asynchronously
    if options.auth_state.mode in ("bearer_provider", "sso"):
        try:
            auth_headers = await resolve_auth_headers_async(options.auth_state)
        except (RuntimeError, TypeError) as exc:
            raise SeclaiConfigurationError(str(exc)) from exc
        except Exception as exc:
            raise SeclaiConfigurationError(f"Auth resolution failed: {exc}") from exc
        _merge_headers(merged, auth_headers)
    _validate_request_version(options, request_headers)
    _merge_headers(merged, request_headers)
    _validate_client_version(options, merged, client_headers)
    return merged


def _raise_for_status(response: httpx.Response) -> None:
    """Raise on a non-success status, `SeclaiAPIValidationError` for a 422."""
    if 200 <= response.status_code < 400:
        return
    try:
        response_text = response.text
    except Exception:
        response_text = None
    if response.status_code == 422:
        try:
            payload = response.json()
        except Exception:
            payload = None
        if isinstance(payload, dict) and "detail" in payload:
            # `detail` only holds a list of `{loc, msg, type}` objects when the
            # 422 came from request-model validation. A hand-raised
            # `HTTPException(422, detail="...")` puts a bare string there, and
            # `from_dict` then iterates it and raises ValueError/TypeError/
            # KeyError from inside the generated models. Fall through to the
            # status error rather than replacing an API failure with a decoding
            # one that no `except SeclaiError` handler catches.
            try:
                validation_error = HTTPValidationError.from_dict(payload)
            except Exception:
                validation_error = None
            if validation_error is not None:
                raise SeclaiAPIValidationError(
                    message="Validation error",
                    status_code=response.status_code,
                    method=response.request.method,
                    url=str(response.request.url),
                    response_text=response_text,
                    validation_error=validation_error,
                    headers=response.headers,
                )
    raise SeclaiAPIStatusError(
        message=f"Request failed with status {response.status_code}",
        status_code=response.status_code,
        method=response.request.method,
        url=str(response.request.url),
        response_text=response_text,
        headers=response.headers,
    )


def _raise_for_unread_status(response: httpx.Response) -> None:
    """Raise on an error status of a streamed response whose body is unread.

    The body is read for the error text and the response closed before
    raising. A transport error while reading that body still raises the status
    error, without response text and with the transport error as its
    ``__cause__``, so the status a caller sees does not depend on whether the
    error body arrived.
    """
    if not response.is_error:
        return
    read_error: httpx.HTTPError | None = None
    try:
        response.read()
    except httpx.HTTPError as e:
        read_error = e
    finally:
        response.close()
    _raise_for_read_status(response, read_error)


async def _araise_for_unread_status(response: httpx.Response) -> None:
    """Async twin of :func:`_raise_for_unread_status`."""
    if not response.is_error:
        return
    read_error: httpx.HTTPError | None = None
    try:
        await response.aread()
    except httpx.HTTPError as e:
        read_error = e
    finally:
        await response.aclose()
    _raise_for_read_status(response, read_error)


def _raise_for_read_status(
    response: httpx.Response, read_error: httpx.HTTPError | None
) -> None:
    """Raise the status error, chained to ``read_error`` when the body read failed."""
    if read_error is None:
        _raise_for_status(response)
        return
    try:
        _raise_for_status(response)
    except SeclaiError as e:
        raise e from read_error


def _send_url(client: httpx.Client | httpx.AsyncClient, path: str) -> str:
    """Return ``path`` for a client with a base URL, else the absolute API URL."""
    return path if str(client.base_url) else f"{SECLAI_API_URL.rstrip('/')}{path}"


def _send_timeout(options: ClientOptions, *, upload: bool = False) -> Any:
    """Return the ``timeout`` argument for a request, the same for every method
    but the agent-run streams, which send their own, and the file uploads
    (``upload``).

    A timeout passed to the constructor wins. Without one, the client's own
    timeout applies: the 30-second default of the client the SDK builds, or
    that of a supplied ``http_client``. ``timeout=None``, which httpx reads as
    "no limit", is sent when the caller passed it, and for a file upload
    without a constructor timeout.
    """
    if isinstance(options.explicit_timeout, Unset):
        # As released, the file uploads wait without limit unless the caller
        # passed a timeout.
        return None if upload else httpx.USE_CLIENT_DEFAULT
    return options.explicit_timeout


class _SyncSender:
    """What the generated client sends through: the client every method uses."""

    def __init__(
        self, options: ClientOptions, client: httpx.Client, *, upload: bool = False
    ) -> None:
        self._options = options
        self._client = client
        self._upload = upload

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        kwargs["timeout"] = _send_timeout(self._options, upload=self._upload)
        kwargs["headers"] = _merge_request_headers(
            options=self._options,
            client_headers=self._client.headers,
            request_headers=kwargs.get("headers"),
        )
        response = self._client.request(method, _send_url(self._client, url), **kwargs)
        _raise_for_status(response)
        return response


class _AsyncSender:
    """Async twin of :class:`_SyncSender`."""

    def __init__(
        self,
        options: ClientOptions,
        client: httpx.AsyncClient,
        *,
        upload: bool = False,
    ) -> None:
        self._options = options
        self._client = client
        self._upload = upload

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        kwargs["timeout"] = _send_timeout(self._options, upload=self._upload)
        kwargs["headers"] = await _merge_request_headers_async(
            options=self._options,
            client_headers=self._client.headers,
            request_headers=kwargs.get("headers"),
        )
        response = await self._client.request(
            method, _send_url(self._client, url), **kwargs
        )
        _raise_for_status(response)
        return response


def _validate_request_version(
    options: ClientOptions, request_headers: Mapping[str, str] | None
) -> None:
    """Apply the unknown-version guard to a per-request ``Seclai-Version``."""
    # The last spelling is the one `_merge_headers` leaves on the wire.
    versions = [
        value
        for key, value in (request_headers or {}).items()
        if key.lower() == "seclai-version"
    ]
    if not versions:
        return
    try:
        validate_api_version(
            versions[-1], allow_unknown=options.allow_unknown_api_version
        )
    except ValueError as e:
        raise SeclaiConfigurationError(f"{e} (via headers['Seclai-Version'])") from e


def _validate_client_version(
    options: ClientOptions,
    headers: Mapping[str, str],
    client_headers: httpx.Headers | None,
) -> None:
    """Apply the unknown-version guard to a ``Seclai-Version`` the httpx client carries.

    httpx sends its client's default only when ``headers`` does not set one.
    """
    if client_headers is None or "seclai-version" not in client_headers:
        return
    if any(key.lower() == "seclai-version" for key in headers):
        return
    try:
        validate_api_version(
            client_headers["seclai-version"],
            allow_unknown=options.allow_unknown_api_version,
        )
    except ValueError as e:
        raise SeclaiConfigurationError(
            f"{e} (via http_client.headers['Seclai-Version'])"
        ) from e


class _SeclaiBase:
    """Shared implementation for Seclai sync/async clients.

    This class centralizes credential resolution, option storage, and configuration of
    the generated OpenAPI client.
    """

    def __init__(
        self,
        *,
        api_key: str | None,
        access_token: str | Callable[[], str | Awaitable[str]] | None,
        timeout: float | Unset,
        api_key_header: str,
        default_headers: Mapping[str, str] | None,
        profile: str | None,
        config_dir: str | None,
        auto_refresh: bool,
        account_id: str | None,
        api_version: str | None = None,
        allow_unknown_api_version: bool = False,
    ) -> None:
        """Initialize shared client state.

        Args:
            api_key: API key used for authentication. If omitted, ``SECLAI_API_KEY`` is used.
            access_token: Static bearer token string or a provider callable.
                Mutually exclusive with ``api_key``.
            timeout: Request timeout (seconds).
            api_key_header: Header name to use for the API key.
            default_headers: Extra headers to include on every request.
            profile: SSO profile name from ``~/.seclai/config``.
            config_dir: Override the config directory path.
            auto_refresh: Whether to auto-refresh expired SSO tokens. Defaults to ``True``.
            account_id: Target organization account ID (``X-Account-Id`` header).
            api_version: Dated API version (``YYYY-MM-DD``) sent as the
                ``Seclai-Version`` header, opting into backward-incompatible
                changes released on or before that date. Omitted by default,
                so upgrading the SDK alone never changes response shapes.

        Raises:
            SeclaiConfigurationError: If no credentials are found or if both ``api_key``
                and ``access_token`` are provided.
        """
        if api_key and access_token:
            raise SeclaiConfigurationError(
                "Provide either api_key or access_token, not both."
            )

        # Determine access_token vs provider
        access_token_str: str | None = None
        access_token_provider: Callable[[], str | Awaitable[str]] | None = None
        if callable(access_token):
            access_token_provider = access_token
        elif isinstance(access_token, str):
            access_token_str = access_token

        try:
            auth_state = resolve_credential_chain(
                api_key=api_key,
                access_token=access_token_str,
                access_token_provider=access_token_provider,
                profile=profile,
                config_dir=config_dir,
                auto_refresh=auto_refresh,
                account_id=account_id,
                api_key_header=api_key_header,
            )
        except RuntimeError as e:
            raise SeclaiConfigurationError(str(e)) from e

        # Snapshotted, not aliased: `_build_default_headers` re-reads this on
        # every request, so keeping the caller's mapping would let a later
        # `hdrs["Seclai-Version"] = ...` put an unvalidated version on the wire
        # and defeat the guard below.
        frozen_headers: dict[str, str] = dict(default_headers or {})

        # `default_headers` is applied last so an explicit header wins, which
        # means it can also carry a Seclai-Version. Validate whichever value
        # actually reaches the wire, not just the argument — otherwise the guard
        # is one header away from being bypassed.
        # The LAST matching key, because that is the one the header merge keeps.
        # Taking the first match would approve a value the client never sends
        # when `default_headers` carries two spellings of the same header.
        header_version: str | None = None
        for k, v in frozen_headers.items():
            if k.lower() == "seclai-version":
                header_version = v
        # `is None`, not truthiness: an empty `Seclai-Version` still reaches the
        # wire and still suppresses the `api_version` opt-in, so it has to be
        # validated (and rejected) rather than read as "no header supplied".
        try:
            validate_api_version(
                api_version if header_version is None else header_version,
                allow_unknown=allow_unknown_api_version,
            )
        except ValueError as e:
            source = (
                "default_headers['Seclai-Version']"
                if header_version is not None
                else "api_version"
            )
            raise SeclaiConfigurationError(f"{e} (via {source})") from e

        self._options = ClientOptions(
            auth_state=auth_state,
            timeout=30.0 if isinstance(timeout, Unset) else timeout,
            explicit_timeout=timeout,
            api_key_header=api_key_header,
            default_headers=frozen_headers,
            api_version=api_version,
            allow_unknown_api_version=allow_unknown_api_version,
        )

    @property
    def api_key(self) -> str | None:
        """Return the resolved API key used for authentication, or ``None`` for bearer auth."""
        return self._options.auth_state.api_key

    def _default_headers(self) -> dict[str, str]:
        """Build default request headers for the underlying HTTP clients.

        Returns:
            A header dictionary containing auth, user-agent, and any configured defaults.
        """
        return _build_default_headers(
            auth_state=self._options.auth_state,
            default_headers=self._options.default_headers,
            api_version=self._options.api_version,
        )

    def _build_url(self, path: str) -> str:
        """Build an absolute URL string from a request path.

        Args:
            path: API path (with or without a leading `/`).

        Returns:
            Absolute URL combining the configured base URL and the given path.
        """
        base = SECLAI_API_URL.rstrip("/")
        rel = path if path.startswith("/") else f"/{path}"
        return f"{base}{rel}"

    def _raise_for_openapi_response(
        self,
        *,
        method: str,
        path: str,
        response: OpenAPIResponse[Any],
        ok_statuses: set[HTTPStatus],
    ) -> None:
        """Raise an SDK exception if an OpenAPI response is not an expected success.

        Args:
            method: HTTP method used (e.g. `"GET"`).
            path: API path used (e.g. `"/sources/"`).
            response: The generated client's detailed response object.
            ok_statuses: Acceptable HTTP status codes for this operation.

        Raises:
            SeclaiAPIValidationError: If the API returned a validation error payload.
            SeclaiAPIStatusError: For any other non-success status.
        """
        if response.status_code in ok_statuses:
            return

        response_text: str | None
        try:
            response_text = response.content.decode("utf-8")
        except Exception:
            response_text = None

        if isinstance(response.parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message=f"Request failed with status {int(response.status_code)}",
                status_code=int(response.status_code),
                method=method,
                url=self._build_url(path),
                response_text=response_text,
                validation_error=response.parsed,
                headers=response.headers,
            )

        raise SeclaiAPIStatusError(
            message=f"Request failed with status {int(response.status_code)}",
            status_code=int(response.status_code),
            method=method,
            url=self._build_url(path),
            response_text=response_text,
            headers=response.headers,
        )


class Seclai(_SeclaiBase):
    """Seclai synchronous client.

    Most users should prefer the typed convenience methods (e.g. `run_agent`, `list_sources`)
    which raise SDK exceptions on failures.

    This client can be used as a context manager:

        with Seclai(api_key="...") as client:
            sources = client.list_sources()
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        access_token: str | Callable[[], str] | None = None,
        timeout: float | Unset = UNSET,
        api_key_header: str = "x-api-key",
        default_headers: Mapping[str, str] | None = None,
        http_client: httpx.Client | None = None,
        profile: str | None = None,
        config_dir: str | None = None,
        auto_refresh: bool = True,
        account_id: str | None = None,
        api_version: str | None = None,
        allow_unknown_api_version: bool = False,
    ) -> None:
        """Create a synchronous Seclai client.

        Credentials are resolved via a chain (first match wins):

        1. Explicit ``api_key``
        2. Explicit ``access_token`` (static string or provider callable)
        3. ``SECLAI_API_KEY`` environment variable
        4. SSO profile from ``~/.seclai/config`` + cached tokens

        Args:
            api_key: API key used for authentication. If omitted, ``SECLAI_API_KEY`` is used.
            access_token: Static bearer token string or a callable returning one.
                Mutually exclusive with ``api_key``.
            timeout: Request timeout (seconds), applied to every method.
                Without it, every method but those named below uses the HTTP
                client's own timeout:
                30 seconds for the client the SDK builds, or that of a
                supplied ``http_client``. ``run_streaming_agent`` and
                ``run_streaming_agent_and_wait`` take their own ``timeout``,
                which defaults to this one, or to 30 seconds, also with an
                ``http_client``. ``upload_file_to_source`` and
                ``upload_file_to_content`` wait without limit unless you pass
                one.
            api_key_header: Header name to use for the API key.
            default_headers: Extra headers to include on every request.
            http_client: Optional pre-configured ``httpx.Client`` to use. A
                ``Seclai-Version`` among its default headers is checked as one
                in ``default_headers`` is, at construction and on each request.
            profile: SSO profile name from ``~/.seclai/config``.
            config_dir: Override the config directory path.
            auto_refresh: Auto-refresh expired SSO tokens. Defaults to ``True``.
            account_id: Target organization account ID (``X-Account-Id`` header).
            api_version: Dated API version (``YYYY-MM-DD``) sent as the
                ``Seclai-Version`` header, opting into backward-incompatible
                changes released on or before that date. Omitted by default,
                so upgrading the SDK alone never changes response shapes.

        Raises:
            SeclaiConfigurationError: If no credentials are found.
        """
        super().__init__(
            api_key=api_key,
            access_token=access_token,
            timeout=timeout,
            api_key_header=api_key_header,
            default_headers=default_headers,
            profile=profile,
            config_dir=config_dir,
            auto_refresh=auto_refresh,
            account_id=account_id,
            api_version=api_version,
            allow_unknown_api_version=allow_unknown_api_version,
        )
        self._client = http_client or httpx.Client(
            base_url=SECLAI_API_URL,
            timeout=self._options.timeout,
            headers=self._default_headers(),
        )
        self._generated = GeneratedClient(base_url=SECLAI_API_URL).set_httpx_client(
            cast(httpx.Client, _SyncSender(self._options, self._client))
        )
        self._generated_upload = GeneratedClient(
            base_url=SECLAI_API_URL
        ).set_httpx_client(
            cast(httpx.Client, _SyncSender(self._options, self._client, upload=True))
        )
        self._owns_client = http_client is None
        if http_client is not None:
            _validate_client_version(
                self._options, self._default_headers(), http_client.headers
            )

    def close(self) -> None:
        """Close underlying HTTP resources owned by this client.

        If you created the client with a custom ``http_client``, this is a no-op
        for that client (you remain responsible for closing it).
        """
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        """Enter a context manager and return self."""
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        """Exit the context manager and close resources.

        Args:
            exc_type: Exception type (if any).
            exc: Exception instance (if any).
            tb: Traceback (if any).
        """
        self.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: JSONValue | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> JSONValue | str | None:
        """Make a raw HTTP request to the Seclai API.

        This is a low-level escape hatch. For most operations, prefer the typed
        convenience methods on this client.

        Args:
            method: HTTP method (e.g. `"GET"`, `"POST"`).
            path: Request path relative to `SECLAI_API_URL` (e.g. `"/sources/"`).
            params: Query parameters.
            json: JSON body to send.
            headers: Per-request header overrides.

        Returns:
            Parsed JSON for JSON responses, raw text for non-JSON responses, or `None` for empty bodies.

        Raises:
            SeclaiAPIStatusError: If the response status code is not successful.
        """
        response = self._client.request(
            method,
            path,
            params=params,
            json=json,
            timeout=_send_timeout(self._options),
            headers=_merge_request_headers(
                options=self._options,
                client_headers=self._client.headers,
                request_headers=headers,
            ),
        )
        _raise_for_status(response)
        if not response.content:
            return None
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            return cast(JSONValue, response.json())
        return response.text

    def _stream_get(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """Send a GET and return the response unread, for the caller to stream.

        On an error status the body is read for the error message and the
        connection released before raising; see
        :func:`_raise_for_unread_status`.
        """
        request = self._client.build_request(
            "GET",
            path,
            params=params,
            timeout=_send_timeout(self._options),
            headers=_merge_request_headers(
                options=self._options,
                client_headers=self._client.headers,
                request_headers=headers,
            ),
        )
        response = self._client.send(request, stream=True)
        _raise_for_unread_status(response)
        return response

    def run_agent(self, agent_id: str, body: AgentRunRequest) -> AgentRunResponse:
        """Run an agent.

        Starts a new agent run for the given agent and returns the run record. You'll need the agent run ID to track the run's progress and fetch the result of completed runs.

        Args:
            agent_id: Agent identifier.
            body: Agent run request payload.

        Returns:
            The created agent run.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.agents.run_agent_api_agents_agent_id_runs_post import (
            sync_detailed,
        )

        path = f"/agents/{agent_id}/runs"
        response = sync_detailed(agent_id=agent_id, client=self._generated, body=body)
        self._raise_for_openapi_response(
            method="POST",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="POST",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="POST",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        # ``parsed`` can only be the success model here: _raise_for_openapi_response
        # already raised for any non-200 status, including the 402
        # InsufficientCreditsResponse envelope.
        return cast(AgentRunResponse, parsed)

    def run_streaming_agent_and_wait(
        self,
        agent_id: str,
        body: AgentRunStreamRequest,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
        return_on_result: bool = False,
        raise_on_incomplete: bool = False,
    ) -> AgentRunResponse:
        """Run an agent via SSE streaming and block until completion.

        This uses POST /agents/{agent_id}/runs/stream and consumes Server-Sent
        Events (SSE). The method returns the run from the ``done`` event, or,
        with ``return_on_result``, the snapshot from the ``result`` event.

        By default, when the stream ends before ``done`` it returns the latest
        snapshot, which may be a run that has not finished: check ``status``
        and ``result_reported_at``. A connection cut mid-stream raises the
        ``httpx`` error, unless the ``done`` event, or with
        ``return_on_result`` the ``result`` event, was read before the cut.
        Pass ``raise_on_incomplete=True`` (recommended; the default in the
        next major version) to raise :class:`SeclaiStreamingError` instead,
        with the latest snapshot in ``run`` (the ``result`` one if it arrived,
        so its ``output`` is the answer). On ``timeout``, and on an ``error``
        or ``timeout`` event from the server, it raises
        :class:`SeclaiStreamingError` with ``run`` either way; for ``error``
        the message includes the server's error text. A plain JSON reply is
        read as the ``done`` event when its run has finished (or, with
        ``return_on_result``, reported its result), else as the latest snapshot.

        Every event but ``init``, ``result``, ``done``, ``error`` and
        ``timeout`` is discarded, so
        ``include_reasoning`` and ``include_commentary`` are removed from the
        body before it is sent: those events would only add traffic and count
        against ``timeout``. Use ``run_streaming_agent`` to receive
        ``stream_reasoning`` and ``stream_commentary`` events.

        Args:
            agent_id: Agent identifier.
            body: Streaming agent run request payload.
            timeout: Time (seconds) to wait for the final result
                (client-side), checked when a chunk arrives. An event that has
                begun arriving, including one in the first chunk after the
                timeout, is read on, at most until the first chunk that arrives
                more than one more ``timeout`` past the deadline, which is the
                last one read. Each read can wait up to ``timeout``. Defaults
                to the ``timeout`` passed to the constructor, else 30 seconds
                (also with an ``http_client``).
            headers: Optional extra headers for this request.
            return_on_result: Return the ``result`` snapshot as soon as it
                arrives, without waiting for ``done``. That run may still be
                in progress: its ``status`` may not be terminal and it can
                still fail, so check ``result_reported_at``, not ``status``.
            raise_on_incomplete: Raise :class:`SeclaiStreamingError` when the
                stream ends or is cut before ``done``, rather than returning
                the latest snapshot or letting the ``httpx`` error through.
                Becomes the default in the next major version.

        Returns:
            The run from the ``done`` event, or with ``return_on_result`` the
            ``result`` snapshot. Without ``raise_on_incomplete``, the latest
            snapshot when the stream ends before ``done``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiStreamingError: If ``timeout`` passes before the run
                finished, the server sends an ``error`` or ``timeout`` event,
                or the stream ends with no snapshot; with
                ``raise_on_incomplete``, also if the stream ends or is cut
                before ``done``. ``run`` holds the latest snapshot, or
                ``None`` if none arrived.
            httpx.TransportError: Without ``raise_on_incomplete``, if the
                connection is cut mid-stream before ``done`` (or, with
                ``return_on_result``, ``result``) was read.
        """
        path = f"/agents/{agent_id}/runs/stream"

        merged_headers = _merge_request_headers(
            options=self._options,
            client_headers=self._client.headers,
            request_headers=headers,
        )
        _setdefault_header(merged_headers, "accept", "text/event-stream")

        timeout_seconds = self._options.timeout if timeout is None else timeout
        timed_out = f"Timed out after {timeout_seconds}s waiting for streaming agent run to complete"
        deadline = _stream_deadline(timeout_seconds)
        wait = _RunWait(return_on_result=return_on_result)
        try:
            with self._client.stream(
                "POST",
                path,
                json=_without_discarded_events(body),
                headers=merged_headers,
                timeout=timeout_seconds,
            ) as response:
                # Lazy body inside `stream()`; read it so the error carries
                # its text and a 422 its field-level detail.
                _raise_for_unread_status(response)
                wait.json_reply = _is_json_reply(response)
                events = _iter_stream_events(response, deadline, timeout_seconds)
                try:
                    for event in events:
                        run = wait.take(event)
                        if run is not None:
                            return run
                        if wait.ending is not None:
                            break
                except _StreamDeadline:
                    wait.ending = timed_out
                except httpx.TransportError as e:
                    if not raise_on_incomplete and not isinstance(
                        e, httpx.TimeoutException
                    ):
                        raise  # as released: the cut surfaces raw
                    wait.cause = e
                    wait.ending = (
                        timed_out
                        if isinstance(e, httpx.TimeoutException)
                        else f"The stream was cut ({type(e).__name__}: {e})"
                    )
                finally:
                    events.close()
        except httpx.TimeoutException as e:
            wait.cause = e
            wait.ending = timed_out
        return wait.finish(raise_on_incomplete=raise_on_incomplete)

    def list_agent_runs(
        self,
        agent_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        version_id: str | UUID | None = None,
    ) -> AgentRunListResponse:
        """List agent runs.

        Returns paginated runs for a single agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            version_id: Only runs that started on this version of the agent (a
                version ID, not a tag).

        Returns:
            A paginated list of runs.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.agents.list_agent_runs_api_agents_agent_id_runs_get import (
            sync_detailed,
        )

        path = f"/agents/{agent_id}/runs"
        response = sync_detailed(
            agent_id=agent_id,
            client=self._generated,
            page=page,
            limit=limit,
            # Sent as given, so the API answers a malformed ID, as it does elsewhere.
            version_id=cast(UUID | None, _id_text(version_id)),
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, AgentRunListResponse)

    @overload
    def get_agent_run(
        self, run_id: str, /, *, include_step_outputs: bool = False
    ) -> AgentRunResponse: ...

    @overload
    def get_agent_run(
        self, agent_id: str, run_id: str, /, *, include_step_outputs: bool = False
    ) -> AgentRunResponse: ...

    def get_agent_run(
        self, *args: str, include_step_outputs: bool = False
    ) -> AgentRunResponse:
        """Get details of a specific agent run.

        Fetches the current state and details for a previously created run.

        Args:
            run_id: Run identifier.
            agent_id: Deprecated. Ignored if provided; maintained for backwards compatibility.
            include_step_outputs: If true, include per-step outputs with timing,
                durations, and credits. Defaults to False.

        Returns:
            Agent run details.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        if len(args) == 1:
            run_id = args[0]
        elif len(args) == 2:
            # Backwards compatible: get_agent_run(agent_id, run_id)
            run_id = args[1]
        else:
            raise TypeError("get_agent_run expects (run_id) or (agent_id, run_id)")

        from seclai._generated.api.agents.get_agent_run_api_agents_runs_run_id_get import (
            sync_detailed,
        )

        path = f"/agents/runs/{run_id}"
        response = sync_detailed(
            run_id=run_id,
            client=self._generated,
            include_step_outputs=include_step_outputs,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, AgentRunResponse)

    @overload
    def delete_agent_run(self, run_id: str, /) -> AgentRunResponse: ...

    @overload
    def delete_agent_run(self, agent_id: str, run_id: str, /) -> AgentRunResponse: ...

    def delete_agent_run(self, *args: str) -> AgentRunResponse:
        """Cancel an agent run.

        Requests cancellation of a run and returns the updated run record. Note: cancellation will not stop the currently executing step, but will prevent any further steps from running.

        Args:
            run_id: Run identifier.
            agent_id: Deprecated. Ignored if provided; maintained for backwards compatibility.

        Returns:
            The updated agent run.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        if len(args) == 1:
            run_id = args[0]
        elif len(args) == 2:
            # Backwards compatible: delete_agent_run(agent_id, run_id)
            run_id = args[1]
        else:
            raise TypeError("delete_agent_run expects (run_id) or (agent_id, run_id)")

        from seclai._generated.api.agents.delete_agent_run_api_agents_runs_run_id_delete import (
            sync_detailed,
        )

        path = f"/agents/runs/{run_id}"
        response = sync_detailed(run_id=run_id, client=self._generated)
        self._raise_for_openapi_response(
            method="DELETE",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="DELETE",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="DELETE",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, AgentRunResponse)

    def get_content_detail(
        self,
        source_connection_content_version: str,
        *,
        start: int = 0,
        end: int = 5000,
    ) -> ContentDetailResponse:
        """Get content detail.

        Fetches a slice of a content version (use `start`/`end` to page through large content).

        Args:
            source_connection_content_version: Content version identifier.
            start: Start offset for returned content detail.
            end: End offset for returned content detail.

        Returns:
            Content details for the requested range.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.contents.get_content_detail_api_contents_source_connection_content_version_get import (
            sync_detailed,
        )

        path = f"/contents/{source_connection_content_version}"
        response = sync_detailed(
            source_connection_content_version=source_connection_content_version,
            client=self._generated,
            start=start,
            end=end,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, ContentDetailResponse)

    def delete_content(self, source_connection_content_version: str) -> None:
        """Delete a specific content version.

        Permanently removes a content version identified by `source_connection_content_version`.

        Args:
            source_connection_content_version: Content version identifier.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.contents.delete_content_api_contents_source_connection_content_version_delete import (
            sync_detailed,
        )

        path = f"/contents/{source_connection_content_version}"
        response = sync_detailed(
            source_connection_content_version=source_connection_content_version,
            client=self._generated,
        )
        self._raise_for_openapi_response(
            method="DELETE",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.NO_CONTENT},
        )
        return None

    def list_content_embeddings(
        self,
        source_connection_content_version: str,
        *,
        page: int = 1,
        limit: int = 20,
    ) -> ContentEmbeddingsListResponse:
        """List embeddings for a content version.

        Returns paginated embeddings that were computed for the given content version.

        Args:
            source_connection_content_version: Content version identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            A paginated list of embeddings.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.contents.list_content_embeddings_api_contents_source_connection_content_version_embeddings_get import (
            sync_detailed,
        )

        path = f"/contents/{source_connection_content_version}/embeddings"
        response = sync_detailed(
            source_connection_content_version=source_connection_content_version,
            client=self._generated,
            page=page,
            limit=limit,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, ContentEmbeddingsListResponse)

    def list_content_attachments(
        self,
        source_connection_content_version: str,
        *,
        page: int | None = None,
        limit: int | None = None,
    ) -> ContentAttachmentsListResponse:
        """List the files attached to a content item.

        An agent's ``write_content_attachment`` step attaches a file, an email
        source attaches the files sent with a message, an RSS source the feed
        files chosen in its ``feed_attachments``, and a source that indexes
        media or document images attaches those images and videos.

        Args:
            source_connection_content_version: Content version identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (default 20).

        Returns:
            The attachments under ``data``, each with its indexing status, and
            ``pagination``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/contents/{source_connection_content_version}/attachments",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _parse_model(payload, ContentAttachmentsListResponse)

    def get_content_attachment(
        self,
        source_connection_content_version: str,
        attachment_id: str,
        *,
        start: int | None = None,
        end: int | None = None,
    ) -> ContentAttachmentDetailResponse:
        """Get one file attached to a content item.

        Args:
            source_connection_content_version: Content version identifier.
            attachment_id: The ``id`` of an entry in
                :meth:`list_content_attachments`.
            start: Start offset of the returned text. Omitted, the API
                uses 0.
            end: End offset of the returned text. Omitted, the API uses 5000.
                Any value from 0, the API's minimum, is sent as given, so
                ``end=0`` asks for the status and metadata without the text.
                Unlike :meth:`get_content_detail`, which defaults to
                ``start=0`` and ``end=5000`` and always sends both, this sends
                ``start`` and ``end`` only when given.

        Returns:
            The attachment's indexing status and reason, its metadata, and the
            text it is indexed by. A file that was not indexed has no text.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code,
                including 402 when the account has no credits left.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/contents/{source_connection_content_version}/attachments/{attachment_id}",
            params=_strip_none({"start": start, "end": end}),
        )
        return _parse_model(payload, ContentAttachmentDetailResponse)

    def list_content_attachment_embeddings(
        self,
        source_connection_content_version: str,
        attachment_id: str,
        *,
        page: int | None = None,
        limit: int | None = None,
    ) -> ContentEmbeddingsListResponse:
        """List the embeddings an attached file is indexed by.

        Args:
            source_connection_content_version: Content version identifier.
            attachment_id: Attachment identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (1-100, default 20).

        Returns:
            A page of embeddings, the same model as
            :meth:`list_content_embeddings`; empty for a file with no completed
            index.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code,
                including 402 when the account has no credits left.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/contents/{source_connection_content_version}/attachments/{attachment_id}/embeddings",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _parse_model(payload, ContentEmbeddingsListResponse)

    def download_content_attachment(
        self,
        source_connection_content_version: str,
        attachment_id: str,
    ) -> httpx.Response:
        """Download the bytes of a file attached to a content item.

        Returns a **streaming** response. The caller is responsible for
        consuming and closing the response::

            response = client.download_content_attachment("content", "att")
            try:
                for chunk in response.iter_bytes():
                    f.write(chunk)
            finally:
                response.close()

        Images, audio, video, PDF and plain text are served with their own
        content type; anything else as ``application/octet-stream``. A file
        withheld by a governance policy, or still being indexed after arriving
        from outside, answers 403 — the attachment's ``file_withheld`` field
        says which beforehand. An account with no credits left gets 402.

        The client's ``timeout`` bounds connecting and each read, not the whole
        transfer, so a large file is not cut off while bytes keep arriving.
        Closing the response stops a download early.

        Args:
            source_connection_content_version: Content version identifier.
            attachment_id: Attachment identifier.

        Returns:
            A streaming ``httpx.Response``. Must be closed by the caller.

        Raises:
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 for a withheld file, 402 when the account has no credits
                left.
        """
        return self._stream_get(
            f"/contents/{source_connection_content_version}/attachments/{attachment_id}/file"
        )

    def list_sources(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        sort: str = "created_at",
        order: str = "desc",
        account_id: str | None = None,
    ) -> SourceListResponse:
        """List sources.

        Returns the sources visible to your account (optionally filtered by `account_id`).

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (e.g. `"asc"` or `"desc"`).
            account_id: Optional account id; defaults to the API key's account.

        Returns:
            A paginated list of sources.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.sources.list_sources_api_sources_get import (
            sync_detailed,
        )

        path = "/sources"
        response = sync_detailed(
            client=self._generated,
            page=page,
            limit=limit,
            sort=sort,
            order=order,
            account_id=account_id,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, SourceListResponse)

    def upload_file_to_source(
        self,
        source_connection_id: str,
        *,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        title: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        file_name: str | None = None,
        mime_type: str | None = None,
    ) -> FileUploadResponse:
        """Upload a file to a specific source connection.

        Sends a file to be ingested under the given source connection.

        Maximum file size: 200 MiB.

        Supported MIME types:
            - `application/epub+zip`
            - `application/json`
            - `application/msword`
            - `application/pdf`
            - `application/vnd.ms-excel`
            - `application/vnd.ms-outlook`
            - `application/vnd.ms-powerpoint`
            - `application/vnd.openxmlformats-officedocument.presentationml.presentation`
            - `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`
            - `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
            - `application/xml`
            - `application/zip`
            - `audio/flac`
            - `audio/mp4`
            - `audio/mpeg`
            - `audio/ogg`
            - `audio/wav`
            - `image/bmp`
            - `image/gif`
            - `image/jpeg`
            - `image/png`
            - `image/tiff`
            - `image/webp`
            - `text/csv`
            - `text/html`
            - `text/markdown` / `text/x-markdown`
            - `text/plain`
            - `text/xml`
            - `video/mp4`
            - `video/quicktime`
            - `video/x-msvideo`

        If `mime_type` is omitted and a filename is available, the SDK tries to infer it.
        If the upload is sent as `application/octet-stream`, the server attempts to infer
        the type from the file extension.

        Notes:
            - If `file` is a path or `bytes`, this method creates an in-memory/file handle and
              closes it before returning.
            - If `file` is a file-like object, the caller owns its lifecycle.

        Args:
            source_connection_id: Source connection identifier.
            file: File payload. Accepts raw bytes, a filesystem path, or a binary file-like.
            title: Optional title for the uploaded file.
            metadata: Optional metadata dictionary to associate with the uploaded content.
            file_name: Optional filename to send when `file` is bytes or a file-like.
            mime_type: Optional MIME type to send.

        Returns:
            Upload response details.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        import json as _json

        from seclai._generated.models.body_upload_file_to_source_api_sources_source_connection_id_upload_post import (
            BodyUploadFileToSourceApiSourcesSourceConnectionIdUploadPost,
        )
        from seclai._generated.types import UNSET, File

        created_payload: BinaryIO | None = None
        try:
            upload_file: File
            if isinstance(file, File):
                upload_file = file
            elif isinstance(file, (str, os.PathLike)):
                file_path = Path(file)
                resolved_file_name = file_name or file_path.name
                resolved_mime_type = mime_type or _guess_mime_type(resolved_file_name)
                created_payload = file_path.open("rb")
                upload_file = File(
                    payload=created_payload,
                    file_name=resolved_file_name,
                    mime_type=resolved_mime_type,
                )
            elif isinstance(file, bytes):
                created_payload = BytesIO(file)
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=created_payload,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )
            else:
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=file,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )

            body = BodyUploadFileToSourceApiSourcesSourceConnectionIdUploadPost(
                file=upload_file,
                title=UNSET if title is None else title,
            )

            if metadata is not None:
                body["metadata"] = _json.dumps(metadata)

            endpoint_path = f"/sources/{source_connection_id}/upload"

            # Note: openapi-python-client currently struggles with Seclai's spec for this endpoint
            # due to duplicate schema names, so we send the multipart request directly and parse
            # into our SDK model types.
            http = self._generated_upload.get_httpx_client()
            raw = http.request(
                "POST",
                endpoint_path,
                files=body.to_multipart(),
            )

            parsed: FileUploadResponse | HTTPValidationError | None = None
            if raw.status_code == 200:
                payload = cast(dict[str, Any], raw.json())
                parsed = FileUploadResponse.from_dict(payload)
            elif raw.status_code == 422:
                payload = cast(dict[str, Any], raw.json())
                parsed = HTTPValidationError.from_dict(payload)

            response = OpenAPIResponse(
                status_code=HTTPStatus(raw.status_code),
                content=raw.content,
                headers=raw.headers,
                parsed=parsed,
            )
            self._raise_for_openapi_response(
                method="POST",
                path=endpoint_path,
                response=response,
                ok_statuses={HTTPStatus.OK},
            )
            if response.parsed is None:
                raise SeclaiAPIStatusError(
                    message="Empty response",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    headers=response.headers,
                )
            parsed_response = cast(
                FileUploadResponse | HTTPValidationError, response.parsed
            )
            if isinstance(parsed_response, HTTPValidationError):
                raise SeclaiAPIValidationError(
                    message="Validation error",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    validation_error=parsed_response,
                    headers=response.headers,
                )
            if not isinstance(parsed_response, FileUploadResponse):
                raise SeclaiAPIStatusError(
                    message="Unexpected response shape",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    headers=response.headers,
                )
            return parsed_response
        finally:
            if created_payload is not None:
                created_payload.close()

    def upload_file_to_content(
        self,
        source_connection_content_version: str,
        *,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        title: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        file_name: str | None = None,
        mime_type: str | None = None,
    ) -> FileUploadResponse:
        """Replace an existing content version with a new file upload.

        This uploads a new file to `/contents/{source_connection_content_version}/upload` and replaces
        the content backing that existing content version.

        Args:
            source_connection_content_version: Source connection content version identifier.
            file: File payload. Accepts raw bytes, a filesystem path, or a binary file-like.
            title: Optional title for the uploaded file.
            metadata: Optional metadata dictionary to associate with the uploaded content.
            file_name: Optional filename to send when `file` is bytes or a file-like.
            mime_type: Optional MIME type to send.

        Returns:
            Upload response details.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        import json as _json

        from seclai._generated.api.contents.upload_file_to_content_api_contents_source_connection_content_version_upload_post import (
            sync_detailed,
        )
        from seclai._generated.models.body_upload_file_to_content_api_contents_source_connection_content_version_upload_post import (
            BodyUploadFileToContentApiContentsSourceConnectionContentVersionUploadPost,
        )
        from seclai._generated.types import UNSET, File

        created_payload: BinaryIO | None = None
        try:
            upload_file: File
            if isinstance(file, File):
                upload_file = file
            elif isinstance(file, (str, os.PathLike)):
                file_path = Path(file)
                resolved_file_name = file_name or file_path.name
                resolved_mime_type = mime_type or _guess_mime_type(resolved_file_name)
                created_payload = file_path.open("rb")
                upload_file = File(
                    payload=created_payload,
                    file_name=resolved_file_name,
                    mime_type=resolved_mime_type,
                )
            elif isinstance(file, bytes):
                created_payload = BytesIO(file)
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=created_payload,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )
            else:
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=file,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )

            body = BodyUploadFileToContentApiContentsSourceConnectionContentVersionUploadPost(
                file=upload_file,
                title=UNSET if title is None else title,
                metadata=UNSET if metadata is None else _json.dumps(metadata),
            )
            endpoint_path = f"/contents/{source_connection_content_version}/upload"
            response = sync_detailed(
                source_connection_content_version=source_connection_content_version,
                client=self._generated_upload,
                body=body,
            )
            self._raise_for_openapi_response(
                method="POST",
                path=endpoint_path,
                response=response,
                ok_statuses={HTTPStatus.OK},
            )
            if response.parsed is None:
                raise SeclaiAPIStatusError(
                    message="Empty response",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    headers=response.headers,
                )
            parsed = response.parsed
            if isinstance(parsed, HTTPValidationError):
                raise SeclaiAPIValidationError(
                    message="Validation error",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    validation_error=parsed,
                    headers=response.headers,
                )
            return _expect_model(parsed, FileUploadResponse)
        finally:
            if created_payload is not None:
                created_payload.close()

    # ── Identity ──────────────────────────────────────────────────────────────────

    def get_me(self) -> dict[str, Any]:
        """Get the authenticated user's identity.

        Returns:
            The caller's personal ``account_id`` and the organizations they belong to.

        """
        return cast(dict[str, Any], self.request("GET", "/me"))

    # ── API Version ───────────────────────────────────────────────────────────

    def get_api_version(self) -> dict[str, Any]:
        """Get the API version this request resolved to, and the versions available.

        Returns:
            ``pinned_version`` (the account's sticky pin, or ``None``),
            ``effective_version`` for THIS request, plus ``default_version``,
            ``latest_version`` and ``known_versions``. Resolution order is the
            ``Seclai-Version`` header, then the account pin, then the default, so
            ``effective_version`` reflects the client's ``api_version`` when set.
        """
        return cast(dict[str, Any], self.request("GET", "/version"))

    def update_api_version(self, version: str | None) -> dict[str, Any]:
        """Pin the account to a dated API version, or clear the pin.

        Owner/admin only.

        Args:
            version: A ``YYYY-MM-DD`` date to pin to, or ``None`` to clear the pin
                and revert to the default baseline.

        Returns:
            The updated version state. ``effective_version`` describes this
            request, not the pin just written — a ``Seclai-Version`` header still
            overrides the pin.

        Raises:
            SeclaiConfigurationError: If ``version`` is one this release was not
                built against. The pin is account-wide and sticky, so an unknown
                version here would silently reshape responses for every
                header-less caller on the account, not just this client — a wider
                blast radius than the ``api_version`` option the constructor
                already guards. Pass ``allow_unknown_api_version=True`` to the
                client to override.
        """
        try:
            validate_api_version(
                version, allow_unknown=self._options.allow_unknown_api_version
            )
        except ValueError as e:
            raise SeclaiConfigurationError(str(e)) from e
        return cast(
            dict[str, Any],
            self.request("PUT", "/version", json={"version": version}),
        )

    # ── Agents ────────────────────────────────────────────────────────────────

    def list_agents(self, *, page: int = 1, limit: int = 50) -> dict[str, Any]:
        """List all agents.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            Paginated list of agents.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/agents",
                params=_strip_none({"page": page, "limit": limit}),
            ),
        )

    def list_agent_examples(
        self,
        *,
        query: str | None = None,
        use_case: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        """List the agent gallery: example agents to start from.

        Pass an entry's ``key`` as ``agent_template`` to :meth:`create_agent`,
        with ``resource_bindings`` for the resources it needs.

        Args:
            query: What the agent should do. From ``Seclai-Version``
                2026-11-09 entries are ranked by how well they match its words
                and meaning, best first, and a query of several words that are
                all filler ("create an agent") counts as no query; before it, only
                entries containing every word are listed.
            use_case: Only entries for this use case.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            The page of examples under ``data`` with ``pagination``.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/agents/examples",
                params=_strip_none(
                    {"query": query, "use_case": use_case, "page": page, "limit": limit}
                ),
            ),
        )

    def create_agent(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a new agent.

        Args:
            body: Agent creation payload: ``name`` (required), ``description``
                and the other ``CreateAgentRequest`` fields. To start from a
                gallery entry, pass its ``key`` from :meth:`list_agent_examples`
                as ``agent_template``, with ``resource_bindings``
                (``{slot: resource_id}``) for the resources it needs. Set
                ``create_missing_resources`` to ``True`` to create each unbound
                slot instead of getting an error.

        Returns:
            The created agent. On a create from ``agent_template`` that created
            resources, ``created_resources`` maps each slot to the new resource
            and ``solution_id`` names the solution grouping them with the agent.
        """
        return cast(dict[str, Any], self.request("POST", "/agents", json=body))

    def get_agent(self, agent_id: str) -> dict[str, Any]:
        """Get an agent by ID.

        Args:
            agent_id: Agent identifier.

        Returns:
            Agent details.
        """
        return cast(dict[str, Any], self.request("GET", f"/agents/{agent_id}"))

    def update_agent(self, agent_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Update an agent.

        Args:
            agent_id: Agent identifier.
            body: Fields to update. Changing the workflow (``agent_definition``)
                or the ``prompt_model_auto_upgrade_strategy`` and
                ``prompt_model_auto_rollback_*`` settings saves a version.
                ``auto_promote: False`` keeps that version from going live; it
                requires a plan with agent versioning and
                ``expected_change_id``, the latest version the change is based
                on (as ``str``). The name, description and run limits belong to
                no version and take effect at once either way.

        Returns:
            The updated agent.
        """
        return cast(
            dict[str, Any], self.request("PUT", f"/agents/{agent_id}", json=body)
        )

    def delete_agent(self, agent_id: str) -> None:
        """Delete an agent.

        Args:
            agent_id: Agent identifier.
        """
        self.request("DELETE", f"/agents/{agent_id}")

    def disable_agent(self, agent_id: str) -> dict[str, Any]:
        """Pause (disable) an agent so it stops firing from every trigger path.

        Args:
            agent_id: Agent identifier.

        Returns:
            The updated agent summary.

        """
        return cast(dict[str, Any], self.request("POST", f"/agents/{agent_id}/disable"))

    def enable_agent(self, agent_id: str) -> dict[str, Any]:
        """Resume (enable) a paused agent.

        Args:
            agent_id: Agent identifier.

        Returns:
            The updated agent summary.

        """
        return cast(dict[str, Any], self.request("POST", f"/agents/{agent_id}/enable"))

    def get_agent_callers(self, agent_id: str) -> list[dict[str, Any]]:
        """List the live agents that call this agent via a ``call_agent`` step.

        Args:
            agent_id: Agent identifier.

        Returns:
            The calling agents, as a list on every API version; each must be
            disabled before this agent can be paused.
        """
        return unwrap_items(self.request("GET", f"/agents/{agent_id}/callers"))

    # ── Agent Export ────────────────────────────────────────────────────────────

    def export_agent(self, agent_id: str, *, download: bool = True) -> dict[str, Any]:
        """Export an agent definition as a portable JSON snapshot.

        Args:
            agent_id: Agent identifier.
            download: When True (default), the server sets Content-Disposition: attachment.

        Returns:
            The exported agent snapshot.
        """
        params = _strip_none({"download": download})
        return cast(
            dict[str, Any],
            self.request("GET", f"/agents/{agent_id}/export", params=params),
        )

    def preview_import_agent(self, body: dict[str, Any]) -> dict[str, Any]:
        """Validate an ``agent_definition`` payload without creating an agent.

        Use before :meth:`create_agent` or :meth:`update_agent` with an
        ``agent_definition`` to surface ``unresolved_refs`` — workflow
        references to knowledge bases, memory banks, source connections, or
        sub-agents that don't exist in the target account. Pass the returned
        ids back in ``entity_remap`` on the commit call to substitute them.

        Args:
            body: ``{"agent_definition": ...}`` — same shape produced by
                :meth:`export_agent`.

        Returns:
            Summary with step/schedule/alert/criteria/policy counts and any
            ``unresolved_refs``.

        Raises:
            SeclaiAPIStatusError: For any non-success response, including
                HTTP 422 when the ``agent_definition`` fails validation.
                On 422 the response body (available as
                ``SeclaiAPIStatusError.response_text``) is an
                ``AgentDefinitionImportErrorResponse`` listing each field
                error with a 1-indexed line/column anchored to the canonical
                ``source`` echo.
        """
        return cast(
            dict[str, Any],
            self.request("POST", "/agents/preview-import", json=body),
        )

    # ── Agent Definitions ─────────────────────────────────────────────────────

    def get_agent_definition(
        self, agent_id: str, *, version_id: str | UUID | None = None
    ) -> dict[str, Any]:
        """Get the step definition for an agent.

        Args:
            agent_id: Agent identifier.
            version_id: The version to read instead of the latest: a version ID,
                a version tag, ``live`` or ``latest``. Anything but ``live``
                requires a plan with agent versioning.

        Returns:
            The agent's step definition. ``change_id`` is the version returned,
            ``latest_change_id`` the newest one, which
            :meth:`update_agent_definition` takes as ``expected_change_id``, and
            ``live_change_id`` the one that runs when a caller names none.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/agents/{agent_id}/definition",
                params=_strip_none({"version_id": _id_text(version_id)}),
            ),
        )

    def update_agent_definition(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update the step definition for an agent.

        Args:
            agent_id: Agent identifier.
            body: ``definition``, the new definition, and ``expected_change_id``,
                the ``latest_change_id`` from :meth:`get_agent_definition`; the
                API answers 409 when a newer version was saved since, including
                one that changed only a trigger's settings. Set
                ``auto_promote`` to ``False`` to save the version without making
                it live, which requires a plan with agent versioning.

        Returns:
            The updated agent definition.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/agents/{agent_id}/definition",
                json=body,
            ),
        )

    # ── Agent Versions ────────────────────────────────────────────────────────

    def list_agent_versions(
        self, agent_id: str, *, page: int = 1, limit: int = 20
    ) -> AgentVersionListResponse:
        """List an agent's versions, newest first.

        A save of the steps, the trigger settings a run reads or the model
        upgrade and rollback settings makes a version.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page (at most 100).

        Returns:
            The page of versions under ``data``, each with ``is_live``,
            ``is_latest`` and its ``tags``, and ``live_promotion``, how the live
            version went live.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/agents/{agent_id}/versions",
            params={"page": page, "limit": limit},
        )
        return _parse_model(payload, AgentVersionListResponse)

    def list_agent_version_history(
        self, agent_id: str, *, page: int = 1, limit: int = 20
    ) -> AgentVersionLedgerResponse:
        """List the moves of an agent's live version and version tags, newest first.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page (at most 100).

        Returns:
            The page of moves under ``data``. An entry's ``tag`` is ``None`` when
            the live version moved.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/agents/{agent_id}/version-history",
            params={"page": page, "limit": limit},
        )
        return _parse_model(payload, AgentVersionLedgerResponse)

    def promote_agent_version(
        self, agent_id: str, version_id: str | UUID
    ) -> AgentVersionPromoteResponse:
        """Make a version of an agent live.

        Every run that names no version then runs it. Runs already in flight
        keep their version.

        Args:
            agent_id: Agent identifier.
            version_id: The version to promote (a version ID, not a tag).

        Returns:
            ``live_version_id``, ``latest_version_id``, and ``warnings`` listing
            what the version leaves uncovered or broken, for which a promotion
            is never refused.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent or version.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "POST", f"/agents/{agent_id}/versions/{version_id}/promote"
        )
        return _parse_model(payload, AgentVersionPromoteResponse)

    def set_agent_version_tag(
        self, agent_id: str, tag: str, version_id: str | UUID
    ) -> AgentVersionTagResponse:
        """Put a version tag on a version of an agent.

        A tag on another version of the agent moves. Callers that run the agent
        by the tag then run this version; the live version does not change.

        Args:
            agent_id: Agent identifier.
            tag: 1-64 letters, digits, ``.``, ``_`` and ``-``, starting with a
                letter or digit; the API lowercases it. ``live``, ``latest`` and
                version IDs are refused.
            version_id: The version to put the tag on.

        Returns:
            The ``tag``, its ``version_id`` and ``previous_version_id``, and
            ``warnings`` listing what runs by the tag would find broken.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent or version.
            SeclaiError: If the response body does not decode as the model.
            ValueError: If ``tag`` is blank, ``.`` or ``..``; no request is sent.
        """
        payload = self.request(
            "PUT",
            f"/agents/{agent_id}/version-tags/{_path_segment(tag)}",
            json={"version_id": _id_text(version_id)},
        )
        return _parse_model(payload, AgentVersionTagResponse)

    def remove_agent_version_tag(
        self, agent_id: str, tag: str
    ) -> AgentVersionTagResponse:
        """Remove a version tag from an agent.

        A run or ``call_agent`` step naming the tag is then refused as not found.

        Args:
            agent_id: Agent identifier.
            tag: The version tag, in any case.

        Returns:
            The ``tag`` with ``version_id`` ``None`` and ``previous_version_id``
            the version it was on. ``warnings`` lists agents whose
            ``call_agent`` steps name it.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent or tag.
            SeclaiError: If the response body does not decode as the model.
            ValueError: If ``tag`` is blank, ``.`` or ``..``; no request is sent.
        """
        payload = self.request(
            "DELETE",
            f"/agents/{agent_id}/version-tags/{_path_segment(tag)}",
        )
        return _parse_model(payload, AgentVersionTagResponse)

    def list_version_tag_names(
        self, *, page: int = 1, limit: int = 50
    ) -> VersionTagNameListResponse:
        """List the version tag names used on the account's agents.

        ``live`` and ``latest`` are not listed: every agent has them.

        Args:
            page: Page number (1-indexed).
            limit: Items per page (at most 100).

        Returns:
            The page of names under ``data``, by name.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            "/agents/version-tags",
            params={"page": page, "limit": limit},
        )
        return _parse_model(payload, VersionTagNameListResponse)

    # ── Agent Runs (additional) ───────────────────────────────────────────────

    def search_agent_runs(self, body: dict[str, Any]) -> dict[str, Any]:
        """Search agent runs across agents.

        Args:
            body: Search request with query filters. ``version_id`` keeps only runs
                that started on that version (a version ID as ``str``, not a tag).

        Returns:
            Search results with matching runs.
        """
        return cast(
            dict[str, Any], self.request("POST", "/agents/runs/search", json=body)
        )

    def cancel_agent_run(self, run_id: str) -> dict[str, Any]:
        """Cancel an agent run that has not ended.

        Cancellation is ``DELETE`` on the run resource — the API exposes no
        ``POST .../cancel`` route, and no operation that deletes a run.
        A ``queued``, ``pending``, ``processing``, ``waiting_human`` or
        ``waiting_scheduled`` run can be cancelled; one that has ended
        (``completed``, ``failed`` or ``cancelled``) is rejected. The run ends
        ``cancelled``, or ``failed`` with ``Seclai-Version`` before 2026-11-08.
        Cancelling a run started by another agent's ``call_agent`` step that
        is still waiting for it ends the outermost such calling run, and every
        run below it that has not reported its result. A key bound to a user who
        is not an owner or administrator cancels only runs that user started;
        any other is refused with 403.

        Hits the same endpoint as :meth:`delete_agent_run`. Both surface a 422
        as :class:`SeclaiAPIValidationError`.

        Args:
            run_id: Run identifier.

        Returns:
            The updated agent run, as a plain dict.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        return cast(dict[str, Any], self.request("DELETE", f"/agents/runs/{run_id}"))

    # ── Agent Input Uploads ───────────────────────────────────────────────────

    def upload_agent_input(
        self,
        agent_id: str,
        *,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        file_name: str | None = None,
        mime_type: str | None = None,
    ) -> dict[str, Any]:
        """Upload a file as input for an agent run.

        Only a ``dynamic_input`` agent takes uploads; any other agent answers
        400. The limit is 200 MB per file.

        From ``Seclai-Version: 2026-10-16`` a file of any type is accepted and
        is ``ready`` at once, so pass its ``upload_id`` as ``input_upload_id``
        to a run straight away. Earlier versions accept only a fixed list of
        extensions and extract each file's text into ``input``: poll
        :meth:`get_agent_input_upload_status` until ``status`` is ``ready``
        before running.

        Args:
            agent_id: Agent identifier.
            file: File payload (bytes, path, or file-like).
            file_name: Filename to send.
            mime_type: MIME type of the file.

        Returns:
            Upload response with the input upload ID.
        """
        payload, created = self._prepare_upload_payload(file, file_name, mime_type)
        try:
            response = self._client.post(
                f"/agents/{agent_id}/upload-input",
                files={"file": payload},
                timeout=_send_timeout(self._options),
                headers=_merge_request_headers(
                    options=self._options,
                    client_headers=self._client.headers,
                    request_headers=None,
                ),
            )
            _raise_for_status(response)
            return cast(dict[str, Any], response.json())
        finally:
            if created is not None:
                created.close()

    def get_agent_input_upload_status(
        self, agent_id: str, upload_id: str
    ) -> dict[str, Any]:
        """Get the status of an agent input upload.

        Args:
            agent_id: Agent identifier.
            upload_id: Upload identifier.

        Returns:
            Upload status details.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/agents/{agent_id}/input-uploads/{upload_id}",
            ),
        )

    def get_agent_attachment_references(self, agent_id: str) -> dict[str, Any]:
        """Get the static attachment-reference contract for an agent.

        Call this before staging uploads to learn whether the agent accepts
        files at all (``requires_uploads``) and which specific filenames,
        indexes, or glob patterns its templates reference. A run-time upload
        batch that does not satisfy every declared selector is rejected with
        HTTP 400.

        Args:
            agent_id: Agent identifier.

        Returns:
            The agent's attachment-reference contract, including the
            ``accepted_attachments`` its trigger declares.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/agents/{agent_id}/attachment-references",
            ),
        )

    def download_agent_run_attachment(
        self,
        run_id: str,
        attachment_id: str,
        *,
        download_name: str | None = None,
        range_start: int | None = None,
        range_end: int | None = None,
        range_suffix: int | None = None,
    ) -> httpx.Response:
        """Download a file of an agent run, or one byte range of it.

        The file is one a step emitted or one the run started with.

        Returns a **streaming** response. The caller is responsible for
        consuming and closing the response::

            response = client.download_agent_run_attachment("run", "att")
            try:
                for chunk in response.iter_bytes():
                    f.write(chunk)
            finally:
                response.close()

        Args:
            run_id: Run identifier.
            attachment_id: The ``id`` of an entry in the run's or a step's
                ``attachments``, or the URL-safe-base64-encoded storage key
                that webhook and email links carry.
            download_name: Optional filename hint for the download disposition.
            range_start: First byte to fetch, counting from 0. Alone, fetches
                from there to the end of the file.
            range_end: Last byte to fetch, inclusive. Needs ``range_start``.
            range_suffix: Fetch only the last this many bytes. Cannot be
                combined with ``range_start`` or ``range_end``.

        Returns:
            A streaming ``httpx.Response``. Must be closed by the caller. With
            a range, its ``status_code`` is 206 and ``Content-Range`` names the
            bytes sent; a 200 is the whole file, which is what an empty file
            returns.

        Raises:
            ValueError: If the range arguments are not one valid byte range;
                nothing is sent.
            SeclaiAPIStatusError: On an error status, including 416 when the
                range starts at or past the end of a non-empty file; its
                ``headers["Content-Range"]`` (``bytes */<size>``) gives the
                file size.
        """
        headers = _byte_range_headers(range_start, range_end, range_suffix)
        return self._stream_get(
            f"/v2/agent-runs/{run_id}/attachments/{attachment_id}",
            params=_strip_none({"download_name": download_name}),
            headers=headers,
        )

    # ── Agent AI Assistant ────────────────────────────────────────────────────

    def generate_agent_steps(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate agent steps.

        Args:
            agent_id: Agent identifier.
            body: Prompt and context for step generation.

        Returns:
            Generated steps suggestion.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/agents/{agent_id}/ai-assistant/generate-steps",
                json=body,
            ),
        )

    def generate_step_config(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate configuration for a single step.

        Args:
            agent_id: Agent identifier.
            body: Step type and context for config generation.

        Returns:
            Generated step configuration.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/agents/{agent_id}/ai-assistant/step-config",
                json=body,
            ),
        )

    def get_agent_ai_conversation_history(
        self,
        agent_id: str,
        *,
        step_type: str | None = None,
        step_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """Get the AI assistant conversation history for an agent.

        Args:
            agent_id: Agent identifier.
            step_type: Step type to look up. Required by the API. Keyword-only
                with no default so the released one-argument signature still
                imports, but a call that omits it cannot succeed.
            step_id: Filter to a single step.
            limit: Max turns to return (1-50, default 10).
            offset: Number of recent turns to skip.

        Returns:
            Conversation history with the AI assistant.

        Raises:
            ValueError: If ``step_type`` is missing. The API marks it required,
                so omitting it answers 422 naming the wire parameter; failing
                here names the argument instead, and makes the broken call
                obvious rather than deferring it to the server.
        """
        if not step_type:
            raise ValueError(
                "step_type is required by the API; pass e.g. step_type='llm'."
            )
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/agents/{agent_id}/ai-assistant/conversations",
                params=_strip_none(
                    {
                        "step_type": step_type,
                        "step_id": step_id,
                        "limit": limit,
                        "offset": offset,
                    }
                ),
            ),
        )

    def mark_agent_ai_suggestion(
        self, agent_id: str, conversation_id: str, body: dict[str, Any]
    ) -> None:
        """Mark an AI assistant suggestion as accepted or rejected.

        Args:
            agent_id: Agent identifier.
            conversation_id: Conversation identifier.
            body: Acceptance/rejection payload.
        """
        self.request(
            "PATCH",
            f"/agents/{agent_id}/ai-assistant/{conversation_id}",
            json=body,
        )

    # ── Agent Evaluations ─────────────────────────────────────────────────────

    def list_evaluation_criteria(
        self, agent_id: str, *, page: int = 1, limit: int = 50
    ) -> list[dict[str, Any]]:
        """List evaluation criteria for an agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed). **Ignored** unless the client opts in
                with ``api_version="2026-07-27"`` or later — the legacy response
                is unpaginated and always contains every criterion, so a
                paginate-until-empty loop over it never terminates.
            limit: Items per page. Ignored on the legacy shape, as above.

        Returns:
            The evaluation criteria. Either wire shape is accepted: a bare array
            by default, the canonical ``{data, pagination}`` envelope once opted
            in. Use :meth:`list_evaluation_criteria_page` for the metadata.
        """
        page_result = self.list_evaluation_criteria_page(
            agent_id, page=page, limit=limit
        )
        return unwrap_items(page_result)

    def list_evaluation_criteria_page(
        self, agent_id: str, *, page: int = 1, limit: int = 50
    ) -> dict[str, Any]:
        """List evaluation criteria for an agent with pagination metadata.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            ``{"data": [...], "pagination": {"page", "limit", "total", "pages",
            "has_next", "has_prev"}}`` when the client opts in with
            ``api_version="2026-07-27"`` or later.

            Without that opt-in the endpoint answers with a bare, **unpaginated**
            array of every criterion, which is returned as ``{"data": [...]}``
            with no ``pagination`` key — so read it with ``.get("pagination")``
            rather than indexing.
        """
        result = self.request(
            "GET",
            f"/agents/{agent_id}/evaluation-criteria",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _keyed_list(result, "data")

    def create_evaluation_criteria(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Create evaluation criteria for an agent.

        Args:
            agent_id: Agent identifier.
            body: Criteria definition.

        Returns:
            The created evaluation criteria.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/agents/{agent_id}/evaluation-criteria",
                json=body,
            ),
        )

    def get_evaluation_criteria(self, criteria_id: str) -> dict[str, Any]:
        """Get evaluation criteria by ID.

        Args:
            criteria_id: Evaluation criteria identifier.

        Returns:
            Evaluation criteria details.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}",
            ),
        )

    def update_evaluation_criteria(
        self, criteria_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
            body: Fields to update.

        Returns:
            The updated evaluation criteria.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PATCH",
                f"/agents/evaluation-criteria/{criteria_id}",
                json=body,
            ),
        )

    def delete_evaluation_criteria(self, criteria_id: str) -> None:
        """Delete evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
        """
        self.request("DELETE", f"/agents/evaluation-criteria/{criteria_id}")

    def get_evaluation_criteria_summary(self, criteria_id: str) -> dict[str, Any]:
        """Get the result summary for evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.

        Returns:
            Summary of evaluation results.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}/summary",
            ),
        )

    def list_evaluation_results(
        self,
        criteria_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        flagged_only: bool | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> dict[str, Any]:
        """List evaluation results for criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            status: Only results with this status.
            flagged_only: Only flagged results.
            time_from: Only results at or after this time (ISO 8601).
            time_to: Only results at or before this time (ISO 8601).
            version_id: Only results from runs that started on this version of the
                agent (a version ID, not a tag).

        Returns:
            The page of results under ``data`` with ``total``, ``page`` and
            ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}/results",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "status": status,
                        "flagged_only": flagged_only,
                        "time_from": time_from,
                        "time_to": time_to,
                        "version_id": _id_text(version_id),
                    }
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    def create_evaluation_result(
        self, criteria_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a manual evaluation result.

        Args:
            criteria_id: Evaluation criteria identifier.
            body: Evaluation result payload.

        Returns:
            The created evaluation result.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/agents/evaluation-criteria/{criteria_id}/results",
                json=body,
            ),
        )

    def list_compatible_runs(
        self,
        criteria_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        started_after: str | None = None,
    ) -> dict[str, Any]:
        """List agent runs compatible with evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            started_after: Only runs started after this time (ISO 8601).

        Returns:
            The page of compatible runs under ``data`` with ``total``, ``page`` and
            ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}/compatible-runs",
                params=_strip_none(
                    {"page": page, "limit": limit, "started_after": started_after}
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    def test_draft_evaluation(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Test a draft evaluation criteria without persisting.

        Args:
            agent_id: Agent identifier.
            body: Draft evaluation criteria and test run.

        Returns:
            Test evaluation result. ``status`` is ``"error"`` when the evaluator
            returned no verdict; from ``2026-10-21`` ``score`` and ``passed`` are
            then ``None``, and earlier versions return ``0.5`` and ``False``.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/agents/{agent_id}/evaluation-criteria/test-draft",
                json=body,
            ),
        )

    def list_agent_evaluation_results(
        self,
        agent_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        step: str | None = None,
        flagged_only: bool | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> dict[str, Any]:
        """List all evaluation results for an agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            status: Only results with this status.
            step: Only results for this agent step.
            flagged_only: Only flagged results.
            time_from: Only results at or after this time (ISO 8601).
            time_to: Only results at or before this time (ISO 8601).
            version_id: Only results from runs that started on this version of the
                agent (a version ID, not a tag).

        Returns:
            The page of results with their criteria under ``data`` with ``total``,
            ``page`` and ``limit``, on every API version. Once the client opts in
            with ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                f"/agents/{agent_id}/evaluation-results",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "status": status,
                        "step": step,
                        "flagged_only": flagged_only,
                        "time_from": time_from,
                        "time_to": time_to,
                        "version_id": _id_text(version_id),
                    }
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    def list_run_evaluation_results(
        self, agent_id: str, run_id: str, *, page: int = 1, limit: int = 50
    ) -> list[dict[str, Any]]:
        """List evaluation results for a specific agent run.

        Args:
            agent_id: Agent identifier.
            run_id: Run identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            The evaluation results. Either wire shape is accepted: a bare array
            by default, the canonical ``{data, pagination}`` envelope once the
            client opts in with ``api_version="2026-07-27"`` or later. Use
            :meth:`list_run_evaluation_results_page` for the metadata.
        """
        page_result = self.list_run_evaluation_results_page(
            agent_id, run_id, page=page, limit=limit
        )
        return unwrap_items(page_result)

    def list_run_evaluation_results_page(
        self, agent_id: str, run_id: str, *, page: int = 1, limit: int = 50
    ) -> dict[str, Any]:
        """List evaluation results for a run, with pagination metadata.

        Args:
            agent_id: Agent identifier.
            run_id: Run identifier.
            page: Page number (1-indexed). Ignored unless the client opts in with
                ``api_version="2026-07-27"`` or later; the legacy response is
                unpaginated and always contains every result for the run.
            limit: Items per page. Ignored on the legacy shape, as above.

        Returns:
            ``{"data": [...], "pagination": {...}}`` when opted in, otherwise
            ``{"data": [...]}`` with no ``pagination`` key.
        """
        result = self.request(
            "GET",
            f"/agents/{agent_id}/runs/{run_id}/evaluation-results",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _keyed_list(result, "data")

    def list_evaluation_runs(
        self,
        agent_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        step: str | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> dict[str, Any]:
        """List evaluation run summaries for an agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            status: Only runs with this status.
            step: Only runs for this agent step.
            time_from: Only runs at or after this time (ISO 8601).
            time_to: Only runs at or before this time (ISO 8601).
            version_id: Only evaluation runs from runs that started on this version of the
                agent (a version ID, not a tag).

        Returns:
            The page of run summaries under ``data`` with ``total``, ``page`` and
            ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                f"/agents/{agent_id}/evaluation-runs",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "status": status,
                        "step": step,
                        "time_from": time_from,
                        "time_to": time_to,
                        "version_id": _id_text(version_id),
                    }
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    def get_non_manual_evaluation_summary(
        self,
        agent_id: str | None = None,
        *,
        days: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Get the non-manual evaluation summary, scoped to an agent when opted in.

        Args:
            agent_id: Agent identifier; omit it for the account-wide summary.
                Scoping is part of the ``2026-07-27`` changeset: on the legacy
                baseline the API **ignores** it and always returns the
                account-wide rollup, so set ``api_version="2026-07-27"`` (or
                pin the account) to get per-agent numbers.
            days: Report the last this many days (the API defaults to 30).
            start_date: First day to report (YYYY-MM-DD). When given it
                overrides ``days``, and the range runs to ``end_date`` or today.
            end_date: Last day to report (YYYY-MM-DD). Ignored without
                ``start_date``. From ``2026-12-04`` a range that ends before it
                starts, an omitted ``end_date`` being today (UTC), is a 400;
                earlier versions return an all-zero summary.

        Returns:
            Summary of automated evaluation results — for ``agent_id`` when the
            client has opted in, account-wide otherwise. The two are
            indistinguishable in the payload, so check the client's
            ``api_version`` rather than the response. From ``2026-10-21``,
            ``failed`` and the rates leave out results counted in ``error``.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/agents/evaluation-results/non-manual-summary",
                params=_strip_none(
                    {
                        "agent_id": agent_id,
                        "days": days,
                        "start_date": start_date,
                        "end_date": end_date,
                    }
                ),
            ),
        )

    # ── Agent Email Governance ────────────────────────────────────────────────────

    def list_agent_email_optouts(
        self,
        *,
        agent_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """List recipients who have opted out of this account's agent emails.

        Args:
            agent_id: Filter to one agent (account-wide opt-outs still apply).
            limit: Page size (1-200, default 50).
            offset: Rows to skip.

        Returns:
            The page of opt-outs under ``items`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/agents/agent-email-optouts",
                params=_strip_none(
                    {"agent_id": agent_id, "limit": limit, "offset": offset}
                ),
            ),
            "items",
            ("total",),
        )

    def remove_agent_email_optout(self, optout_id: str) -> None:
        """Revoke an opt-out, opting the recipient back in to agent emails.

        Args:
            optout_id: Opt-out identifier.

        """
        self.request("DELETE", f"/agents/agent-email-optouts/{optout_id}")

    def list_blocked_email_senders(
        self,
        *,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """List the account's blocked inbound email senders and the auto-block mode.

        Args:
            limit: Page size (1-200, default 50).
            offset: Rows to skip.

        Returns:
            The page of blocked senders under ``items`` with ``total`` and
            ``auto_block_mode``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/agents/blocked-email-senders",
                params=_strip_none({"limit": limit, "offset": offset}),
            ),
            "items",
            ("total",),
        )

    def block_email_sender(self, body: dict[str, Any]) -> dict[str, Any]:
        """Add a sender address or a whole domain to the account blocklist.

        Args:
            body: ``sender_email`` plus optional ``match_type`` (``address``
                default, or ``domain``) and ``note``.

        Returns:
            The blocked-sender entry.

        """
        return cast(
            dict[str, Any],
            self.request("POST", "/agents/blocked-email-senders", json=body),
        )

    def unblock_email_sender(self, blocked_id: str) -> None:
        """Remove a blocked sender by id.

        Args:
            blocked_id: Blocked-sender identifier.

        """
        self.request("DELETE", f"/agents/blocked-email-senders/{blocked_id}")

    def set_auto_block_mode(self, body: dict[str, Any]) -> dict[str, Any]:
        """Set whether a governance BLOCK auto-adds the sender to the blocklist.

        Args:
            body: ``mode``: ``disabled``, ``input``, or ``input_and_output``.

        Returns:
            The first 50 blocked senders under ``items`` with ``auto_block_mode``,
            on every API version. ``total`` is the account's count by default, and
            the number of rows returned once the client opts in with
            ``api_version="2026-07-27"`` or later, where the response also carries
            ``data`` and ``pagination``.
        """
        return _keyed_list(
            self.request("PUT", "/agents/blocked-email-senders/mode", json=body),
            "items",
            ("total",),
        )

    def list_inbound_email_rejections(
        self,
        *,
        agent_id: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """List recent inbound emails discarded before running an agent.

        Args:
            agent_id: Filter to a single agent's rejections.
            limit: Maximum results (1-200, default 50).

        Returns:
            The discarded inbound emails, as a list on every API version.
        """
        return unwrap_items(
            self.request(
                "GET",
                "/agents/inbound-email-rejections",
                params=_strip_none({"agent_id": agent_id, "limit": limit}),
            )
        )

    def get_inbound_email_status(self) -> dict[str, Any]:
        """Get the account's inbound-email overload status.

        Returns:
            Whether the breaker has paused inbound mail, and the queued backlog size.

        """
        return cast(dict[str, Any], self.request("GET", "/agents/inbound-email-status"))

    def cancel_queued_email_runs(self) -> dict[str, Any]:
        """Cancel all of the account's QUEUED (over-quota parked) inbound-email runs.

        Each ends ``cancelled``, or ``failed`` with ``Seclai-Version`` before
        2026-11-08.

        Returns:
            The count cancelled.

        """
        return cast(
            dict[str, Any],
            self.request("POST", "/agents/inbound-email-status/cancel-queued"),
        )

    def resume_inbound_email(self) -> dict[str, Any]:
        """Manually lift the account-wide inbound-email pause.

        Returns:
            Whether the pause was lifted. One-shot: the breaker re-arms if still overloaded.

        """
        return cast(
            dict[str, Any],
            self.request("POST", "/agents/inbound-email-status/resume"),
        )

    # ── Agent Email Triggers ──────────────────────────────────────────────────────

    def set_email_trigger_config(
        self,
        agent_id: str,
        trigger_id: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """Configure an agent's EMAIL_RECEIVED trigger.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier.
            body: Fields to set (alias, allowed_senders, ignore_auto_generated,
                require_sender_auth, queue_on_quota, run_on_attachment_mismatch).
                Omitted fields are unchanged.

        Returns:
            The trigger's resolved email address(es) and config.

        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/agents/{agent_id}/triggers/{trigger_id}/email-config",
                json=body,
            ),
        )

    def set_slack_trigger_config(
        self,
        agent_id: str,
        trigger_id: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """Configure an agent's SLACK_COMMAND trigger.

        People run the agent from Slack with ``/seclai`` or the message shortcut.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier.
            body: Fields to set (mcp_client_id, alias, form, scope,
                channel_ids, allow_dms, activation, visibility,
                start_without_form, turns_enabled, turns_anyone, max_turns,
                include_invoker_email, notify_failure_after_answer). Omitted
                fields are unchanged. ``alias`` is the name people type after
                ``/seclai`` to run this agent; it is generated from the agent's
                name when not set. A run's input is the text after
                ``/seclai <alias>``, or the message the shortcut was used on;
                form values reach it as ``{{metadata.<key>}}``.
                Deprecated: ``input``, the trigger's input template; the API
                ignores it. A body that still sets it is sent as given, so
                existing callers keep working.
                Changing ``form``, ``visibility``, ``include_invoker_email`` or
                ``notify_failure_after_answer`` saves a version of the agent.
                ``auto_promote: False`` keeps that version from going live; it
                requires a plan with agent versioning and
                ``expected_change_id``, the latest version the change is based
                on (as ``str``). The other fields belong to no version and take
                effect at once either way.

        Returns:
            The trigger's Slack config, with ``missing_scopes`` listing what the
            Slack connection lacks for optional features.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/agents/{agent_id}/triggers/{trigger_id}/slack-config",
                json=body,
            ),
        )

    def set_accepted_attachments(
        self,
        agent_id: str,
        trigger_id: str,
        accepted_attachments: (
            Sequence[AcceptedAttachmentSlot | Mapping[str, Any]] | None
        ),
        *,
        auto_promote: bool | None = None,
        expected_change_id: str | UUID | None = None,
    ) -> AcceptedAttachmentsResponse:
        """Declare the input attachments a trigger accepts.

        Replaces the trigger's declaration. A run's files are each assigned to
        one declared attachment before any step runs, and steps reference one as
        ``{{agent.attachments.<name>}}``. Only ``dynamic_input``,
        ``email_received`` and ``slack_command`` triggers take files. The API answers 400 when the
        agent references an attachment the new declaration leaves out.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier, as :meth:`get_agent` returns it.
            accepted_attachments: The attachments, each with a ``name`` and
                optional ``label``, ``content_types``, ``name_pattern``, ``min``
                and ``max``, as dicts or as the ``AcceptedAttachmentSlot``
                models a response returns. ``None`` accepts any files, as one
                attachment named ``files``, and is sent as ``null``.
            auto_promote: ``False`` saves the change as the latest version
                without making it live, which requires a plan with agent
                versioning and ``expected_change_id``. Unset, the API makes the
                saved version live.
            expected_change_id: The latest version this change is based on; the
                API answers 409 when a newer one exists. Unset, the change is
                made to the live version and made live. A response's
                ``change_id`` can be passed as it is.

        Returns:
            The trigger's ``accepted_attachments`` with its ``agent_id`` and
            ``trigger_id``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        body: dict[str, Any] = {
            "accepted_attachments": (
                None
                if accepted_attachments is None
                else [
                    (
                        slot.to_dict()
                        if isinstance(slot, AcceptedAttachmentSlot)
                        else dict(slot)
                    )
                    for slot in accepted_attachments
                ]
            ),
            **_version_options(
                auto_promote=auto_promote, expected_change_id=expected_change_id
            ),
        }
        payload = self.request(
            "PUT",
            f"/agents/{agent_id}/triggers/{trigger_id}/accepted-attachments",
            json=body,
        )
        return _parse_model(payload, AcceptedAttachmentsResponse)

    def get_metadata_keys(
        self,
        agent_id: str,
        trigger_id: str,
    ) -> MetadataKeysResponse:
        """Get the run metadata keys a trigger declares.

        Steps reference a declared key as ``{{metadata.<key>}}``. ``system``
        and ``source`` keys are written by the platform and are never required;
        ``custom`` keys are sent by the caller. A run you start is refused with
        a 400 when it lacks a required key or sends a custom key the trigger
        does not declare.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier, as :meth:`get_agent` returns it.

        Returns:
            The trigger's ``metadata_keys``, the ``declarable_keys`` its type
            offers, and ``accepts_any_source_key``. ``warnings`` is always
            empty here.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/agents/{agent_id}/triggers/{trigger_id}/metadata-keys",
        )
        return _parse_model(payload, MetadataKeysResponse)

    def set_metadata_keys(
        self,
        agent_id: str,
        trigger_id: str,
        metadata_keys: Sequence[MetadataKeyDeclaration | Mapping[str, Any]],
        *,
        auto_promote: bool | None = None,
        expected_change_id: str | UUID | None = None,
    ) -> MetadataKeysResponse:
        """Declare the run metadata keys a trigger accepts.

        Replaces the trigger's whole declaration. The API answers 400 when the
        agent references a key that no trigger of its branch then declares.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier, as :meth:`get_agent` returns it.
            metadata_keys: The keys, each with a ``key``, an ``origin``
                (``system``, ``source`` or ``custom``) and an optional
                ``required`` (default ``False``; only a ``custom`` key can be
                required), as dicts or as the ``MetadataKeyDeclaration``
                models :meth:`get_metadata_keys` returns, so its
                ``metadata_keys`` can be edited and sent back. ``[]`` declares
                none.
            auto_promote: ``False`` saves the change as the latest version
                without making it live, which requires a plan with agent
                versioning and ``expected_change_id``. Unset, the API makes the
                saved version live.
            expected_change_id: The latest version this change is based on; the
                API answers 409 when a newer one exists. Unset, the change is
                made to the live version and made live. A response's
                ``change_id`` can be passed as it is.

        Returns:
            The new declaration, as :meth:`get_metadata_keys` returns it.
            ``warnings``, when the API sends it, names agents whose
            ``call_agent`` mapping no longer fits it; it is ``UNSET`` when
            omitted, so check ``isinstance(result.warnings, Unset)`` first
            (``from seclai import Unset``).

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        body: dict[str, Any] = {
            "metadata_keys": [
                key.to_dict() if isinstance(key, MetadataKeyDeclaration) else dict(key)
                for key in metadata_keys
            ],
            **_version_options(
                auto_promote=auto_promote, expected_change_id=expected_change_id
            ),
        }
        payload = self.request(
            "PUT",
            f"/agents/{agent_id}/triggers/{trigger_id}/metadata-keys",
            json=body,
        )
        return _parse_model(payload, MetadataKeysResponse)

    # ── Knowledge Bases ───────────────────────────────────────────────────────

    def list_knowledge_bases(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        sort: str = "created_at",
        order: str = "desc",
    ) -> dict[str, Any]:
        """List knowledge bases.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (``"asc"`` or ``"desc"``).

        Returns:
            The page of knowledge bases under ``knowledge_bases`` with ``total``,
            ``page`` and ``limit``, on every API version. Once the client opts in
            with ``api_version="2026-07-27"`` or later the response also carries
            ``data`` and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/knowledge_bases",
                params=_strip_none(
                    {"page": page, "limit": limit, "sort": sort, "order": order}
                ),
            ),
            "knowledge_bases",
            _PAGE_COUNTERS,
        )

    def create_knowledge_base(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a knowledge base.

        Args:
            body: Knowledge base creation payload.

        Returns:
            The created knowledge base.
        """
        return cast(dict[str, Any], self.request("POST", "/knowledge_bases", json=body))

    def get_knowledge_base(self, knowledge_base_id: str) -> dict[str, Any]:
        """Get a knowledge base by ID.

        Args:
            knowledge_base_id: Knowledge base identifier.

        Returns:
            Knowledge base details.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/knowledge_bases/{knowledge_base_id}",
            ),
        )

    def update_knowledge_base(
        self, knowledge_base_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a knowledge base.

        Args:
            knowledge_base_id: Knowledge base identifier.
            body: Fields to update.

        Returns:
            The updated knowledge base.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/knowledge_bases/{knowledge_base_id}",
                json=body,
            ),
        )

    def delete_knowledge_base(self, knowledge_base_id: str) -> None:
        """Delete a knowledge base.

        Args:
            knowledge_base_id: Knowledge base identifier.
        """
        self.request("DELETE", f"/knowledge_bases/{knowledge_base_id}")

    def get_knowledge_base_metadata_key_stats(
        self, knowledge_base_id: str
    ) -> KnowledgeBaseMetadataKeyStats:
        """Count the item-metadata keys on a knowledge base's content.

        For choosing the keys a content trigger declares
        (:meth:`set_metadata_keys`). Each item is counted once, at its latest
        version; a null value counts as absent, and reserved and
        platform-set keys are left out.

        Args:
            knowledge_base_id: Knowledge base identifier.

        Returns:
            One entry in ``windows`` per window (``all_time``,
            ``last_30_days``, ``last_7_days``), each with ``total_items`` and
            its ``keys``, most frequent first, with their top values.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET", f"/knowledge_bases/{knowledge_base_id}/metadata-key-stats"
        )
        return _parse_model(payload, KnowledgeBaseMetadataKeyStats)

    # ── Memory Banks ──────────────────────────────────────────────────────────

    def list_memory_banks(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        sort: str = "created_at",
        order: str = "desc",
        # Named for the wire param; shadows the builtin, so don't call type() here.
        type: str | None = None,
    ) -> dict[str, Any]:
        """List memory banks.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (``"asc"`` or ``"desc"``).
            type: Only banks of this type (``"conversation"`` or ``"general"``).

        Returns:
            The page of memory banks under ``memory_banks`` with ``total``, ``page``
            and ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/memory_banks",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "sort": sort,
                        "order": order,
                        "type": type,
                    }
                ),
            ),
            "memory_banks",
            _PAGE_COUNTERS,
        )

    def create_memory_bank(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a memory bank.

        Args:
            body: Memory bank creation payload (name, type, config, etc.).

        Returns:
            The created memory bank.
        """
        return cast(dict[str, Any], self.request("POST", "/memory_banks", json=body))

    def get_memory_bank(self, memory_bank_id: str) -> dict[str, Any]:
        """Get a memory bank by ID.

        Args:
            memory_bank_id: Memory bank identifier.

        Returns:
            Memory bank details.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/memory_banks/{memory_bank_id}",
            ),
        )

    def update_memory_bank(
        self, memory_bank_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
            body: Fields to update.

        Returns:
            The updated memory bank.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/memory_banks/{memory_bank_id}",
                json=body,
            ),
        )

    def delete_memory_bank(self, memory_bank_id: str) -> None:
        """Delete a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
        """
        self.request("DELETE", f"/memory_banks/{memory_bank_id}")

    def get_agents_using_memory_bank(self, memory_bank_id: str) -> JSONValue:
        """Get agents that use a specific memory bank.

        Args:
            memory_bank_id: Memory bank identifier.

        Returns:
            The agents using this memory bank, as a list on every API version.
        """
        return cast(
            JSONValue,
            unwrap_items(self.request("GET", f"/memory_banks/{memory_bank_id}/agents")),
        )

    def get_memory_bank_stats(
        self,
        memory_bank_id: str,
        *,
        days: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> JSONValue:
        """Get statistics for a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
            days: Report the last this many days (the API defaults to 30).
            start_date: First day to report (YYYY-MM-DD). Only with
                ``end_date``, when the two override ``days``; either alone is
                ignored.
            end_date: Last day to report (YYYY-MM-DD). Only with ``start_date``.

        Returns:
            Memory bank statistics.
        """
        return self.request(
            "GET",
            f"/memory_banks/{memory_bank_id}/stats",
            params=_strip_none(
                {"days": days, "start_date": start_date, "end_date": end_date}
            ),
        )

    def compact_memory_bank(self, memory_bank_id: str) -> None:
        """Trigger compaction of a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
        """
        self.request("POST", f"/memory_banks/{memory_bank_id}/compact")

    def delete_memory_bank_source(self, memory_bank_id: str) -> None:
        """Delete the source backing a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
        """
        self.request("DELETE", f"/memory_banks/{memory_bank_id}/source")

    def test_memory_bank_compaction(
        self, memory_bank_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Test compaction of a memory bank without applying.

        Args:
            memory_bank_id: Memory bank identifier.
            body: Test compaction parameters.

        Returns:
            Compaction test result.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/memory_banks/{memory_bank_id}/test-compaction",
                json=body,
            ),
        )

    def test_compaction_prompt_standalone(self, body: dict[str, Any]) -> dict[str, Any]:
        """Test a compaction prompt without an existing memory bank.

        Args:
            body: Standalone test compaction parameters.

        Returns:
            Compaction test result.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/memory_banks/test-compaction",
                json=body,
            ),
        )

    def list_memory_bank_templates(self) -> JSONValue:
        """List available memory bank templates.

        Returns:
            The available templates, as a list on every API version.
        """
        return cast(
            JSONValue, unwrap_items(self.request("GET", "/memory_banks/templates"))
        )

    def generate_memory_bank_config(self, body: dict[str, Any]) -> dict[str, Any]:
        """Use the AI assistant to generate memory bank configuration.

        Args:
            body: Prompt and context for config generation.

        Returns:
            Generated memory bank configuration.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/memory_banks/ai-assistant",
                json=body,
            ),
        )

    def get_memory_bank_ai_last_conversation(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> dict[str, Any]:
        """Get the last AI assistant conversation for memory banks.

        Args:
            limit: Most turns to return (the API defaults to 5).
            offset: Number of most recent turns to skip.

        Returns:
            Last conversation with the memory bank AI assistant.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/memory_banks/ai-assistant/last-conversation",
                params=_strip_none({"limit": limit, "offset": offset}),
            ),
        )

    def accept_memory_bank_ai_suggestion(
        self, conversation_id: str, body: dict[str, Any]
    ) -> JSONValue:
        """Accept an AI assistant suggestion for a memory bank.

        Args:
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Acceptance result.
        """
        return self.request(
            "PATCH",
            f"/memory_banks/ai-assistant/{conversation_id}",
            json=body,
        )

    # ── Sources (additional) ──────────────────────────────────────────────────

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a new source.

        Args:
            body: Source creation payload.

        Returns:
            The created source.
        """
        return cast(dict[str, Any], self.request("POST", "/sources", json=body))

    def get_source(self, source_id: str) -> dict[str, Any]:
        """Get a source by ID.

        Args:
            source_id: Source identifier.

        Returns:
            Source details.
        """
        return cast(dict[str, Any], self.request("GET", f"/sources/{source_id}"))

    def update_source(self, source_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Update a source.

        Args:
            source_id: Source identifier.
            body: Fields to update.

        Returns:
            The updated source.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/sources/{source_id}",
                json=body,
            ),
        )

    def list_email_source_rejections(
        self,
        source_id: str,
        *,
        page: int | None = None,
        limit: int | None = None,
    ) -> EmailSourceRejectionListResponse:
        """List mail an email content source refused, newest first.

        Each entry says who sent the message and why it was refused, never its
        subject or body. To accept a refused sender, add its ``from_address`` or
        that address's domain to the source's ``email_allowed_senders`` — which
        only helps when ``authenticated`` is true. Requires an account owner or
        administrator; the API answers 404 for a source that is not an email
        source.

        Args:
            source_id: Source identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (1-100, default 20).

        Returns:
            The refusals under ``data``, and ``pagination``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = self.request(
            "GET",
            f"/sources/{source_id}/email-rejections",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _parse_model(payload, EmailSourceRejectionListResponse)

    def delete_source(self, source_id: str) -> None:
        """Delete a source.

        Args:
            source_id: Source identifier.
        """
        self.request("DELETE", f"/sources/{source_id}")

    def upload_inline_text_to_source(
        self, source_connection_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Upload inline text content to a source connection.

        Args:
            source_connection_id: Source connection identifier.
            body: Inline text payload with title and content.

        Returns:
            Upload response details.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/sources/{source_connection_id}",
                json=body,
            ),
        )

    def list_source_contents(
        self,
        source_id: str,
        *,
        page: int | None = None,
        limit: int | None = None,
        sort: str | None = None,
        order: str | None = None,
        status: str | None = None,
        content_version_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """List a source's content items and their indexing status.

        Args:
            source_id: Source identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (1-100, default 20).
            sort: Sort field — ``created_at``, ``title`` or ``status``.
            order: ``asc`` or ``desc``.
            status: Keep only one status: ``pending``, ``fetching``,
                ``transcribing``, ``scanning``, ``indexing``, ``completed`` or
                ``failed``.
            content_version_ids: Keep only these items — the
                ``content_version_id`` values the upload methods return — to
                poll a batch of uploads in one request. Keep it to about 100:
                the ids travel in the query string, and a URL over 8,192 bytes
                is rejected with a 414. The API itself accepts at most 500.

        Returns:
            ``{"data": [...], "pagination": {...}}`` on every API version. An
            empty ``content_version_ids`` matches nothing: an empty page is
            returned without sending a request.
        """
        if content_version_ids is not None and not content_version_ids:
            return _empty_page(page=page or 1, limit=limit or 20)
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/sources/{source_id}/contents",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "sort": sort,
                        "order": order,
                        "status": status,
                        "content_version_id": content_version_ids,
                    }
                ),
            ),
        )

    def get_source_content_status(
        self, source_id: str, content_version_id: str
    ) -> dict[str, Any]:
        """Get one content item's indexing status.

        Args:
            source_id: Source identifier.
            content_version_id: The ``content_version_id`` an upload returned.

        Returns:
            The item and its indexing status.
        """
        return cast(
            dict[str, Any],
            self.request("GET", f"/sources/{source_id}/contents/{content_version_id}"),
        )

    # ── Source Exports ────────────────────────────────────────────────────────

    def list_source_exports(
        self, source_id: str, *, page: int = 1, limit: int = 50
    ) -> dict[str, Any]:
        """List exports for a source.

        Args:
            source_id: Source identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            Paginated list of exports.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/sources/{source_id}/exports",
                params=_strip_none({"page": page, "limit": limit}),
            ),
        )

    def create_source_export(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Create an export for a source.

        Args:
            source_id: Source identifier.
            body: Export configuration (format, filters, etc.).

        Returns:
            The created export.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/sources/{source_id}/exports",
                json=body,
            ),
        )

    def get_source_export(self, source_id: str, export_id: str) -> dict[str, Any]:
        """Get details of a source export.

        Args:
            source_id: Source identifier.
            export_id: Export identifier.

        Returns:
            Export details.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/sources/{source_id}/exports/{export_id}",
            ),
        )

    def cancel_source_export(self, source_id: str, export_id: str) -> dict[str, Any]:
        """Cancel a source export.

        Args:
            source_id: Source identifier.
            export_id: Export identifier.

        Returns:
            The updated export.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/sources/{source_id}/exports/{export_id}/cancel",
            ),
        )

    def delete_source_export(self, source_id: str, export_id: str) -> None:
        """Delete a source export.

        Args:
            source_id: Source identifier.
            export_id: Export identifier.
        """
        self.request("DELETE", f"/sources/{source_id}/exports/{export_id}")

    def download_source_export(self, source_id: str, export_id: str) -> httpx.Response:
        """Download a completed source export.

        Returns a **streaming** response. The caller is responsible for
        consuming and closing the response::

            response = client.download_source_export("src", "exp")
            try:
                for chunk in response.iter_bytes():
                    f.write(chunk)
            finally:
                response.close()

        Args:
            source_id: Source identifier.
            export_id: Export identifier.

        Returns:
            A streaming ``httpx.Response``. Must be closed by the caller.
        """
        return self._stream_get(f"/sources/{source_id}/exports/{export_id}/download")

    def estimate_source_export(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Estimate the size/cost of a source export.

        Args:
            source_id: Source identifier.
            body: Export estimation parameters.

        Returns:
            Export estimate.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/sources/{source_id}/exports/estimate",
                json=body,
            ),
        )

    # ── Source Embedding Migrations ───────────────────────────────────────────

    def get_source_embedding_migration(self, source_id: str) -> dict[str, Any]:
        """Get the embedding migration status for a source.

        Args:
            source_id: Source identifier.

        Returns:
            Migration status.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/sources/{source_id}/embedding-migration",
            ),
        )

    def start_source_embedding_migration(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Start an embedding migration for a source.

        Args:
            source_id: Source identifier.
            body: Migration configuration.

        Returns:
            The started migration.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/sources/{source_id}/embedding-migration",
                json=body,
            ),
        )

    def cancel_source_embedding_migration(self, source_id: str) -> dict[str, Any]:
        """Cancel an in-progress embedding migration for a source.

        Args:
            source_id: Source identifier.

        Returns:
            The cancelled migration.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/sources/{source_id}/embedding-migration/cancel",
            ),
        )

    # ── Content (additional) ──────────────────────────────────────────────────

    def replace_content_with_inline_text(
        self, content_version_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Replace content with inline text.

        Args:
            content_version_id: Content version identifier.
            body: Inline text payload.

        Returns:
            Upload response.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PUT",
                f"/contents/{content_version_id}",
                json=body,
            ),
        )

    # ── Solutions ─────────────────────────────────────────────────────────────

    def list_solutions(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        sort: str = "created_at",
        order: str = "desc",
        search: str | None = None,
    ) -> dict[str, Any]:
        """List solutions.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (``"asc"`` or ``"desc"``).
            search: Only solutions whose name contains this text, ignoring case.

        Returns:
            Paginated list of solutions.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/solutions",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "sort": sort,
                        "order": order,
                        "search": search,
                    }
                ),
            ),
        )

    def create_solution(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a solution.

        Args:
            body: Solution creation payload.

        Returns:
            The created solution.
        """
        return cast(dict[str, Any], self.request("POST", "/solutions", json=body))

    def get_solution(self, solution_id: str) -> dict[str, Any]:
        """Get a solution by ID.

        Args:
            solution_id: Solution identifier.

        Returns:
            Solution details.
        """
        return cast(dict[str, Any], self.request("GET", f"/solutions/{solution_id}"))

    def update_solution(self, solution_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Update a solution.

        Args:
            solution_id: Solution identifier.
            body: Fields to update.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "PATCH",
                f"/solutions/{solution_id}",
                json=body,
            ),
        )

    def delete_solution(self, solution_id: str) -> None:
        """Delete a solution.

        Args:
            solution_id: Solution identifier.
        """
        self.request("DELETE", f"/solutions/{solution_id}")

    def link_agents_to_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Link agents to a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to link.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/agents",
                json=body,
            ),
        )

    def unlink_agents_from_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Unlink agents from a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to unlink.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "DELETE",
                f"/solutions/{solution_id}/agents",
                json=body,
            ),
        )

    def link_knowledge_bases_to_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Link knowledge bases to a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to link.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/knowledge-bases",
                json=body,
            ),
        )

    def unlink_knowledge_bases_from_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Unlink knowledge bases from a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to unlink.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "DELETE",
                f"/solutions/{solution_id}/knowledge-bases",
                json=body,
            ),
        )

    def link_source_connections_to_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Link source connections to a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to link.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/source-connections",
                json=body,
            ),
        )

    def unlink_source_connections_from_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Unlink source connections from a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to unlink.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            self.request(
                "DELETE",
                f"/solutions/{solution_id}/source-connections",
                json=body,
            ),
        )

    def list_solution_conversations(self, solution_id: str) -> list[dict[str, Any]]:
        """List AI assistant conversations for a solution.

        Args:
            solution_id: Solution identifier.

        Returns:
            The conversation turns, as a list on every API version.
        """
        return unwrap_items(
            self.request(
                "GET",
                f"/solutions/{solution_id}/conversations",
            )
        )

    def add_solution_conversation_turn(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Add a turn to a solution AI conversation.

        Args:
            solution_id: Solution identifier.
            body: Conversation turn payload.

        Returns:
            The conversation response.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/conversations",
                json=body,
            ),
        )

    def mark_solution_conversation_turn(
        self, solution_id: str, conversation_id: str, body: dict[str, Any]
    ) -> None:
        """Mark a solution conversation turn as accepted or rejected.

        Args:
            solution_id: Solution identifier.
            conversation_id: Conversation identifier.
            body: Acceptance/rejection payload.
        """
        self.request(
            "PATCH",
            f"/solutions/{solution_id}/conversations/{conversation_id}",
            json=body,
        )

    def generate_solution_ai_plan(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate a solution plan.

        Args:
            solution_id: Solution identifier.
            body: Prompt and context.

        Returns:
            Generated plan with proposed actions.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/generate",
                json=body,
            ),
        )

    def generate_solution_ai_knowledge_base(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate a knowledge base plan for a solution.

        Args:
            solution_id: Solution identifier.
            body: Prompt and context.

        Returns:
            Generated knowledge base plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/knowledge-base",
                json=body,
            ),
        )

    def generate_solution_ai_source(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate a source plan for a solution.

        Args:
            solution_id: Solution identifier.
            body: Prompt and context.

        Returns:
            Generated source plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/source",
                json=body,
            ),
        )

    def accept_solution_ai_plan(
        self, solution_id: str, conversation_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Accept an AI-generated solution plan.

        Args:
            solution_id: Solution identifier.
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Result of applying the plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/{conversation_id}/accept",
                json=body,
            ),
        )

    def decline_solution_ai_plan(self, solution_id: str, conversation_id: str) -> None:
        """Decline an AI-generated solution plan.

        Args:
            solution_id: Solution identifier.
            conversation_id: Conversation identifier.
        """
        self.request(
            "POST",
            f"/solutions/{solution_id}/ai-assistant/{conversation_id}/decline",
        )

    # ── Governance AI ─────────────────────────────────────────────────────────

    def generate_governance_ai_plan(self, body: dict[str, Any]) -> dict[str, Any]:
        """Use the AI assistant to generate a governance plan.

        Args:
            body: Prompt and context for governance policy management.

        Returns:
            Generated governance plan with proposed actions.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/governance/ai-assistant",
                json=body,
            ),
        )

    def list_governance_ai_conversations(
        self, *, limit: int | None = None
    ) -> list[dict[str, Any]]:
        """List governance AI assistant conversations.

        Args:
            limit: Most conversations to return (the API defaults to 20).

        Returns:
            The governance conversations, as a list on every API version.
        """
        return unwrap_items(
            self.request(
                "GET",
                "/governance/ai-assistant/conversations",
                params=_strip_none({"limit": limit}),
            )
        )

    def accept_governance_ai_plan(self, conversation_id: str) -> dict[str, Any]:
        """Accept an AI-generated governance plan.

        Args:
            conversation_id: Conversation identifier.

        Returns:
            Result of applying the governance plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/governance/ai-assistant/{conversation_id}/accept",
            ),
        )

    def decline_governance_ai_plan(self, conversation_id: str) -> None:
        """Decline an AI-generated governance plan.

        Args:
            conversation_id: Conversation identifier.
        """
        self.request(
            "POST",
            f"/governance/ai-assistant/{conversation_id}/decline",
        )

    # ── Alerts ────────────────────────────────────────────────────────────────

    def list_alerts(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        severity: str | None = None,
        agent_id: str | None = None,
        source_connection_id: str | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> JSONValue:
        """List alerts.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            status: Filter by alert status.
            severity: Deprecated and ignored. The API declares no severity filter
                on this endpoint, so it never filtered anything, and sending it
                is a 422 once ``api_version`` is ``2026-07-27`` or later. It is
                accepted and dropped so existing call sites keep working.
            agent_id: Only alerts for this agent.
            source_connection_id: Only alerts for this source.
            time_from: Only alerts at or after this time (ISO 8601).
            time_to: Only alerts at or before this time (ISO 8601).
            version_id: Only alerts about one run that started on this agent
                version (a version ID, not a tag), and consecutive-failure,
                error-rate and run-burst alerts that count only its runs. Some
                of the latter were not emailed and are missing from the
                unfiltered list.

        Returns:
            Paginated list of alerts.
        """
        return self.request(
            "GET",
            "/alerts",
            params=_strip_none(
                {
                    "page": page,
                    "limit": limit,
                    "status": status,
                    "agent_id": agent_id,
                    "source_connection_id": source_connection_id,
                    "time_from": time_from,
                    "time_to": time_to,
                    "version_id": _id_text(version_id),
                }
            ),
        )

    def get_alert(self, alert_id: str) -> JSONValue:
        """Get an alert by ID.

        Args:
            alert_id: Alert identifier.

        Returns:
            Alert details.
        """
        return self.request("GET", f"/alerts/{alert_id}")

    def change_alert_status(self, alert_id: str, body: dict[str, Any]) -> JSONValue:
        """Change the status of an alert.

        Args:
            alert_id: Alert identifier.
            body: New status payload.

        Returns:
            Updated alert.
        """
        return self.request("POST", f"/alerts/{alert_id}/status", json=body)

    def add_alert_comment(self, alert_id: str, body: dict[str, Any]) -> JSONValue:
        """Add a comment to an alert.

        Args:
            alert_id: Alert identifier.
            body: Comment payload.

        Returns:
            Comment result.
        """
        return self.request("POST", f"/alerts/{alert_id}/comments", json=body)

    def subscribe_to_alert(self, alert_id: str) -> JSONValue:
        """Subscribe to an alert.

        Args:
            alert_id: Alert identifier.

        Returns:
            Subscription result.
        """
        return self.request("POST", f"/alerts/{alert_id}/subscribe")

    def unsubscribe_from_alert(self, alert_id: str) -> JSONValue:
        """Unsubscribe from an alert.

        Args:
            alert_id: Alert identifier.

        Returns:
            Unsubscription result.
        """
        return self.request("POST", f"/alerts/{alert_id}/unsubscribe")

    # ── Alert Configs ─────────────────────────────────────────────────────────

    def list_alert_configs(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        agent_id: str | None = None,
        source_connection_id: str | None = None,
        scope: str | None = None,
    ) -> JSONValue:
        """List alert configurations.

        Args:
            page: Page number (1-indexed). **Ignored** unless the client opts in
                with ``api_version="2026-07-27"`` or later — by default the
                response is unpaginated and always contains every configuration.
            limit: Items per page. Ignored by default, as above.
            agent_id: Only configurations for this agent.
            source_connection_id: Only configurations for this source.
            scope: ``"source"`` lists the account-level source alert
                configurations.

        Returns:
            The configurations under ``configs`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``. It is then
            one page rather than every configuration.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/alerts/configs",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "agent_id": agent_id,
                        "source_connection_id": source_connection_id,
                        "scope": scope,
                    }
                ),
            ),
            "configs",
            ("total",),
        )

    def create_alert_config(self, body: dict[str, Any]) -> JSONValue:
        """Create an alert configuration.

        Args:
            body: Alert config creation payload.

        Returns:
            The created alert configuration.
        """
        return self.request("POST", "/alerts/configs", json=body)

    def get_alert_config(self, config_id: str) -> JSONValue:
        """Get an alert configuration by ID.

        Args:
            config_id: Alert config identifier.

        Returns:
            Alert configuration details.
        """
        return self.request("GET", f"/alerts/configs/{config_id}")

    def update_alert_config(self, config_id: str, body: dict[str, Any]) -> JSONValue:
        """Update an alert configuration.

        Args:
            config_id: Alert config identifier.
            body: Fields to update.

        Returns:
            The updated alert configuration.
        """
        return self.request("PATCH", f"/alerts/configs/{config_id}", json=body)

    def delete_alert_config(self, config_id: str) -> None:
        """Delete an alert configuration.

        Args:
            config_id: Alert config identifier.
        """
        self.request("DELETE", f"/alerts/configs/{config_id}")

    # ── Alert Preferences ─────────────────────────────────────────────────────

    def list_organization_alert_preferences(
        self,
        *,
        organization_id: str | None = None,
        include_defaults: bool | None = None,
    ) -> dict[str, Any]:
        """List organization alert preferences.

        Args:
            organization_id: Only preferences for this organization.
            include_defaults: Also return the effective subscribed state for
                every alert type, not only explicit overrides.

        Returns:
            The preferences under ``preferences`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/alerts/organization-preferences/list",
                params=_strip_none(
                    {
                        "organization_id": organization_id,
                        "include_defaults": include_defaults,
                    }
                ),
            ),
            "preferences",
            ("total",),
        )

    def update_organization_alert_preference(
        self, organization_id: str, alert_type: str, body: dict[str, Any]
    ) -> JSONValue:
        """Update an organization alert preference.

        Args:
            organization_id: Organization identifier.
            alert_type: Alert type to configure.
            body: Preference update payload.

        Returns:
            Updated preference.
        """
        return self.request(
            "PATCH",
            f"/alerts/organization-preferences/{organization_id}/{alert_type}",
            json=body,
        )

    # ── Model Alerts ──────────────────────────────────────────────────────────

    def list_model_alerts(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        agent_id: str | None = None,
        unread_only: bool | None = None,
    ) -> JSONValue:
        """List model alerts.

        Args:
            page: Page number (1-indexed). Translated to the ``offset`` the
                endpoint actually declares; it does not accept ``page``, so
                every page but the first previously returned page 1.
            limit: Items per page.
            agent_id: Only alerts for this agent.
            unread_only: Only unread alerts.

        Returns:
            The alerts under ``alerts`` with ``total``, on every API version. Once
            the client opts in with ``api_version="2026-07-27"`` or later the
            response also carries ``data`` and ``pagination``.
        """
        # `offset` is declared `minimum: 0`, so a defensive caller passing page=0
        # would turn a previously-ignored parameter into a hard 422.
        offset = max(page - 1, 0) * limit
        return _keyed_list(
            self.request(
                "GET",
                "/models/alerts",
                params=_strip_none(
                    {
                        "offset": offset,
                        "limit": limit,
                        "agent_id": agent_id,
                        "unread_only": unread_only,
                    }
                ),
            ),
            "alerts",
            ("total",),
        )

    def mark_all_model_alerts_read(self) -> None:
        """Mark all model alerts as read for the current account."""
        self.request("POST", "/models/alerts/mark-all-read")

    def get_unread_model_alert_count(self) -> JSONValue:
        """Get the count of unread model alerts.

        Returns:
            Unread alert count.
        """
        return self.request("GET", "/models/alerts/unread-count")

    def mark_model_alert_read(self, alert_id: str) -> None:
        """Mark a model alert as read.

        Args:
            alert_id: Alert identifier.
        """
        self.request("PATCH", f"/models/alerts/{alert_id}/read")

    # ── Models ────────────────────────────────────────────────────────────────

    def get_model_recommendations(
        self,
        model_id: str,
        *,
        require_tool_use: bool | None = None,
        require_structured_output: bool | None = None,
        require_thinking: bool | None = None,
        min_context_tokens: int | None = None,
        min_output_tokens: int | None = None,
    ) -> JSONValue:
        """Get recommendations for a model.

        Args:
            model_id: Model identifier.
            require_tool_use: Only recommend models that support tool use.
            require_structured_output: Only recommend models that support
                structured output.
            require_thinking: Only recommend models that support thinking.
            min_context_tokens: Smallest context window to accept, in tokens.
            min_output_tokens: Smallest output token limit to accept.

        Returns:
            Model recommendations.
        """
        return self.request(
            "GET",
            f"/models/{model_id}/recommendations",
            params=_strip_none(
                {
                    "require_tool_use": require_tool_use,
                    "require_structured_output": require_structured_output,
                    "require_thinking": require_thinking,
                    "min_context_tokens": min_context_tokens,
                    "min_output_tokens": min_output_tokens,
                }
            ),
        )

    def list_models(
        self,
        *,
        provider: str | None = None,
        supports_tool_use: bool | None = None,
        supports_thinking: bool | None = None,
        supports_input_media: str | None = None,
        supports_output_media: str | None = None,
    ) -> JSONValue:
        """List all enabled LLM models grouped by provider.

        Args:
            provider: Filter by provider name.
            supports_tool_use: Filter to models that support tool use.
            supports_thinking: Filter to models that support extended thinking.
            supports_input_media: Filter to models that accept this input: a
                kind (``image``, ``audio``, ``video``, ``pdf``) or a full MIME type.
            supports_output_media: Filter to models that produce this output: a
                kind (``image``, ``audio``, ``video``) or a full MIME type.

        Returns:
            The provider groups with their models, as a list on every API version.
        """
        return cast(
            JSONValue,
            unwrap_items(
                self.request(
                    "GET",
                    "/models",
                    params=_strip_none(
                        {
                            "provider": provider,
                            "supports_tool_use": supports_tool_use,
                            "supports_thinking": supports_thinking,
                            "supports_input_media": supports_input_media,
                            "supports_output_media": supports_output_media,
                        }
                    ),
                )
            ),
        )

    def get_model(self, model_id: str) -> JSONValue:
        """Get full details for a specific model.

        Args:
            model_id: Model identifier.

        Returns:
            Model details including capabilities, pricing, and lifecycle status.
        """
        return self.request("GET", f"/models/{model_id}/details")

    def get_generation_tiers(self) -> dict[str, Any]:
        """List the media-generation quality tiers and what each resolves to.

        Returns:
            Each ``(modality, tier)`` mapped to its generator, credits, and price
            label, under ``tiers`` on every API version. Once the client opts in
            with ``api_version="2026-07-27"`` or later the response also carries
            ``data`` and ``pagination``.
        """
        return _keyed_list(self.request("GET", "/models/generation-tiers"), "tiers")

    def list_embedding_models(
        self, *, supports_input_media: str | None = None
    ) -> dict[str, Any]:
        """List the embedding models a source can index with, and their pricing.

        Args:
            supports_input_media: Keep only embedders that can index this input
                modality.

        Returns:
            The embedders under ``models`` on every API version, with the defaults
            and pricing beside them. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/models/embedders",
                params=_strip_none({"supports_input_media": supports_input_media}),
            ),
            "models",
        )

    def list_reranker_models(self) -> dict[str, Any]:
        """List the reranker models a knowledge base can use, and their pricing.

        Returns:
            The rerankers under ``models`` on every API version, with the default
            and pricing beside them. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(self.request("GET", "/models/rerankers"), "models")

    # ── Model Playground Experiments ──────────────────────────────────────────

    def list_experiments(
        self,
        *,
        days: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> JSONValue:
        """List model playground experiments.

        Args:
            days: Look-back window in days (1-730, default 30).
            start_date: Start date filter (YYYY-MM-DD).
            end_date: End date filter (YYYY-MM-DD).
            limit: Maximum number of results.
            offset: Pagination offset.

        Returns:
            The experiments under ``experiments`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(
            self.request(
                "GET",
                "/models/playground/experiments",
                params=_strip_none(
                    {
                        "days": days,
                        "start_date": start_date,
                        "end_date": end_date,
                        "limit": limit,
                        "offset": offset,
                    }
                ),
            ),
            "experiments",
            ("total",),
        )

    def create_experiment(self, body: dict[str, Any]) -> JSONValue:
        """Create a model playground experiment.

        Args:
            body: Experiment configuration including prompt, model_ids, etc.

        Returns:
            Created experiment details.

        Raises:
            SeclaiAPIStatusError: With status 429 and error code
                ``experiment_limit_reached`` when 10 experiments (3 on a
                trial) are already pending or running across the account and the
                organizations it pays for, or with another non-success status
                code.
        """
        return self.request("POST", "/models/playground/experiments", json=body)

    def get_experiment(self, experiment_id: str) -> JSONValue:
        """Get a model playground experiment by ID.

        Args:
            experiment_id: Experiment identifier.

        Returns:
            Experiment details.
        """
        return self.request("GET", f"/models/playground/experiments/{experiment_id}")

    def cancel_experiment(self, experiment_id: str) -> JSONValue:
        """Cancel a running model playground experiment.

        Args:
            experiment_id: Experiment identifier.

        Returns:
            Cancellation confirmation.
        """
        return self.request(
            "POST", f"/models/playground/experiments/{experiment_id}/cancel"
        )

    def delete_experiment(self, experiment_id: str) -> None:
        """Soft-delete a model playground experiment.

        Removes the experiment from list/detail views while preserving audit
        history.

        Args:
            experiment_id: Experiment identifier.
        """
        self.request("DELETE", f"/models/playground/experiments/{experiment_id}")

    # ── Cloud Drives ──────────────────────────────────────────────────────────

    def list_cloud_drive_providers(self) -> list[dict[str, Any]]:
        """List the cloud-drive providers available to the account.

        Returns:
            The providers, read from either response shape.
        """
        return unwrap_items(self.request("GET", "/cloud-drives/providers"))

    def list_cloud_drives(self) -> list[dict[str, Any]]:
        """List the account's cloud-drive connections.

        Returns:
            The connections, read from either response shape.
        """
        return unwrap_items(self.request("GET", "/cloud-drives"))

    def get_cloud_drive(self, connection_id: str) -> dict[str, Any]:
        """Get a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.

        Returns:
            The connection.
        """
        return cast(
            dict[str, Any], self.request("GET", f"/cloud-drives/{connection_id}")
        )

    def update_cloud_drive(
        self, connection_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.
            body: Fields to change — ``name`` and/or ``folder_path``.

        Returns:
            The updated connection.
        """
        return cast(
            dict[str, Any],
            self.request("PATCH", f"/cloud-drives/{connection_id}", json=body),
        )

    def disconnect_cloud_drive(self, connection_id: str) -> dict[str, Any]:
        """Disconnect a cloud-drive connection, keeping the connection itself.

        Args:
            connection_id: Cloud-drive connection identifier.

        Returns:
            The connection in its disconnected state.
        """
        return cast(
            dict[str, Any],
            self.request("POST", f"/cloud-drives/{connection_id}/disconnect"),
        )

    def delete_cloud_drive(self, connection_id: str) -> None:
        """Delete a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.
        """
        self.request("DELETE", f"/cloud-drives/{connection_id}")

    def get_agents_using_cloud_drive(self, connection_id: str) -> list[dict[str, Any]]:
        """List the agents that use a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.

        Returns:
            The agents, read from either response shape.
        """
        return unwrap_items(
            self.request("GET", f"/cloud-drives/{connection_id}/agents")
        )

    def list_cloud_drive_rejections(
        self, connection_id: str, *, limit: int | None = None
    ) -> list[dict[str, Any]]:
        """List the files a cloud-drive connection skipped, newest first.

        A skipped file fires no trigger, so this is where to look when an agent
        did not run for a file.

        Args:
            connection_id: Cloud-drive connection identifier.
            limit: Maximum number of rejections (1-200, default 50).

        Returns:
            The rejections with their reasons, read from either response shape.
        """
        return unwrap_items(
            self.request(
                "GET",
                f"/cloud-drives/{connection_id}/rejections",
                params=_strip_none({"limit": limit}),
            )
        )

    # ── Search ────────────────────────────────────────────────────────────────

    def search(
        self,
        *,
        query: str,
        limit: int = 10,
        entity_type: str | None = None,
    ) -> JSONValue:
        """Search across the Seclai platform.

        Args:
            query: Search query string.
            limit: Maximum results to return.
            entity_type: Optional entity type filter.

        Returns:
            Search results.
        """
        return self.request(
            "GET",
            "/search",
            params=_strip_none(
                {"q": query, "limit": limit, "entity_type": entity_type}
            ),
        )

    # ── Email Domains ─────────────────────────────────────────────────────────────

    def list_email_domains(self) -> dict[str, Any]:
        """List the account's agent-email domains and plan capabilities.

        Returns:
            The domains under ``domains`` with verification status and required DNS
            records, and the plan capabilities beside them, on every API version.
            Once the client opts in with ``api_version="2026-07-27"`` or later the
            response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(self.request("GET", "/email-domains"), "domains")

    def add_email_domain(self, body: dict[str, Any]) -> dict[str, Any]:
        """Add and provision a vanity or custom agent-email domain.

        Args:
            body: ``kind`` (``vanity``/``custom``) and ``value``; optional
                ``delegated`` (default false) to let Seclai manage the zone.

        Returns:
            The new domain, including the DNS records to publish.

        """
        return cast(dict[str, Any], self.request("POST", "/email-domains", json=body))

    def remove_email_domain(self, domain_id: str) -> dict[str, Any]:
        """Remove a domain and tear down its SES identity and DNS.

        Args:
            domain_id: Domain identifier.

        Returns:
            ``removed``, plus a ``cleanup_note`` when the domain was Seclai-managed.

        """
        return cast(
            dict[str, Any],
            self.request("DELETE", f"/email-domains/{domain_id}"),
        )

    def verify_email_domain(self, domain_id: str) -> dict[str, Any]:
        """Re-poll SES and DNS for this domain now ('Check now').

        Args:
            domain_id: Domain identifier.

        Returns:
            The updated status and DNS-record check results.

        """
        return cast(
            dict[str, Any],
            self.request("POST", f"/email-domains/{domain_id}/verify"),
        )

    def set_primary_email_domain(self, domain_id: str) -> dict[str, Any]:
        """Promote a verified domain to the account's primary domain.

        Args:
            domain_id: Domain identifier; must already be verified.

        Returns:
            The updated domain.

        """
        return cast(
            dict[str, Any],
            self.request("POST", f"/email-domains/{domain_id}/primary"),
        )

    def use_shared_email_domain(self) -> None:
        """Revert to the shared ``agent.seclai.com`` sending/inbound domain."""
        self.request("POST", "/email-domains/use-shared-domain")

    def send_email_domain_test_email(self, domain_id: str) -> dict[str, Any]:
        """Send a test message from a verified domain to the account owner.

        Args:
            domain_id: Domain identifier.

        Returns:
            Whether the message was sent.

        """
        return cast(
            dict[str, Any],
            self.request("POST", f"/email-domains/{domain_id}/test-email"),
        )

    def get_dmarc_summary(
        self,
        domain_id: str,
        *,
        days: int | None = None,
        top_sources: int | None = None,
    ) -> dict[str, Any]:
        """Get the DMARC aggregate-report summary for a domain.

        Args:
            domain_id: Domain identifier.
            days: Window length in days (default 30).
            top_sources: Number of top failing sources to return (default 10).

        Returns:
            Pass rate, disposition breakdown, and top failing source IPs.

        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                f"/email-domains/{domain_id}/dmarc",
                params=_strip_none({"days": days, "top_sources": top_sources}),
            ),
        )

    def search_docs(
        self,
        query: str,
        *,
        mode: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Search the Seclai documentation by content.

        Args:
            query: Search query (1-200 chars).
            mode: ``keyword`` (default; titles and summaries) or ``semantic`` (body).
            limit: Maximum results (1-20, default 8).

        Returns:
            Matching pages, each with a ``doc_slug`` and optional section ``anchor``.

        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/docs-search",
                params=_strip_none({"q": query, "mode": mode, "limit": limit}),
            ),
        )

    # ── Top-level AI Assistant ─────────────────────────────────────────────────

    def submit_ai_feedback(self, body: dict[str, Any]) -> dict[str, Any]:
        """Submit feedback to the AI assistant.

        Args:
            body: Feedback payload.

        Returns:
            Feedback response.
        """
        return cast(
            dict[str, Any], self.request("POST", "/ai-assistant/feedback", json=body)
        )

    def ai_assistant_knowledge_base(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a knowledge base plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/ai-assistant/knowledge-base",
                json=body,
            ),
        )

    def ai_assistant_source(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a source plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/ai-assistant/source",
                json=body,
            ),
        )

    def ai_assistant_solution(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a solution plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/ai-assistant/solution",
                json=body,
            ),
        )

    def ai_assistant_memory_bank(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a memory bank plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                "/ai-assistant/memory-bank",
                json=body,
            ),
        )

    def get_ai_assistant_memory_bank_history(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> dict[str, Any]:
        """Get the last AI assistant memory bank conversation.

        Args:
            limit: Most turns to return (the API defaults to 5).
            offset: Number of most recent turns to skip.

        Returns:
            Last conversation.
        """
        return cast(
            dict[str, Any],
            self.request(
                "GET",
                "/ai-assistant/memory-bank/last-conversation",
                params=_strip_none({"limit": limit, "offset": offset}),
            ),
        )

    def accept_ai_assistant_plan(
        self, conversation_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Accept a top-level AI assistant plan.

        Args:
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Result of applying the plan.
        """
        return cast(
            dict[str, Any],
            self.request(
                "POST",
                f"/ai-assistant/{conversation_id}/accept",
                json=body,
            ),
        )

    def decline_ai_assistant_plan(self, conversation_id: str) -> None:
        """Decline a top-level AI assistant plan.

        Args:
            conversation_id: Conversation identifier.
        """
        self.request("POST", f"/ai-assistant/{conversation_id}/decline")

    def accept_ai_memory_bank_suggestion(
        self, conversation_id: str, body: dict[str, Any]
    ) -> JSONValue:
        """Accept a top-level AI memory bank suggestion.

        Args:
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Acceptance result.
        """
        return self.request(
            "PATCH",
            f"/ai-assistant/memory-bank/{conversation_id}",
            json=body,
        )

    # ── Pagination helper ─────────────────────────────────────────────────────

    def paginate(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        limit: int = 50,
        items_key: str = "data",
        param_style: Literal["page", "offset"] = "page",
    ) -> Generator[dict[str, Any]]:
        """Auto-paginate a list endpoint.

        Yields individual items from each page.

        The walk ends after a page that is a bare array, that is short or
        empty, that reports ``pagination.has_next`` false, or that reaches the
        ``total`` the body reports. A page holding more than ``limit`` items
        also ends it — the endpoint ignored ``limit`` and returned everything —
        unless the body itself says more exist.

        A page identical to the one before it is never yielded: the endpoint
        did not advance for the cursor it was sent. If that page reports more
        items (``has_next`` true, or a ``total`` above the number yielded) the
        walk raises `SeclaiError` rather than return a short result; if it
        reports no paging information the walk ends quietly. Two consecutive
        pages that are legitimately identical cannot be told apart from that,
        and are treated the same way.

        Args:
            method: HTTP method (typically ``"GET"``).
            path: API path.
            params: Extra query parameters (the cursor and ``limit`` are managed
                automatically).
            limit: Items per page, a positive integer.
            items_key: Per-resource key the items sit under when the response
                is not the ``data`` envelope, which is always read first.
            param_style: ``"page"`` (default) sends a 1-indexed ``page``;
                ``"offset"`` sends a 0-based ``offset``. A few endpoints —
                ``/models/alerts`` among them — declare only ``offset``. They
                ignore ``page`` by default, which the walk reports as an error
                on the second page, and reject it with a 422 once the client
                opts in with ``api_version="2026-07-27"`` or later.

        Yields:
            Individual item dicts from each page.

        Raises:
            ValueError: If ``param_style`` is neither ``"page"`` nor ``"offset"``,
                or ``limit`` is not a positive integer.
            SeclaiError: If a page is neither a list nor an object carrying
                ``data`` or ``items_key``, or if the endpoint returns the same
                page twice while reporting more items.
        """
        walk = _PageWalk(limit=limit, param_style=param_style)
        base_params = dict(params) if params else {}
        while not walk.finished:
            base_params.update(walk._next_params())
            result = self.request(method, path, params=base_params)
            items = walk._accept(result, items_key)
            if items is None:
                return
            yield from items

    # ── High-level Abstractions ───────────────────────────────────────────────

    def run_agent_and_poll(
        self,
        agent_id: str,
        body: AgentRunRequest,
        *,
        poll_interval: float = 2.0,
        include_step_outputs: bool = False,
        return_on_result: bool = False,
    ) -> AgentRunResponse:
        """Run an agent and poll until it reaches a terminal status.

        Starts the agent run and then repeatedly polls ``get_agent_run`` until
        the status is ``"completed"``, ``"failed"`` or ``"cancelled"``, or, with
        ``return_on_result``, until the run has reported its result.

        Args:
            agent_id: Agent identifier.
            body: Agent run request payload.
            poll_interval: Seconds between poll attempts (default 2.0).
            include_step_outputs: Include per-step outputs when polling. When
                the ``run_agent`` response would already end the poll, the
                run is fetched once more with them, since that response
                carries no step outputs.
            return_on_result: Return as soon as a snapshot has
                ``result_reported_at`` set: its ``output`` is the answer, and
                for an agent whose ``report_success`` is ``on_result`` that can
                be before later steps finish. The run's ``status`` may then
                still be ``"processing"``, and the run can still fail after
                its result. A terminal status is returned at once either way.

        Returns:
            The final agent run (completed, failed or cancelled), or with
            ``return_on_result`` the first snapshot that reported its result.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        run = self.run_agent(agent_id, body)
        if include_step_outputs and (
            run.status in _TERMINAL_RUN_STATUSES
            or (return_on_result and run.result_reported_at)
        ):
            # The run_agent response carries no step outputs, so it must not
            # end the poll: fetch the run with them and check that instead.
            run = self.get_agent_run(run.run_id, include_step_outputs=True)
        while run.status not in _TERMINAL_RUN_STATUSES and not (
            return_on_result and run.result_reported_at
        ):
            time.sleep(poll_interval)
            run = self.get_agent_run(
                run.run_id, include_step_outputs=include_step_outputs
            )
        return run

    def run_streaming_agent(
        self,
        agent_id: str,
        body: AgentRunStreamRequest,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Generator[tuple[str, dict[str, Any]]]:
        """Run an agent via SSE streaming, yielding events as they arrive.

        This is a generator that yields ``(event_type, data)`` tuples for each
        SSE event received. Event types include ``"init"`` (the first run
        snapshot), ``"result"`` (the snapshot once the run has reported its
        result: ``result_reported_at`` is set and ``output`` is the answer; it
        can arrive while later steps still run) and ``"done"`` (the terminal
        snapshot). Callers who only need the answer can stop at ``"result"``;
        ``"done"`` says whether the whole run succeeded, which can still fail
        after its result.

        Args:
            agent_id: Agent identifier.
            body: Streaming agent run request payload.
            timeout: Time (seconds) to wait on the stream, checked when a
                chunk arrives. An event that has begun arriving, including one
                in the first chunk after the timeout, is read on, at most until
                the first chunk that arrives more than one more ``timeout`` past
                the deadline, which is the last one read. Each read can wait up
                to ``timeout``. Time you spend handling a yielded event does
                not count. Defaults to the ``timeout`` passed to the
                constructor, else 30 seconds (also with an ``http_client``).
            headers: Optional extra headers.

        Yields:
            Tuples of ``(event_type, parsed_data)`` for each SSE event. A plain
            JSON reply is yielded as one ``"done"`` event carrying the run. An
            event read before the connection is cut is yielded before the
            error is raised: the ``httpx`` error, or :class:`SeclaiError` on a
            timeout. The iteration ends after a ``done`` whose data decoded.

        Raises:
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiStreamingError: If an ``error`` event is received; its
                message is the server's error text.
            SeclaiError: If the stream times out.
        """
        path = f"/agents/{agent_id}/runs/stream"
        merged_headers = _merge_request_headers(
            options=self._options,
            client_headers=self._client.headers,
            request_headers=headers,
        )
        _setdefault_header(merged_headers, "accept", "text/event-stream")
        timeout_seconds = self._options.timeout if timeout is None else timeout
        timed_out = (
            f"Timed out after {timeout_seconds}s waiting for streaming agent run."
        )
        deadline = _stream_deadline(timeout_seconds)

        try:
            with self._client.stream(
                "POST",
                path,
                json=body,
                headers=merged_headers,
                timeout=timeout_seconds,
            ) as response:
                # Lazy body inside `stream()`; read it so a 422's field-level
                # detail survives into SeclaiAPIValidationError.
                _raise_for_unread_status(response)
                events = _iter_stream_events(response, deadline, timeout_seconds)
                try:
                    for name, data, raw in events:
                        if name == "error":
                            raise SeclaiStreamingError(
                                _stream_error_text(data, raw),
                                run_id=_event_run_id(data),
                            )
                        yield (name, data)
                        if name == "done" and data != {"raw": raw}:
                            # The server closes the stream after `done`. A
                            # `done` whose data did not decode (cut short, or
                            # not JSON) keeps reading, so an error still raises.
                            return
                except _StreamDeadline:
                    raise SeclaiError(timed_out) from None
                finally:
                    events.close()
        except httpx.TimeoutException as e:
            raise SeclaiError(timed_out) from e

    # ── Upload Helper ─────────────────────────────────────────────────────────

    def _prepare_upload_payload(
        self,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        file_name: str | None,
        mime_type: str | None,
    ) -> tuple[tuple[str | None, BinaryIO, str | None], BinaryIO | None]:
        """Prepare a file for multipart upload.

        Returns:
            A ``(file_tuple, created_handle)`` pair. ``created_handle`` must be
            closed by the caller when non-``None``.
        """
        created: BinaryIO | None = None
        if isinstance(file, (str, os.PathLike)):
            file_path = Path(file)
            resolved_name = file_name or file_path.name
            resolved_mime = mime_type or _guess_mime_type(resolved_name)
            created = file_path.open("rb")
            return (resolved_name, created, resolved_mime), created
        if isinstance(file, bytes):
            created = BytesIO(file)
            resolved_mime = mime_type or _guess_mime_type(file_name)
            return (file_name, created, resolved_mime), created
        resolved_mime = mime_type or _guess_mime_type(file_name)
        return (file_name, file, resolved_mime), None


class AsyncSeclai(_SeclaiBase):
    """Seclai asynchronous client.

    Most users should prefer the typed convenience methods (e.g. `run_agent`, `list_sources`)
    which raise SDK exceptions on failures.

    This client can be used as an async context manager:

        async with AsyncSeclai(api_key="...") as client:
            sources = await client.list_sources()
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        access_token: str | Callable[[], str | Awaitable[str]] | None = None,
        timeout: float | Unset = UNSET,
        api_key_header: str = "x-api-key",
        default_headers: Mapping[str, str] | None = None,
        http_client: httpx.AsyncClient | None = None,
        profile: str | None = None,
        config_dir: str | None = None,
        auto_refresh: bool = True,
        account_id: str | None = None,
        api_version: str | None = None,
        allow_unknown_api_version: bool = False,
    ) -> None:
        """Create an asynchronous Seclai client.

        Credentials are resolved via a chain (first match wins):

        1. Explicit ``api_key``
        2. Explicit ``access_token`` (static string or provider callable)
        3. ``SECLAI_API_KEY`` environment variable
        4. SSO profile from ``~/.seclai/config`` + cached tokens

        Args:
            api_key: API key used for authentication. If omitted, ``SECLAI_API_KEY`` is used.
            access_token: Static bearer token string or a callable returning one
                (sync or async). Mutually exclusive with ``api_key``.
            timeout: Request timeout (seconds), applied to every method.
                Without it, every method but those named below uses the HTTP
                client's own timeout:
                30 seconds for the client the SDK builds, or that of a
                supplied ``http_client``. ``run_streaming_agent`` and
                ``run_streaming_agent_and_wait`` take their own ``timeout``,
                which defaults to this one, or to 30 seconds, also with an
                ``http_client``. ``upload_file_to_source`` and
                ``upload_file_to_content`` wait without limit unless you pass
                one.
            api_key_header: Header name to use for the API key.
            default_headers: Extra headers to include on every request.
            http_client: Optional pre-configured ``httpx.AsyncClient`` to use. A
                ``Seclai-Version`` among its default headers is checked as one
                in ``default_headers`` is, at construction and on each request.
            profile: SSO profile name from ``~/.seclai/config``.
            config_dir: Override the config directory path.
            auto_refresh: Auto-refresh expired SSO tokens. Defaults to ``True``.
            account_id: Target organization account ID (``X-Account-Id`` header).
            api_version: Dated API version (``YYYY-MM-DD``) sent as the
                ``Seclai-Version`` header, opting into backward-incompatible
                changes released on or before that date. Omitted by default,
                so upgrading the SDK alone never changes response shapes.

        Raises:
            SeclaiConfigurationError: If no credentials are found.
        """
        super().__init__(
            api_key=api_key,
            access_token=access_token,
            timeout=timeout,
            api_key_header=api_key_header,
            default_headers=default_headers,
            profile=profile,
            config_dir=config_dir,
            auto_refresh=auto_refresh,
            account_id=account_id,
            api_version=api_version,
            allow_unknown_api_version=allow_unknown_api_version,
        )
        self._client = http_client or httpx.AsyncClient(
            base_url=SECLAI_API_URL,
            timeout=self._options.timeout,
            headers=self._default_headers(),
        )
        self._generated = GeneratedClient(
            base_url=SECLAI_API_URL
        ).set_async_httpx_client(
            cast(httpx.AsyncClient, _AsyncSender(self._options, self._client))
        )
        self._generated_upload = GeneratedClient(
            base_url=SECLAI_API_URL
        ).set_async_httpx_client(
            cast(
                httpx.AsyncClient,
                _AsyncSender(self._options, self._client, upload=True),
            )
        )
        self._owns_client = http_client is None
        if http_client is not None:
            _validate_client_version(
                self._options, self._default_headers(), http_client.headers
            )

    async def aclose(self) -> None:
        """Close underlying HTTP resources owned by this client.

        If you created the client with a custom ``http_client``, this is a no-op
        for that client (you remain responsible for closing it).
        """
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> Self:
        """Enter an async context manager and return self."""
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        """Exit the async context manager and close resources.

        Args:
            exc_type: Exception type (if any).
            exc: Exception instance (if any).
            tb: Traceback (if any).
        """
        await self.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: JSONValue | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> JSONValue | str | None:
        """Make a raw HTTP request to the Seclai API.

        This is a low-level escape hatch. For most operations, prefer the typed
        convenience methods on this client.

        Args:
            method: HTTP method (e.g. `"GET"`, `"POST"`).
            path: Request path relative to `SECLAI_API_URL` (e.g. `"/sources/"`).
            params: Query parameters.
            json: JSON body to send.
            headers: Per-request header overrides.

        Returns:
            Parsed JSON for JSON responses, raw text for non-JSON responses, or `None` for empty bodies.

        Raises:
            SeclaiAPIStatusError: If the response status code is not successful.
        """
        response = await self._client.request(
            method,
            path,
            params=params,
            json=json,
            timeout=_send_timeout(self._options),
            headers=await _merge_request_headers_async(
                options=self._options,
                client_headers=self._client.headers,
                request_headers=headers,
            ),
        )
        _raise_for_status(response)
        if not response.content:
            return None
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            return cast(JSONValue, response.json())
        return response.text

    async def _stream_get(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """Send a GET and return the response unread, for the caller to stream.

        On an error status the body is read for the error message and the
        connection released before raising; see
        :func:`_raise_for_unread_status`.
        """
        request = self._client.build_request(
            "GET",
            path,
            params=params,
            timeout=_send_timeout(self._options),
            headers=await _merge_request_headers_async(
                options=self._options,
                client_headers=self._client.headers,
                request_headers=headers,
            ),
        )
        response = await self._client.send(request, stream=True)
        await _araise_for_unread_status(response)
        return response

    async def run_agent(self, agent_id: str, body: AgentRunRequest) -> AgentRunResponse:
        """Run an agent.

        Starts a new agent run for the given agent and returns the run record.

        Args:
            agent_id: Agent identifier.
            body: Agent run request payload.

        Returns:
            The created agent run.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.agents.run_agent_api_agents_agent_id_runs_post import (
            asyncio_detailed,
        )

        path = f"/agents/{agent_id}/runs"
        response = await asyncio_detailed(
            agent_id=agent_id, client=self._generated, body=body
        )
        self._raise_for_openapi_response(
            method="POST",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="POST",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="POST",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        # ``parsed`` can only be the success model here: _raise_for_openapi_response
        # already raised for any non-200 status, including the 402
        # InsufficientCreditsResponse envelope.
        return cast(AgentRunResponse, parsed)

    async def run_streaming_agent_and_wait(
        self,
        agent_id: str,
        body: AgentRunStreamRequest,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
        return_on_result: bool = False,
        raise_on_incomplete: bool = False,
    ) -> AgentRunResponse:
        """Run an agent via SSE streaming and block until completion (async).

        This uses POST /agents/{agent_id}/runs/stream and consumes Server-Sent
        Events (SSE). The method returns the run from the ``done`` event, or,
        with ``return_on_result``, the snapshot from the ``result`` event.

        By default, when the stream ends before ``done`` it returns the latest
        snapshot, which may be a run that has not finished: check ``status``
        and ``result_reported_at``. A connection cut mid-stream raises the
        ``httpx`` error, unless the ``done`` event, or with
        ``return_on_result`` the ``result`` event, was read before the cut.
        Pass ``raise_on_incomplete=True`` (recommended; the default in the
        next major version) to raise :class:`SeclaiStreamingError` instead,
        with the latest snapshot in ``run`` (the ``result`` one if it arrived,
        so its ``output`` is the answer). On ``timeout``, and on an ``error``
        or ``timeout`` event from the server, it raises
        :class:`SeclaiStreamingError` with ``run`` either way; for ``error``
        the message includes the server's error text. A plain JSON reply is
        read as the ``done`` event when its run has finished (or, with
        ``return_on_result``, reported its result), else as the latest snapshot.

        Every event but ``init``, ``result``, ``done``, ``error`` and
        ``timeout`` is discarded, so
        ``include_reasoning`` and ``include_commentary`` are removed from the
        body before it is sent: those events would only add traffic and count
        against ``timeout``. Use ``run_streaming_agent`` to receive
        ``stream_reasoning`` and ``stream_commentary`` events.

        Args:
            agent_id: Agent identifier.
            body: Streaming agent run request payload.
            timeout: Time (seconds) to wait for the final result
                (client-side), checked when a chunk arrives. An event that has
                begun arriving, including one in the first chunk after the
                timeout, is read on, at most until the first chunk that arrives
                more than one more ``timeout`` past the deadline, which is the
                last one read. Each read can wait up to ``timeout``. Defaults
                to the ``timeout`` passed to the constructor, else 30 seconds
                (also with an ``http_client``).
            headers: Optional extra headers for this request.
            return_on_result: Return the ``result`` snapshot as soon as it
                arrives, without waiting for ``done``. That run may still be
                in progress: its ``status`` may not be terminal and it can
                still fail, so check ``result_reported_at``, not ``status``.
            raise_on_incomplete: Raise :class:`SeclaiStreamingError` when the
                stream ends or is cut before ``done``, rather than returning
                the latest snapshot or letting the ``httpx`` error through.
                Becomes the default in the next major version.

        Returns:
            The run from the ``done`` event, or with ``return_on_result`` the
            ``result`` snapshot. Without ``raise_on_incomplete``, the latest
            snapshot when the stream ends before ``done``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiStreamingError: If ``timeout`` passes before the run
                finished, the server sends an ``error`` or ``timeout`` event,
                or the stream ends with no snapshot; with
                ``raise_on_incomplete``, also if the stream ends or is cut
                before ``done``. ``run`` holds the latest snapshot, or
                ``None`` if none arrived.
            httpx.TransportError: Without ``raise_on_incomplete``, if the
                connection is cut mid-stream before ``done`` (or, with
                ``return_on_result``, ``result``) was read.
        """
        path = f"/agents/{agent_id}/runs/stream"

        merged_headers = await _merge_request_headers_async(
            options=self._options,
            client_headers=self._client.headers,
            request_headers=headers,
        )
        _setdefault_header(merged_headers, "accept", "text/event-stream")

        timeout_seconds = self._options.timeout if timeout is None else timeout
        timed_out = f"Timed out after {timeout_seconds}s waiting for streaming agent run to complete"
        deadline = _stream_deadline(timeout_seconds)
        wait = _RunWait(return_on_result=return_on_result)
        try:
            async with self._client.stream(
                "POST",
                path,
                json=_without_discarded_events(body),
                headers=merged_headers,
                timeout=timeout_seconds,
            ) as response:
                # Lazy body inside `stream()`; read it so the error carries
                # its text and a 422 its field-level detail.
                await _araise_for_unread_status(response)
                wait.json_reply = _is_json_reply(response)
                events = _aiter_stream_events(response, deadline, timeout_seconds)
                try:
                    async for event in events:
                        run = wait.take(event)
                        if run is not None:
                            return run
                        if wait.ending is not None:
                            break
                except _StreamDeadline:
                    wait.ending = timed_out
                except httpx.TransportError as e:
                    if not raise_on_incomplete and not isinstance(
                        e, httpx.TimeoutException
                    ):
                        raise  # as released: the cut surfaces raw
                    wait.cause = e
                    wait.ending = (
                        timed_out
                        if isinstance(e, httpx.TimeoutException)
                        else f"The stream was cut ({type(e).__name__}: {e})"
                    )
                finally:
                    await events.aclose()
        except httpx.TimeoutException as e:
            wait.cause = e
            wait.ending = timed_out
        return wait.finish(raise_on_incomplete=raise_on_incomplete)

    async def list_agent_runs(
        self,
        agent_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        version_id: str | UUID | None = None,
    ) -> AgentRunListResponse:
        """List agent runs.

        Returns paginated runs for a single agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            version_id: Only runs that started on this version of the agent (a
                version ID, not a tag).

        Returns:
            A paginated list of runs.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.agents.list_agent_runs_api_agents_agent_id_runs_get import (
            asyncio_detailed,
        )

        path = f"/agents/{agent_id}/runs"
        response = await asyncio_detailed(
            agent_id=agent_id,
            client=self._generated,
            page=page,
            limit=limit,
            # Sent as given, so the API answers a malformed ID, as it does elsewhere.
            version_id=cast(UUID | None, _id_text(version_id)),
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, AgentRunListResponse)

    @overload
    async def get_agent_run(
        self, run_id: str, /, *, include_step_outputs: bool = False
    ) -> AgentRunResponse: ...

    @overload
    async def get_agent_run(
        self, agent_id: str, run_id: str, /, *, include_step_outputs: bool = False
    ) -> AgentRunResponse: ...

    async def get_agent_run(
        self, *args: str, include_step_outputs: bool = False
    ) -> AgentRunResponse:
        """Get details of a specific agent run.

        Fetches the current state and details for a previously created run.

        Args:
            run_id: Run identifier.
            agent_id: Deprecated. Ignored if provided; maintained for backwards compatibility.
            include_step_outputs: If true, include per-step outputs with timing,
                durations, and credits. Defaults to False.

        Returns:
            Agent run details.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        if len(args) == 1:
            run_id = args[0]
        elif len(args) == 2:
            # Backwards compatible: get_agent_run(agent_id, run_id)
            run_id = args[1]
        else:
            raise TypeError("get_agent_run expects (run_id) or (agent_id, run_id)")

        from seclai._generated.api.agents.get_agent_run_api_agents_runs_run_id_get import (
            asyncio_detailed,
        )

        path = f"/agents/runs/{run_id}"
        response = await asyncio_detailed(
            run_id=run_id,
            client=self._generated,
            include_step_outputs=include_step_outputs,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, AgentRunResponse)

    @overload
    async def delete_agent_run(self, run_id: str, /) -> AgentRunResponse: ...

    @overload
    async def delete_agent_run(
        self, agent_id: str, run_id: str, /
    ) -> AgentRunResponse: ...

    async def delete_agent_run(self, *args: str) -> AgentRunResponse:
        """Cancel an agent run.

        Requests cancellation of a run and returns the updated run record.

        Args:
            run_id: Run identifier.
            agent_id: Deprecated. Ignored if provided; maintained for backwards compatibility.

        Returns:
            The updated agent run.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        if len(args) == 1:
            run_id = args[0]
        elif len(args) == 2:
            # Backwards compatible: delete_agent_run(agent_id, run_id)
            run_id = args[1]
        else:
            raise TypeError("delete_agent_run expects (run_id) or (agent_id, run_id)")

        from seclai._generated.api.agents.delete_agent_run_api_agents_runs_run_id_delete import (
            asyncio_detailed,
        )

        path = f"/agents/runs/{run_id}"
        response = await asyncio_detailed(
            run_id=run_id,
            client=self._generated,
        )
        self._raise_for_openapi_response(
            method="DELETE",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="DELETE",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="DELETE",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, AgentRunResponse)

    async def get_content_detail(
        self,
        source_connection_content_version: str,
        *,
        start: int = 0,
        end: int = 5000,
    ) -> ContentDetailResponse:
        """Get content detail.

        Fetches a slice of a content version (use `start`/`end` to page through large content).

        Args:
            source_connection_content_version: Content version identifier.
            start: Start offset for returned content detail.
            end: End offset for returned content detail.

        Returns:
            Content details for the requested range.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.contents.get_content_detail_api_contents_source_connection_content_version_get import (
            asyncio_detailed,
        )

        path = f"/contents/{source_connection_content_version}"
        response = await asyncio_detailed(
            source_connection_content_version=source_connection_content_version,
            client=self._generated,
            start=start,
            end=end,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, ContentDetailResponse)

    async def delete_content(self, source_connection_content_version: str) -> None:
        """Delete a specific content version.

        Permanently removes a content version identified by `source_connection_content_version`.

        Args:
            source_connection_content_version: Content version identifier.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.contents.delete_content_api_contents_source_connection_content_version_delete import (
            asyncio_detailed,
        )

        path = f"/contents/{source_connection_content_version}"
        response = await asyncio_detailed(
            source_connection_content_version=source_connection_content_version,
            client=self._generated,
        )
        self._raise_for_openapi_response(
            method="DELETE",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.NO_CONTENT},
        )
        return None

    async def list_content_embeddings(
        self,
        source_connection_content_version: str,
        *,
        page: int = 1,
        limit: int = 20,
    ) -> ContentEmbeddingsListResponse:
        """List embeddings for a content version.

        Returns paginated embeddings that were computed for the given content version.

        Args:
            source_connection_content_version: Content version identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            A paginated list of embeddings.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.contents.list_content_embeddings_api_contents_source_connection_content_version_embeddings_get import (
            asyncio_detailed,
        )

        path = f"/contents/{source_connection_content_version}/embeddings"
        response = await asyncio_detailed(
            source_connection_content_version=source_connection_content_version,
            client=self._generated,
            page=page,
            limit=limit,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, ContentEmbeddingsListResponse)

    async def list_content_attachments(
        self,
        source_connection_content_version: str,
        *,
        page: int | None = None,
        limit: int | None = None,
    ) -> ContentAttachmentsListResponse:
        """List the files attached to a content item.

        An agent's ``write_content_attachment`` step attaches a file, an email
        source attaches the files sent with a message, an RSS source the feed
        files chosen in its ``feed_attachments``, and a source that indexes
        media or document images attaches those images and videos.

        Args:
            source_connection_content_version: Content version identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (default 20).

        Returns:
            The attachments under ``data``, each with its indexing status, and
            ``pagination``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/contents/{source_connection_content_version}/attachments",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _parse_model(payload, ContentAttachmentsListResponse)

    async def get_content_attachment(
        self,
        source_connection_content_version: str,
        attachment_id: str,
        *,
        start: int | None = None,
        end: int | None = None,
    ) -> ContentAttachmentDetailResponse:
        """Get one file attached to a content item.

        Args:
            source_connection_content_version: Content version identifier.
            attachment_id: The ``id`` of an entry in
                :meth:`list_content_attachments`.
            start: Start offset of the returned text. Omitted, the API
                uses 0.
            end: End offset of the returned text. Omitted, the API uses 5000.
                Any value from 0, the API's minimum, is sent as given, so
                ``end=0`` asks for the status and metadata without the text.
                Unlike :meth:`get_content_detail`, which defaults to
                ``start=0`` and ``end=5000`` and always sends both, this sends
                ``start`` and ``end`` only when given.

        Returns:
            The attachment's indexing status and reason, its metadata, and the
            text it is indexed by. A file that was not indexed has no text.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code,
                including 402 when the account has no credits left.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/contents/{source_connection_content_version}/attachments/{attachment_id}",
            params=_strip_none({"start": start, "end": end}),
        )
        return _parse_model(payload, ContentAttachmentDetailResponse)

    async def list_content_attachment_embeddings(
        self,
        source_connection_content_version: str,
        attachment_id: str,
        *,
        page: int | None = None,
        limit: int | None = None,
    ) -> ContentEmbeddingsListResponse:
        """List the embeddings an attached file is indexed by.

        Args:
            source_connection_content_version: Content version identifier.
            attachment_id: Attachment identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (1-100, default 20).

        Returns:
            A page of embeddings, the same model as
            :meth:`list_content_embeddings`; empty for a file with no completed
            index.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code,
                including 402 when the account has no credits left.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/contents/{source_connection_content_version}/attachments/{attachment_id}/embeddings",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _parse_model(payload, ContentEmbeddingsListResponse)

    async def download_content_attachment(
        self,
        source_connection_content_version: str,
        attachment_id: str,
    ) -> httpx.Response:
        """Download the bytes of a file attached to a content item.

        Returns a **streaming** response. The caller is responsible for
        consuming and closing the response::

            response = await client.download_content_attachment("content", "att")
            try:
                async for chunk in response.aiter_bytes():
                    f.write(chunk)
            finally:
                await response.aclose()

        Images, audio, video, PDF and plain text are served with their own
        content type; anything else as ``application/octet-stream``. A file
        withheld by a governance policy, or still being indexed after arriving
        from outside, answers 403 — the attachment's ``file_withheld`` field
        says which beforehand. An account with no credits left gets 402.

        The client's ``timeout`` bounds connecting and each read, not the whole
        transfer, so a large file is not cut off while bytes keep arriving.
        Closing the response stops a download early.

        Args:
            source_connection_content_version: Content version identifier.
            attachment_id: Attachment identifier.

        Returns:
            A streaming ``httpx.Response``. Must be closed by the caller.

        Raises:
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 for a withheld file, 402 when the account has no credits
                left.
        """
        return await self._stream_get(
            f"/contents/{source_connection_content_version}/attachments/{attachment_id}/file"
        )

    async def list_sources(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        sort: str = "created_at",
        order: str = "desc",
        account_id: str | None = None,
    ) -> SourceListResponse:
        """List sources.

        Returns the sources visible to your account (optionally filtered by `account_id`).

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (e.g. `"asc"` or `"desc"`).
            account_id: Optional account id; defaults to the API key's account.

        Returns:
            A paginated list of sources.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        from seclai._generated.api.sources.list_sources_api_sources_get import (
            asyncio_detailed,
        )

        path = "/sources"
        response = await asyncio_detailed(
            client=self._generated,
            page=page,
            limit=limit,
            sort=sort,
            order=order,
            account_id=account_id,
        )
        self._raise_for_openapi_response(
            method="GET",
            path=path,
            response=response,
            ok_statuses={HTTPStatus.OK},
        )
        if response.parsed is None:
            raise SeclaiAPIStatusError(
                message="Empty response",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                headers=response.headers,
            )
        parsed = response.parsed
        if isinstance(parsed, HTTPValidationError):
            raise SeclaiAPIValidationError(
                message="Validation error",
                status_code=int(response.status_code),
                method="GET",
                url=self._build_url(path),
                response_text=None,
                validation_error=parsed,
                headers=response.headers,
            )
        return _expect_model(parsed, SourceListResponse)

    async def upload_file_to_source(
        self,
        source_connection_id: str,
        *,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        title: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        file_name: str | None = None,
        mime_type: str | None = None,
    ) -> FileUploadResponse:
        """Upload a file to a specific source connection.

        Sends a file to be ingested under the given source connection.

        Maximum file size: 200 MiB.

        Supported MIME types:
            - `application/epub+zip`
            - `application/json`
            - `application/msword`
            - `application/pdf`
            - `application/vnd.ms-excel`
            - `application/vnd.ms-outlook`
            - `application/vnd.ms-powerpoint`
            - `application/vnd.openxmlformats-officedocument.presentationml.presentation`
            - `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`
            - `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
            - `application/xml`
            - `application/zip`
            - `audio/flac`
            - `audio/mp4`
            - `audio/mpeg`
            - `audio/ogg`
            - `audio/wav`
            - `image/bmp`
            - `image/gif`
            - `image/jpeg`
            - `image/png`
            - `image/tiff`
            - `image/webp`
            - `text/csv`
            - `text/html`
            - `text/markdown` / `text/x-markdown`
            - `text/plain`
            - `text/xml`
            - `video/mp4`
            - `video/quicktime`
            - `video/x-msvideo`

        If `mime_type` is omitted and a filename is available, the SDK tries to infer it.
        If the upload is sent as `application/octet-stream`, the server attempts to infer
        the type from the file extension.

        Notes:
            - If `file` is a path or `bytes`, this method creates an in-memory/file handle and
              closes it before returning.
            - If `file` is a file-like object, the caller owns its lifecycle.

        Args:
            source_connection_id: Source connection identifier.
            file: File payload. Accepts raw bytes, a filesystem path, or a binary file-like.
            title: Optional title for the uploaded file.
            metadata: Optional metadata dictionary to associate with the uploaded content.
            file_name: Optional filename to send when `file` is bytes or a file-like.
            mime_type: Optional MIME type to send.

        Returns:
            Upload response details.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        import json as _json

        from seclai._generated.models.body_upload_file_to_source_api_sources_source_connection_id_upload_post import (
            BodyUploadFileToSourceApiSourcesSourceConnectionIdUploadPost,
        )
        from seclai._generated.types import UNSET, File

        created_payload: BinaryIO | None = None
        try:
            upload_file: File
            if isinstance(file, File):
                upload_file = file
            elif isinstance(file, (str, os.PathLike)):
                file_path = Path(file)
                resolved_file_name = file_name or file_path.name
                resolved_mime_type = mime_type or _guess_mime_type(resolved_file_name)
                created_payload = file_path.open("rb")
                upload_file = File(
                    payload=created_payload,
                    file_name=resolved_file_name,
                    mime_type=resolved_mime_type,
                )
            elif isinstance(file, bytes):
                created_payload = BytesIO(file)
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=created_payload,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )
            else:
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=file,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )

            body = BodyUploadFileToSourceApiSourcesSourceConnectionIdUploadPost(
                file=upload_file,
                title=UNSET if title is None else title,
            )

            if metadata is not None:
                body["metadata"] = _json.dumps(metadata)

            endpoint_path = f"/sources/{source_connection_id}/upload"

            http = self._generated_upload.get_async_httpx_client()
            raw = await http.request(
                "POST",
                endpoint_path,
                files=body.to_multipart(),
            )

            parsed: FileUploadResponse | HTTPValidationError | None = None
            if raw.status_code == 200:
                payload = cast(dict[str, Any], raw.json())
                parsed = FileUploadResponse.from_dict(payload)
            elif raw.status_code == 422:
                payload = cast(dict[str, Any], raw.json())
                parsed = HTTPValidationError.from_dict(payload)

            response = OpenAPIResponse(
                status_code=HTTPStatus(raw.status_code),
                content=raw.content,
                headers=raw.headers,
                parsed=parsed,
            )
            self._raise_for_openapi_response(
                method="POST",
                path=endpoint_path,
                response=response,
                ok_statuses={HTTPStatus.OK},
            )
            if response.parsed is None:
                raise SeclaiAPIStatusError(
                    message="Empty response",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    headers=response.headers,
                )
            parsed_response = cast(
                FileUploadResponse | HTTPValidationError, response.parsed
            )
            if isinstance(parsed_response, HTTPValidationError):
                raise SeclaiAPIValidationError(
                    message="Validation error",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    validation_error=parsed_response,
                    headers=response.headers,
                )
            if not isinstance(parsed_response, FileUploadResponse):
                raise SeclaiAPIStatusError(
                    message="Unexpected response shape",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    headers=response.headers,
                )
            return parsed_response
        finally:
            if created_payload is not None:
                created_payload.close()

    async def upload_file_to_content(
        self,
        source_connection_content_version: str,
        *,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        title: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        file_name: str | None = None,
        mime_type: str | None = None,
    ) -> FileUploadResponse:
        """Replace an existing content version with a new file upload.

        This uploads a new file to `/contents/{source_connection_content_version}/upload` and replaces
        the content backing that existing content version.

        Args:
            source_connection_content_version: Source connection content version identifier.
            file: File payload. Accepts raw bytes, a filesystem path, or a binary file-like.
            title: Optional title for the uploaded file.
            metadata: Optional metadata dictionary to associate with the uploaded content.
            file_name: Optional filename to send when `file` is bytes or a file-like.
            mime_type: Optional MIME type to send.

        Returns:
            Upload response details.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        import json as _json

        from seclai._generated.api.contents.upload_file_to_content_api_contents_source_connection_content_version_upload_post import (
            asyncio_detailed,
        )
        from seclai._generated.models.body_upload_file_to_content_api_contents_source_connection_content_version_upload_post import (
            BodyUploadFileToContentApiContentsSourceConnectionContentVersionUploadPost,
        )
        from seclai._generated.types import UNSET, File

        created_payload: BinaryIO | None = None
        try:
            upload_file: File
            if isinstance(file, File):
                upload_file = file
            elif isinstance(file, (str, os.PathLike)):
                file_path = Path(file)
                resolved_file_name = file_name or file_path.name
                resolved_mime_type = mime_type or _guess_mime_type(resolved_file_name)
                created_payload = file_path.open("rb")
                upload_file = File(
                    payload=created_payload,
                    file_name=resolved_file_name,
                    mime_type=resolved_mime_type,
                )
            elif isinstance(file, bytes):
                created_payload = BytesIO(file)
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=created_payload,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )
            else:
                resolved_mime_type = mime_type or _guess_mime_type(file_name)
                upload_file = File(
                    payload=file,
                    file_name=file_name,
                    mime_type=resolved_mime_type,
                )

            body = BodyUploadFileToContentApiContentsSourceConnectionContentVersionUploadPost(
                file=upload_file,
                title=UNSET if title is None else title,
                metadata=UNSET if metadata is None else _json.dumps(metadata),
            )
            endpoint_path = f"/contents/{source_connection_content_version}/upload"
            response = await asyncio_detailed(
                source_connection_content_version=source_connection_content_version,
                client=self._generated_upload,
                body=body,
            )
            self._raise_for_openapi_response(
                method="POST",
                path=endpoint_path,
                response=response,
                ok_statuses={HTTPStatus.OK},
            )
            if response.parsed is None:
                raise SeclaiAPIStatusError(
                    message="Empty response",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    headers=response.headers,
                )
            parsed = response.parsed
            if isinstance(parsed, HTTPValidationError):
                raise SeclaiAPIValidationError(
                    message="Validation error",
                    status_code=int(response.status_code),
                    method="POST",
                    url=self._build_url(endpoint_path),
                    response_text=None,
                    validation_error=parsed,
                    headers=response.headers,
                )
            return _expect_model(parsed, FileUploadResponse)
        finally:
            if created_payload is not None:
                created_payload.close()

    # ── Identity ──────────────────────────────────────────────────────────────────

    async def get_me(self) -> dict[str, Any]:
        """Get the authenticated user's identity.

        Returns:
            The caller's personal ``account_id`` and the organizations they belong to.

        """
        return cast(dict[str, Any], await self.request("GET", "/me"))

    # ── API Version ───────────────────────────────────────────────────────────

    async def get_api_version(self) -> dict[str, Any]:
        """Get the API version this request resolved to, and the versions available.

        Returns:
            ``pinned_version`` (the account's sticky pin, or ``None``),
            ``effective_version`` for THIS request, plus ``default_version``,
            ``latest_version`` and ``known_versions``. Resolution order is the
            ``Seclai-Version`` header, then the account pin, then the default, so
            ``effective_version`` reflects the client's ``api_version`` when set.
        """
        return cast(dict[str, Any], await self.request("GET", "/version"))

    async def update_api_version(self, version: str | None) -> dict[str, Any]:
        """Pin the account to a dated API version, or clear the pin.

        Owner/admin only.

        Args:
            version: A ``YYYY-MM-DD`` date to pin to, or ``None`` to clear the pin
                and revert to the default baseline.

        Returns:
            The updated version state. ``effective_version`` describes this
            request, not the pin just written — a ``Seclai-Version`` header still
            overrides the pin.

        Raises:
            SeclaiConfigurationError: If ``version`` is one this release was not
                built against. The pin is account-wide and sticky, so an unknown
                version here would silently reshape responses for every
                header-less caller on the account, not just this client — a wider
                blast radius than the ``api_version`` option the constructor
                already guards. Pass ``allow_unknown_api_version=True`` to the
                client to override.
        """
        try:
            validate_api_version(
                version, allow_unknown=self._options.allow_unknown_api_version
            )
        except ValueError as e:
            raise SeclaiConfigurationError(str(e)) from e
        return cast(
            dict[str, Any],
            await self.request("PUT", "/version", json={"version": version}),
        )

    # ── Agents ────────────────────────────────────────────────────────────────

    async def list_agents(self, *, page: int = 1, limit: int = 50) -> dict[str, Any]:
        """List all agents.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            Paginated list of agents.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/agents",
                params=_strip_none({"page": page, "limit": limit}),
            ),
        )

    async def list_agent_examples(
        self,
        *,
        query: str | None = None,
        use_case: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        """List the agent gallery: example agents to start from.

        Pass an entry's ``key`` as ``agent_template`` to :meth:`create_agent`,
        with ``resource_bindings`` for the resources it needs.

        Args:
            query: What the agent should do. From ``Seclai-Version``
                2026-11-09 entries are ranked by how well they match its words
                and meaning, best first, and a query of several words that are
                all filler ("create an agent") counts as no query; before it, only
                entries containing every word are listed.
            use_case: Only entries for this use case.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            The page of examples under ``data`` with ``pagination``.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/agents/examples",
                params=_strip_none(
                    {"query": query, "use_case": use_case, "page": page, "limit": limit}
                ),
            ),
        )

    async def create_agent(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a new agent.

        Args:
            body: Agent creation payload: ``name`` (required), ``description``
                and the other ``CreateAgentRequest`` fields. To start from a
                gallery entry, pass its ``key`` from :meth:`list_agent_examples`
                as ``agent_template``, with ``resource_bindings``
                (``{slot: resource_id}``) for the resources it needs. Set
                ``create_missing_resources`` to ``True`` to create each unbound
                slot instead of getting an error.

        Returns:
            The created agent. On a create from ``agent_template`` that created
            resources, ``created_resources`` maps each slot to the new resource
            and ``solution_id`` names the solution grouping them with the agent.
        """
        return cast(dict[str, Any], await self.request("POST", "/agents", json=body))

    async def get_agent(self, agent_id: str) -> dict[str, Any]:
        """Get an agent by ID.

        Args:
            agent_id: Agent identifier.

        Returns:
            Agent details.
        """
        return cast(dict[str, Any], await self.request("GET", f"/agents/{agent_id}"))

    async def update_agent(self, agent_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Update an agent.

        Args:
            agent_id: Agent identifier.
            body: Fields to update. Changing the workflow (``agent_definition``)
                or the ``prompt_model_auto_upgrade_strategy`` and
                ``prompt_model_auto_rollback_*`` settings saves a version.
                ``auto_promote: False`` keeps that version from going live; it
                requires a plan with agent versioning and
                ``expected_change_id``, the latest version the change is based
                on (as ``str``). The name, description and run limits belong to
                no version and take effect at once either way.

        Returns:
            The updated agent.
        """
        return cast(
            dict[str, Any], await self.request("PUT", f"/agents/{agent_id}", json=body)
        )

    async def delete_agent(self, agent_id: str) -> None:
        """Delete an agent.

        Args:
            agent_id: Agent identifier.
        """
        await self.request("DELETE", f"/agents/{agent_id}")

    async def disable_agent(self, agent_id: str) -> dict[str, Any]:
        """Pause (disable) an agent so it stops firing from every trigger path.

        Args:
            agent_id: Agent identifier.

        Returns:
            The updated agent summary.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", f"/agents/{agent_id}/disable"),
        )

    async def enable_agent(self, agent_id: str) -> dict[str, Any]:
        """Resume (enable) a paused agent.

        Args:
            agent_id: Agent identifier.

        Returns:
            The updated agent summary.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", f"/agents/{agent_id}/enable"),
        )

    async def get_agent_callers(self, agent_id: str) -> list[dict[str, Any]]:
        """List the live agents that call this agent via a ``call_agent`` step.

        Args:
            agent_id: Agent identifier.

        Returns:
            The calling agents, as a list on every API version; each must be
            disabled before this agent can be paused.
        """
        return unwrap_items(await self.request("GET", f"/agents/{agent_id}/callers"))

    # ── Agent Export ──────────────────────────────────────────────────────────

    async def export_agent(
        self, agent_id: str, *, download: bool = True
    ) -> dict[str, Any]:
        """Export an agent definition as a portable JSON snapshot.

        Args:
            agent_id: Agent identifier.
            download: When True (default), the server sets Content-Disposition: attachment.

        Returns:
            The exported agent snapshot.
        """
        params = _strip_none({"download": download})
        return cast(
            dict[str, Any],
            await self.request("GET", f"/agents/{agent_id}/export", params=params),
        )

    async def preview_import_agent(self, body: dict[str, Any]) -> dict[str, Any]:
        """Validate an ``agent_definition`` payload without creating an agent.

        Use before :meth:`create_agent` or :meth:`update_agent` with an
        ``agent_definition`` to surface ``unresolved_refs`` — workflow
        references to knowledge bases, memory banks, source connections, or
        sub-agents that don't exist in the target account. Pass the returned
        ids back in ``entity_remap`` on the commit call to substitute them.

        Args:
            body: ``{"agent_definition": ...}`` — same shape produced by
                :meth:`export_agent`.

        Returns:
            Summary with step/schedule/alert/criteria/policy counts and any
            ``unresolved_refs``.

        Raises:
            SeclaiAPIStatusError: For any non-success response, including
                HTTP 422 when the ``agent_definition`` fails validation.
                On 422 the response body (available as
                ``SeclaiAPIStatusError.response_text``) is an
                ``AgentDefinitionImportErrorResponse`` listing each field
                error with a 1-indexed line/column anchored to the canonical
                ``source`` echo.
        """
        return cast(
            dict[str, Any],
            await self.request("POST", "/agents/preview-import", json=body),
        )

    # ── Agent Definitions ─────────────────────────────────────────────────────

    async def get_agent_definition(
        self, agent_id: str, *, version_id: str | UUID | None = None
    ) -> dict[str, Any]:
        """Get the step definition for an agent.

        Args:
            agent_id: Agent identifier.
            version_id: The version to read instead of the latest: a version ID,
                a version tag, ``live`` or ``latest``. Anything but ``live``
                requires a plan with agent versioning.

        Returns:
            The agent's step definition. ``change_id`` is the version returned,
            ``latest_change_id`` the newest one, which
            :meth:`update_agent_definition` takes as ``expected_change_id``, and
            ``live_change_id`` the one that runs when a caller names none.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/agents/{agent_id}/definition",
                params=_strip_none({"version_id": _id_text(version_id)}),
            ),
        )

    async def update_agent_definition(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update the step definition for an agent.

        Args:
            agent_id: Agent identifier.
            body: ``definition``, the new definition, and ``expected_change_id``,
                the ``latest_change_id`` from :meth:`get_agent_definition`; the
                API answers 409 when a newer version was saved since, including
                one that changed only a trigger's settings. Set
                ``auto_promote`` to ``False`` to save the version without making
                it live, which requires a plan with agent versioning.

        Returns:
            The updated agent definition.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/agents/{agent_id}/definition",
                json=body,
            ),
        )

    # ── Agent Versions ────────────────────────────────────────────────────────

    async def list_agent_versions(
        self, agent_id: str, *, page: int = 1, limit: int = 20
    ) -> AgentVersionListResponse:
        """List an agent's versions, newest first.

        A save of the steps, the trigger settings a run reads or the model
        upgrade and rollback settings makes a version.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page (at most 100).

        Returns:
            The page of versions under ``data``, each with ``is_live``,
            ``is_latest`` and its ``tags``, and ``live_promotion``, how the live
            version went live.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/agents/{agent_id}/versions",
            params={"page": page, "limit": limit},
        )
        return _parse_model(payload, AgentVersionListResponse)

    async def list_agent_version_history(
        self, agent_id: str, *, page: int = 1, limit: int = 20
    ) -> AgentVersionLedgerResponse:
        """List the moves of an agent's live version and version tags, newest first.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page (at most 100).

        Returns:
            The page of moves under ``data``. An entry's ``tag`` is ``None`` when
            the live version moved.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/agents/{agent_id}/version-history",
            params={"page": page, "limit": limit},
        )
        return _parse_model(payload, AgentVersionLedgerResponse)

    async def promote_agent_version(
        self, agent_id: str, version_id: str | UUID
    ) -> AgentVersionPromoteResponse:
        """Make a version of an agent live.

        Every run that names no version then runs it. Runs already in flight
        keep their version.

        Args:
            agent_id: Agent identifier.
            version_id: The version to promote (a version ID, not a tag).

        Returns:
            ``live_version_id``, ``latest_version_id``, and ``warnings`` listing
            what the version leaves uncovered or broken, for which a promotion
            is never refused.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent or version.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "POST", f"/agents/{agent_id}/versions/{version_id}/promote"
        )
        return _parse_model(payload, AgentVersionPromoteResponse)

    async def set_agent_version_tag(
        self, agent_id: str, tag: str, version_id: str | UUID
    ) -> AgentVersionTagResponse:
        """Put a version tag on a version of an agent.

        A tag on another version of the agent moves. Callers that run the agent
        by the tag then run this version; the live version does not change.

        Args:
            agent_id: Agent identifier.
            tag: 1-64 letters, digits, ``.``, ``_`` and ``-``, starting with a
                letter or digit; the API lowercases it. ``live``, ``latest`` and
                version IDs are refused.
            version_id: The version to put the tag on.

        Returns:
            The ``tag``, its ``version_id`` and ``previous_version_id``, and
            ``warnings`` listing what runs by the tag would find broken.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent or version.
            SeclaiError: If the response body does not decode as the model.
            ValueError: If ``tag`` is blank, ``.`` or ``..``; no request is sent.
        """
        payload = await self.request(
            "PUT",
            f"/agents/{agent_id}/version-tags/{_path_segment(tag)}",
            json={"version_id": _id_text(version_id)},
        )
        return _parse_model(payload, AgentVersionTagResponse)

    async def remove_agent_version_tag(
        self, agent_id: str, tag: str
    ) -> AgentVersionTagResponse:
        """Remove a version tag from an agent.

        A run or ``call_agent`` step naming the tag is then refused as not found.

        Args:
            agent_id: Agent identifier.
            tag: The version tag, in any case.

        Returns:
            The ``tag`` with ``version_id`` ``None`` and ``previous_version_id``
            the version it was on. ``warnings`` lists agents whose
            ``call_agent`` steps name it.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning, 404 for an unknown agent or tag.
            SeclaiError: If the response body does not decode as the model.
            ValueError: If ``tag`` is blank, ``.`` or ``..``; no request is sent.
        """
        payload = await self.request(
            "DELETE",
            f"/agents/{agent_id}/version-tags/{_path_segment(tag)}",
        )
        return _parse_model(payload, AgentVersionTagResponse)

    async def list_version_tag_names(
        self, *, page: int = 1, limit: int = 50
    ) -> VersionTagNameListResponse:
        """List the version tag names used on the account's agents.

        ``live`` and ``latest`` are not listed: every agent has them.

        Args:
            page: Page number (1-indexed).
            limit: Items per page (at most 100).

        Returns:
            The page of names under ``data``, by name.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code:
                403 without a plan with agent versioning.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            "/agents/version-tags",
            params={"page": page, "limit": limit},
        )
        return _parse_model(payload, VersionTagNameListResponse)

    # ── Agent Runs (additional) ───────────────────────────────────────────────

    async def search_agent_runs(self, body: dict[str, Any]) -> dict[str, Any]:
        """Search agent runs across agents.

        Args:
            body: Search request with query filters. ``version_id`` keeps only runs
                that started on that version (a version ID as ``str``, not a tag).

        Returns:
            Search results with matching runs.
        """
        return cast(
            dict[str, Any], await self.request("POST", "/agents/runs/search", json=body)
        )

    async def cancel_agent_run(self, run_id: str) -> dict[str, Any]:
        """Cancel an agent run that has not ended.

        Cancellation is ``DELETE`` on the run resource — the API exposes no
        ``POST .../cancel`` route, and no operation that deletes a run.
        A ``queued``, ``pending``, ``processing``, ``waiting_human`` or
        ``waiting_scheduled`` run can be cancelled; one that has ended
        (``completed``, ``failed`` or ``cancelled``) is rejected. The run ends
        ``cancelled``, or ``failed`` with ``Seclai-Version`` before 2026-11-08.
        Cancelling a run started by another agent's ``call_agent`` step that
        is still waiting for it ends the outermost such calling run, and every
        run below it that has not reported its result. A key bound to a user who
        is not an owner or administrator cancels only runs that user started;
        any other is refused with 403.

        Hits the same endpoint as :meth:`delete_agent_run`. Both surface a 422
        as :class:`SeclaiAPIValidationError`.

        Args:
            run_id: Run identifier.

        Returns:
            The updated agent run, as a plain dict.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        return cast(
            dict[str, Any], await self.request("DELETE", f"/agents/runs/{run_id}")
        )

    # ── Agent Input Uploads ───────────────────────────────────────────────────

    async def upload_agent_input(
        self,
        agent_id: str,
        *,
        file: bytes | str | os.PathLike[str] | BinaryIO,
        file_name: str | None = None,
        mime_type: str | None = None,
    ) -> dict[str, Any]:
        """Upload a file as input for an agent run.

        Only a ``dynamic_input`` agent takes uploads; any other agent answers
        400. The limit is 200 MB per file.

        From ``Seclai-Version: 2026-10-16`` a file of any type is accepted and
        is ``ready`` at once, so pass its ``upload_id`` as ``input_upload_id``
        to a run straight away. Earlier versions accept only a fixed list of
        extensions and extract each file's text into ``input``: poll
        :meth:`get_agent_input_upload_status` until ``status`` is ``ready``
        before running.

        Args:
            agent_id: Agent identifier.
            file: File payload (bytes, path, or file-like).
            file_name: Filename to send.
            mime_type: MIME type of the file.

        Returns:
            Upload response with the input upload ID.
        """
        payload, created = Seclai._prepare_upload_payload(
            self,  # type: ignore[arg-type]  # reuse sync helper from async context
            file,
            file_name,
            mime_type,
        )
        try:
            response = await self._client.post(
                f"/agents/{agent_id}/upload-input",
                files={"file": payload},
                timeout=_send_timeout(self._options),
                headers=await _merge_request_headers_async(
                    options=self._options,
                    client_headers=self._client.headers,
                    request_headers=None,
                ),
            )
            _raise_for_status(response)
            return cast(dict[str, Any], response.json())
        finally:
            if created is not None:
                created.close()

    async def get_agent_input_upload_status(
        self, agent_id: str, upload_id: str
    ) -> dict[str, Any]:
        """Get the status of an agent input upload.

        Args:
            agent_id: Agent identifier.
            upload_id: Upload identifier.

        Returns:
            Upload status details.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/agents/{agent_id}/input-uploads/{upload_id}",
            ),
        )

    async def get_agent_attachment_references(self, agent_id: str) -> dict[str, Any]:
        """Get the static attachment-reference contract for an agent.

        Call this before staging uploads to learn whether the agent accepts
        files at all (``requires_uploads``) and which specific filenames,
        indexes, or glob patterns its templates reference. A run-time upload
        batch that does not satisfy every declared selector is rejected with
        HTTP 400.

        Args:
            agent_id: Agent identifier.

        Returns:
            The agent's attachment-reference contract, including the
            ``accepted_attachments`` its trigger declares.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/agents/{agent_id}/attachment-references",
            ),
        )

    async def download_agent_run_attachment(
        self,
        run_id: str,
        attachment_id: str,
        *,
        download_name: str | None = None,
        range_start: int | None = None,
        range_end: int | None = None,
        range_suffix: int | None = None,
    ) -> httpx.Response:
        """Download a file of an agent run, or one byte range of it.

        The file is one a step emitted or one the run started with.

        Returns a **streaming** response. The caller is responsible for
        consuming and closing the response::

            response = await client.download_agent_run_attachment("run", "att")
            try:
                async for chunk in response.aiter_bytes():
                    f.write(chunk)
            finally:
                await response.aclose()

        Args:
            run_id: Run identifier.
            attachment_id: The ``id`` of an entry in the run's or a step's
                ``attachments``, or the URL-safe-base64-encoded storage key
                that webhook and email links carry.
            download_name: Optional filename hint for the download disposition.
            range_start: First byte to fetch, counting from 0. Alone, fetches
                from there to the end of the file.
            range_end: Last byte to fetch, inclusive. Needs ``range_start``.
            range_suffix: Fetch only the last this many bytes. Cannot be
                combined with ``range_start`` or ``range_end``.

        Returns:
            A streaming ``httpx.Response``. Must be closed by the caller. With
            a range, its ``status_code`` is 206 and ``Content-Range`` names the
            bytes sent; a 200 is the whole file, which is what an empty file
            returns.

        Raises:
            ValueError: If the range arguments are not one valid byte range;
                nothing is sent.
            SeclaiAPIStatusError: On an error status, including 416 when the
                range starts at or past the end of a non-empty file; its
                ``headers["Content-Range"]`` (``bytes */<size>``) gives the
                file size.
        """
        headers = _byte_range_headers(range_start, range_end, range_suffix)
        return await self._stream_get(
            f"/v2/agent-runs/{run_id}/attachments/{attachment_id}",
            params=_strip_none({"download_name": download_name}),
            headers=headers,
        )

    # ── Agent AI Assistant ────────────────────────────────────────────────────

    async def generate_agent_steps(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate agent steps.

        Args:
            agent_id: Agent identifier.
            body: Prompt and context for step generation.

        Returns:
            Generated steps suggestion.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/agents/{agent_id}/ai-assistant/generate-steps",
                json=body,
            ),
        )

    async def generate_step_config(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate configuration for a single step.

        Args:
            agent_id: Agent identifier.
            body: Step type and context for config generation.

        Returns:
            Generated step configuration.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/agents/{agent_id}/ai-assistant/step-config",
                json=body,
            ),
        )

    async def get_agent_ai_conversation_history(
        self,
        agent_id: str,
        *,
        step_type: str | None = None,
        step_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """Get the AI assistant conversation history for an agent.

        Args:
            agent_id: Agent identifier.
            step_type: Step type to look up. Required by the API. Keyword-only
                with no default so the released one-argument signature still
                imports, but a call that omits it cannot succeed.
            step_id: Filter to a single step.
            limit: Max turns to return (1-50, default 10).
            offset: Number of recent turns to skip.

        Returns:
            Conversation history with the AI assistant.

        Raises:
            ValueError: If ``step_type`` is missing. The API marks it required,
                so omitting it answers 422 naming the wire parameter; failing
                here names the argument instead, and makes the broken call
                obvious rather than deferring it to the server.
        """
        if not step_type:
            raise ValueError(
                "step_type is required by the API; pass e.g. step_type='llm'."
            )
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/agents/{agent_id}/ai-assistant/conversations",
                params=_strip_none(
                    {
                        "step_type": step_type,
                        "step_id": step_id,
                        "limit": limit,
                        "offset": offset,
                    }
                ),
            ),
        )

    async def mark_agent_ai_suggestion(
        self, agent_id: str, conversation_id: str, body: dict[str, Any]
    ) -> None:
        """Mark an AI assistant suggestion as accepted or rejected.

        Args:
            agent_id: Agent identifier.
            conversation_id: Conversation identifier.
            body: Acceptance/rejection payload.
        """
        await self.request(
            "PATCH",
            f"/agents/{agent_id}/ai-assistant/{conversation_id}",
            json=body,
        )

    # ── Agent Evaluations ─────────────────────────────────────────────────────

    async def list_evaluation_criteria(
        self, agent_id: str, *, page: int = 1, limit: int = 50
    ) -> list[dict[str, Any]]:
        """List evaluation criteria for an agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed). **Ignored** unless the client opts in
                with ``api_version="2026-07-27"`` or later — the legacy response
                is unpaginated and always contains every criterion, so a
                paginate-until-empty loop over it never terminates.
            limit: Items per page. Ignored on the legacy shape, as above.

        Returns:
            The evaluation criteria. Either wire shape is accepted: a bare array
            by default, the canonical ``{data, pagination}`` envelope once opted
            in. Use :meth:`list_evaluation_criteria_page` for the metadata.
        """
        page_result = await self.list_evaluation_criteria_page(
            agent_id, page=page, limit=limit
        )
        return unwrap_items(page_result)

    async def list_evaluation_criteria_page(
        self, agent_id: str, *, page: int = 1, limit: int = 50
    ) -> dict[str, Any]:
        """List evaluation criteria for an agent with pagination metadata.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            ``{"data": [...], "pagination": {"page", "limit", "total", "pages",
            "has_next", "has_prev"}}`` when the client opts in with
            ``api_version="2026-07-27"`` or later.

            Without that opt-in the endpoint answers with a bare, **unpaginated**
            array of every criterion, which is returned as ``{"data": [...]}``
            with no ``pagination`` key — so read it with ``.get("pagination")``
            rather than indexing.
        """
        result = await self.request(
            "GET",
            f"/agents/{agent_id}/evaluation-criteria",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _keyed_list(result, "data")

    async def create_evaluation_criteria(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Create evaluation criteria for an agent.

        Args:
            agent_id: Agent identifier.
            body: Criteria definition.

        Returns:
            The created evaluation criteria.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/agents/{agent_id}/evaluation-criteria",
                json=body,
            ),
        )

    async def get_evaluation_criteria(self, criteria_id: str) -> dict[str, Any]:
        """Get evaluation criteria by ID.

        Args:
            criteria_id: Evaluation criteria identifier.

        Returns:
            Evaluation criteria details.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}",
            ),
        )

    async def update_evaluation_criteria(
        self, criteria_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
            body: Fields to update.

        Returns:
            The updated evaluation criteria.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PATCH",
                f"/agents/evaluation-criteria/{criteria_id}",
                json=body,
            ),
        )

    async def delete_evaluation_criteria(self, criteria_id: str) -> None:
        """Delete evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
        """
        await self.request("DELETE", f"/agents/evaluation-criteria/{criteria_id}")

    async def get_evaluation_criteria_summary(self, criteria_id: str) -> dict[str, Any]:
        """Get the result summary for evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.

        Returns:
            Summary of evaluation results.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}/summary",
            ),
        )

    async def list_evaluation_results(
        self,
        criteria_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        flagged_only: bool | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> dict[str, Any]:
        """List evaluation results for criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            status: Only results with this status.
            flagged_only: Only flagged results.
            time_from: Only results at or after this time (ISO 8601).
            time_to: Only results at or before this time (ISO 8601).
            version_id: Only results from runs that started on this version of the
                agent (a version ID, not a tag).

        Returns:
            The page of results under ``data`` with ``total``, ``page`` and
            ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}/results",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "status": status,
                        "flagged_only": flagged_only,
                        "time_from": time_from,
                        "time_to": time_to,
                        "version_id": _id_text(version_id),
                    }
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    async def create_evaluation_result(
        self, criteria_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a manual evaluation result.

        Args:
            criteria_id: Evaluation criteria identifier.
            body: Evaluation result payload.

        Returns:
            The created evaluation result.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/agents/evaluation-criteria/{criteria_id}/results",
                json=body,
            ),
        )

    async def list_compatible_runs(
        self,
        criteria_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        started_after: str | None = None,
    ) -> dict[str, Any]:
        """List agent runs compatible with evaluation criteria.

        Args:
            criteria_id: Evaluation criteria identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            started_after: Only runs started after this time (ISO 8601).

        Returns:
            The page of compatible runs under ``data`` with ``total``, ``page`` and
            ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                f"/agents/evaluation-criteria/{criteria_id}/compatible-runs",
                params=_strip_none(
                    {"page": page, "limit": limit, "started_after": started_after}
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    async def test_draft_evaluation(
        self, agent_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Test a draft evaluation criteria without persisting.

        Args:
            agent_id: Agent identifier.
            body: Draft evaluation criteria and test run.

        Returns:
            Test evaluation result. ``status`` is ``"error"`` when the evaluator
            returned no verdict; from ``2026-10-21`` ``score`` and ``passed`` are
            then ``None``, and earlier versions return ``0.5`` and ``False``.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/agents/{agent_id}/evaluation-criteria/test-draft",
                json=body,
            ),
        )

    async def list_agent_evaluation_results(
        self,
        agent_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        step: str | None = None,
        flagged_only: bool | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> dict[str, Any]:
        """List all evaluation results for an agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            status: Only results with this status.
            step: Only results for this agent step.
            flagged_only: Only flagged results.
            time_from: Only results at or after this time (ISO 8601).
            time_to: Only results at or before this time (ISO 8601).
            version_id: Only results from runs that started on this version of the
                agent (a version ID, not a tag).

        Returns:
            The page of results with their criteria under ``data`` with ``total``,
            ``page`` and ``limit``, on every API version. Once the client opts in
            with ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                f"/agents/{agent_id}/evaluation-results",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "status": status,
                        "step": step,
                        "flagged_only": flagged_only,
                        "time_from": time_from,
                        "time_to": time_to,
                        "version_id": _id_text(version_id),
                    }
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    async def list_run_evaluation_results(
        self, agent_id: str, run_id: str, *, page: int = 1, limit: int = 50
    ) -> list[dict[str, Any]]:
        """List evaluation results for a specific agent run.

        Args:
            agent_id: Agent identifier.
            run_id: Run identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            The evaluation results. Either wire shape is accepted: a bare array
            by default, the canonical ``{data, pagination}`` envelope once the
            client opts in with ``api_version="2026-07-27"`` or later. Use
            :meth:`list_run_evaluation_results_page` for the metadata.
        """
        page_result = await self.list_run_evaluation_results_page(
            agent_id, run_id, page=page, limit=limit
        )
        return unwrap_items(page_result)

    async def list_run_evaluation_results_page(
        self, agent_id: str, run_id: str, *, page: int = 1, limit: int = 50
    ) -> dict[str, Any]:
        """List evaluation results for a run, with pagination metadata.

        Args:
            agent_id: Agent identifier.
            run_id: Run identifier.
            page: Page number (1-indexed). Ignored unless the client opts in with
                ``api_version="2026-07-27"`` or later; the legacy response is
                unpaginated and always contains every result for the run.
            limit: Items per page. Ignored on the legacy shape, as above.

        Returns:
            ``{"data": [...], "pagination": {...}}`` when opted in, otherwise
            ``{"data": [...]}`` with no ``pagination`` key.
        """
        result = await self.request(
            "GET",
            f"/agents/{agent_id}/runs/{run_id}/evaluation-results",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _keyed_list(result, "data")

    async def list_evaluation_runs(
        self,
        agent_id: str,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        step: str | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> dict[str, Any]:
        """List evaluation run summaries for an agent.

        Args:
            agent_id: Agent identifier.
            page: Page number (1-indexed).
            limit: Items per page.
            status: Only runs with this status.
            step: Only runs for this agent step.
            time_from: Only runs at or after this time (ISO 8601).
            time_to: Only runs at or before this time (ISO 8601).
            version_id: Only evaluation runs from runs that started on this version of the
                agent (a version ID, not a tag).

        Returns:
            The page of run summaries under ``data`` with ``total``, ``page`` and
            ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries
            ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                f"/agents/{agent_id}/evaluation-runs",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "status": status,
                        "step": step,
                        "time_from": time_from,
                        "time_to": time_to,
                        "version_id": _id_text(version_id),
                    }
                ),
            ),
            "data",
            _PAGE_COUNTERS,
        )

    async def get_non_manual_evaluation_summary(
        self,
        agent_id: str | None = None,
        *,
        days: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Get the non-manual evaluation summary, scoped to an agent when opted in.

        Args:
            agent_id: Agent identifier; omit it for the account-wide summary.
                Scoping is part of the ``2026-07-27`` changeset: on the legacy
                baseline the API **ignores** it and always returns the
                account-wide rollup, so set ``api_version="2026-07-27"`` (or
                pin the account) to get per-agent numbers.
            days: Report the last this many days (the API defaults to 30).
            start_date: First day to report (YYYY-MM-DD). When given it
                overrides ``days``, and the range runs to ``end_date`` or today.
            end_date: Last day to report (YYYY-MM-DD). Ignored without
                ``start_date``. From ``2026-12-04`` a range that ends before it
                starts, an omitted ``end_date`` being today (UTC), is a 400;
                earlier versions return an all-zero summary.

        Returns:
            Summary of automated evaluation results — for ``agent_id`` when the
            client has opted in, account-wide otherwise. The two are
            indistinguishable in the payload, so check the client's
            ``api_version`` rather than the response. From ``2026-10-21``,
            ``failed`` and the rates leave out results counted in ``error``.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/agents/evaluation-results/non-manual-summary",
                params=_strip_none(
                    {
                        "agent_id": agent_id,
                        "days": days,
                        "start_date": start_date,
                        "end_date": end_date,
                    }
                ),
            ),
        )

    # ── Agent Email Governance ────────────────────────────────────────────────────

    async def list_agent_email_optouts(
        self,
        *,
        agent_id: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """List recipients who have opted out of this account's agent emails.

        Args:
            agent_id: Filter to one agent (account-wide opt-outs still apply).
            limit: Page size (1-200, default 50).
            offset: Rows to skip.

        Returns:
            The page of opt-outs under ``items`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/agents/agent-email-optouts",
                params=_strip_none(
                    {"agent_id": agent_id, "limit": limit, "offset": offset}
                ),
            ),
            "items",
            ("total",),
        )

    async def remove_agent_email_optout(self, optout_id: str) -> None:
        """Revoke an opt-out, opting the recipient back in to agent emails.

        Args:
            optout_id: Opt-out identifier.

        """
        await self.request("DELETE", f"/agents/agent-email-optouts/{optout_id}")

    async def list_blocked_email_senders(
        self,
        *,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        """List the account's blocked inbound email senders and the auto-block mode.

        Args:
            limit: Page size (1-200, default 50).
            offset: Rows to skip.

        Returns:
            The page of blocked senders under ``items`` with ``total`` and
            ``auto_block_mode``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/agents/blocked-email-senders",
                params=_strip_none({"limit": limit, "offset": offset}),
            ),
            "items",
            ("total",),
        )

    async def block_email_sender(self, body: dict[str, Any]) -> dict[str, Any]:
        """Add a sender address or a whole domain to the account blocklist.

        Args:
            body: ``sender_email`` plus optional ``match_type`` (``address``
                default, or ``domain``) and ``note``.

        Returns:
            The blocked-sender entry.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", "/agents/blocked-email-senders", json=body),
        )

    async def unblock_email_sender(self, blocked_id: str) -> None:
        """Remove a blocked sender by id.

        Args:
            blocked_id: Blocked-sender identifier.

        """
        await self.request("DELETE", f"/agents/blocked-email-senders/{blocked_id}")

    async def set_auto_block_mode(self, body: dict[str, Any]) -> dict[str, Any]:
        """Set whether a governance BLOCK auto-adds the sender to the blocklist.

        Args:
            body: ``mode``: ``disabled``, ``input``, or ``input_and_output``.

        Returns:
            The first 50 blocked senders under ``items`` with ``auto_block_mode``,
            on every API version. ``total`` is the account's count by default, and
            the number of rows returned once the client opts in with
            ``api_version="2026-07-27"`` or later, where the response also carries
            ``data`` and ``pagination``.
        """
        return _keyed_list(
            await self.request("PUT", "/agents/blocked-email-senders/mode", json=body),
            "items",
            ("total",),
        )

    async def list_inbound_email_rejections(
        self,
        *,
        agent_id: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """List recent inbound emails discarded before running an agent.

        Args:
            agent_id: Filter to a single agent's rejections.
            limit: Maximum results (1-200, default 50).

        Returns:
            The discarded inbound emails, as a list on every API version.
        """
        return unwrap_items(
            await self.request(
                "GET",
                "/agents/inbound-email-rejections",
                params=_strip_none({"agent_id": agent_id, "limit": limit}),
            )
        )

    async def get_inbound_email_status(self) -> dict[str, Any]:
        """Get the account's inbound-email overload status.

        Returns:
            Whether the breaker has paused inbound mail, and the queued backlog size.

        """
        return cast(
            dict[str, Any],
            await self.request("GET", "/agents/inbound-email-status"),
        )

    async def cancel_queued_email_runs(self) -> dict[str, Any]:
        """Cancel all of the account's QUEUED (over-quota parked) inbound-email runs.

        Each ends ``cancelled``, or ``failed`` with ``Seclai-Version`` before
        2026-11-08.

        Returns:
            The count cancelled.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", "/agents/inbound-email-status/cancel-queued"),
        )

    async def resume_inbound_email(self) -> dict[str, Any]:
        """Manually lift the account-wide inbound-email pause.

        Returns:
            Whether the pause was lifted. One-shot: the breaker re-arms if still overloaded.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", "/agents/inbound-email-status/resume"),
        )

    # ── Agent Email Triggers ──────────────────────────────────────────────────────

    async def set_email_trigger_config(
        self,
        agent_id: str,
        trigger_id: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """Configure an agent's EMAIL_RECEIVED trigger.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier.
            body: Fields to set (alias, allowed_senders, ignore_auto_generated,
                require_sender_auth, queue_on_quota, run_on_attachment_mismatch).
                Omitted fields are unchanged.

        Returns:
            The trigger's resolved email address(es) and config.

        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/agents/{agent_id}/triggers/{trigger_id}/email-config",
                json=body,
            ),
        )

    async def set_slack_trigger_config(
        self,
        agent_id: str,
        trigger_id: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """Configure an agent's SLACK_COMMAND trigger.

        People run the agent from Slack with ``/seclai`` or the message shortcut.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier.
            body: Fields to set (mcp_client_id, alias, form, scope,
                channel_ids, allow_dms, activation, visibility,
                start_without_form, turns_enabled, turns_anyone, max_turns,
                include_invoker_email, notify_failure_after_answer). Omitted
                fields are unchanged. ``alias`` is the name people type after
                ``/seclai`` to run this agent; it is generated from the agent's
                name when not set. A run's input is the text after
                ``/seclai <alias>``, or the message the shortcut was used on;
                form values reach it as ``{{metadata.<key>}}``.
                Deprecated: ``input``, the trigger's input template; the API
                ignores it. A body that still sets it is sent as given, so
                existing callers keep working.
                Changing ``form``, ``visibility``, ``include_invoker_email`` or
                ``notify_failure_after_answer`` saves a version of the agent.
                ``auto_promote: False`` keeps that version from going live; it
                requires a plan with agent versioning and
                ``expected_change_id``, the latest version the change is based
                on (as ``str``). The other fields belong to no version and take
                effect at once either way.

        Returns:
            The trigger's Slack config, with ``missing_scopes`` listing what the
            Slack connection lacks for optional features.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/agents/{agent_id}/triggers/{trigger_id}/slack-config",
                json=body,
            ),
        )

    async def set_accepted_attachments(
        self,
        agent_id: str,
        trigger_id: str,
        accepted_attachments: (
            Sequence[AcceptedAttachmentSlot | Mapping[str, Any]] | None
        ),
        *,
        auto_promote: bool | None = None,
        expected_change_id: str | UUID | None = None,
    ) -> AcceptedAttachmentsResponse:
        """Declare the input attachments a trigger accepts.

        Replaces the trigger's declaration. A run's files are each assigned to
        one declared attachment before any step runs, and steps reference one as
        ``{{agent.attachments.<name>}}``. Only ``dynamic_input``,
        ``email_received`` and ``slack_command`` triggers take files. The API answers 400 when the
        agent references an attachment the new declaration leaves out.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier, as :meth:`get_agent` returns it.
            accepted_attachments: The attachments, each with a ``name`` and
                optional ``label``, ``content_types``, ``name_pattern``, ``min``
                and ``max``, as dicts or as the ``AcceptedAttachmentSlot``
                models a response returns. ``None`` accepts any files, as one
                attachment named ``files``, and is sent as ``null``.
            auto_promote: ``False`` saves the change as the latest version
                without making it live, which requires a plan with agent
                versioning and ``expected_change_id``. Unset, the API makes the
                saved version live.
            expected_change_id: The latest version this change is based on; the
                API answers 409 when a newer one exists. Unset, the change is
                made to the live version and made live. A response's
                ``change_id`` can be passed as it is.

        Returns:
            The trigger's ``accepted_attachments`` with its ``agent_id`` and
            ``trigger_id``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        body: dict[str, Any] = {
            "accepted_attachments": (
                None
                if accepted_attachments is None
                else [
                    (
                        slot.to_dict()
                        if isinstance(slot, AcceptedAttachmentSlot)
                        else dict(slot)
                    )
                    for slot in accepted_attachments
                ]
            ),
            **_version_options(
                auto_promote=auto_promote, expected_change_id=expected_change_id
            ),
        }
        payload = await self.request(
            "PUT",
            f"/agents/{agent_id}/triggers/{trigger_id}/accepted-attachments",
            json=body,
        )
        return _parse_model(payload, AcceptedAttachmentsResponse)

    async def get_metadata_keys(
        self,
        agent_id: str,
        trigger_id: str,
    ) -> MetadataKeysResponse:
        """Get the run metadata keys a trigger declares.

        Steps reference a declared key as ``{{metadata.<key>}}``. ``system``
        and ``source`` keys are written by the platform and are never required;
        ``custom`` keys are sent by the caller. A run you start is refused with
        a 400 when it lacks a required key or sends a custom key the trigger
        does not declare.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier, as :meth:`get_agent` returns it.

        Returns:
            The trigger's ``metadata_keys``, the ``declarable_keys`` its type
            offers, and ``accepts_any_source_key``. ``warnings`` is always
            empty here.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/agents/{agent_id}/triggers/{trigger_id}/metadata-keys",
        )
        return _parse_model(payload, MetadataKeysResponse)

    async def set_metadata_keys(
        self,
        agent_id: str,
        trigger_id: str,
        metadata_keys: Sequence[MetadataKeyDeclaration | Mapping[str, Any]],
        *,
        auto_promote: bool | None = None,
        expected_change_id: str | UUID | None = None,
    ) -> MetadataKeysResponse:
        """Declare the run metadata keys a trigger accepts.

        Replaces the trigger's whole declaration. The API answers 400 when the
        agent references a key that no trigger of its branch then declares.

        Args:
            agent_id: Agent identifier.
            trigger_id: Trigger identifier, as :meth:`get_agent` returns it.
            metadata_keys: The keys, each with a ``key``, an ``origin``
                (``system``, ``source`` or ``custom``) and an optional
                ``required`` (default ``False``; only a ``custom`` key can be
                required), as dicts or as the ``MetadataKeyDeclaration``
                models :meth:`get_metadata_keys` returns, so its
                ``metadata_keys`` can be edited and sent back. ``[]`` declares
                none.
            auto_promote: ``False`` saves the change as the latest version
                without making it live, which requires a plan with agent
                versioning and ``expected_change_id``. Unset, the API makes the
                saved version live.
            expected_change_id: The latest version this change is based on; the
                API answers 409 when a newer one exists. Unset, the change is
                made to the live version and made live. A response's
                ``change_id`` can be passed as it is.

        Returns:
            The new declaration, as :meth:`get_metadata_keys` returns it.
            ``warnings``, when the API sends it, names agents whose
            ``call_agent`` mapping no longer fits it; it is ``UNSET`` when
            omitted, so check ``isinstance(result.warnings, Unset)`` first
            (``from seclai import Unset``).

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        body: dict[str, Any] = {
            "metadata_keys": [
                key.to_dict() if isinstance(key, MetadataKeyDeclaration) else dict(key)
                for key in metadata_keys
            ],
            **_version_options(
                auto_promote=auto_promote, expected_change_id=expected_change_id
            ),
        }
        payload = await self.request(
            "PUT",
            f"/agents/{agent_id}/triggers/{trigger_id}/metadata-keys",
            json=body,
        )
        return _parse_model(payload, MetadataKeysResponse)

    # ── Knowledge Bases ───────────────────────────────────────────────────────

    async def list_knowledge_bases(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        sort: str = "created_at",
        order: str = "desc",
    ) -> dict[str, Any]:
        """List knowledge bases.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (``"asc"`` or ``"desc"``).

        Returns:
            The page of knowledge bases under ``knowledge_bases`` with ``total``,
            ``page`` and ``limit``, on every API version. Once the client opts in
            with ``api_version="2026-07-27"`` or later the response also carries
            ``data`` and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/knowledge_bases",
                params=_strip_none(
                    {"page": page, "limit": limit, "sort": sort, "order": order}
                ),
            ),
            "knowledge_bases",
            _PAGE_COUNTERS,
        )

    async def create_knowledge_base(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a knowledge base.

        Args:
            body: Knowledge base creation payload.

        Returns:
            The created knowledge base.
        """
        return cast(
            dict[str, Any], await self.request("POST", "/knowledge_bases", json=body)
        )

    async def get_knowledge_base(self, knowledge_base_id: str) -> dict[str, Any]:
        """Get a knowledge base by ID.

        Args:
            knowledge_base_id: Knowledge base identifier.

        Returns:
            Knowledge base details.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/knowledge_bases/{knowledge_base_id}",
            ),
        )

    async def update_knowledge_base(
        self, knowledge_base_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a knowledge base.

        Args:
            knowledge_base_id: Knowledge base identifier.
            body: Fields to update.

        Returns:
            The updated knowledge base.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/knowledge_bases/{knowledge_base_id}",
                json=body,
            ),
        )

    async def delete_knowledge_base(self, knowledge_base_id: str) -> None:
        """Delete a knowledge base.

        Args:
            knowledge_base_id: Knowledge base identifier.
        """
        await self.request("DELETE", f"/knowledge_bases/{knowledge_base_id}")

    async def get_knowledge_base_metadata_key_stats(
        self, knowledge_base_id: str
    ) -> KnowledgeBaseMetadataKeyStats:
        """Count the item-metadata keys on a knowledge base's content.

        For choosing the keys a content trigger declares
        (:meth:`set_metadata_keys`). Each item is counted once, at its latest
        version; a null value counts as absent, and reserved and
        platform-set keys are left out.

        Args:
            knowledge_base_id: Knowledge base identifier.

        Returns:
            One entry in ``windows`` per window (``all_time``,
            ``last_30_days``, ``last_7_days``), each with ``total_items`` and
            its ``keys``, most frequent first, with their top values.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET", f"/knowledge_bases/{knowledge_base_id}/metadata-key-stats"
        )
        return _parse_model(payload, KnowledgeBaseMetadataKeyStats)

    # ── Memory Banks ──────────────────────────────────────────────────────────

    async def list_memory_banks(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        sort: str = "created_at",
        order: str = "desc",
        # Named for the wire param; shadows the builtin, so don't call type() here.
        type: str | None = None,
    ) -> dict[str, Any]:
        """List memory banks.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (``"asc"`` or ``"desc"``).
            type: Only banks of this type (``"conversation"`` or ``"general"``).

        Returns:
            The page of memory banks under ``memory_banks`` with ``total``, ``page``
            and ``limit``, on every API version. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/memory_banks",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "sort": sort,
                        "order": order,
                        "type": type,
                    }
                ),
            ),
            "memory_banks",
            _PAGE_COUNTERS,
        )

    async def create_memory_bank(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a memory bank.

        Args:
            body: Memory bank creation payload (name, type, config, etc.).

        Returns:
            The created memory bank.
        """
        return cast(
            dict[str, Any], await self.request("POST", "/memory_banks", json=body)
        )

    async def get_memory_bank(self, memory_bank_id: str) -> dict[str, Any]:
        """Get a memory bank by ID.

        Args:
            memory_bank_id: Memory bank identifier.

        Returns:
            Memory bank details.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/memory_banks/{memory_bank_id}",
            ),
        )

    async def update_memory_bank(
        self, memory_bank_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
            body: Fields to update.

        Returns:
            The updated memory bank.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/memory_banks/{memory_bank_id}",
                json=body,
            ),
        )

    async def delete_memory_bank(self, memory_bank_id: str) -> None:
        """Delete a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
        """
        await self.request("DELETE", f"/memory_banks/{memory_bank_id}")

    async def get_agents_using_memory_bank(self, memory_bank_id: str) -> JSONValue:
        """Get agents that use a specific memory bank.

        Args:
            memory_bank_id: Memory bank identifier.

        Returns:
            The agents using this memory bank, as a list on every API version.
        """
        return cast(
            JSONValue,
            unwrap_items(
                await self.request("GET", f"/memory_banks/{memory_bank_id}/agents")
            ),
        )

    async def get_memory_bank_stats(
        self,
        memory_bank_id: str,
        *,
        days: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> JSONValue:
        """Get statistics for a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
            days: Report the last this many days (the API defaults to 30).
            start_date: First day to report (YYYY-MM-DD). Only with
                ``end_date``, when the two override ``days``; either alone is
                ignored.
            end_date: Last day to report (YYYY-MM-DD). Only with ``start_date``.

        Returns:
            Memory bank statistics.
        """
        return await self.request(
            "GET",
            f"/memory_banks/{memory_bank_id}/stats",
            params=_strip_none(
                {"days": days, "start_date": start_date, "end_date": end_date}
            ),
        )

    async def compact_memory_bank(self, memory_bank_id: str) -> None:
        """Trigger compaction of a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
        """
        await self.request("POST", f"/memory_banks/{memory_bank_id}/compact")

    async def delete_memory_bank_source(self, memory_bank_id: str) -> None:
        """Delete the source backing a memory bank.

        Args:
            memory_bank_id: Memory bank identifier.
        """
        await self.request("DELETE", f"/memory_banks/{memory_bank_id}/source")

    async def test_memory_bank_compaction(
        self, memory_bank_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Test compaction of a memory bank without applying.

        Args:
            memory_bank_id: Memory bank identifier.
            body: Test compaction parameters.

        Returns:
            Compaction test result.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/memory_banks/{memory_bank_id}/test-compaction",
                json=body,
            ),
        )

    async def test_compaction_prompt_standalone(
        self, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Test a compaction prompt without an existing memory bank.

        Args:
            body: Standalone test compaction parameters.

        Returns:
            Compaction test result.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/memory_banks/test-compaction",
                json=body,
            ),
        )

    async def list_memory_bank_templates(self) -> JSONValue:
        """List available memory bank templates.

        Returns:
            The available templates, as a list on every API version.
        """
        return cast(
            JSONValue,
            unwrap_items(await self.request("GET", "/memory_banks/templates")),
        )

    async def generate_memory_bank_config(self, body: dict[str, Any]) -> dict[str, Any]:
        """Use the AI assistant to generate memory bank configuration.

        Args:
            body: Prompt and context for config generation.

        Returns:
            Generated memory bank configuration.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/memory_banks/ai-assistant",
                json=body,
            ),
        )

    async def get_memory_bank_ai_last_conversation(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> dict[str, Any]:
        """Get the last AI assistant conversation for memory banks.

        Args:
            limit: Most turns to return (the API defaults to 5).
            offset: Number of most recent turns to skip.

        Returns:
            Last conversation with the memory bank AI assistant.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/memory_banks/ai-assistant/last-conversation",
                params=_strip_none({"limit": limit, "offset": offset}),
            ),
        )

    async def accept_memory_bank_ai_suggestion(
        self, conversation_id: str, body: dict[str, Any]
    ) -> JSONValue:
        """Accept an AI assistant suggestion for a memory bank.

        Args:
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Acceptance result.
        """
        return await self.request(
            "PATCH",
            f"/memory_banks/ai-assistant/{conversation_id}",
            json=body,
        )

    # ── Sources (additional) ──────────────────────────────────────────────────

    async def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a new source.

        Args:
            body: Source creation payload.

        Returns:
            The created source.
        """
        return cast(dict[str, Any], await self.request("POST", "/sources", json=body))

    async def get_source(self, source_id: str) -> dict[str, Any]:
        """Get a source by ID.

        Args:
            source_id: Source identifier.

        Returns:
            Source details.
        """
        return cast(dict[str, Any], await self.request("GET", f"/sources/{source_id}"))

    async def update_source(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a source.

        Args:
            source_id: Source identifier.
            body: Fields to update.

        Returns:
            The updated source.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/sources/{source_id}",
                json=body,
            ),
        )

    async def list_email_source_rejections(
        self,
        source_id: str,
        *,
        page: int | None = None,
        limit: int | None = None,
    ) -> EmailSourceRejectionListResponse:
        """List mail an email content source refused, newest first.

        Each entry says who sent the message and why it was refused, never its
        subject or body. To accept a refused sender, add its ``from_address`` or
        that address's domain to the source's ``email_allowed_senders`` — which
        only helps when ``authenticated`` is true. Requires an account owner or
        administrator; the API answers 404 for a source that is not an email
        source.

        Args:
            source_id: Source identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (1-100, default 20).

        Returns:
            The refusals under ``data``, and ``pagination``.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiError: If the response body does not decode as the model.
        """
        payload = await self.request(
            "GET",
            f"/sources/{source_id}/email-rejections",
            params=_strip_none({"page": page, "limit": limit}),
        )
        return _parse_model(payload, EmailSourceRejectionListResponse)

    async def delete_source(self, source_id: str) -> None:
        """Delete a source.

        Args:
            source_id: Source identifier.
        """
        await self.request("DELETE", f"/sources/{source_id}")

    async def upload_inline_text_to_source(
        self, source_connection_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Upload inline text content to a source connection.

        Args:
            source_connection_id: Source connection identifier.
            body: Inline text payload with title and content.

        Returns:
            Upload response details.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/sources/{source_connection_id}",
                json=body,
            ),
        )

    async def list_source_contents(
        self,
        source_id: str,
        *,
        page: int | None = None,
        limit: int | None = None,
        sort: str | None = None,
        order: str | None = None,
        status: str | None = None,
        content_version_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """List a source's content items and their indexing status.

        Args:
            source_id: Source identifier.
            page: Page number (1-indexed, default 1).
            limit: Items per page (1-100, default 20).
            sort: Sort field — ``created_at``, ``title`` or ``status``.
            order: ``asc`` or ``desc``.
            status: Keep only one status: ``pending``, ``fetching``,
                ``transcribing``, ``scanning``, ``indexing``, ``completed`` or
                ``failed``.
            content_version_ids: Keep only these items — the
                ``content_version_id`` values the upload methods return — to
                poll a batch of uploads in one request. Keep it to about 100:
                the ids travel in the query string, and a URL over 8,192 bytes
                is rejected with a 414. The API itself accepts at most 500.

        Returns:
            ``{"data": [...], "pagination": {...}}`` on every API version. An
            empty ``content_version_ids`` matches nothing: an empty page is
            returned without sending a request.
        """
        if content_version_ids is not None and not content_version_ids:
            return _empty_page(page=page or 1, limit=limit or 20)
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/sources/{source_id}/contents",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "sort": sort,
                        "order": order,
                        "status": status,
                        "content_version_id": content_version_ids,
                    }
                ),
            ),
        )

    async def get_source_content_status(
        self, source_id: str, content_version_id: str
    ) -> dict[str, Any]:
        """Get one content item's indexing status.

        Args:
            source_id: Source identifier.
            content_version_id: The ``content_version_id`` an upload returned.

        Returns:
            The item and its indexing status.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET", f"/sources/{source_id}/contents/{content_version_id}"
            ),
        )

    # ── Source Exports ────────────────────────────────────────────────────────

    async def list_source_exports(
        self, source_id: str, *, page: int = 1, limit: int = 50
    ) -> dict[str, Any]:
        """List exports for a source.

        Args:
            source_id: Source identifier.
            page: Page number (1-indexed).
            limit: Items per page.

        Returns:
            Paginated list of exports.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/sources/{source_id}/exports",
                params=_strip_none({"page": page, "limit": limit}),
            ),
        )

    async def create_source_export(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Create an export for a source.

        Args:
            source_id: Source identifier.
            body: Export configuration (format, filters, etc.).

        Returns:
            The created export.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/sources/{source_id}/exports",
                json=body,
            ),
        )

    async def get_source_export(self, source_id: str, export_id: str) -> dict[str, Any]:
        """Get details of a source export.

        Args:
            source_id: Source identifier.
            export_id: Export identifier.

        Returns:
            Export details.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/sources/{source_id}/exports/{export_id}",
            ),
        )

    async def cancel_source_export(
        self, source_id: str, export_id: str
    ) -> dict[str, Any]:
        """Cancel a source export.

        Args:
            source_id: Source identifier.
            export_id: Export identifier.

        Returns:
            The updated export.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/sources/{source_id}/exports/{export_id}/cancel",
            ),
        )

    async def delete_source_export(self, source_id: str, export_id: str) -> None:
        """Delete a source export.

        Args:
            source_id: Source identifier.
            export_id: Export identifier.
        """
        await self.request("DELETE", f"/sources/{source_id}/exports/{export_id}")

    async def download_source_export(
        self, source_id: str, export_id: str
    ) -> httpx.Response:
        """Download a completed source export.

        Returns a **streaming** response. The caller is responsible for
        consuming and closing the response::

            response = await client.download_source_export("src", "exp")
            try:
                async for chunk in response.aiter_bytes():
                    f.write(chunk)
            finally:
                await response.aclose()

        Args:
            source_id: Source identifier.
            export_id: Export identifier.

        Returns:
            A streaming ``httpx.Response``. Must be closed by the caller.
        """
        return await self._stream_get(
            f"/sources/{source_id}/exports/{export_id}/download"
        )

    async def estimate_source_export(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Estimate the size/cost of a source export.

        Args:
            source_id: Source identifier.
            body: Export estimation parameters.

        Returns:
            Export estimate.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/sources/{source_id}/exports/estimate",
                json=body,
            ),
        )

    # ── Source Embedding Migrations ───────────────────────────────────────────

    async def get_source_embedding_migration(self, source_id: str) -> dict[str, Any]:
        """Get the embedding migration status for a source.

        Args:
            source_id: Source identifier.

        Returns:
            Migration status.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/sources/{source_id}/embedding-migration",
            ),
        )

    async def start_source_embedding_migration(
        self, source_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Start an embedding migration for a source.

        Args:
            source_id: Source identifier.
            body: Migration configuration.

        Returns:
            The started migration.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/sources/{source_id}/embedding-migration",
                json=body,
            ),
        )

    async def cancel_source_embedding_migration(self, source_id: str) -> dict[str, Any]:
        """Cancel an in-progress embedding migration for a source.

        Args:
            source_id: Source identifier.

        Returns:
            The cancelled migration.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/sources/{source_id}/embedding-migration/cancel",
            ),
        )

    # ── Content (additional) ──────────────────────────────────────────────────

    async def replace_content_with_inline_text(
        self, content_version_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Replace content with inline text.

        Args:
            content_version_id: Content version identifier.
            body: Inline text payload.

        Returns:
            Upload response.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PUT",
                f"/contents/{content_version_id}",
                json=body,
            ),
        )

    # ── Solutions ─────────────────────────────────────────────────────────────

    async def list_solutions(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        sort: str = "created_at",
        order: str = "desc",
        search: str | None = None,
    ) -> dict[str, Any]:
        """List solutions.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            sort: Sort field.
            order: Sort order (``"asc"`` or ``"desc"``).
            search: Only solutions whose name contains this text, ignoring case.

        Returns:
            Paginated list of solutions.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/solutions",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "sort": sort,
                        "order": order,
                        "search": search,
                    }
                ),
            ),
        )

    async def create_solution(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a solution.

        Args:
            body: Solution creation payload.

        Returns:
            The created solution.
        """
        return cast(dict[str, Any], await self.request("POST", "/solutions", json=body))

    async def get_solution(self, solution_id: str) -> dict[str, Any]:
        """Get a solution by ID.

        Args:
            solution_id: Solution identifier.

        Returns:
            Solution details.
        """
        return cast(
            dict[str, Any], await self.request("GET", f"/solutions/{solution_id}")
        )

    async def update_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a solution.

        Args:
            solution_id: Solution identifier.
            body: Fields to update.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "PATCH",
                f"/solutions/{solution_id}",
                json=body,
            ),
        )

    async def delete_solution(self, solution_id: str) -> None:
        """Delete a solution.

        Args:
            solution_id: Solution identifier.
        """
        await self.request("DELETE", f"/solutions/{solution_id}")

    async def link_agents_to_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Link agents to a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to link.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/agents",
                json=body,
            ),
        )

    async def unlink_agents_from_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Unlink agents from a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to unlink.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "DELETE",
                f"/solutions/{solution_id}/agents",
                json=body,
            ),
        )

    async def link_knowledge_bases_to_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Link knowledge bases to a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to link.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/knowledge-bases",
                json=body,
            ),
        )

    async def unlink_knowledge_bases_from_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Unlink knowledge bases from a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to unlink.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "DELETE",
                f"/solutions/{solution_id}/knowledge-bases",
                json=body,
            ),
        )

    async def link_source_connections_to_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Link source connections to a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to link.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/source-connections",
                json=body,
            ),
        )

    async def unlink_source_connections_from_solution(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Unlink source connections from a solution.

        Args:
            solution_id: Solution identifier.
            body: Resource IDs to unlink.

        Returns:
            The updated solution.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "DELETE",
                f"/solutions/{solution_id}/source-connections",
                json=body,
            ),
        )

    async def list_solution_conversations(
        self, solution_id: str
    ) -> list[dict[str, Any]]:
        """List AI assistant conversations for a solution.

        Args:
            solution_id: Solution identifier.

        Returns:
            The conversation turns, as a list on every API version.
        """
        return unwrap_items(
            await self.request(
                "GET",
                f"/solutions/{solution_id}/conversations",
            )
        )

    async def add_solution_conversation_turn(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Add a turn to a solution AI conversation.

        Args:
            solution_id: Solution identifier.
            body: Conversation turn payload.

        Returns:
            The conversation response.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/conversations",
                json=body,
            ),
        )

    async def mark_solution_conversation_turn(
        self, solution_id: str, conversation_id: str, body: dict[str, Any]
    ) -> None:
        """Mark a solution conversation turn as accepted or rejected.

        Args:
            solution_id: Solution identifier.
            conversation_id: Conversation identifier.
            body: Acceptance/rejection payload.
        """
        await self.request(
            "PATCH",
            f"/solutions/{solution_id}/conversations/{conversation_id}",
            json=body,
        )

    async def generate_solution_ai_plan(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate a solution plan.

        Args:
            solution_id: Solution identifier.
            body: Prompt and context.

        Returns:
            Generated plan with proposed actions.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/generate",
                json=body,
            ),
        )

    async def generate_solution_ai_knowledge_base(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate a knowledge base plan for a solution.

        Args:
            solution_id: Solution identifier.
            body: Prompt and context.

        Returns:
            Generated knowledge base plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/knowledge-base",
                json=body,
            ),
        )

    async def generate_solution_ai_source(
        self, solution_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Use the AI assistant to generate a source plan for a solution.

        Args:
            solution_id: Solution identifier.
            body: Prompt and context.

        Returns:
            Generated source plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/source",
                json=body,
            ),
        )

    async def accept_solution_ai_plan(
        self, solution_id: str, conversation_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Accept an AI-generated solution plan.

        Args:
            solution_id: Solution identifier.
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Result of applying the plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/solutions/{solution_id}/ai-assistant/{conversation_id}/accept",
                json=body,
            ),
        )

    async def decline_solution_ai_plan(
        self, solution_id: str, conversation_id: str
    ) -> None:
        """Decline an AI-generated solution plan.

        Args:
            solution_id: Solution identifier.
            conversation_id: Conversation identifier.
        """
        await self.request(
            "POST",
            f"/solutions/{solution_id}/ai-assistant/{conversation_id}/decline",
        )

    # ── Governance AI ─────────────────────────────────────────────────────────

    async def generate_governance_ai_plan(self, body: dict[str, Any]) -> dict[str, Any]:
        """Use the AI assistant to generate a governance plan.

        Args:
            body: Prompt and context for governance policy management.

        Returns:
            Generated governance plan with proposed actions.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/governance/ai-assistant",
                json=body,
            ),
        )

    async def list_governance_ai_conversations(
        self, *, limit: int | None = None
    ) -> list[dict[str, Any]]:
        """List governance AI assistant conversations.

        Args:
            limit: Most conversations to return (the API defaults to 20).

        Returns:
            The governance conversations, as a list on every API version.
        """
        return unwrap_items(
            await self.request(
                "GET",
                "/governance/ai-assistant/conversations",
                params=_strip_none({"limit": limit}),
            )
        )

    async def accept_governance_ai_plan(self, conversation_id: str) -> dict[str, Any]:
        """Accept an AI-generated governance plan.

        Args:
            conversation_id: Conversation identifier.

        Returns:
            Result of applying the governance plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/governance/ai-assistant/{conversation_id}/accept",
            ),
        )

    async def decline_governance_ai_plan(self, conversation_id: str) -> None:
        """Decline an AI-generated governance plan.

        Args:
            conversation_id: Conversation identifier.
        """
        await self.request(
            "POST",
            f"/governance/ai-assistant/{conversation_id}/decline",
        )

    # ── Alerts ────────────────────────────────────────────────────────────────

    async def list_alerts(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        status: str | None = None,
        severity: str | None = None,
        agent_id: str | None = None,
        source_connection_id: str | None = None,
        time_from: str | None = None,
        time_to: str | None = None,
        version_id: str | UUID | None = None,
    ) -> JSONValue:
        """List alerts.

        Args:
            page: Page number (1-indexed).
            limit: Items per page.
            status: Filter by alert status.
            severity: Deprecated and ignored. The API declares no severity filter
                on this endpoint, so it never filtered anything, and sending it
                is a 422 once ``api_version`` is ``2026-07-27`` or later. It is
                accepted and dropped so existing call sites keep working.
            agent_id: Only alerts for this agent.
            source_connection_id: Only alerts for this source.
            time_from: Only alerts at or after this time (ISO 8601).
            time_to: Only alerts at or before this time (ISO 8601).
            version_id: Only alerts about one run that started on this agent
                version (a version ID, not a tag), and consecutive-failure,
                error-rate and run-burst alerts that count only its runs. Some
                of the latter were not emailed and are missing from the
                unfiltered list.

        Returns:
            Paginated list of alerts.
        """
        return await self.request(
            "GET",
            "/alerts",
            params=_strip_none(
                {
                    "page": page,
                    "limit": limit,
                    "status": status,
                    "agent_id": agent_id,
                    "source_connection_id": source_connection_id,
                    "time_from": time_from,
                    "time_to": time_to,
                    "version_id": _id_text(version_id),
                }
            ),
        )

    async def get_alert(self, alert_id: str) -> JSONValue:
        """Get an alert by ID.

        Args:
            alert_id: Alert identifier.

        Returns:
            Alert details.
        """
        return await self.request("GET", f"/alerts/{alert_id}")

    async def change_alert_status(
        self, alert_id: str, body: dict[str, Any]
    ) -> JSONValue:
        """Change the status of an alert.

        Args:
            alert_id: Alert identifier.
            body: New status payload.

        Returns:
            Updated alert.
        """
        return await self.request("POST", f"/alerts/{alert_id}/status", json=body)

    async def add_alert_comment(self, alert_id: str, body: dict[str, Any]) -> JSONValue:
        """Add a comment to an alert.

        Args:
            alert_id: Alert identifier.
            body: Comment payload.

        Returns:
            Comment result.
        """
        return await self.request("POST", f"/alerts/{alert_id}/comments", json=body)

    async def subscribe_to_alert(self, alert_id: str) -> JSONValue:
        """Subscribe to an alert.

        Args:
            alert_id: Alert identifier.

        Returns:
            Subscription result.
        """
        return await self.request("POST", f"/alerts/{alert_id}/subscribe")

    async def unsubscribe_from_alert(self, alert_id: str) -> JSONValue:
        """Unsubscribe from an alert.

        Args:
            alert_id: Alert identifier.

        Returns:
            Unsubscription result.
        """
        return await self.request("POST", f"/alerts/{alert_id}/unsubscribe")

    # ── Alert Configs ─────────────────────────────────────────────────────────

    async def list_alert_configs(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        agent_id: str | None = None,
        source_connection_id: str | None = None,
        scope: str | None = None,
    ) -> JSONValue:
        """List alert configurations.

        Args:
            page: Page number (1-indexed). **Ignored** unless the client opts in
                with ``api_version="2026-07-27"`` or later — by default the
                response is unpaginated and always contains every configuration.
            limit: Items per page. Ignored by default, as above.
            agent_id: Only configurations for this agent.
            source_connection_id: Only configurations for this source.
            scope: ``"source"`` lists the account-level source alert
                configurations.

        Returns:
            The configurations under ``configs`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``. It is then
            one page rather than every configuration.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/alerts/configs",
                params=_strip_none(
                    {
                        "page": page,
                        "limit": limit,
                        "agent_id": agent_id,
                        "source_connection_id": source_connection_id,
                        "scope": scope,
                    }
                ),
            ),
            "configs",
            ("total",),
        )

    async def create_alert_config(self, body: dict[str, Any]) -> JSONValue:
        """Create an alert configuration.

        Args:
            body: Alert config creation payload.

        Returns:
            The created alert configuration.
        """
        return await self.request("POST", "/alerts/configs", json=body)

    async def get_alert_config(self, config_id: str) -> JSONValue:
        """Get an alert configuration by ID.

        Args:
            config_id: Alert config identifier.

        Returns:
            Alert configuration details.
        """
        return await self.request("GET", f"/alerts/configs/{config_id}")

    async def update_alert_config(
        self, config_id: str, body: dict[str, Any]
    ) -> JSONValue:
        """Update an alert configuration.

        Args:
            config_id: Alert config identifier.
            body: Fields to update.

        Returns:
            The updated alert configuration.
        """
        return await self.request("PATCH", f"/alerts/configs/{config_id}", json=body)

    async def delete_alert_config(self, config_id: str) -> None:
        """Delete an alert configuration.

        Args:
            config_id: Alert config identifier.
        """
        await self.request("DELETE", f"/alerts/configs/{config_id}")

    # ── Alert Preferences ─────────────────────────────────────────────────────

    async def list_organization_alert_preferences(
        self,
        *,
        organization_id: str | None = None,
        include_defaults: bool | None = None,
    ) -> dict[str, Any]:
        """List organization alert preferences.

        Args:
            organization_id: Only preferences for this organization.
            include_defaults: Also return the effective subscribed state for
                every alert type, not only explicit overrides.

        Returns:
            The preferences under ``preferences`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/alerts/organization-preferences/list",
                params=_strip_none(
                    {
                        "organization_id": organization_id,
                        "include_defaults": include_defaults,
                    }
                ),
            ),
            "preferences",
            ("total",),
        )

    async def update_organization_alert_preference(
        self, organization_id: str, alert_type: str, body: dict[str, Any]
    ) -> JSONValue:
        """Update an organization alert preference.

        Args:
            organization_id: Organization identifier.
            alert_type: Alert type to configure.
            body: Preference update payload.

        Returns:
            Updated preference.
        """
        return await self.request(
            "PATCH",
            f"/alerts/organization-preferences/{organization_id}/{alert_type}",
            json=body,
        )

    # ── Model Alerts ──────────────────────────────────────────────────────────

    async def list_model_alerts(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        agent_id: str | None = None,
        unread_only: bool | None = None,
    ) -> JSONValue:
        """List model alerts.

        Args:
            page: Page number (1-indexed). Translated to the ``offset`` the
                endpoint actually declares; it does not accept ``page``, so
                every page but the first previously returned page 1.
            limit: Items per page.
            agent_id: Only alerts for this agent.
            unread_only: Only unread alerts.

        Returns:
            The alerts under ``alerts`` with ``total``, on every API version. Once
            the client opts in with ``api_version="2026-07-27"`` or later the
            response also carries ``data`` and ``pagination``.
        """
        # `offset` is declared `minimum: 0`, so a defensive caller passing page=0
        # would turn a previously-ignored parameter into a hard 422.
        offset = max(page - 1, 0) * limit
        return _keyed_list(
            await self.request(
                "GET",
                "/models/alerts",
                params=_strip_none(
                    {
                        "offset": offset,
                        "limit": limit,
                        "agent_id": agent_id,
                        "unread_only": unread_only,
                    }
                ),
            ),
            "alerts",
            ("total",),
        )

    async def mark_all_model_alerts_read(self) -> None:
        """Mark all model alerts as read for the current account."""
        await self.request("POST", "/models/alerts/mark-all-read")

    async def get_unread_model_alert_count(self) -> JSONValue:
        """Get the count of unread model alerts.

        Returns:
            Unread alert count.
        """
        return await self.request("GET", "/models/alerts/unread-count")

    async def mark_model_alert_read(self, alert_id: str) -> None:
        """Mark a model alert as read.

        Args:
            alert_id: Alert identifier.
        """
        await self.request("PATCH", f"/models/alerts/{alert_id}/read")

    # ── Models ────────────────────────────────────────────────────────────────

    async def get_model_recommendations(
        self,
        model_id: str,
        *,
        require_tool_use: bool | None = None,
        require_structured_output: bool | None = None,
        require_thinking: bool | None = None,
        min_context_tokens: int | None = None,
        min_output_tokens: int | None = None,
    ) -> JSONValue:
        """Get recommendations for a model.

        Args:
            model_id: Model identifier.
            require_tool_use: Only recommend models that support tool use.
            require_structured_output: Only recommend models that support
                structured output.
            require_thinking: Only recommend models that support thinking.
            min_context_tokens: Smallest context window to accept, in tokens.
            min_output_tokens: Smallest output token limit to accept.

        Returns:
            Model recommendations.
        """
        return await self.request(
            "GET",
            f"/models/{model_id}/recommendations",
            params=_strip_none(
                {
                    "require_tool_use": require_tool_use,
                    "require_structured_output": require_structured_output,
                    "require_thinking": require_thinking,
                    "min_context_tokens": min_context_tokens,
                    "min_output_tokens": min_output_tokens,
                }
            ),
        )

    async def list_models(
        self,
        *,
        provider: str | None = None,
        supports_tool_use: bool | None = None,
        supports_thinking: bool | None = None,
        supports_input_media: str | None = None,
        supports_output_media: str | None = None,
    ) -> JSONValue:
        """List all enabled LLM models grouped by provider.

        Args:
            provider: Filter by provider name.
            supports_tool_use: Filter to models that support tool use.
            supports_thinking: Filter to models that support extended thinking.
            supports_input_media: Filter to models that accept this input: a
                kind (``image``, ``audio``, ``video``, ``pdf``) or a full MIME type.
            supports_output_media: Filter to models that produce this output: a
                kind (``image``, ``audio``, ``video``) or a full MIME type.

        Returns:
            The provider groups with their models, as a list on every API version.
        """
        return cast(
            JSONValue,
            unwrap_items(
                await self.request(
                    "GET",
                    "/models",
                    params=_strip_none(
                        {
                            "provider": provider,
                            "supports_tool_use": supports_tool_use,
                            "supports_thinking": supports_thinking,
                            "supports_input_media": supports_input_media,
                            "supports_output_media": supports_output_media,
                        }
                    ),
                )
            ),
        )

    async def get_model(self, model_id: str) -> JSONValue:
        """Get full details for a specific model.

        Args:
            model_id: Model identifier.

        Returns:
            Model details including capabilities, pricing, and lifecycle status.
        """
        return await self.request("GET", f"/models/{model_id}/details")

    async def get_generation_tiers(self) -> dict[str, Any]:
        """List the media-generation quality tiers and what each resolves to.

        Returns:
            Each ``(modality, tier)`` mapped to its generator, credits, and price
            label, under ``tiers`` on every API version. Once the client opts in
            with ``api_version="2026-07-27"`` or later the response also carries
            ``data`` and ``pagination``.
        """
        return _keyed_list(
            await self.request("GET", "/models/generation-tiers"), "tiers"
        )

    async def list_embedding_models(
        self, *, supports_input_media: str | None = None
    ) -> dict[str, Any]:
        """List the embedding models a source can index with, and their pricing.

        Args:
            supports_input_media: Keep only embedders that can index this input
                modality.

        Returns:
            The embedders under ``models`` on every API version, with the defaults
            and pricing beside them. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/models/embedders",
                params=_strip_none({"supports_input_media": supports_input_media}),
            ),
            "models",
        )

    async def list_reranker_models(self) -> dict[str, Any]:
        """List the reranker models a knowledge base can use, and their pricing.

        Returns:
            The rerankers under ``models`` on every API version, with the default
            and pricing beside them. Once the client opts in with
            ``api_version="2026-07-27"`` or later the response also carries ``data``
            and ``pagination``.
        """
        return _keyed_list(await self.request("GET", "/models/rerankers"), "models")

    # ── Model Playground Experiments ──────────────────────────────────────────

    async def list_experiments(
        self,
        *,
        days: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> JSONValue:
        """List model playground experiments.

        Args:
            days: Look-back window in days (1-730, default 30).
            start_date: Start date filter (YYYY-MM-DD).
            end_date: End date filter (YYYY-MM-DD).
            limit: Maximum number of results.
            offset: Pagination offset.

        Returns:
            The experiments under ``experiments`` with ``total``, on every API
            version. Once the client opts in with ``api_version="2026-07-27"`` or
            later the response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(
            await self.request(
                "GET",
                "/models/playground/experiments",
                params=_strip_none(
                    {
                        "days": days,
                        "start_date": start_date,
                        "end_date": end_date,
                        "limit": limit,
                        "offset": offset,
                    }
                ),
            ),
            "experiments",
            ("total",),
        )

    async def create_experiment(self, body: dict[str, Any]) -> JSONValue:
        """Create a model playground experiment.

        Args:
            body: Experiment configuration including prompt, model_ids, etc.

        Returns:
            Created experiment details.

        Raises:
            SeclaiAPIStatusError: With status 429 and error code
                ``experiment_limit_reached`` when 10 experiments (3 on a
                trial) are already pending or running across the account and the
                organizations it pays for, or with another non-success status
                code.
        """
        return await self.request("POST", "/models/playground/experiments", json=body)

    async def get_experiment(self, experiment_id: str) -> JSONValue:
        """Get a model playground experiment by ID.

        Args:
            experiment_id: Experiment identifier.

        Returns:
            Experiment details.
        """
        return await self.request(
            "GET", f"/models/playground/experiments/{experiment_id}"
        )

    async def cancel_experiment(self, experiment_id: str) -> JSONValue:
        """Cancel a running model playground experiment.

        Args:
            experiment_id: Experiment identifier.

        Returns:
            Cancellation confirmation.
        """
        return await self.request(
            "POST", f"/models/playground/experiments/{experiment_id}/cancel"
        )

    async def delete_experiment(self, experiment_id: str) -> None:
        """Soft-delete a model playground experiment.

        Removes the experiment from list/detail views while preserving audit
        history.

        Args:
            experiment_id: Experiment identifier.
        """
        await self.request("DELETE", f"/models/playground/experiments/{experiment_id}")

    # ── Cloud Drives ──────────────────────────────────────────────────────────

    async def list_cloud_drive_providers(self) -> list[dict[str, Any]]:
        """List the cloud-drive providers available to the account.

        Returns:
            The providers, read from either response shape.
        """
        return unwrap_items(await self.request("GET", "/cloud-drives/providers"))

    async def list_cloud_drives(self) -> list[dict[str, Any]]:
        """List the account's cloud-drive connections.

        Returns:
            The connections, read from either response shape.
        """
        return unwrap_items(await self.request("GET", "/cloud-drives"))

    async def get_cloud_drive(self, connection_id: str) -> dict[str, Any]:
        """Get a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.

        Returns:
            The connection.
        """
        return cast(
            dict[str, Any],
            await self.request("GET", f"/cloud-drives/{connection_id}"),
        )

    async def update_cloud_drive(
        self, connection_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.
            body: Fields to change — ``name`` and/or ``folder_path``.

        Returns:
            The updated connection.
        """
        return cast(
            dict[str, Any],
            await self.request("PATCH", f"/cloud-drives/{connection_id}", json=body),
        )

    async def disconnect_cloud_drive(self, connection_id: str) -> dict[str, Any]:
        """Disconnect a cloud-drive connection, keeping the connection itself.

        Args:
            connection_id: Cloud-drive connection identifier.

        Returns:
            The connection in its disconnected state.
        """
        return cast(
            dict[str, Any],
            await self.request("POST", f"/cloud-drives/{connection_id}/disconnect"),
        )

    async def delete_cloud_drive(self, connection_id: str) -> None:
        """Delete a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.
        """
        await self.request("DELETE", f"/cloud-drives/{connection_id}")

    async def get_agents_using_cloud_drive(
        self, connection_id: str
    ) -> list[dict[str, Any]]:
        """List the agents that use a cloud-drive connection.

        Args:
            connection_id: Cloud-drive connection identifier.

        Returns:
            The agents, read from either response shape.
        """
        return unwrap_items(
            await self.request("GET", f"/cloud-drives/{connection_id}/agents")
        )

    async def list_cloud_drive_rejections(
        self, connection_id: str, *, limit: int | None = None
    ) -> list[dict[str, Any]]:
        """List the files a cloud-drive connection skipped, newest first.

        A skipped file fires no trigger, so this is where to look when an agent
        did not run for a file.

        Args:
            connection_id: Cloud-drive connection identifier.
            limit: Maximum number of rejections (1-200, default 50).

        Returns:
            The rejections with their reasons, read from either response shape.
        """
        return unwrap_items(
            await self.request(
                "GET",
                f"/cloud-drives/{connection_id}/rejections",
                params=_strip_none({"limit": limit}),
            )
        )

    # ── Search ────────────────────────────────────────────────────────────────

    async def search(
        self,
        *,
        query: str,
        limit: int = 10,
        entity_type: str | None = None,
    ) -> JSONValue:
        """Search across the Seclai platform.

        Args:
            query: Search query string.
            limit: Maximum results to return.
            entity_type: Optional entity type filter.

        Returns:
            Search results.
        """
        return await self.request(
            "GET",
            "/search",
            params=_strip_none(
                {"q": query, "limit": limit, "entity_type": entity_type}
            ),
        )

    # ── Email Domains ─────────────────────────────────────────────────────────────

    async def list_email_domains(self) -> dict[str, Any]:
        """List the account's agent-email domains and plan capabilities.

        Returns:
            The domains under ``domains`` with verification status and required DNS
            records, and the plan capabilities beside them, on every API version.
            Once the client opts in with ``api_version="2026-07-27"`` or later the
            response also carries ``data`` and ``pagination``.
        """
        return _keyed_list(await self.request("GET", "/email-domains"), "domains")

    async def add_email_domain(self, body: dict[str, Any]) -> dict[str, Any]:
        """Add and provision a vanity or custom agent-email domain.

        Args:
            body: ``kind`` (``vanity``/``custom``) and ``value``; optional
                ``delegated`` (default false) to let Seclai manage the zone.

        Returns:
            The new domain, including the DNS records to publish.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", "/email-domains", json=body),
        )

    async def remove_email_domain(self, domain_id: str) -> dict[str, Any]:
        """Remove a domain and tear down its SES identity and DNS.

        Args:
            domain_id: Domain identifier.

        Returns:
            ``removed``, plus a ``cleanup_note`` when the domain was Seclai-managed.

        """
        return cast(
            dict[str, Any],
            await self.request("DELETE", f"/email-domains/{domain_id}"),
        )

    async def verify_email_domain(self, domain_id: str) -> dict[str, Any]:
        """Re-poll SES and DNS for this domain now ('Check now').

        Args:
            domain_id: Domain identifier.

        Returns:
            The updated status and DNS-record check results.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", f"/email-domains/{domain_id}/verify"),
        )

    async def set_primary_email_domain(self, domain_id: str) -> dict[str, Any]:
        """Promote a verified domain to the account's primary domain.

        Args:
            domain_id: Domain identifier; must already be verified.

        Returns:
            The updated domain.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", f"/email-domains/{domain_id}/primary"),
        )

    async def use_shared_email_domain(self) -> None:
        """Revert to the shared ``agent.seclai.com`` sending/inbound domain."""
        await self.request("POST", "/email-domains/use-shared-domain")

    async def send_email_domain_test_email(self, domain_id: str) -> dict[str, Any]:
        """Send a test message from a verified domain to the account owner.

        Args:
            domain_id: Domain identifier.

        Returns:
            Whether the message was sent.

        """
        return cast(
            dict[str, Any],
            await self.request("POST", f"/email-domains/{domain_id}/test-email"),
        )

    async def get_dmarc_summary(
        self,
        domain_id: str,
        *,
        days: int | None = None,
        top_sources: int | None = None,
    ) -> dict[str, Any]:
        """Get the DMARC aggregate-report summary for a domain.

        Args:
            domain_id: Domain identifier.
            days: Window length in days (default 30).
            top_sources: Number of top failing sources to return (default 10).

        Returns:
            Pass rate, disposition breakdown, and top failing source IPs.

        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                f"/email-domains/{domain_id}/dmarc",
                params=_strip_none({"days": days, "top_sources": top_sources}),
            ),
        )

    async def search_docs(
        self,
        query: str,
        *,
        mode: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Search the Seclai documentation by content.

        Args:
            query: Search query (1-200 chars).
            mode: ``keyword`` (default; titles and summaries) or ``semantic`` (body).
            limit: Maximum results (1-20, default 8).

        Returns:
            Matching pages, each with a ``doc_slug`` and optional section ``anchor``.

        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/docs-search",
                params=_strip_none({"q": query, "mode": mode, "limit": limit}),
            ),
        )

    # ── Top-level AI Assistant ─────────────────────────────────────────────────

    async def submit_ai_feedback(self, body: dict[str, Any]) -> dict[str, Any]:
        """Submit feedback to the AI assistant.

        Args:
            body: Feedback payload.

        Returns:
            Feedback response.
        """
        return cast(
            dict[str, Any],
            await self.request("POST", "/ai-assistant/feedback", json=body),
        )

    async def ai_assistant_knowledge_base(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a knowledge base plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/ai-assistant/knowledge-base",
                json=body,
            ),
        )

    async def ai_assistant_source(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a source plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/ai-assistant/source",
                json=body,
            ),
        )

    async def ai_assistant_solution(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a solution plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/ai-assistant/solution",
                json=body,
            ),
        )

    async def ai_assistant_memory_bank(self, body: dict[str, Any]) -> dict[str, Any]:
        """Generate a memory bank plan via the top-level AI assistant.

        Args:
            body: Prompt and context.

        Returns:
            Generated plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                "/ai-assistant/memory-bank",
                json=body,
            ),
        )

    async def get_ai_assistant_memory_bank_history(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> dict[str, Any]:
        """Get the last AI assistant memory bank conversation.

        Args:
            limit: Most turns to return (the API defaults to 5).
            offset: Number of most recent turns to skip.

        Returns:
            Last conversation.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "GET",
                "/ai-assistant/memory-bank/last-conversation",
                params=_strip_none({"limit": limit, "offset": offset}),
            ),
        )

    async def accept_ai_assistant_plan(
        self, conversation_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Accept a top-level AI assistant plan.

        Args:
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Result of applying the plan.
        """
        return cast(
            dict[str, Any],
            await self.request(
                "POST",
                f"/ai-assistant/{conversation_id}/accept",
                json=body,
            ),
        )

    async def decline_ai_assistant_plan(self, conversation_id: str) -> None:
        """Decline a top-level AI assistant plan.

        Args:
            conversation_id: Conversation identifier.
        """
        await self.request("POST", f"/ai-assistant/{conversation_id}/decline")

    async def accept_ai_memory_bank_suggestion(
        self, conversation_id: str, body: dict[str, Any]
    ) -> JSONValue:
        """Accept a top-level AI memory bank suggestion.

        Args:
            conversation_id: Conversation identifier.
            body: Acceptance payload.

        Returns:
            Acceptance result.
        """
        return await self.request(
            "PATCH",
            f"/ai-assistant/memory-bank/{conversation_id}",
            json=body,
        )

    # ── Pagination helper ─────────────────────────────────────────────────────

    async def paginate(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        limit: int = 50,
        items_key: str = "data",
        param_style: Literal["page", "offset"] = "page",
    ) -> AsyncGenerator[dict[str, Any]]:
        """Auto-paginate a list endpoint, yielding items lazily.

        Fetches pages sequentially; use ``async for item in client.paginate(...):``
        to iterate.

        The walk ends after a page that is a bare array, that is short or
        empty, that reports ``pagination.has_next`` false, or that reaches the
        ``total`` the body reports. A page holding more than ``limit`` items
        also ends it — the endpoint ignored ``limit`` and returned everything —
        unless the body itself says more exist.

        A page identical to the one before it is never yielded: the endpoint
        did not advance for the cursor it was sent. If that page reports more
        items (``has_next`` true, or a ``total`` above the number yielded) the
        walk raises `SeclaiError` rather than return a short result; if it
        reports no paging information the walk ends quietly. Two consecutive
        pages that are legitimately identical cannot be told apart from that,
        and are treated the same way.

        Args:
            method: HTTP method (typically ``"GET"``).
            path: API path.
            params: Extra query parameters (the cursor and ``limit`` are managed
                automatically).
            limit: Items per page, a positive integer.
            items_key: Per-resource key the items sit under when the response
                is not the ``data`` envelope, which is always read first.
            param_style: ``"page"`` (default) sends a 1-indexed ``page``;
                ``"offset"`` sends a 0-based ``offset``. A few endpoints —
                ``/models/alerts`` among them — declare only ``offset``. They
                ignore ``page`` by default, which the walk reports as an error
                on the second page, and reject it with a 422 once the client
                opts in with ``api_version="2026-07-27"`` or later.

        Yields:
            Individual items from each page.

        Raises:
            ValueError: If ``param_style`` is neither ``"page"`` nor ``"offset"``,
                or ``limit`` is not a positive integer.
            SeclaiError: If a page is neither a list nor an object carrying
                ``data`` or ``items_key``, or if the endpoint returns the same
                page twice while reporting more items.
        """
        walk = _PageWalk(limit=limit, param_style=param_style)
        base_params = dict(params) if params else {}
        while not walk.finished:
            base_params.update(walk._next_params())
            result = await self.request(method, path, params=base_params)
            items = walk._accept(result, items_key)
            if items is None:
                break
            for item in items:
                yield item

    # ── High-level Abstractions ───────────────────────────────────────────────

    async def run_agent_and_poll(
        self,
        agent_id: str,
        body: AgentRunRequest,
        *,
        poll_interval: float = 2.0,
        include_step_outputs: bool = False,
        return_on_result: bool = False,
    ) -> AgentRunResponse:
        """Run an agent and poll until it reaches a terminal status.

        Starts the agent run and then repeatedly polls ``get_agent_run`` until
        the status is ``"completed"``, ``"failed"`` or ``"cancelled"``, or, with
        ``return_on_result``, until the run has reported its result.

        Args:
            agent_id: Agent identifier.
            body: Agent run request payload.
            poll_interval: Seconds between poll attempts (default 2.0).
            include_step_outputs: Include per-step outputs when polling. When
                the ``run_agent`` response would already end the poll, the
                run is fetched once more with them, since that response
                carries no step outputs.
            return_on_result: Return as soon as a snapshot has
                ``result_reported_at`` set: its ``output`` is the answer, and
                for an agent whose ``report_success`` is ``on_result`` that can
                be before later steps finish. The run's ``status`` may then
                still be ``"processing"``, and the run can still fail after
                its result. A terminal status is returned at once either way.

        Returns:
            The final agent run (completed, failed or cancelled), or with
            ``return_on_result`` the first snapshot that reported its result.

        Raises:
            SeclaiAPIValidationError: If the API returns a validation error.
            SeclaiAPIStatusError: If the API returns a non-success status code.
        """
        import asyncio

        run = await self.run_agent(agent_id, body)
        if include_step_outputs and (
            run.status in _TERMINAL_RUN_STATUSES
            or (return_on_result and run.result_reported_at)
        ):
            # The run_agent response carries no step outputs, so it must not
            # end the poll: fetch the run with them and check that instead.
            run = await self.get_agent_run(run.run_id, include_step_outputs=True)
        while run.status not in _TERMINAL_RUN_STATUSES and not (
            return_on_result and run.result_reported_at
        ):
            await asyncio.sleep(poll_interval)
            run = await self.get_agent_run(
                run.run_id, include_step_outputs=include_step_outputs
            )
        return run

    async def run_streaming_agent(
        self,
        agent_id: str,
        body: AgentRunStreamRequest,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> AsyncGenerator[tuple[str, dict[str, Any]]]:
        """Run an agent via SSE streaming and yield events as they arrive.

        Use ``async for event_type, data in client.run_streaming_agent(...)`` to
        process events lazily without buffering the entire stream. Event types
        include ``"init"`` (the first run
        snapshot), ``"result"`` (the snapshot once the run has reported its
        result: ``result_reported_at`` is set and ``output`` is the answer; it
        can arrive while later steps still run) and ``"done"`` (the terminal
        snapshot). Callers who only need the answer can stop at ``"result"``;
        ``"done"`` says whether the whole run succeeded, which can still fail
        after its result.

        Args:
            agent_id: Agent identifier.
            body: Streaming agent run request payload.
            timeout: Time (seconds) to wait on the stream, checked when a
                chunk arrives. An event that has begun arriving, including one
                in the first chunk after the timeout, is read on, at most until
                the first chunk that arrives more than one more ``timeout`` past
                the deadline, which is the last one read. Each read can wait up
                to ``timeout``. Time you spend handling a yielded event does
                not count. Defaults to the ``timeout`` passed to the
                constructor, else 30 seconds (also with an ``http_client``).
            headers: Optional extra headers.

        Yields:
            ``(event_type, parsed_data)`` tuples for each SSE event. A plain
            JSON reply is yielded as one ``"done"`` event carrying the run. An
            event read before the connection is cut is yielded before the
            error is raised: the ``httpx`` error, or :class:`SeclaiError` on a
            timeout. The iteration ends after a ``done`` whose data decoded.

        Raises:
            SeclaiAPIStatusError: If the API returns a non-success status code.
            SeclaiStreamingError: If an ``error`` event is received; its
                message is the server's error text.
            SeclaiError: If the stream times out.
        """
        path = f"/agents/{agent_id}/runs/stream"
        merged_headers = await _merge_request_headers_async(
            options=self._options,
            client_headers=self._client.headers,
            request_headers=headers,
        )
        _setdefault_header(merged_headers, "accept", "text/event-stream")
        timeout_seconds = self._options.timeout if timeout is None else timeout
        timed_out = (
            f"Timed out after {timeout_seconds}s waiting for streaming agent run."
        )
        deadline = _stream_deadline(timeout_seconds)

        try:
            async with self._client.stream(
                "POST",
                path,
                json=body,
                headers=merged_headers,
                timeout=timeout_seconds,
            ) as response:
                # Lazy body inside `stream()`; read it so a 422's field-level
                # detail survives into SeclaiAPIValidationError.
                await _araise_for_unread_status(response)
                events = _aiter_stream_events(response, deadline, timeout_seconds)
                try:
                    async for name, data, raw in events:
                        if name == "error":
                            raise SeclaiStreamingError(
                                _stream_error_text(data, raw),
                                run_id=_event_run_id(data),
                            )
                        yield (name, data)
                        if name == "done" and data != {"raw": raw}:
                            # The server closes the stream after `done`. A
                            # `done` whose data did not decode (cut short, or
                            # not JSON) keeps reading, so an error still raises.
                            return
                except _StreamDeadline:
                    raise SeclaiError(timed_out) from None
                finally:
                    await events.aclose()
        except httpx.TimeoutException as e:
            raise SeclaiError(timed_out) from e
