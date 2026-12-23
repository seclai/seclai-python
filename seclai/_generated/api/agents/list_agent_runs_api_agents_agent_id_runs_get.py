from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.agent_run_list_response import AgentRunListResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.pending_processing_completed_failed_status import (
    PendingProcessingCompletedFailedStatus,
)
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    agent_id: str,
    *,
    page: int | Unset = 1,
    limit: int | Unset = 50,
    status: None | PendingProcessingCompletedFailedStatus | Unset = UNSET,
    version_id: None | Unset | UUID = UNSET,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(x_account_id, Unset):
        headers["X-Account-Id"] = x_account_id

    if not isinstance(seclai_version, Unset):
        headers["Seclai-Version"] = seclai_version

    params: dict[str, Any] = {}

    params["page"] = page

    params["limit"] = limit

    json_status: None | str | Unset
    if isinstance(status, Unset):
        json_status = UNSET
    elif isinstance(status, PendingProcessingCompletedFailedStatus):
        json_status = status.value
    else:
        json_status = status
    params["status"] = json_status

    json_version_id: None | str | Unset
    if isinstance(version_id, Unset):
        json_version_id = UNSET
    elif isinstance(version_id, UUID):
        json_version_id = str(version_id)
    else:
        json_version_id = version_id
    params["version_id"] = json_version_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/agents/{agent_id}/runs".format(
            agent_id=quote(str(agent_id), safe=""),
        ),
        "params": params,
    }

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AgentRunListResponse | HTTPValidationError | ServiceUnavailableError | None:
    if response.status_code == 200:
        response_200 = AgentRunListResponse.from_dict(response.json())

        return response_200

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if response.status_code == 503:
        response_503 = ServiceUnavailableError.from_dict(response.json())

        return response_503

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AgentRunListResponse | HTTPValidationError | ServiceUnavailableError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    agent_id: str,
    *,
    client: AuthenticatedClient | Client,
    page: int | Unset = 1,
    limit: int | Unset = 50,
    status: None | PendingProcessingCompletedFailedStatus | Unset = UNSET,
    version_id: None | Unset | UUID = UNSET,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[AgentRunListResponse | HTTPValidationError | ServiceUnavailableError]:
    """List agent runs

     List runs for a specific agent (most recent first), with pagination.

    Typical use cases:
    - Build a traces UI for an agent.
    - Debug recent executions and inspect terminal statuses.

    Notes:
    - This endpoint returns a summary list. Fetch full details with `GET /agents/runs/{run_id}`.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only list runs for agents in your
    account.

    Args:
        agent_id (str):
        page (int | Unset): Page number Default: 1.
        limit (int | Unset): Items per page Default: 50.
        status (None | PendingProcessingCompletedFailedStatus | Unset): Filter runs by status
        version_id (None | Unset | UUID): Only runs that started on this version of the agent
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentRunListResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        agent_id=agent_id,
        page=page,
        limit=limit,
        status=status,
        version_id=version_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    agent_id: str,
    *,
    client: AuthenticatedClient | Client,
    page: int | Unset = 1,
    limit: int | Unset = 50,
    status: None | PendingProcessingCompletedFailedStatus | Unset = UNSET,
    version_id: None | Unset | UUID = UNSET,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentRunListResponse | HTTPValidationError | ServiceUnavailableError | None:
    """List agent runs

     List runs for a specific agent (most recent first), with pagination.

    Typical use cases:
    - Build a traces UI for an agent.
    - Debug recent executions and inspect terminal statuses.

    Notes:
    - This endpoint returns a summary list. Fetch full details with `GET /agents/runs/{run_id}`.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only list runs for agents in your
    account.

    Args:
        agent_id (str):
        page (int | Unset): Page number Default: 1.
        limit (int | Unset): Items per page Default: 50.
        status (None | PendingProcessingCompletedFailedStatus | Unset): Filter runs by status
        version_id (None | Unset | UUID): Only runs that started on this version of the agent
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentRunListResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        agent_id=agent_id,
        client=client,
        page=page,
        limit=limit,
        status=status,
        version_id=version_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    agent_id: str,
    *,
    client: AuthenticatedClient | Client,
    page: int | Unset = 1,
    limit: int | Unset = 50,
    status: None | PendingProcessingCompletedFailedStatus | Unset = UNSET,
    version_id: None | Unset | UUID = UNSET,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[AgentRunListResponse | HTTPValidationError | ServiceUnavailableError]:
    """List agent runs

     List runs for a specific agent (most recent first), with pagination.

    Typical use cases:
    - Build a traces UI for an agent.
    - Debug recent executions and inspect terminal statuses.

    Notes:
    - This endpoint returns a summary list. Fetch full details with `GET /agents/runs/{run_id}`.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only list runs for agents in your
    account.

    Args:
        agent_id (str):
        page (int | Unset): Page number Default: 1.
        limit (int | Unset): Items per page Default: 50.
        status (None | PendingProcessingCompletedFailedStatus | Unset): Filter runs by status
        version_id (None | Unset | UUID): Only runs that started on this version of the agent
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentRunListResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        agent_id=agent_id,
        page=page,
        limit=limit,
        status=status,
        version_id=version_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    agent_id: str,
    *,
    client: AuthenticatedClient | Client,
    page: int | Unset = 1,
    limit: int | Unset = 50,
    status: None | PendingProcessingCompletedFailedStatus | Unset = UNSET,
    version_id: None | Unset | UUID = UNSET,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentRunListResponse | HTTPValidationError | ServiceUnavailableError | None:
    """List agent runs

     List runs for a specific agent (most recent first), with pagination.

    Typical use cases:
    - Build a traces UI for an agent.
    - Debug recent executions and inspect terminal statuses.

    Notes:
    - This endpoint returns a summary list. Fetch full details with `GET /agents/runs/{run_id}`.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only list runs for agents in your
    account.

    Args:
        agent_id (str):
        page (int | Unset): Page number Default: 1.
        limit (int | Unset): Items per page Default: 50.
        status (None | PendingProcessingCompletedFailedStatus | Unset): Filter runs by status
        version_id (None | Unset | UUID): Only runs that started on this version of the agent
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentRunListResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            agent_id=agent_id,
            client=client,
            page=page,
            limit=limit,
            status=status,
            version_id=version_id,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
