from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.accepted_attachment_slot import AcceptedAttachmentSlot


T = TypeVar("T", bound="AcceptedAttachmentsResponse")


@_attrs_define
class AcceptedAttachmentsResponse:
    """
    Attributes:
        accepted_attachments (list[AcceptedAttachmentSlot]):
        agent_id (UUID):
        trigger_id (UUID):
        change_id (None | Unset | UUID): The version this request saved; null when it saved none.
        live_change_id (None | Unset | UUID): The live version after this request.
        version_warnings (list[str] | Unset): Set when the save turned the latest version into an older one.
    """

    accepted_attachments: list[AcceptedAttachmentSlot]
    agent_id: UUID
    trigger_id: UUID
    change_id: None | Unset | UUID = UNSET
    live_change_id: None | Unset | UUID = UNSET
    version_warnings: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        accepted_attachments = []
        for accepted_attachments_item_data in self.accepted_attachments:
            accepted_attachments_item = accepted_attachments_item_data.to_dict()
            accepted_attachments.append(accepted_attachments_item)

        agent_id = str(self.agent_id)

        trigger_id = str(self.trigger_id)

        change_id: None | str | Unset
        if isinstance(self.change_id, Unset):
            change_id = UNSET
        elif isinstance(self.change_id, UUID):
            change_id = str(self.change_id)
        else:
            change_id = self.change_id

        live_change_id: None | str | Unset
        if isinstance(self.live_change_id, Unset):
            live_change_id = UNSET
        elif isinstance(self.live_change_id, UUID):
            live_change_id = str(self.live_change_id)
        else:
            live_change_id = self.live_change_id

        version_warnings: list[str] | Unset = UNSET
        if not isinstance(self.version_warnings, Unset):
            version_warnings = self.version_warnings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "accepted_attachments": accepted_attachments,
                "agent_id": agent_id,
                "trigger_id": trigger_id,
            }
        )
        if change_id is not UNSET:
            field_dict["change_id"] = change_id
        if live_change_id is not UNSET:
            field_dict["live_change_id"] = live_change_id
        if version_warnings is not UNSET:
            field_dict["version_warnings"] = version_warnings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.accepted_attachment_slot import AcceptedAttachmentSlot

        d = dict(src_dict)
        accepted_attachments = []
        _accepted_attachments = d.pop("accepted_attachments")
        for accepted_attachments_item_data in _accepted_attachments:
            accepted_attachments_item = AcceptedAttachmentSlot.from_dict(
                accepted_attachments_item_data
            )

            accepted_attachments.append(accepted_attachments_item)

        agent_id = UUID(d.pop("agent_id"))

        trigger_id = UUID(d.pop("trigger_id"))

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

        version_warnings = cast(list[str], d.pop("version_warnings", UNSET))

        accepted_attachments_response = cls(
            accepted_attachments=accepted_attachments,
            agent_id=agent_id,
            trigger_id=trigger_id,
            change_id=change_id,
            live_change_id=live_change_id,
            version_warnings=version_warnings,
        )

        accepted_attachments_response.additional_properties = d
        return accepted_attachments_response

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
