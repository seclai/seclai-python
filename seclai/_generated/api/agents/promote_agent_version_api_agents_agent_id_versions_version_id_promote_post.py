from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.agent_version_promote_response import AgentVersionPromoteResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    agent_id: UUID,
    version_id: UUID,
    *,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(x_account_id, Unset):
        headers["X-Account-Id"] = x_account_id

    if not isinstance(seclai_version, Unset):
        headers["Seclai-Version"] = seclai_version

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/agents/{agent_id}/versions/{version_id}/promote".format(
            agent_id=quote(str(agent_id), safe=""),
            version_id=quote(str(version_id), safe=""),
        ),
    }

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError | None:
    if response.status_code == 200:
        response_200 = AgentVersionPromoteResponse.from_dict(response.json())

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
) -> Response[
    AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError
]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    agent_id: UUID,
    version_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[
    AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError
]:
    """Promote an agent version to live

     Makes the version live: every run that names no version runs it, from schedules, email, Slack,
    content and drive events, `call_agent`, the API, MCP and the UI. Runs already in flight keep their
    version. The promote is never refused for what the version references; `warnings` lists what it
    leaves uncovered or broken. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        version_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        agent_id=agent_id,
        version_id=version_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    agent_id: UUID,
    version_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Promote an agent version to live

     Makes the version live: every run that names no version runs it, from schedules, email, Slack,
    content and drive events, `call_agent`, the API, MCP and the UI. Runs already in flight keep their
    version. The promote is never refused for what the version references; `warnings` lists what it
    leaves uncovered or broken. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        version_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        agent_id=agent_id,
        version_id=version_id,
        client=client,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    agent_id: UUID,
    version_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[
    AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError
]:
    """Promote an agent version to live

     Makes the version live: every run that names no version runs it, from schedules, email, Slack,
    content and drive events, `call_agent`, the API, MCP and the UI. Runs already in flight keep their
    version. The promote is never refused for what the version references; `warnings` lists what it
    leaves uncovered or broken. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        version_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        agent_id=agent_id,
        version_id=version_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    agent_id: UUID,
    version_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Promote an agent version to live

     Makes the version live: every run that names no version runs it, from schedules, email, Slack,
    content and drive events, `call_agent`, the API, MCP and the UI. Runs already in flight keep their
    version. The promote is never refused for what the version references; `warnings` lists what it
    leaves uncovered or broken. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        version_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentVersionPromoteResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            agent_id=agent_id,
            version_id=version_id,
            client=client,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
