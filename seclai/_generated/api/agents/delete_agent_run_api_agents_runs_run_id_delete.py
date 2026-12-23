from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.agent_run_response import AgentRunResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    run_id: str,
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
        "method": "delete",
        "url": "/agents/runs/{run_id}".format(
            run_id=quote(str(run_id), safe=""),
        ),
    }

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AgentRunResponse | HTTPValidationError | ServiceUnavailableError | None:
    if response.status_code == 200:
        response_200 = AgentRunResponse.from_dict(response.json())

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
) -> Response[AgentRunResponse | HTTPValidationError | ServiceUnavailableError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    run_id: str,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[AgentRunResponse | HTTPValidationError | ServiceUnavailableError]:
    """Cancel an agent run

     Cancel an agent run that has not ended: `queued`, `pending`, `processing`, `waiting_human` or
    `waiting_scheduled`.

    A `queued` run is an inbound-email run parked by the per-plan rate quota that has not yet been
    dispatched; it has consumed no quota. A waiting run's open approval request is cancelled with it,
    and its reviewers are told.

    If the run was started by another agent's `call_agent` step that is still waiting for its result,
    the cancel ends the outermost such calling run, and every run below it that has not reported its
    result.

    The run ends `cancelled`. With `Seclai-Version` before `2026-11-08` it shows `failed`.

    If the run has already ended (`completed`, `failed` or `cancelled`), cancellation is rejected.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only cancel runs belonging to your
    account.
    - A key bound to a user who is not an owner or administrator of the account cancels only runs that
    user started; any other is refused with 403 `permission_denied`.

    Args:
        run_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentRunResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: str,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentRunResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Cancel an agent run

     Cancel an agent run that has not ended: `queued`, `pending`, `processing`, `waiting_human` or
    `waiting_scheduled`.

    A `queued` run is an inbound-email run parked by the per-plan rate quota that has not yet been
    dispatched; it has consumed no quota. A waiting run's open approval request is cancelled with it,
    and its reviewers are told.

    If the run was started by another agent's `call_agent` step that is still waiting for its result,
    the cancel ends the outermost such calling run, and every run below it that has not reported its
    result.

    The run ends `cancelled`. With `Seclai-Version` before `2026-11-08` it shows `failed`.

    If the run has already ended (`completed`, `failed` or `cancelled`), cancellation is rejected.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only cancel runs belonging to your
    account.
    - A key bound to a user who is not an owner or administrator of the account cancels only runs that
    user started; any other is refused with 403 `permission_denied`.

    Args:
        run_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentRunResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    run_id: str,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[AgentRunResponse | HTTPValidationError | ServiceUnavailableError]:
    """Cancel an agent run

     Cancel an agent run that has not ended: `queued`, `pending`, `processing`, `waiting_human` or
    `waiting_scheduled`.

    A `queued` run is an inbound-email run parked by the per-plan rate quota that has not yet been
    dispatched; it has consumed no quota. A waiting run's open approval request is cancelled with it,
    and its reviewers are told.

    If the run was started by another agent's `call_agent` step that is still waiting for its result,
    the cancel ends the outermost such calling run, and every run below it that has not reported its
    result.

    The run ends `cancelled`. With `Seclai-Version` before `2026-11-08` it shows `failed`.

    If the run has already ended (`completed`, `failed` or `cancelled`), cancellation is rejected.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only cancel runs belonging to your
    account.
    - A key bound to a user who is not an owner or administrator of the account cancels only runs that
    user started; any other is refused with 403 `permission_denied`.

    Args:
        run_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AgentRunResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: str,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> AgentRunResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Cancel an agent run

     Cancel an agent run that has not ended: `queued`, `pending`, `processing`, `waiting_human` or
    `waiting_scheduled`.

    A `queued` run is an inbound-email run parked by the per-plan rate quota that has not yet been
    dispatched; it has consumed no quota. A waiting run's open approval request is cancelled with it,
    and its reviewers are told.

    If the run was started by another agent's `call_agent` step that is still waiting for its result,
    the cancel ends the outermost such calling run, and every run below it that has not reported its
    result.

    The run ends `cancelled`. With `Seclai-Version` before `2026-11-08` it shows `failed`.

    If the run has already ended (`completed`, `failed` or `cancelled`), cancellation is rejected.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. You can only cancel runs belonging to your
    account.
    - A key bound to a user who is not an owner or administrator of the account cancels only runs that
    user started; any other is refused with 403 `permission_denied`.

    Args:
        run_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AgentRunResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
