from http import HTTPStatus
from typing import Any, cast
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.create_experiment_response import CreateExperimentResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.playground_create_request import PlaygroundCreateRequest
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    body: PlaygroundCreateRequest,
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
        "url": "/models/playground/experiments",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> (
    Any
    | CreateExperimentResponse
    | HTTPValidationError
    | ServiceUnavailableError
    | None
):
    if response.status_code == 200:
        response_200 = CreateExperimentResponse.from_dict(response.json())

        return response_200

    if response.status_code == 403:
        response_403 = cast(Any, None)
        return response_403

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if response.status_code == 429:
        response_429 = cast(Any, None)
        return response_429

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
    Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError
]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PlaygroundCreateRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[
    Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError
]:
    """Create Experiment

     Create and schedule a model playground experiment.

    Runs the given prompt against 1-10 models in parallel and optionally evaluates the outputs with an
    LLM judge.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token.
    - When the credential is bound to a user, the experiment belongs to that user; only that user or an
    account-scoped key can cancel or delete it.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Limits:
    - An account and the organizations it pays for may have 10 experiments pending or running at once (3
    on a trial). Past that, the request is refused with 429 and error code `experiment_limit_reached`,
    carrying `limit` and `running`. A canceled experiment counts until its task finishes or its worker
    is found stopped.
    - The compared models start only when the account's credits cover their combined estimated cost and
    the plan's hourly and daily prompt-call limits allow them; otherwise each fails with the reason as
    its `error`. The evaluator is checked separately: if it is refused, the evaluation's `summary` gives
    the reason and `rankings` is empty.
    - On a trial, a chat model whose output limit is above 4,096 tokens is limited to 4,096, including
    any limit a `json_template` sets; a model result cut off there carries a `notice`.
    - A `json_template` may hold only the keys the model's payload schema lists, in every object whose
    keys the schema lists; another key is refused with 422. Before the call, every output limit it
    names, and `max_tokens`, is set to the lowest positive limit it sets, at most the call's cap; answer
    counts (`n`, `candidate_count`, `candidateCount`) become 1 and an Anthropic thinking budget falls
    below that limit.

    Args:
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (PlaygroundCreateRequest): Create a model playground experiment via the public API.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: PlaygroundCreateRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> (
    Any
    | CreateExperimentResponse
    | HTTPValidationError
    | ServiceUnavailableError
    | None
):
    """Create Experiment

     Create and schedule a model playground experiment.

    Runs the given prompt against 1-10 models in parallel and optionally evaluates the outputs with an
    LLM judge.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token.
    - When the credential is bound to a user, the experiment belongs to that user; only that user or an
    account-scoped key can cancel or delete it.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Limits:
    - An account and the organizations it pays for may have 10 experiments pending or running at once (3
    on a trial). Past that, the request is refused with 429 and error code `experiment_limit_reached`,
    carrying `limit` and `running`. A canceled experiment counts until its task finishes or its worker
    is found stopped.
    - The compared models start only when the account's credits cover their combined estimated cost and
    the plan's hourly and daily prompt-call limits allow them; otherwise each fails with the reason as
    its `error`. The evaluator is checked separately: if it is refused, the evaluation's `summary` gives
    the reason and `rankings` is empty.
    - On a trial, a chat model whose output limit is above 4,096 tokens is limited to 4,096, including
    any limit a `json_template` sets; a model result cut off there carries a `notice`.
    - A `json_template` may hold only the keys the model's payload schema lists, in every object whose
    keys the schema lists; another key is refused with 422. Before the call, every output limit it
    names, and `max_tokens`, is set to the lowest positive limit it sets, at most the call's cap; answer
    counts (`n`, `candidate_count`, `candidateCount`) become 1 and an Anthropic thinking budget falls
    below that limit.

    Args:
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (PlaygroundCreateRequest): Create a model playground experiment via the public API.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        client=client,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PlaygroundCreateRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[
    Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError
]:
    """Create Experiment

     Create and schedule a model playground experiment.

    Runs the given prompt against 1-10 models in parallel and optionally evaluates the outputs with an
    LLM judge.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token.
    - When the credential is bound to a user, the experiment belongs to that user; only that user or an
    account-scoped key can cancel or delete it.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Limits:
    - An account and the organizations it pays for may have 10 experiments pending or running at once (3
    on a trial). Past that, the request is refused with 429 and error code `experiment_limit_reached`,
    carrying `limit` and `running`. A canceled experiment counts until its task finishes or its worker
    is found stopped.
    - The compared models start only when the account's credits cover their combined estimated cost and
    the plan's hourly and daily prompt-call limits allow them; otherwise each fails with the reason as
    its `error`. The evaluator is checked separately: if it is refused, the evaluation's `summary` gives
    the reason and `rankings` is empty.
    - On a trial, a chat model whose output limit is above 4,096 tokens is limited to 4,096, including
    any limit a `json_template` sets; a model result cut off there carries a `notice`.
    - A `json_template` may hold only the keys the model's payload schema lists, in every object whose
    keys the schema lists; another key is refused with 422. Before the call, every output limit it
    names, and `max_tokens`, is set to the lowest positive limit it sets, at most the call's cap; answer
    counts (`n`, `candidate_count`, `candidateCount`) become 1 and an Anthropic thinking budget falls
    below that limit.

    Args:
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (PlaygroundCreateRequest): Create a model playground experiment via the public API.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: PlaygroundCreateRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> (
    Any
    | CreateExperimentResponse
    | HTTPValidationError
    | ServiceUnavailableError
    | None
):
    """Create Experiment

     Create and schedule a model playground experiment.

    Runs the given prompt against 1-10 models in parallel and optionally evaluates the outputs with an
    LLM judge.

    Auth & scoping:
    - Requires `X-API-Key` header or OAuth Bearer token.
    - When the credential is bound to a user, the experiment belongs to that user; only that user or an
    account-scoped key can cancel or delete it.
    - A key bound to a user must belong to an owner or administrator of the account; a member's key is
    refused with 403 `permission_denied`.

    Limits:
    - An account and the organizations it pays for may have 10 experiments pending or running at once (3
    on a trial). Past that, the request is refused with 429 and error code `experiment_limit_reached`,
    carrying `limit` and `running`. A canceled experiment counts until its task finishes or its worker
    is found stopped.
    - The compared models start only when the account's credits cover their combined estimated cost and
    the plan's hourly and daily prompt-call limits allow them; otherwise each fails with the reason as
    its `error`. The evaluator is checked separately: if it is refused, the evaluation's `summary` gives
    the reason and `rankings` is empty.
    - On a trial, a chat model whose output limit is above 4,096 tokens is limited to 4,096, including
    any limit a `json_template` sets; a model result cut off there carries a `notice`.
    - A `json_template` may hold only the keys the model's payload schema lists, in every object whose
    keys the schema lists; another key is refused with 422. Before the call, every output limit it
    names, and `max_tokens`, is set to the lowest positive limit it sets, at most the call's cap; answer
    counts (`n`, `candidate_count`, `candidateCount`) become 1 and an Anthropic thinking budget falls
    below that limit.

    Args:
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (PlaygroundCreateRequest): Create a model playground experiment via the public API.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | CreateExperimentResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
