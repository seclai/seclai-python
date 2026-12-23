from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.create_evaluation_result_request import CreateEvaluationResultRequest
from ...models.evaluation_result_response import EvaluationResultResponse
from ...models.http_validation_error import HTTPValidationError
from ...models.service_unavailable_error import ServiceUnavailableError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    criteria_id: str,
    *,
    body: CreateEvaluationResultRequest,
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
        "url": "/agents/evaluation-criteria/{criteria_id}/results".format(
            criteria_id=quote(str(criteria_id), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError | None:
    if response.status_code == 201:
        response_201 = EvaluationResultResponse.from_dict(response.json())

        return response_201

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
) -> Response[EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    criteria_id: str,
    *,
    client: AuthenticatedClient | Client,
    body: CreateEvaluationResultRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError]:
    """Create Evaluation Result

     Record an evaluation result for a criteria.

    Use this endpoint to push results from external test harnesses, CI/CD
    pipelines, or custom evaluation logic.  Each result is linked to a
    run of the criteria's agent and optionally a specific step run. From
    Seclai-Version 2026-11-04 `retry_triggered: true` returns 400: evaluations
    never retry a step.

    Args:
        criteria_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (CreateEvaluationResultRequest): Request body for recording an evaluation result.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        criteria_id=criteria_id,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    criteria_id: str,
    *,
    client: AuthenticatedClient | Client,
    body: CreateEvaluationResultRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Create Evaluation Result

     Record an evaluation result for a criteria.

    Use this endpoint to push results from external test harnesses, CI/CD
    pipelines, or custom evaluation logic.  Each result is linked to a
    run of the criteria's agent and optionally a specific step run. From
    Seclai-Version 2026-11-04 `retry_triggered: true` returns 400: evaluations
    never retry a step.

    Args:
        criteria_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (CreateEvaluationResultRequest): Request body for recording an evaluation result.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError
    """

    return sync_detailed(
        criteria_id=criteria_id,
        client=client,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    ).parsed


async def asyncio_detailed(
    criteria_id: str,
    *,
    client: AuthenticatedClient | Client,
    body: CreateEvaluationResultRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> Response[EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError]:
    """Create Evaluation Result

     Record an evaluation result for a criteria.

    Use this endpoint to push results from external test harnesses, CI/CD
    pipelines, or custom evaluation logic.  Each result is linked to a
    run of the criteria's agent and optionally a specific step run. From
    Seclai-Version 2026-11-04 `retry_triggered: true` returns 400: evaluations
    never retry a step.

    Args:
        criteria_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (CreateEvaluationResultRequest): Request body for recording an evaluation result.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError]
    """

    kwargs = _get_kwargs(
        criteria_id=criteria_id,
        body=body,
        x_account_id=x_account_id,
        seclai_version=seclai_version,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    criteria_id: str,
    *,
    client: AuthenticatedClient | Client,
    body: CreateEvaluationResultRequest,
    x_account_id: UUID | Unset = UNSET,
    seclai_version: str | Unset = UNSET,
) -> EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError | None:
    """Create Evaluation Result

     Record an evaluation result for a criteria.

    Use this endpoint to push results from external test harnesses, CI/CD
    pipelines, or custom evaluation logic.  Each result is linked to a
    run of the criteria's agent and optionally a specific step run. From
    Seclai-Version 2026-11-04 `retry_triggered: true` returns 400: evaluations
    never retry a step.

    Args:
        criteria_id (str):
        x_account_id (UUID | Unset):
        seclai_version (str | Unset):
        body (CreateEvaluationResultRequest): Request body for recording an evaluation result.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        EvaluationResultResponse | HTTPValidationError | ServiceUnavailableError
    """

    return (
        await asyncio_detailed(
            criteria_id=criteria_id,
            client=client,
            body=body,
            x_account_id=x_account_id,
            seclai_version=seclai_version,
        )
    ).parsed
