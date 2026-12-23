from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_definition_response_definition import (
        AgentDefinitionResponseDefinition,
    )
    from ..models.agent_definition_response_warnings_type_0_item import (
        AgentDefinitionResponseWarningsType0Item,
    )
    from ..models.run_settings_response import RunSettingsResponse


T = TypeVar("T", bound="AgentDefinitionResponse")


@_attrs_define
class AgentDefinitionResponse:
    """
    Attributes:
        change_id (str): The version returned. Pass latest_change_id as expected_change_id when updating; without
            version_id the two are the same.
        definition (AgentDefinitionResponseDefinition): The agent definition containing name, description, tags, and
            step workflow tree. Step types include prompt_call, retrieval, regex_replace, evaluate_step, extract_data,
            extract_content, add_chat_turn, load_chat_history, add_memory, search_memory, load_memory, send_email,
            webhook_call, call_agent, write_metadata, write_content_attachment, load_content_attachment, load_content, text,
            for_each, if_else, switch, parallel, and others.
        schema_version (str): Agent schema version.
        latest_change_id (None | str | Unset): The newest version: the one an update is based on.
        live_change_id (None | str | Unset): The version that runs when a caller names none.
        run_settings (None | RunSettingsResponse | Unset): The settings this version runs with: its trigger input,
            metadata, declared keys and attachments, Slack form and reply settings, and model upgrade settings.
        warnings (list[AgentDefinitionResponseWarningsType0Item] | None | Unset): Validation warnings, if any. Each has
            `step_path`, `message` and `severity` (`info` or `warning`).
    """

    change_id: str
    definition: AgentDefinitionResponseDefinition
    schema_version: str
    latest_change_id: None | str | Unset = UNSET
    live_change_id: None | str | Unset = UNSET
    run_settings: None | RunSettingsResponse | Unset = UNSET
    warnings: list[AgentDefinitionResponseWarningsType0Item] | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.run_settings_response import RunSettingsResponse

        change_id = self.change_id

        definition = self.definition.to_dict()

        schema_version = self.schema_version

        latest_change_id: None | str | Unset
        if isinstance(self.latest_change_id, Unset):
            latest_change_id = UNSET
        else:
            latest_change_id = self.latest_change_id

        live_change_id: None | str | Unset
        if isinstance(self.live_change_id, Unset):
            live_change_id = UNSET
        else:
            live_change_id = self.live_change_id

        run_settings: dict[str, Any] | None | Unset
        if isinstance(self.run_settings, Unset):
            run_settings = UNSET
        elif isinstance(self.run_settings, RunSettingsResponse):
            run_settings = self.run_settings.to_dict()
        else:
            run_settings = self.run_settings

        warnings: list[dict[str, Any]] | None | Unset
        if isinstance(self.warnings, Unset):
            warnings = UNSET
        elif isinstance(self.warnings, list):
            warnings = []
            for warnings_type_0_item_data in self.warnings:
                warnings_type_0_item = warnings_type_0_item_data.to_dict()
                warnings.append(warnings_type_0_item)

        else:
            warnings = self.warnings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "change_id": change_id,
                "definition": definition,
                "schema_version": schema_version,
            }
        )
        if latest_change_id is not UNSET:
            field_dict["latest_change_id"] = latest_change_id
        if live_change_id is not UNSET:
            field_dict["live_change_id"] = live_change_id
        if run_settings is not UNSET:
            field_dict["run_settings"] = run_settings
        if warnings is not UNSET:
            field_dict["warnings"] = warnings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_definition_response_definition import (
            AgentDefinitionResponseDefinition,
        )
        from ..models.agent_definition_response_warnings_type_0_item import (
            AgentDefinitionResponseWarningsType0Item,
        )
        from ..models.run_settings_response import RunSettingsResponse

        d = dict(src_dict)
        change_id = d.pop("change_id")

        definition = AgentDefinitionResponseDefinition.from_dict(d.pop("definition"))

        schema_version = d.pop("schema_version")

        def _parse_latest_change_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        latest_change_id = _parse_latest_change_id(d.pop("latest_change_id", UNSET))

        def _parse_live_change_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        live_change_id = _parse_live_change_id(d.pop("live_change_id", UNSET))

        def _parse_run_settings(data: object) -> None | RunSettingsResponse | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                run_settings_type_0 = RunSettingsResponse.from_dict(data)

                return run_settings_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | RunSettingsResponse | Unset, data)

        run_settings = _parse_run_settings(d.pop("run_settings", UNSET))

        def _parse_warnings(
            data: object,
        ) -> list[AgentDefinitionResponseWarningsType0Item] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                warnings_type_0 = []
                _warnings_type_0 = data
                for warnings_type_0_item_data in _warnings_type_0:
                    warnings_type_0_item = (
                        AgentDefinitionResponseWarningsType0Item.from_dict(
                            warnings_type_0_item_data
                        )
                    )

                    warnings_type_0.append(warnings_type_0_item)

                return warnings_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                list[AgentDefinitionResponseWarningsType0Item] | None | Unset, data
            )

        warnings = _parse_warnings(d.pop("warnings", UNSET))

        agent_definition_response = cls(
            change_id=change_id,
            definition=definition,
            schema_version=schema_version,
            latest_change_id=latest_change_id,
            live_change_id=live_change_id,
            run_settings=run_settings,
            warnings=warnings,
        )

        agent_definition_response.additional_properties = d
        return agent_definition_response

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
