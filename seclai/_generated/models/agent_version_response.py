from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="AgentVersionResponse")


@_attrs_define
class AgentVersionResponse:
    """
    Attributes:
        id (str): Version ID. Pass it as `version_id` to run or view it.
        is_latest (bool): Whether this is the newest version.
        is_live (bool): Whether this version runs when none is named.
        parent_id (None | str): The version this one was saved from.
        saved_at (datetime.datetime): When this version was saved.
        saved_by_name (None | str): That person's name, or their email when they have no name; null when they are no
            longer in the agent's account.
        saved_by_system (None | str): The system writer that saved it instead of a person: `auto_rollback`.
        saved_by_user_id (None | str): The person who saved this version, if a person did.
        tags (list[str]): The version tags on this version, by name. Pass one as `version_id` to run or view the version
            it is on.
    """

    id: str
    is_latest: bool
    is_live: bool
    parent_id: None | str
    saved_at: datetime.datetime
    saved_by_name: None | str
    saved_by_system: None | str
    saved_by_user_id: None | str
    tags: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        is_latest = self.is_latest

        is_live = self.is_live

        parent_id: None | str
        parent_id = self.parent_id

        saved_at = self.saved_at.isoformat()

        saved_by_name: None | str
        saved_by_name = self.saved_by_name

        saved_by_system: None | str
        saved_by_system = self.saved_by_system

        saved_by_user_id: None | str
        saved_by_user_id = self.saved_by_user_id

        tags = self.tags

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "is_latest": is_latest,
                "is_live": is_live,
                "parent_id": parent_id,
                "saved_at": saved_at,
                "saved_by_name": saved_by_name,
                "saved_by_system": saved_by_system,
                "saved_by_user_id": saved_by_user_id,
                "tags": tags,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        is_latest = d.pop("is_latest")

        is_live = d.pop("is_live")

        def _parse_parent_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        parent_id = _parse_parent_id(d.pop("parent_id"))

        saved_at = isoparse(d.pop("saved_at"))

        def _parse_saved_by_name(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        saved_by_name = _parse_saved_by_name(d.pop("saved_by_name"))

        def _parse_saved_by_system(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        saved_by_system = _parse_saved_by_system(d.pop("saved_by_system"))

        def _parse_saved_by_user_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        saved_by_user_id = _parse_saved_by_user_id(d.pop("saved_by_user_id"))

        tags = cast(list[str], d.pop("tags"))

        agent_version_response = cls(
            id=id,
            is_latest=is_latest,
            is_live=is_live,
            parent_id=parent_id,
            saved_at=saved_at,
            saved_by_name=saved_by_name,
            saved_by_system=saved_by_system,
            saved_by_user_id=saved_by_user_id,
            tags=tags,
        )

        agent_version_response.additional_properties = d
        return agent_version_response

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
