from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.agent_version_promotion_response_warnings_item import (
        AgentVersionPromotionResponseWarningsItem,
    )


T = TypeVar("T", bound="AgentVersionPromotionResponse")


@_attrs_define
class AgentVersionPromotionResponse:
    """
    Attributes:
        api_key_id (None | str): The API key that made it live, if any.
        from_version_id (None | str): The version live before.
        promoted_at (datetime.datetime): When it went live.
        source (str): What made it live: `user`, `auto_promote` (a save), `auto_rollback`, or `entitlement_loss`.
        to_version_id (str): The version made live.
        user_id (None | str): The person who made it live, if any.
        warnings (list[AgentVersionPromotionResponseWarningsItem]): What this version left uncovered or broken when a
            person, a rollback or a loss of the versioning plan made it live; empty for a save.
    """

    api_key_id: None | str
    from_version_id: None | str
    promoted_at: datetime.datetime
    source: str
    to_version_id: str
    user_id: None | str
    warnings: list[AgentVersionPromotionResponseWarningsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        api_key_id: None | str
        api_key_id = self.api_key_id

        from_version_id: None | str
        from_version_id = self.from_version_id

        promoted_at = self.promoted_at.isoformat()

        source = self.source

        to_version_id = self.to_version_id

        user_id: None | str
        user_id = self.user_id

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
                "promoted_at": promoted_at,
                "source": source,
                "to_version_id": to_version_id,
                "user_id": user_id,
                "warnings": warnings,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_version_promotion_response_warnings_item import (
            AgentVersionPromotionResponseWarningsItem,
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

        promoted_at = isoparse(d.pop("promoted_at"))

        source = d.pop("source")

        to_version_id = d.pop("to_version_id")

        def _parse_user_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        user_id = _parse_user_id(d.pop("user_id"))

        warnings = []
        _warnings = d.pop("warnings")
        for warnings_item_data in _warnings:
            warnings_item = AgentVersionPromotionResponseWarningsItem.from_dict(
                warnings_item_data
            )

            warnings.append(warnings_item)

        agent_version_promotion_response = cls(
            api_key_id=api_key_id,
            from_version_id=from_version_id,
            promoted_at=promoted_at,
            source=source,
            to_version_id=to_version_id,
            user_id=user_id,
            warnings=warnings,
        )

        agent_version_promotion_response.additional_properties = d
        return agent_version_promotion_response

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
