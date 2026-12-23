from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_run_stream_request_metadata_type_0 import (
        AgentRunStreamRequestMetadataType0,
    )


T = TypeVar("T", bound="AgentRunStreamRequest")


@_attrs_define
class AgentRunStreamRequest:
    """
    Attributes:
        include_commentary (bool | Unset): Receive `stream_commentary` events carrying the text a model on OpenAI's
            Responses API writes outside its final answer, with its `phase` and `message` number. They are sent only for a
            `prompt_call` whose `run_result` enables `show_commentary`, and never when a governance policy redacts that
            step. Default: False.
        include_reasoning (bool | Unset): Receive `stream_reasoning` events carrying the model's reasoning while it
            thinks. They are sent only for a `prompt_call` whose `run_result` enables `show_reasoning`, and never when a
            governance policy redacts that step. Default: False.
        input_ (None | str | Unset): Input to provide to the agent upon running for agents with dynamic triggers.
        input_upload_id (None | Unset | UUID): ID of a previously uploaded file (via POST /{agent_id}/upload-input) to
            use as the run input for dynamic-input triggers. Mutually exclusive with ``input_upload_ids`` — use that field
            to attach multiple files. May be combined with ``input``. Must fit the trigger's ``accepted_attachments``, as on
            the non-streaming endpoint.
        input_upload_ids (list[UUID] | None | Unset): IDs of multiple previously uploaded files. See the non-streaming
            endpoint for full semantics, including fitting the trigger's ``accepted_attachments`` (else HTTP 400) and
            combining the batch with ``input`` prompt text. Max 20.
        metadata (AgentRunStreamRequestMetadataType0 | None | Unset): Metadata for string substitution in agent tasks.
            Each key must be one the agent's trigger declares (or sets); a run that sends another custom key, or lacks a
            required one, is refused with HTTP 400.
        replay_of_run_id (None | Unset | UUID): Re-run reusing a prior run's uploaded input files (re-resolved server-
            side from the source run, which must belong to this account and agent). A fresh upload batch takes precedence.
            Files the trigger's ``accepted_attachments`` no longer accepts are left out.
        version_id (None | str | Unset): A version of this agent to run instead of the live one: a version ID, a version
            tag (runs the version the tag is on when the run starts), `latest`, or `live` (the same as omitting it).
            Anything but `live` requires a plan with agent versioning.
    """

    include_commentary: bool | Unset = False
    include_reasoning: bool | Unset = False
    input_: None | str | Unset = UNSET
    input_upload_id: None | Unset | UUID = UNSET
    input_upload_ids: list[UUID] | None | Unset = UNSET
    metadata: AgentRunStreamRequestMetadataType0 | None | Unset = UNSET
    replay_of_run_id: None | Unset | UUID = UNSET
    version_id: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.agent_run_stream_request_metadata_type_0 import (
            AgentRunStreamRequestMetadataType0,
        )

        include_commentary = self.include_commentary

        include_reasoning = self.include_reasoning

        input_: None | str | Unset
        if isinstance(self.input_, Unset):
            input_ = UNSET
        else:
            input_ = self.input_

        input_upload_id: None | str | Unset
        if isinstance(self.input_upload_id, Unset):
            input_upload_id = UNSET
        elif isinstance(self.input_upload_id, UUID):
            input_upload_id = str(self.input_upload_id)
        else:
            input_upload_id = self.input_upload_id

        input_upload_ids: list[str] | None | Unset
        if isinstance(self.input_upload_ids, Unset):
            input_upload_ids = UNSET
        elif isinstance(self.input_upload_ids, list):
            input_upload_ids = []
            for input_upload_ids_type_0_item_data in self.input_upload_ids:
                input_upload_ids_type_0_item = str(input_upload_ids_type_0_item_data)
                input_upload_ids.append(input_upload_ids_type_0_item)

        else:
            input_upload_ids = self.input_upload_ids

        metadata: dict[str, Any] | None | Unset
        if isinstance(self.metadata, Unset):
            metadata = UNSET
        elif isinstance(self.metadata, AgentRunStreamRequestMetadataType0):
            metadata = self.metadata.to_dict()
        else:
            metadata = self.metadata

        replay_of_run_id: None | str | Unset
        if isinstance(self.replay_of_run_id, Unset):
            replay_of_run_id = UNSET
        elif isinstance(self.replay_of_run_id, UUID):
            replay_of_run_id = str(self.replay_of_run_id)
        else:
            replay_of_run_id = self.replay_of_run_id

        version_id: None | str | Unset
        if isinstance(self.version_id, Unset):
            version_id = UNSET
        else:
            version_id = self.version_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if include_commentary is not UNSET:
            field_dict["include_commentary"] = include_commentary
        if include_reasoning is not UNSET:
            field_dict["include_reasoning"] = include_reasoning
        if input_ is not UNSET:
            field_dict["input"] = input_
        if input_upload_id is not UNSET:
            field_dict["input_upload_id"] = input_upload_id
        if input_upload_ids is not UNSET:
            field_dict["input_upload_ids"] = input_upload_ids
        if metadata is not UNSET:
            field_dict["metadata"] = metadata
        if replay_of_run_id is not UNSET:
            field_dict["replay_of_run_id"] = replay_of_run_id
        if version_id is not UNSET:
            field_dict["version_id"] = version_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_run_stream_request_metadata_type_0 import (
            AgentRunStreamRequestMetadataType0,
        )

        d = dict(src_dict)
        include_commentary = d.pop("include_commentary", UNSET)

        include_reasoning = d.pop("include_reasoning", UNSET)

        def _parse_input_(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        input_ = _parse_input_(d.pop("input", UNSET))

        def _parse_input_upload_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                input_upload_id_type_0 = UUID(data)

                return input_upload_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        input_upload_id = _parse_input_upload_id(d.pop("input_upload_id", UNSET))

        def _parse_input_upload_ids(data: object) -> list[UUID] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                input_upload_ids_type_0 = []
                _input_upload_ids_type_0 = data
                for input_upload_ids_type_0_item_data in _input_upload_ids_type_0:
                    input_upload_ids_type_0_item = UUID(
                        input_upload_ids_type_0_item_data
                    )

                    input_upload_ids_type_0.append(input_upload_ids_type_0_item)

                return input_upload_ids_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[UUID] | None | Unset, data)

        input_upload_ids = _parse_input_upload_ids(d.pop("input_upload_ids", UNSET))

        def _parse_metadata(
            data: object,
        ) -> AgentRunStreamRequestMetadataType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                metadata_type_0 = AgentRunStreamRequestMetadataType0.from_dict(data)

                return metadata_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AgentRunStreamRequestMetadataType0 | None | Unset, data)

        metadata = _parse_metadata(d.pop("metadata", UNSET))

        def _parse_replay_of_run_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                replay_of_run_id_type_0 = UUID(data)

                return replay_of_run_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        replay_of_run_id = _parse_replay_of_run_id(d.pop("replay_of_run_id", UNSET))

        def _parse_version_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        version_id = _parse_version_id(d.pop("version_id", UNSET))

        agent_run_stream_request = cls(
            include_commentary=include_commentary,
            include_reasoning=include_reasoning,
            input_=input_,
            input_upload_id=input_upload_id,
            input_upload_ids=input_upload_ids,
            metadata=metadata,
            replay_of_run_id=replay_of_run_id,
            version_id=version_id,
        )

        agent_run_stream_request.additional_properties = d
        return agent_run_stream_request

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
