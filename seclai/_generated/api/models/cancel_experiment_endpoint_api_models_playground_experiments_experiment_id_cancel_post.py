from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.cancel_experiment_response import CancelExperimentResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    experiment_id: UUID,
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
        "url": "/models/playground/experiments/{experiment_id}/cancel".format(
            experiment_id=quote(str(experiment_id), safe=""),
        ),
    }

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> (
    Any
    | CancelExperimentResponse
    | HTTPValidationError
    | ServiceUnavailableError
    | None
):
    if response.status_code == 200:
        response_200 = CancelExperimentResponse.from_dict(response.json())

        return response_200

    if response.status_code == 403:
        response_403 = cast(Any, None)
        return response_403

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
    Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError
]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    experiment_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[
    Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError
]:
    """Cancel Experiment Endpoint

     Cancel a running or pending model playground experiment.

    Marks the experiment as canceled. An experiment that has not started never runs. One that is running
    starts no further model calls, and records each model it did not call with the error `Canceled`. A
    model call or evaluation already in progress is not interrupted by the cancel: it continues and is
    billed, and its result is recorded on the canceled experiment. Canceling may therefore not shorten
    the run or reduce its cost.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. The experiment must belong to the caller's
    account and, when the credential is bound to a user, to that user; otherwise 404.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Args:
        experiment_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        experiment_id=experiment_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    experiment_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> (
    Any
    | CancelExperimentResponse
    | HTTPValidationError
    | ServiceUnavailableError
    | None
):
    """Cancel Experiment Endpoint

     Cancel a running or pending model playground experiment.

    Marks the experiment as canceled. An experiment that has not started never runs. One that is running
    starts no further model calls, and records each model it did not call with the error `Canceled`. A
    model call or evaluation already in progress is not interrupted by the cancel: it continues and is
    billed, and its result is recorded on the canceled experiment. Canceling may therefore not shorten
    the run or reduce its cost.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. The experiment must belong to the caller's
    account and, when the credential is bound to a user, to that user; otherwise 404.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Args:
        experiment_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        experiment_id=experiment_id,
        client=client,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    experiment_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[
    Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError
]:
    """Cancel Experiment Endpoint

     Cancel a running or pending model playground experiment.

    Marks the experiment as canceled. An experiment that has not started never runs. One that is running
    starts no further model calls, and records each model it did not call with the error `Canceled`. A
    model call or evaluation already in progress is not interrupted by the cancel: it continues and is
    billed, and its result is recorded on the canceled experiment. Canceling may therefore not shorten
    the run or reduce its cost.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. The experiment must belong to the caller's
    account and, when the credential is bound to a user, to that user; otherwise 404.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Args:
        experiment_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        experiment_id=experiment_id,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    experiment_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> (
    Any
    | CancelExperimentResponse
    | HTTPValidationError
    | ServiceUnavailableError
    | None
):
    """Cancel Experiment Endpoint

     Cancel a running or pending model playground experiment.

    Marks the experiment as canceled. An experiment that has not started never runs. One that is running
    starts no further model calls, and records each model it did not call with the error `Canceled`. A
    model call or evaluation already in progress is not interrupted by the cancel: it continues and is
    billed, and its result is recorded on the canceled experiment. Canceling may therefore not shorten
    the run or reduce its cost.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token. The experiment must belong to the caller's
    account and, when the credential is bound to a user, to that user; otherwise 404.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Args:
        experiment_id (UUID):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | CancelExperimentResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            experiment_id=experiment_id,
            client=client,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
