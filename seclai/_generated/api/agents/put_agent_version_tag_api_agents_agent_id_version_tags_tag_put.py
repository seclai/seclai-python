from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.agent_version_tag_request import AgentVersionTagRequest
from ...models.agent_version_tag_response import AgentVersionTagResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    agent_id: UUID,
    tag: str,
    *,
    body: AgentVersionTagRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    if not isinstance(x_account_id, Unset):
        headers["X-Account-Id"] = x_account_id

    if not isinstance(seclai_version, Unset):
        headers["Seclai-Version"] = seclai_version

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/agents/{agent_id}/version-tags/{tag}".format(
            agent_id=quote(str(agent_id), safe=""),
            tag=quote(str(tag), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError | None:
    if response.status_code == 200:
        response_200 = AgentVersionTagResponse.from_dict(response.json())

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
) -> Response[AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    agent_id: UUID,
    tag: str,
    *,
    client: AuthenticatedClient | Client,
    body: AgentVersionTagRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError]:
    """Put a version tag on an agent version

     Puts the tag on the version, moving it there if it is on another version of this agent. Callers that
    run by the tag (`version_id` on a run, or a `call_agent` step's `agent_version`) then run this
    version; runs already in flight keep theirs. Live does not move. Tag names are 1-64 lowercase
    letters, digits, `.`, `_` and `-`; `live`, `latest` and version IDs are refused. Never refused for
    what the version references: `warnings` lists it. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        tag (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (AgentVersionTagRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        agent_id=agent_id,
        tag=tag,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    agent_id: UUID,
    tag: str,
    *,
    client: AuthenticatedClient | Client,
    body: AgentVersionTagRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Put a version tag on an agent version

     Puts the tag on the version, moving it there if it is on another version of this agent. Callers that
    run by the tag (`version_id` on a run, or a `call_agent` step's `agent_version`) then run this
    version; runs already in flight keep theirs. Live does not move. Tag names are 1-64 lowercase
    letters, digits, `.`, `_` and `-`; `live`, `latest` and version IDs are refused. Never refused for
    what the version references: `warnings` lists it. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        tag (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (AgentVersionTagRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        agent_id=agent_id,
        tag=tag,
        client=client,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    agent_id: UUID,
    tag: str,
    *,
    client: AuthenticatedClient | Client,
    body: AgentVersionTagRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError]:
    """Put a version tag on an agent version

     Puts the tag on the version, moving it there if it is on another version of this agent. Callers that
    run by the tag (`version_id` on a run, or a `call_agent` step's `agent_version`) then run this
    version; runs already in flight keep theirs. Live does not move. Tag names are 1-64 lowercase
    letters, digits, `.`, `_` and `-`; `live`, `latest` and version IDs are refused. Never refused for
    what the version references: `warnings` lists it. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        tag (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (AgentVersionTagRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        agent_id=agent_id,
        tag=tag,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    agent_id: UUID,
    tag: str,
    *,
    client: AuthenticatedClient | Client,
    body: AgentVersionTagRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Put a version tag on an agent version

     Puts the tag on the version, moving it there if it is on another version of this agent. Callers that
    run by the tag (`version_id` on a run, or a `call_agent` step's `agent_version`) then run this
    version; runs already in flight keep theirs. Live does not move. Tag names are 1-64 lowercase
    letters, digits, `.`, `_` and `-`; `live`, `latest` and version IDs are refused. Never refused for
    what the version references: `warnings` lists it. Requires a plan with agent versioning.

    Args:
        agent_id (UUID):
        tag (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (AgentVersionTagRequest):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentVersionTagResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            agent_id=agent_id,
            tag=tag,
            client=client,
            body=body,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
