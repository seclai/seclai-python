from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.agent_version_ledger_entry_response_warnings_item import (
        AgentVersionLedgerEntryResponseWarningsItem,
    )


T = TypeVar("T", bound="AgentVersionLedgerEntryResponse")


@_attrs_define
class AgentVersionLedgerEntryResponse:
    """
    Attributes:
        api_key_id (None | str): The API key that moved it, if any.
        from_version_id (None | str): The version it moved from; null when a tag was put on.
        id (str): Record ID.
        moved_at (datetime.datetime): When it moved.
        source (str): What moved it: `user` (a person or API key), or for live also `auto_promote`, `auto_rollback` or
            `entitlement_loss`.
        tag (None | str): The tag that moved; null when live moved (a promotion).
        to_version_id (None | str): The version it moved to; null when a tag was removed.
        user_id (None | str): The person who moved it, if any.
        user_name (None | str): That person's name, or their email when they have no name; null when no person moved it
            or they are no longer in the agent's account.
        warnings (list[AgentVersionLedgerEntryResponseWarningsItem]): What the move left uncovered or broken, as shown
            when it was made.
    """

    api_key_id: None | str
    from_version_id: None | str
    id: str
    moved_at: datetime.datetime
    source: str
    tag: None | str
    to_version_id: None | str
    user_id: None | str
    user_name: None | str
    warnings: list[AgentVersionLedgerEntryResponseWarningsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        api_key_id: None | str
        api_key_id = self.api_key_id

        from_version_id: None | str
        from_version_id = self.from_version_id

        id = self.id

        moved_at = self.moved_at.isoformat()

        source = self.source

        tag: None | str
        tag = self.tag

        to_version_id: None | str
        to_version_id = self.to_version_id

        user_id: None | str
        user_id = self.user_id

        user_name: None | str
        user_name = self.user_name

        warnings = []
        for warnings_item_data in self.warnings:
            warnings_item = warnings_item_data.to_dict()
            warnings.append(warnings_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "api_key_id": api_key_id,
                "from_version_id": from_version_id,
                "id": id,
                "moved_at": moved_at,
                "source": source,
                "tag": tag,
                "to_version_id": to_version_id,
                "user_id": user_id,
                "user_name": user_name,
                "warnings": warnings,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_version_ledger_entry_response_warnings_item import (
            AgentVersionLedgerEntryResponseWarningsItem,
        )

        d = dict(src_dict)

        def _parse_api_key_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        api_key_id = _parse_api_key_id(d.pop("api_key_id"))

        def _parse_from_version_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        from_version_id = _parse_from_version_id(d.pop("from_version_id"))

        id = d.pop("id")

        moved_at = isoparse(d.pop("moved_at"))

        source = d.pop("source")

        def _parse_tag(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        tag = _parse_tag(d.pop("tag"))

        def _parse_to_version_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        to_version_id = _parse_to_version_id(d.pop("to_version_id"))

        def _parse_user_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        user_id = _parse_user_id(d.pop("user_id"))

        def _parse_user_name(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        user_name = _parse_user_name(d.pop("user_name"))

        warnings = []
        _warnings = d.pop("warnings")
        for warnings_item_data in _warnings:
            warnings_item = AgentVersionLedgerEntryResponseWarningsItem.from_dict(
                warnings_item_data
            )

            warnings.append(warnings_item)

        agent_version_ledger_entry_response = cls(
            api_key_id=api_key_id,
            from_version_id=from_version_id,
            id=id,
            moved_at=moved_at,
            source=source,
            tag=tag,
            to_version_id=to_version_id,
            user_id=user_id,
            user_name=user_name,
            warnings=warnings,
        )

        agent_version_ledger_entry_response.additional_properties = d
        return agent_version_ledger_entry_response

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
