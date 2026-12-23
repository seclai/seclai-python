from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_summary_response_created_resources_type_0 import (
        AgentSummaryResponseCreatedResourcesType0,
    )
    from ..models.agent_summary_response_sampling_config_type_0 import (
        AgentSummaryResponseSamplingConfigType0,
    )
    from ..models.import_skip_response import ImportSkipResponse


T = TypeVar("T", bound="AgentSummaryResponse")


@_attrs_define
class AgentSummaryResponse:
    """
    Attributes:
        created_at (str): ISO 8601 creation timestamp.
        description (None | str): Agent description.
        id (str): Unique agent identifier.
        name (str): Agent name.
        updated_at (str): ISO 8601 last-updated timestamp.
        change_id (None | Unset | UUID): On an update: the version it saved, if any.
        created_resources (AgentSummaryResponseCreatedResourcesType0 | None | Unset): On a create from an
            `agent_template`: {slot: resource_id} for each resource `create_missing_resources` created.
        default_evaluation_tier (None | str | Unset): Default evaluation tier: fast, balanced, or thorough.
        disabled (bool | Unset): Whether the agent is paused (disabled). Default: False.
        disabled_at (None | str | Unset): ISO 8601 timestamp the agent was paused.
        disabled_reason (None | str | Unset): Why the agent is paused: 'manual' or 'email_overload'.
        evaluation_mode (str | Unset): Evaluation mode: output_expectation or sample_and_flag. Default:
            'sample_and_flag'.
        import_warnings (list[ImportSkipResponse] | None | Unset): One entry per item dropped or substituted during
            import. Present only on endpoints that accept agent_definition; null on non-import calls; [] when the import had
            no skips.
        live_change_id (None | Unset | UUID): On an update: the live version after it.
        max_credits_per_period (float | None | Unset): Credit limit per billing period; null when none.
        max_credits_per_run (float | None | Unset): Credit limit per run; null when none.
        max_retries (int | Unset): Deprecated: has no effect. Default: 3.
        max_runs_per_day (int | None | Unset): Runs per day limit; null when none.
        max_runs_per_hour (int | None | Unset): Runs per hour limit; null when none.
        max_runs_total (int | None | Unset): Limit on runs in total; null when none.
        prompt_model_auto_rollback_enabled (bool | Unset): Whether automatic rollback is enabled for upgraded models.
            Default: False.
        prompt_model_auto_rollback_triggers (list[str] | None | Unset): Failure signals that trigger rollback. Defaults
            to governance_block, agent_run_failed when null.
        prompt_model_auto_upgrade_strategy (str | Unset): Auto-upgrade strategy: none, early_adopter, middle_of_road,
            cautious_adopter. Default: 'none'.
        retry_on_failure (bool | Unset): Deprecated: has no effect. Default: True.
        sampling_config (AgentSummaryResponseSamplingConfigType0 | None | Unset): Sampling configuration for
            sample_and_flag mode.
        solution_id (None | str | Unset): On a create from an `agent_template` that created resources: the solution
            grouping the agent with them.
        trigger_id (None | str | Unset): ID of the agent's trigger, for the `/agents/{agent_id}/triggers/{trigger_id}/…`
            endpoints such as `accepted-attachments` and `email-config`.
        trigger_type (None | str | Unset): Trigger type for the agent.
        version_warnings (list[str] | None | Unset): On an update: set when the save turned the latest version into an
            older one.
    """

    created_at: str
    description: None | str
    id: str
    name: str
    updated_at: str
    change_id: None | Unset | UUID = UNSET
    created_resources: AgentSummaryResponseCreatedResourcesType0 | None | Unset = UNSET
    default_evaluation_tier: None | str | Unset = UNSET
    disabled: bool | Unset = False
    disabled_at: None | str | Unset = UNSET
    disabled_reason: None | str | Unset = UNSET
    evaluation_mode: str | Unset = "sample_and_flag"
    import_warnings: list[ImportSkipResponse] | None | Unset = UNSET
    live_change_id: None | Unset | UUID = UNSET
    max_credits_per_period: float | None | Unset = UNSET
    max_credits_per_run: float | None | Unset = UNSET
    max_retries: int | Unset = 3
    max_runs_per_day: int | None | Unset = UNSET
    max_runs_per_hour: int | None | Unset = UNSET
    max_runs_total: int | None | Unset = UNSET
    prompt_model_auto_rollback_enabled: bool | Unset = False
    prompt_model_auto_rollback_triggers: list[str] | None | Unset = UNSET
    prompt_model_auto_upgrade_strategy: str | Unset = "none"
    retry_on_failure: bool | Unset = True
    sampling_config: AgentSummaryResponseSamplingConfigType0 | None | Unset = UNSET
    solution_id: None | str | Unset = UNSET
    trigger_id: None | str | Unset = UNSET
    trigger_type: None | str | Unset = UNSET
    version_warnings: list[str] | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.agent_summary_response_created_resources_type_0 import (
            AgentSummaryResponseCreatedResourcesType0,
        )
        from ..models.agent_summary_response_sampling_config_type_0 import (
            AgentSummaryResponseSamplingConfigType0,
        )

        created_at = self.created_at

        description: None | str
        description = self.description

        id = self.id

        name = self.name

        updated_at = self.updated_at

        change_id: None | str | Unset
        if isinstance(self.change_id, Unset):
            change_id = UNSET
        elif isinstance(self.change_id, UUID):
            change_id = str(self.change_id)
        else:
            change_id = self.change_id

        created_resources: dict[str, Any] | None | Unset
        if isinstance(self.created_resources, Unset):
            created_resources = UNSET
        elif isinstance(
            self.created_resources, AgentSummaryResponseCreatedResourcesType0
        ):
            created_resources = self.created_resources.to_dict()
        else:
            created_resources = self.created_resources

        default_evaluation_tier: None | str | Unset
        if isinstance(self.default_evaluation_tier, Unset):
            default_evaluation_tier = UNSET
        else:
            default_evaluation_tier = self.default_evaluation_tier

        disabled = self.disabled

        disabled_at: None | str | Unset
        if isinstance(self.disabled_at, Unset):
            disabled_at = UNSET
        else:
            disabled_at = self.disabled_at

        disabled_reason: None | str | Unset
        if isinstance(self.disabled_reason, Unset):
            disabled_reason = UNSET
        else:
            disabled_reason = self.disabled_reason

        evaluation_mode = self.evaluation_mode

        import_warnings: list[dict[str, Any]] | None | Unset
        if isinstance(self.import_warnings, Unset):
            import_warnings = UNSET
        elif isinstance(self.import_warnings, list):
            import_warnings = []
            for import_warnings_type_0_item_data in self.import_warnings:
                import_warnings_type_0_item = import_warnings_type_0_item_data.to_dict()
                import_warnings.append(import_warnings_type_0_item)

        else:
            import_warnings = self.import_warnings

        live_change_id: None | str | Unset
        if isinstance(self.live_change_id, Unset):
            live_change_id = UNSET
        elif isinstance(self.live_change_id, UUID):
            live_change_id = str(self.live_change_id)
        else:
            live_change_id = self.live_change_id

        max_credits_per_period: float | None | Unset
        if isinstance(self.max_credits_per_period, Unset):
            max_credits_per_period = UNSET
        else:
            max_credits_per_period = self.max_credits_per_period

        max_credits_per_run: float | None | Unset
        if isinstance(self.max_credits_per_run, Unset):
            max_credits_per_run = UNSET
        else:
            max_credits_per_run = self.max_credits_per_run

        max_retries = self.max_retries

        max_runs_per_day: int | None | Unset
        if isinstance(self.max_runs_per_day, Unset):
            max_runs_per_day = UNSET
        else:
            max_runs_per_day = self.max_runs_per_day

        max_runs_per_hour: int | None | Unset
        if isinstance(self.max_runs_per_hour, Unset):
            max_runs_per_hour = UNSET
        else:
            max_runs_per_hour = self.max_runs_per_hour

        max_runs_total: int | None | Unset
        if isinstance(self.max_runs_total, Unset):
            max_runs_total = UNSET
        else:
            max_runs_total = self.max_runs_total

        prompt_model_auto_rollback_enabled = self.prompt_model_auto_rollback_enabled

        prompt_model_auto_rollback_triggers: list[str] | None | Unset
        if isinstance(self.prompt_model_auto_rollback_triggers, Unset):
            prompt_model_auto_rollback_triggers = UNSET
        elif isinstance(self.prompt_model_auto_rollback_triggers, list):
            prompt_model_auto_rollback_triggers = (
                self.prompt_model_auto_rollback_triggers
            )

        else:
            prompt_model_auto_rollback_triggers = (
                self.prompt_model_auto_rollback_triggers
            )

        prompt_model_auto_upgrade_strategy = self.prompt_model_auto_upgrade_strategy

        retry_on_failure = self.retry_on_failure

        sampling_config: dict[str, Any] | None | Unset
        if isinstance(self.sampling_config, Unset):
            sampling_config = UNSET
        elif isinstance(self.sampling_config, AgentSummaryResponseSamplingConfigType0):
            sampling_config = self.sampling_config.to_dict()
        else:
            sampling_config = self.sampling_config

        solution_id: None | str | Unset
        if isinstance(self.solution_id, Unset):
            solution_id = UNSET
        else:
            solution_id = self.solution_id

        trigger_id: None | str | Unset
        if isinstance(self.trigger_id, Unset):
            trigger_id = UNSET
        else:
            trigger_id = self.trigger_id

        trigger_type: None | str | Unset
        if isinstance(self.trigger_type, Unset):
            trigger_type = UNSET
        else:
            trigger_type = self.trigger_type

        version_warnings: list[str] | None | Unset
        if isinstance(self.version_warnings, Unset):
            version_warnings = UNSET
        elif isinstance(self.version_warnings, list):
            version_warnings = self.version_warnings

        else:
            version_warnings = self.version_warnings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "description": description,
                "id": id,
                "name": name,
                "updated_at": updated_at,
            }
        )
        if change_id is not UNSET:
            field_dict["change_id"] = change_id
        if created_resources is not UNSET:
            field_dict["created_resources"] = created_resources
        if default_evaluation_tier is not UNSET:
            field_dict["default_evaluation_tier"] = default_evaluation_tier
        if disabled is not UNSET:
            field_dict["disabled"] = disabled
        if disabled_at is not UNSET:
            field_dict["disabled_at"] = disabled_at
        if disabled_reason is not UNSET:
            field_dict["disabled_reason"] = disabled_reason
        if evaluation_mode is not UNSET:
            field_dict["evaluation_mode"] = evaluation_mode
        if import_warnings is not UNSET:
            field_dict["import_warnings"] = import_warnings
        if live_change_id is not UNSET:
            field_dict["live_change_id"] = live_change_id
        if max_credits_per_period is not UNSET:
            field_dict["max_credits_per_period"] = max_credits_per_period
        if max_credits_per_run is not UNSET:
            field_dict["max_credits_per_run"] = max_credits_per_run
        if max_retries is not UNSET:
            field_dict["max_retries"] = max_retries
        if max_runs_per_day is not UNSET:
            field_dict["max_runs_per_day"] = max_runs_per_day
        if max_runs_per_hour is not UNSET:
            field_dict["max_runs_per_hour"] = max_runs_per_hour
        if max_runs_total is not UNSET:
            field_dict["max_runs_total"] = max_runs_total
        if prompt_model_auto_rollback_enabled is not UNSET:
            field_dict["prompt_model_auto_rollback_enabled"] = (
                prompt_model_auto_rollback_enabled
            )
        if prompt_model_auto_rollback_triggers is not UNSET:
            field_dict["prompt_model_auto_rollback_triggers"] = (
                prompt_model_auto_rollback_triggers
            )
        if prompt_model_auto_upgrade_strategy is not UNSET:
            field_dict["prompt_model_auto_upgrade_strategy"] = (
                prompt_model_auto_upgrade_strategy
            )
        if retry_on_failure is not UNSET:
            field_dict["retry_on_failure"] = retry_on_failure
        if sampling_config is not UNSET:
            field_dict["sampling_config"] = sampling_config
        if solution_id is not UNSET:
            field_dict["solution_id"] = solution_id
        if trigger_id is not UNSET:
            field_dict["trigger_id"] = trigger_id
        if trigger_type is not UNSET:
            field_dict["trigger_type"] = trigger_type
        if version_warnings is not UNSET:
            field_dict["version_warnings"] = version_warnings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_summary_response_created_resources_type_0 import (
            AgentSummaryResponseCreatedResourcesType0,
        )
        from ..models.agent_summary_response_sampling_config_type_0 import (
            AgentSummaryResponseSamplingConfigType0,
        )
        from ..models.import_skip_response import ImportSkipResponse

        d = dict(src_dict)
        created_at = d.pop("created_at")

        def _parse_description(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        description = _parse_description(d.pop("description"))

        id = d.pop("id")

        name = d.pop("name")

        updated_at = d.pop("updated_at")

        def _parse_change_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                change_id_type_0 = UUID(data)

                return change_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        change_id = _parse_change_id(d.pop("change_id", UNSET))

        def _parse_created_resources(
            data: object,
        ) -> AgentSummaryResponseCreatedResourcesType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                created_resources_type_0 = (
                    AgentSummaryResponseCreatedResourcesType0.from_dict(data)
                )

                return created_resources_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AgentSummaryResponseCreatedResourcesType0 | None | Unset, data)

        created_resources = _parse_created_resources(d.pop("created_resources", UNSET))

        def _parse_default_evaluation_tier(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        default_evaluation_tier = _parse_default_evaluation_tier(
            d.pop("default_evaluation_tier", UNSET)
        )

        disabled = d.pop("disabled", UNSET)

        def _parse_disabled_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        disabled_at = _parse_disabled_at(d.pop("disabled_at", UNSET))

        def _parse_disabled_reason(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        disabled_reason = _parse_disabled_reason(d.pop("disabled_reason", UNSET))

        evaluation_mode = d.pop("evaluation_mode", UNSET)

        def _parse_import_warnings(
            data: object,
        ) -> list[ImportSkipResponse] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                import_warnings_type_0 = []
                _import_warnings_type_0 = data
                for import_warnings_type_0_item_data in _import_warnings_type_0:
                    import_warnings_type_0_item = ImportSkipResponse.from_dict(
                        import_warnings_type_0_item_data
                    )

                    import_warnings_type_0.append(import_warnings_type_0_item)

                return import_warnings_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[ImportSkipResponse] | None | Unset, data)

        import_warnings = _parse_import_warnings(d.pop("import_warnings", UNSET))

        def _parse_live_change_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                live_change_id_type_0 = UUID(data)

                return live_change_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        live_change_id = _parse_live_change_id(d.pop("live_change_id", UNSET))

        def _parse_max_credits_per_period(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        max_credits_per_period = _parse_max_credits_per_period(
            d.pop("max_credits_per_period", UNSET)
        )

        def _parse_max_credits_per_run(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        max_credits_per_run = _parse_max_credits_per_run(
            d.pop("max_credits_per_run", UNSET)
        )

        max_retries = d.pop("max_retries", UNSET)

        def _parse_max_runs_per_day(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        max_runs_per_day = _parse_max_runs_per_day(d.pop("max_runs_per_day", UNSET))

        def _parse_max_runs_per_hour(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        max_runs_per_hour = _parse_max_runs_per_hour(d.pop("max_runs_per_hour", UNSET))

        def _parse_max_runs_total(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        max_runs_total = _parse_max_runs_total(d.pop("max_runs_total", UNSET))

        prompt_model_auto_rollback_enabled = d.pop(
            "prompt_model_auto_rollback_enabled", UNSET
        )

        def _parse_prompt_model_auto_rollback_triggers(
            data: object,
        ) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                prompt_model_auto_rollback_triggers_type_0 = cast(list[str], data)

                return prompt_model_auto_rollback_triggers_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        prompt_model_auto_rollback_triggers = (
            _parse_prompt_model_auto_rollback_triggers(
                d.pop("prompt_model_auto_rollback_triggers", UNSET)
            )
        )

        prompt_model_auto_upgrade_strategy = d.pop(
            "prompt_model_auto_upgrade_strategy", UNSET
        )

        retry_on_failure = d.pop("retry_on_failure", UNSET)

        def _parse_sampling_config(
            data: object,
        ) -> AgentSummaryResponseSamplingConfigType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                sampling_config_type_0 = (
                    AgentSummaryResponseSamplingConfigType0.from_dict(data)
                )

                return sampling_config_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AgentSummaryResponseSamplingConfigType0 | None | Unset, data)

        sampling_config = _parse_sampling_config(d.pop("sampling_config", UNSET))

        def _parse_solution_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        solution_id = _parse_solution_id(d.pop("solution_id", UNSET))

        def _parse_trigger_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        trigger_id = _parse_trigger_id(d.pop("trigger_id", UNSET))

        def _parse_trigger_type(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        trigger_type = _parse_trigger_type(d.pop("trigger_type", UNSET))

        def _parse_version_warnings(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                version_warnings_type_0 = cast(list[str], data)

                return version_warnings_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        version_warnings = _parse_version_warnings(d.pop("version_warnings", UNSET))

        agent_summary_response = cls(
            created_at=created_at,
            description=description,
            id=id,
            name=name,
            updated_at=updated_at,
            change_id=change_id,
            created_resources=created_resources,
            default_evaluation_tier=default_evaluation_tier,
            disabled=disabled,
            disabled_at=disabled_at,
            disabled_reason=disabled_reason,
            evaluation_mode=evaluation_mode,
            import_warnings=import_warnings,
            live_change_id=live_change_id,
            max_credits_per_period=max_credits_per_period,
            max_credits_per_run=max_credits_per_run,
            max_retries=max_retries,
            max_runs_per_day=max_runs_per_day,
            max_runs_per_hour=max_runs_per_hour,
            max_runs_total=max_runs_total,
            prompt_model_auto_rollback_enabled=prompt_model_auto_rollback_enabled,
            prompt_model_auto_rollback_triggers=prompt_model_auto_rollback_triggers,
            prompt_model_auto_upgrade_strategy=prompt_model_auto_upgrade_strategy,
            retry_on_failure=retry_on_failure,
            sampling_config=sampling_config,
            solution_id=solution_id,
            trigger_id=trigger_id,
            trigger_type=trigger_type,
            version_warnings=version_warnings,
        )

        agent_summary_response.additional_properties = d
        return agent_summary_response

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
