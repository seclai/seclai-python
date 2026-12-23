from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.agent_version_promote_response_warnings_item import (
        AgentVersionPromoteResponseWarningsItem,
    )


T = TypeVar("T", bound="AgentVersionPromoteResponse")


@_attrs_define
class AgentVersionPromoteResponse:
    """
    Attributes:
        latest_version_id (None | str): The newest version.
        live_version_id (str): The version now live.
        warnings (list[AgentVersionPromoteResponseWarningsItem]): What the promoted version leaves uncovered or broken,
            for example step-scoped governance or evaluation criteria with no matching step, resources it references that
            have been deleted, or an agent calling it whose mapping no longer fits. The promote is never refused for these.
    """

    latest_version_id: None | str
    live_version_id: str
    warnings: list[AgentVersionPromoteResponseWarningsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        latest_version_id: None | str
        latest_version_id = self.latest_version_id

        live_version_id = self.live_version_id

        warnings = []
        for warnings_item_data in self.warnings:
            warnings_item = warnings_item_data.to_dict()
            warnings.append(warnings_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "latest_version_id": latest_version_id,
                "live_version_id": live_version_id,
                "warnings": warnings,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_version_promote_response_warnings_item import (
            AgentVersionPromoteResponseWarningsItem,
        )

        d = dict(src_dict)

        def _parse_latest_version_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        latest_version_id = _parse_latest_version_id(d.pop("latest_version_id"))

        live_version_id = d.pop("live_version_id")

        warnings = []
        _warnings = d.pop("warnings")
        for warnings_item_data in _warnings:
            warnings_item = AgentVersionPromoteResponseWarningsItem.from_dict(
                warnings_item_data
            )

            warnings.append(warnings_item)

        agent_version_promote_response = cls(
            latest_version_id=latest_version_id,
            live_version_id=live_version_id,
            warnings=warnings,
        )

        agent_version_promote_response.additional_properties = d
        return agent_version_promote_response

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
