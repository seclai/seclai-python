from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.agent_version_tag_response_warnings_item import (
        AgentVersionTagResponseWarningsItem,
    )


T = TypeVar("T", bound="AgentVersionTagResponse")


@_attrs_define
class AgentVersionTagResponse:
    """
    Attributes:
        previous_version_id (None | str): The version the tag was on before; null when it was just added. Equal to
            `version_id` when the tag was already there, which changes nothing.
        tag (str): The tag, lowercased.
        version_id (None | str): The version the tag is on now; null after a removal.
        warnings (list[AgentVersionTagResponseWarningsItem]): What runs by the tag would find broken: step-scoped
            governance or evaluation criteria with no matching step, deleted resources the version references, and agents
            whose `call_agent` steps name the tag. Never refused for these.
    """

    previous_version_id: None | str
    tag: str
    version_id: None | str
    warnings: list[AgentVersionTagResponseWarningsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        previous_version_id: None | str
        previous_version_id = self.previous_version_id

        tag = self.tag

        version_id: None | str
        version_id = self.version_id

        warnings = []
        for warnings_item_data in self.warnings:
            warnings_item = warnings_item_data.to_dict()
            warnings.append(warnings_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "previous_version_id": previous_version_id,
                "tag": tag,
                "version_id": version_id,
                "warnings": warnings,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_version_tag_response_warnings_item import (
            AgentVersionTagResponseWarningsItem,
        )

        d = dict(src_dict)

        def _parse_previous_version_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        previous_version_id = _parse_previous_version_id(d.pop("previous_version_id"))

        tag = d.pop("tag")

        def _parse_version_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        version_id = _parse_version_id(d.pop("version_id"))

        warnings = []
        _warnings = d.pop("warnings")
        for warnings_item_data in _warnings:
            warnings_item = AgentVersionTagResponseWarningsItem.from_dict(
                warnings_item_data
            )

            warnings.append(warnings_item)

        agent_version_tag_response = cls(
            previous_version_id=previous_version_id,
            tag=tag,
            version_id=version_id,
            warnings=warnings,
        )

        agent_version_tag_response.additional_properties = d
        return agent_version_tag_response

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
