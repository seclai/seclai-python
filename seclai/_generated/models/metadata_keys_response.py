from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.declarable_metadata_key import DeclarableMetadataKey
    from ..models.metadata_key_declaration import MetadataKeyDeclaration


T = TypeVar("T", bound="MetadataKeysResponse")


@_attrs_define
class MetadataKeysResponse:
    """
    Attributes:
        accepts_any_source_key (bool): True for content triggers, which may declare any item-metadata key.
        agent_id (UUID):
        declarable_keys (list[DeclarableMetadataKey]): The system and source keys this trigger's type can declare.
        metadata_keys (list[MetadataKeyDeclaration]): The keys the agent's steps may reference. Static trigger metadata
            and Slack form fields are declared custom keys too, and are not repeated here.
        trigger_id (UUID):
        change_id (None | Unset | UUID): The version this request saved; null when it saved none.
        live_change_id (None | Unset | UUID): The live version after this request.
        version_warnings (list[str] | Unset): Set when the save turned the latest version into an older one.
        warnings (list[str] | Unset): Set by a PUT that changes the declaration: agents whose `call_agent` mapping no
            longer fits it. Always empty on GET.
    """

    accepts_any_source_key: bool
    agent_id: UUID
    declarable_keys: list[DeclarableMetadataKey]
    metadata_keys: list[MetadataKeyDeclaration]
    trigger_id: UUID
    change_id: None | Unset | UUID = UNSET
    live_change_id: None | Unset | UUID = UNSET
    version_warnings: list[str] | Unset = UNSET
    warnings: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        accepts_any_source_key = self.accepts_any_source_key

        agent_id = str(self.agent_id)

        declarable_keys = []
        for declarable_keys_item_data in self.declarable_keys:
            declarable_keys_item = declarable_keys_item_data.to_dict()
            declarable_keys.append(declarable_keys_item)

        metadata_keys = []
        for metadata_keys_item_data in self.metadata_keys:
            metadata_keys_item = metadata_keys_item_data.to_dict()
            metadata_keys.append(metadata_keys_item)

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

        warnings: list[str] | Unset = UNSET
        if not isinstance(self.warnings, Unset):
            warnings = self.warnings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "accepts_any_source_key": accepts_any_source_key,
                "agent_id": agent_id,
                "declarable_keys": declarable_keys,
                "metadata_keys": metadata_keys,
                "trigger_id": trigger_id,
            }
        )
        if change_id is not UNSET:
            field_dict["change_id"] = change_id
        if live_change_id is not UNSET:
            field_dict["live_change_id"] = live_change_id
        if version_warnings is not UNSET:
            field_dict["version_warnings"] = version_warnings
        if warnings is not UNSET:
            field_dict["warnings"] = warnings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.declarable_metadata_key import DeclarableMetadataKey
        from ..models.metadata_key_declaration import MetadataKeyDeclaration

        d = dict(src_dict)
        accepts_any_source_key = d.pop("accepts_any_source_key")

        agent_id = UUID(d.pop("agent_id"))

        declarable_keys = []
        _declarable_keys = d.pop("declarable_keys")
        for declarable_keys_item_data in _declarable_keys:
            declarable_keys_item = DeclarableMetadataKey.from_dict(
                declarable_keys_item_data
            )

            declarable_keys.append(declarable_keys_item)

        metadata_keys = []
        _metadata_keys = d.pop("metadata_keys")
        for metadata_keys_item_data in _metadata_keys:
            metadata_keys_item = MetadataKeyDeclaration.from_dict(
                metadata_keys_item_data
            )

            metadata_keys.append(metadata_keys_item)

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

        warnings = cast(list[str], d.pop("warnings", UNSET))

        metadata_keys_response = cls(
            accepts_any_source_key=accepts_any_source_key,
            agent_id=agent_id,
            declarable_keys=declarable_keys,
            metadata_keys=metadata_keys,
            trigger_id=trigger_id,
            change_id=change_id,
            live_change_id=live_change_id,
            version_warnings=version_warnings,
            warnings=warnings,
        )

        metadata_keys_response.additional_properties = d
        return metadata_keys_response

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
