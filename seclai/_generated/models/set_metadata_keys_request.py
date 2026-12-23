from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.metadata_key_declaration import MetadataKeyDeclaration


T = TypeVar("T", bound="SetMetadataKeysRequest")


@_attrs_define
class SetMetadataKeysRequest:
    """
    Attributes:
        metadata_keys (list[MetadataKeyDeclaration]): The whole declaration; replaces the trigger's current one.
        auto_promote (bool | Unset): Whether the saved version becomes live at once. False saves it as the latest
            version without changing what runs; requires a plan with agent versioning and an `expected_change_id`. Default:
            True.
        expected_change_id (None | Unset | UUID): The latest version this change is based on, for optimistic locking.
            Omitted, the change is made to the live version and made live.
    """

    metadata_keys: list[MetadataKeyDeclaration]
    auto_promote: bool | Unset = True
    expected_change_id: None | Unset | UUID = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        metadata_keys = []
        for metadata_keys_item_data in self.metadata_keys:
            metadata_keys_item = metadata_keys_item_data.to_dict()
            metadata_keys.append(metadata_keys_item)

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
                "metadata_keys": metadata_keys,
            }
        )
        if auto_promote is not UNSET:
            field_dict["auto_promote"] = auto_promote
        if expected_change_id is not UNSET:
            field_dict["expected_change_id"] = expected_change_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.metadata_key_declaration import MetadataKeyDeclaration

        d = dict(src_dict)
        metadata_keys = []
        _metadata_keys = d.pop("metadata_keys")
        for metadata_keys_item_data in _metadata_keys:
            metadata_keys_item = MetadataKeyDeclaration.from_dict(
                metadata_keys_item_data
            )

            metadata_keys.append(metadata_keys_item)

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

        set_metadata_keys_request = cls(
            metadata_keys=metadata_keys,
            auto_promote=auto_promote,
            expected_change_id=expected_change_id,
        )

        set_metadata_keys_request.additional_properties = d
        return set_metadata_keys_request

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
