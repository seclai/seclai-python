from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.pending_processing_completed_failed_status import (
    PendingProcessingCompletedFailedStatus,
)
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_run_attempt_response import AgentRunAttemptResponse
    from ..models.agent_run_file_response import AgentRunFileResponse
    from ..models.agent_run_step_response import AgentRunStepResponse
    from ..models.governance_policy_ref_response import GovernancePolicyRefResponse


T = TypeVar("T", bound="AgentRunResponse")


@_attrs_define
class AgentRunResponse:
    """
    Attributes:
        attempts (list[AgentRunAttemptResponse]): List of attempts made for this agent run.
        credits_ (float | None): Credits charged for the agent run, if applicable, less what was returned for an attempt
            the platform's fault ended. Can still change briefly after the run ends, while governance screening finishes and
            platform-ended attempts are returned.
        error_count (int): Number of errors encountered during the run.
        input_ (None | str): Input provided to the agent for this run.
        output (None | str): The run's output text; its files are in `attachments`.  Below `Seclai-Version: 2026-09-30`
            an output that has files is instead the manifest JSON `{schema, text, attachments: [{storage_key, mime, name,
            label, bytes}]}`; `bytes` can be `null` on runs made before that version shipped.
        priority (bool): Indicates if the run was treated as a priority execution.
        run_id (str): Unique identifier for the agent run.
        status (PendingProcessingCompletedFailedStatus):
        attachments (list[AgentRunFileResponse] | Unset): Files in the run's output, in order. Empty for runs that
            produced none, for runs made before files were listed here, and once the run's trace is purged.
        blocked_policies (list[GovernancePolicyRefResponse] | Unset): Governance policies that produced at least one
            BLOCK verdict during this run.  Deduplicated by policy id.
        flagged_policies (list[GovernancePolicyRefResponse] | Unset): Governance policies that produced at least one
            FLAG verdict during this run.  Deduplicated by policy id.
        governance_input_status (None | str | Unset): Result of the governance input evaluation: pending, safe, blocked,
            skipped, timed_out, or error.
        governance_input_wait_ms (int | None | Unset): Milliseconds spent waiting for governance input evaluation.
        hitl_wait_ms (int | None | Unset): Sum over the run's human_in_the_loop steps of each one's wait for a decision,
            in milliseconds.  Waits that overlap are each counted in full, so the sum can exceed the run's duration.
        input_scan_status (None | str | Unset): Result of the prompt injection scan: safe, unsafe, skipped, timed_out,
            or error.
        output_content_type (None | str | Unset): MIME type of `output` — mirrors the terminal step's
            `output_content_type`.  `text/plain` / `text/*` are free-form text and `application/json` is a JSON document.
            Below `Seclai-Version: 2026-09-30` an output that has files reads `application/vnd.seclai.manifest+json` (see
            `output`); the same files are in `attachments` on every version, each with a `download_url`.  Null on runs that
            produced no terminal output or that pre-date this column.
        result_reported_at (datetime.datetime | None | Unset): When the run reported success: for an agent whose
            `report_success` is `on_result`, once the step carrying `run_result` published, or once its run started if no
            step carries it; else when the run completed.  From then on `output` is the run's answer and never changes; stop
            polling here if you only need the answer.  `status` still follows every step, so a run can report success and
            later fail.  Null until the run reports, for a run that failed before reporting, and for runs that ended before
            this field existed.
        scan_wait_ms (int | None | Unset): Milliseconds spent waiting for prompt injection scan.
        steps (list[AgentRunStepResponse] | None | Unset): Step outputs and per-step timing/credits. Only included when
            requested.
        trace_purged_at (datetime.datetime | None | Unset): When this run's trace content was deleted under the
            account's agent-trace retention window.  Non-null means `input`, `output` and every step's and tool call's I/O
            are null **by design** and will never be available again — the run aged out, it did not fail.  A tool call's
            `error` may be null as well, so a failed tool call can report its status without a message.  Branch on this
            rather than on a null `output`: a run that genuinely produced nothing looks identical.  Status, timing and
            credits remain accurate.
        version_id (None | str | Unset): The agent version this run used.
        version_named (bool | Unset): Whether the caller named the version (`version_id` on the run, other than `live`).
            Default: False.
        version_tag (None | str | Unset): The version tag, or `latest`, the run was started by; null when it named a
            version ID, `live` or nothing.
        version_was_live (bool | None | Unset): Whether the version was live when the run started.
        wait_ms (int | None | Unset): Sum over the run's standard-mode wait steps of each one's wait, in milliseconds.
            Waits that overlap are each counted in full.  Priority waits block inline and are not counted here.
    """

    attempts: list[AgentRunAttemptResponse]
    credits_: float | None
    error_count: int
    input_: None | str
    output: None | str
    priority: bool
    run_id: str
    status: PendingProcessingCompletedFailedStatus
    attachments: list[AgentRunFileResponse] | Unset = UNSET
    blocked_policies: list[GovernancePolicyRefResponse] | Unset = UNSET
    flagged_policies: list[GovernancePolicyRefResponse] | Unset = UNSET
    governance_input_status: None | str | Unset = UNSET
    governance_input_wait_ms: int | None | Unset = UNSET
    hitl_wait_ms: int | None | Unset = UNSET
    input_scan_status: None | str | Unset = UNSET
    output_content_type: None | str | Unset = UNSET
    result_reported_at: datetime.datetime | None | Unset = UNSET
    scan_wait_ms: int | None | Unset = UNSET
    steps: list[AgentRunStepResponse] | None | Unset = UNSET
    trace_purged_at: datetime.datetime | None | Unset = UNSET
    version_id: None | str | Unset = UNSET
    version_named: bool | Unset = False
    version_tag: None | str | Unset = UNSET
    version_was_live: bool | None | Unset = UNSET
    wait_ms: int | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        attempts = []
        for attempts_item_data in self.attempts:
            attempts_item = attempts_item_data.to_dict()
            attempts.append(attempts_item)

        credits_: float | None
        credits_ = self.credits_

        error_count = self.error_count

        input_: None | str
        input_ = self.input_

        output: None | str
        output = self.output

        priority = self.priority

        run_id = self.run_id

        status = self.status.value

        attachments: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.attachments, Unset):
            attachments = []
            for attachments_item_data in self.attachments:
                attachments_item = attachments_item_data.to_dict()
                attachments.append(attachments_item)

        blocked_policies: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.blocked_policies, Unset):
            blocked_policies = []
            for blocked_policies_item_data in self.blocked_policies:
                blocked_policies_item = blocked_policies_item_data.to_dict()
                blocked_policies.append(blocked_policies_item)

        flagged_policies: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.flagged_policies, Unset):
            flagged_policies = []
            for flagged_policies_item_data in self.flagged_policies:
                flagged_policies_item = flagged_policies_item_data.to_dict()
                flagged_policies.append(flagged_policies_item)

        governance_input_status: None | str | Unset
        if isinstance(self.governance_input_status, Unset):
            governance_input_status = UNSET
        else:
            governance_input_status = self.governance_input_status

        governance_input_wait_ms: int | None | Unset
        if isinstance(self.governance_input_wait_ms, Unset):
            governance_input_wait_ms = UNSET
        else:
            governance_input_wait_ms = self.governance_input_wait_ms

        hitl_wait_ms: int | None | Unset
        if isinstance(self.hitl_wait_ms, Unset):
            hitl_wait_ms = UNSET
        else:
            hitl_wait_ms = self.hitl_wait_ms

        input_scan_status: None | str | Unset
        if isinstance(self.input_scan_status, Unset):
            input_scan_status = UNSET
        else:
            input_scan_status = self.input_scan_status

        output_content_type: None | str | Unset
        if isinstance(self.output_content_type, Unset):
            output_content_type = UNSET
        else:
            output_content_type = self.output_content_type

        result_reported_at: None | str | Unset
        if isinstance(self.result_reported_at, Unset):
            result_reported_at = UNSET
        elif isinstance(self.result_reported_at, datetime.datetime):
            result_reported_at = self.result_reported_at.isoformat()
        else:
            result_reported_at = self.result_reported_at

        scan_wait_ms: int | None | Unset
        if isinstance(self.scan_wait_ms, Unset):
            scan_wait_ms = UNSET
        else:
            scan_wait_ms = self.scan_wait_ms

        steps: list[dict[str, Any]] | None | Unset
        if isinstance(self.steps, Unset):
            steps = UNSET
        elif isinstance(self.steps, list):
            steps = []
            for steps_type_0_item_data in self.steps:
                steps_type_0_item = steps_type_0_item_data.to_dict()
                steps.append(steps_type_0_item)

        else:
            steps = self.steps

        trace_purged_at: None | str | Unset
        if isinstance(self.trace_purged_at, Unset):
            trace_purged_at = UNSET
        elif isinstance(self.trace_purged_at, datetime.datetime):
            trace_purged_at = self.trace_purged_at.isoformat()
        else:
            trace_purged_at = self.trace_purged_at

        version_id: None | str | Unset
        if isinstance(self.version_id, Unset):
            version_id = UNSET
        else:
            version_id = self.version_id

        version_named = self.version_named

        version_tag: None | str | Unset
        if isinstance(self.version_tag, Unset):
            version_tag = UNSET
        else:
            version_tag = self.version_tag

        version_was_live: bool | None | Unset
        if isinstance(self.version_was_live, Unset):
            version_was_live = UNSET
        else:
            version_was_live = self.version_was_live

        wait_ms: int | None | Unset
        if isinstance(self.wait_ms, Unset):
            wait_ms = UNSET
        else:
            wait_ms = self.wait_ms

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "attempts": attempts,
                "credits": credits_,
                "error_count": error_count,
                "input": input_,
                "output": output,
                "priority": priority,
                "run_id": run_id,
                "status": status,
            }
        )
        if attachments is not UNSET:
            field_dict["attachments"] = attachments
        if blocked_policies is not UNSET:
            field_dict["blocked_policies"] = blocked_policies
        if flagged_policies is not UNSET:
            field_dict["flagged_policies"] = flagged_policies
        if governance_input_status is not UNSET:
            field_dict["governance_input_status"] = governance_input_status
        if governance_input_wait_ms is not UNSET:
            field_dict["governance_input_wait_ms"] = governance_input_wait_ms
        if hitl_wait_ms is not UNSET:
            field_dict["hitl_wait_ms"] = hitl_wait_ms
        if input_scan_status is not UNSET:
            field_dict["input_scan_status"] = input_scan_status
        if output_content_type is not UNSET:
            field_dict["output_content_type"] = output_content_type
        if result_reported_at is not UNSET:
            field_dict["result_reported_at"] = result_reported_at
        if scan_wait_ms is not UNSET:
            field_dict["scan_wait_ms"] = scan_wait_ms
        if steps is not UNSET:
            field_dict["steps"] = steps
        if trace_purged_at is not UNSET:
            field_dict["trace_purged_at"] = trace_purged_at
        if version_id is not UNSET:
            field_dict["version_id"] = version_id
        if version_named is not UNSET:
            field_dict["version_named"] = version_named
        if version_tag is not UNSET:
            field_dict["version_tag"] = version_tag
        if version_was_live is not UNSET:
            field_dict["version_was_live"] = version_was_live
        if wait_ms is not UNSET:
            field_dict["wait_ms"] = wait_ms

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_run_attempt_response import AgentRunAttemptResponse
        from ..models.agent_run_file_response import AgentRunFileResponse
        from ..models.agent_run_step_response import AgentRunStepResponse
        from ..models.governance_policy_ref_response import GovernancePolicyRefResponse

        d = dict(src_dict)
        attempts = []
        _attempts = d.pop("attempts")
        for attempts_item_data in _attempts:
            attempts_item = AgentRunAttemptResponse.from_dict(attempts_item_data)

            attempts.append(attempts_item)

        def _parse_credits_(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        credits_ = _parse_credits_(d.pop("credits"))

        error_count = d.pop("error_count")

        def _parse_input_(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        input_ = _parse_input_(d.pop("input"))

        def _parse_output(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        output = _parse_output(d.pop("output"))

        priority = d.pop("priority")

        run_id = d.pop("run_id")

        status = PendingProcessingCompletedFailedStatus(d.pop("status"))

        _attachments = d.pop("attachments", UNSET)
        attachments: list[AgentRunFileResponse] | Unset = UNSET
        if _attachments is not UNSET:
            attachments = []
            for attachments_item_data in _attachments:
                attachments_item = AgentRunFileResponse.from_dict(attachments_item_data)

                attachments.append(attachments_item)

        _blocked_policies = d.pop("blocked_policies", UNSET)
        blocked_policies: list[GovernancePolicyRefResponse] | Unset = UNSET
        if _blocked_policies is not UNSET:
            blocked_policies = []
            for blocked_policies_item_data in _blocked_policies:
                blocked_policies_item = GovernancePolicyRefResponse.from_dict(
                    blocked_policies_item_data
                )

                blocked_policies.append(blocked_policies_item)

        _flagged_policies = d.pop("flagged_policies", UNSET)
        flagged_policies: list[GovernancePolicyRefResponse] | Unset = UNSET
        if _flagged_policies is not UNSET:
            flagged_policies = []
            for flagged_policies_item_data in _flagged_policies:
                flagged_policies_item = GovernancePolicyRefResponse.from_dict(
                    flagged_policies_item_data
                )

                flagged_policies.append(flagged_policies_item)

        def _parse_governance_input_status(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        governance_input_status = _parse_governance_input_status(
            d.pop("governance_input_status", UNSET)
        )

        def _parse_governance_input_wait_ms(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        governance_input_wait_ms = _parse_governance_input_wait_ms(
            d.pop("governance_input_wait_ms", UNSET)
        )

        def _parse_hitl_wait_ms(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        hitl_wait_ms = _parse_hitl_wait_ms(d.pop("hitl_wait_ms", UNSET))

        def _parse_input_scan_status(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        input_scan_status = _parse_input_scan_status(d.pop("input_scan_status", UNSET))

        def _parse_output_content_type(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        output_content_type = _parse_output_content_type(
            d.pop("output_content_type", UNSET)
        )

        def _parse_result_reported_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                result_reported_at_type_0 = isoparse(data)

                return result_reported_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        result_reported_at = _parse_result_reported_at(
            d.pop("result_reported_at", UNSET)
        )

        def _parse_scan_wait_ms(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        scan_wait_ms = _parse_scan_wait_ms(d.pop("scan_wait_ms", UNSET))

        def _parse_steps(data: object) -> list[AgentRunStepResponse] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                steps_type_0 = []
                _steps_type_0 = data
                for steps_type_0_item_data in _steps_type_0:
                    steps_type_0_item = AgentRunStepResponse.from_dict(
                        steps_type_0_item_data
                    )

                    steps_type_0.append(steps_type_0_item)

                return steps_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[AgentRunStepResponse] | None | Unset, data)

        steps = _parse_steps(d.pop("steps", UNSET))

        def _parse_trace_purged_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                trace_purged_at_type_0 = isoparse(data)

                return trace_purged_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        trace_purged_at = _parse_trace_purged_at(d.pop("trace_purged_at", UNSET))

        def _parse_version_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        version_id = _parse_version_id(d.pop("version_id", UNSET))

        version_named = d.pop("version_named", UNSET)

        def _parse_version_tag(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        version_tag = _parse_version_tag(d.pop("version_tag", UNSET))

        def _parse_version_was_live(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        version_was_live = _parse_version_was_live(d.pop("version_was_live", UNSET))

        def _parse_wait_ms(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        wait_ms = _parse_wait_ms(d.pop("wait_ms", UNSET))

        agent_run_response = cls(
            attempts=attempts,
            credits_=credits_,
            error_count=error_count,
            input_=input_,
            output=output,
            priority=priority,
            run_id=run_id,
            status=status,
            attachments=attachments,
            blocked_policies=blocked_policies,
            flagged_policies=flagged_policies,
            governance_input_status=governance_input_status,
            governance_input_wait_ms=governance_input_wait_ms,
            hitl_wait_ms=hitl_wait_ms,
            input_scan_status=input_scan_status,
            output_content_type=output_content_type,
            result_reported_at=result_reported_at,
            scan_wait_ms=scan_wait_ms,
            steps=steps,
            trace_purged_at=trace_purged_at,
            version_id=version_id,
            version_named=version_named,
            version_tag=version_tag,
            version_was_live=version_was_live,
            wait_ms=wait_ms,
        )

        agent_run_response.additional_properties = d
        return agent_run_response

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
