from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.accepted_attachment_slot import AcceptedAttachmentSlot


T = TypeVar("T", bound="SetAcceptedAttachmentsRequest")


@_attrs_define
class SetAcceptedAttachmentsRequest:
    """
    Attributes:
        accepted_attachments (list[AcceptedAttachmentSlot] | None): The input attachments the trigger accepts; ``null``
            accepts any files (one attachment named ``files``). Only ``dynamic_input``, ``email_received`` and
            ``slack_command`` triggers take files.
        auto_promote (bool | Unset): Whether the saved version becomes live at once. False saves it as the latest
            version without changing what runs; requires a plan with agent versioning and an `expected_change_id`. Default:
            True.
        expected_change_id (None | Unset | UUID): The latest version this change is based on, for optimistic locking.
            Omitted, the change is made to the live version and made live.
    """

    accepted_attachments: list[AcceptedAttachmentSlot] | None
    auto_promote: bool | Unset = True
    expected_change_id: None | Unset | UUID = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        accepted_attachments: list[dict[str, Any]] | None
        if isinstance(self.accepted_attachments, list):
            accepted_attachments = []
            for accepted_attachments_type_0_item_data in self.accepted_attachments:
                accepted_attachments_type_0_item = (
                    accepted_attachments_type_0_item_data.to_dict()
                )
                accepted_attachments.append(accepted_attachments_type_0_item)

        else:
            accepted_attachments = self.accepted_attachments

        auto_promote = self.auto_promote

        expected_change_id: None | str | Unset
        if isinstance(self.expected_change_id, Unset):
            expected_change_id = UNSET
        elif isinstance(self.expected_change_id, UUID):
            expected_change_id = str(self.expected_change_id)
        else:
            expected_change_id = self.expected_change_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "accepted_attachments": accepted_attachments,
            }
        )
        if auto_promote is not UNSET:
            field_dict["auto_promote"] = auto_promote
        if expected_change_id is not UNSET:
            field_dict["expected_change_id"] = expected_change_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.accepted_attachment_slot import AcceptedAttachmentSlot

        d = dict(src_dict)

        def _parse_accepted_attachments(
            data: object,
        ) -> list[AcceptedAttachmentSlot] | None:
            if data is None:
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                accepted_attachments_type_0 = []
                _accepted_attachments_type_0 = data
                for (
                    accepted_attachments_type_0_item_data
                ) in _accepted_attachments_type_0:
                    accepted_attachments_type_0_item = AcceptedAttachmentSlot.from_dict(
                        accepted_attachments_type_0_item_data
                    )

                    accepted_attachments_type_0.append(accepted_attachments_type_0_item)

                return accepted_attachments_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[AcceptedAttachmentSlot] | None, data)

        accepted_attachments = _parse_accepted_attachments(
            d.pop("accepted_attachments")
        )

        auto_promote = d.pop("auto_promote", UNSET)

        def _parse_expected_change_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expected_change_id_type_0 = UUID(data)

                return expected_change_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        expected_change_id = _parse_expected_change_id(
            d.pop("expected_change_id", UNSET)
        )

        set_accepted_attachments_request = cls(
            accepted_attachments=accepted_attachments,
            auto_promote=auto_promote,
            expected_change_id=expected_change_id,
        )

        set_accepted_attachments_request.additional_properties = d
        return set_accepted_attachments_request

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
