from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.run_settings_response_accepted_attachments_item import (
        RunSettingsResponseAcceptedAttachmentsItem,
    )
    from ..models.run_settings_response_metadata_keys_item import (
        RunSettingsResponseMetadataKeysItem,
    )
    from ..models.run_settings_response_metadata_type_0 import (
        RunSettingsResponseMetadataType0,
    )
    from ..models.run_settings_response_slack_form_type_0_item import (
        RunSettingsResponseSlackFormType0Item,
    )


T = TypeVar("T", bound="RunSettingsResponse")


@_attrs_define
class RunSettingsResponse:
    """
    Attributes:
        accepted_attachments (list[RunSettingsResponseAcceptedAttachmentsItem] | Unset): The input attachments the
            version accepts.
        allow_empty_input (bool | Unset):  Default: False.
        default_input (None | str | Unset):
        email_skips_parser_named_files (bool | Unset):  Default: False.
        input_ (None | str | Unset): A template_input trigger's input template.
        input_content_type (None | str | Unset):
        metadata (None | RunSettingsResponseMetadataType0 | Unset): Static metadata every run of the version carries.
        metadata_keys (list[RunSettingsResponseMetadataKeysItem] | Unset): The run metadata keys the version declares.
        prompt_model_auto_rollback_enabled (bool | Unset):  Default: False.
        prompt_model_auto_rollback_triggers (list[str] | None | Unset):
        prompt_model_auto_upgrade_strategy (str | Unset):  Default: 'none'.
        slack_form (list[RunSettingsResponseSlackFormType0Item] | None | Unset):
        slack_include_invoker_email (bool | Unset):  Default: False.
        slack_notify_failure_after_answer (bool | Unset):  Default: False.
        slack_visibility (str | Unset):  Default: 'channel'.
    """

    accepted_attachments: list[RunSettingsResponseAcceptedAttachmentsItem] | Unset = (
        UNSET
    )
    allow_empty_input: bool | Unset = False
    default_input: None | str | Unset = UNSET
    email_skips_parser_named_files: bool | Unset = False
    input_: None | str | Unset = UNSET
    input_content_type: None | str | Unset = UNSET
    metadata: None | RunSettingsResponseMetadataType0 | Unset = UNSET
    metadata_keys: list[RunSettingsResponseMetadataKeysItem] | Unset = UNSET
    prompt_model_auto_rollback_enabled: bool | Unset = False
    prompt_model_auto_rollback_triggers: list[str] | None | Unset = UNSET
    prompt_model_auto_upgrade_strategy: str | Unset = "none"
    slack_form: list[RunSettingsResponseSlackFormType0Item] | None | Unset = UNSET
    slack_include_invoker_email: bool | Unset = False
    slack_notify_failure_after_answer: bool | Unset = False
    slack_visibility: str | Unset = "channel"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.run_settings_response_metadata_type_0 import (
            RunSettingsResponseMetadataType0,
        )

        accepted_attachments: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.accepted_attachments, Unset):
            accepted_attachments = []
            for accepted_attachments_item_data in self.accepted_attachments:
                accepted_attachments_item = accepted_attachments_item_data.to_dict()
                accepted_attachments.append(accepted_attachments_item)

        allow_empty_input = self.allow_empty_input

        default_input: None | str | Unset
        if isinstance(self.default_input, Unset):
            default_input = UNSET
        else:
            default_input = self.default_input

        email_skips_parser_named_files = self.email_skips_parser_named_files

        input_: None | str | Unset
        if isinstance(self.input_, Unset):
            input_ = UNSET
        else:
            input_ = self.input_

        input_content_type: None | str | Unset
        if isinstance(self.input_content_type, Unset):
            input_content_type = UNSET
        else:
            input_content_type = self.input_content_type

        metadata: dict[str, Any] | None | Unset
        if isinstance(self.metadata, Unset):
            metadata = UNSET
        elif isinstance(self.metadata, RunSettingsResponseMetadataType0):
            metadata = self.metadata.to_dict()
        else:
            metadata = self.metadata

        metadata_keys: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.metadata_keys, Unset):
            metadata_keys = []
            for metadata_keys_item_data in self.metadata_keys:
                metadata_keys_item = metadata_keys_item_data.to_dict()
                metadata_keys.append(metadata_keys_item)

        prompt_model_auto_rollback_enabled = self.prompt_model_auto_rollback_enabled

        prompt_model_auto_rollback_triggers: list[str] | None | Unset
        if isinstance(self.prompt_model_auto_rollback_triggers, Unset):
            prompt_model_auto_rollback_triggers = UNSET
        elif isinstance(self.prompt_model_auto_rollback_triggers, list):
            prompt_model_auto_rollback_triggers = (
                self.prompt_model_auto_rollback_triggers
            )

        else:
            prompt_model_auto_rollback_triggers = (
                self.prompt_model_auto_rollback_triggers
            )

        prompt_model_auto_upgrade_strategy = self.prompt_model_auto_upgrade_strategy

        slack_form: list[dict[str, Any]] | None | Unset
        if isinstance(self.slack_form, Unset):
            slack_form = UNSET
        elif isinstance(self.slack_form, list):
            slack_form = []
            for slack_form_type_0_item_data in self.slack_form:
                slack_form_type_0_item = slack_form_type_0_item_data.to_dict()
                slack_form.append(slack_form_type_0_item)

        else:
            slack_form = self.slack_form

        slack_include_invoker_email = self.slack_include_invoker_email

        slack_notify_failure_after_answer = self.slack_notify_failure_after_answer

        slack_visibility = self.slack_visibility

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if accepted_attachments is not UNSET:
            field_dict["accepted_attachments"] = accepted_attachments
        if allow_empty_input is not UNSET:
            field_dict["allow_empty_input"] = allow_empty_input
        if default_input is not UNSET:
            field_dict["default_input"] = default_input
        if email_skips_parser_named_files is not UNSET:
            field_dict["email_skips_parser_named_files"] = (
                email_skips_parser_named_files
            )
        if input_ is not UNSET:
            field_dict["input"] = input_
        if input_content_type is not UNSET:
            field_dict["input_content_type"] = input_content_type
        if metadata is not UNSET:
            field_dict["metadata"] = metadata
        if metadata_keys is not UNSET:
            field_dict["metadata_keys"] = metadata_keys
        if prompt_model_auto_rollback_enabled is not UNSET:
            field_dict["prompt_model_auto_rollback_enabled"] = (
                prompt_model_auto_rollback_enabled
            )
        if prompt_model_auto_rollback_triggers is not UNSET:
            field_dict["prompt_model_auto_rollback_triggers"] = (
                prompt_model_auto_rollback_triggers
            )
        if prompt_model_auto_upgrade_strategy is not UNSET:
            field_dict["prompt_model_auto_upgrade_strategy"] = (
                prompt_model_auto_upgrade_strategy
            )
        if slack_form is not UNSET:
            field_dict["slack_form"] = slack_form
        if slack_include_invoker_email is not UNSET:
            field_dict["slack_include_invoker_email"] = slack_include_invoker_email
        if slack_notify_failure_after_answer is not UNSET:
            field_dict["slack_notify_failure_after_answer"] = (
                slack_notify_failure_after_answer
            )
        if slack_visibility is not UNSET:
            field_dict["slack_visibility"] = slack_visibility

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_settings_response_accepted_attachments_item import (
            RunSettingsResponseAcceptedAttachmentsItem,
        )
        from ..models.run_settings_response_metadata_keys_item import (
            RunSettingsResponseMetadataKeysItem,
        )
        from ..models.run_settings_response_metadata_type_0 import (
            RunSettingsResponseMetadataType0,
        )
        from ..models.run_settings_response_slack_form_type_0_item import (
            RunSettingsResponseSlackFormType0Item,
        )

        d = dict(src_dict)
        _accepted_attachments = d.pop("accepted_attachments", UNSET)
        accepted_attachments: (
            list[RunSettingsResponseAcceptedAttachmentsItem] | Unset
        ) = UNSET
        if _accepted_attachments is not UNSET:
            accepted_attachments = []
            for accepted_attachments_item_data in _accepted_attachments:
                accepted_attachments_item = (
                    RunSettingsResponseAcceptedAttachmentsItem.from_dict(
                        accepted_attachments_item_data
                    )
                )

                accepted_attachments.append(accepted_attachments_item)

        allow_empty_input = d.pop("allow_empty_input", UNSET)

        def _parse_default_input(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        default_input = _parse_default_input(d.pop("default_input", UNSET))

        email_skips_parser_named_files = d.pop("email_skips_parser_named_files", UNSET)

        def _parse_input_(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        input_ = _parse_input_(d.pop("input", UNSET))

        def _parse_input_content_type(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        input_content_type = _parse_input_content_type(
            d.pop("input_content_type", UNSET)
        )

        def _parse_metadata(
            data: object,
        ) -> None | RunSettingsResponseMetadataType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                metadata_type_0 = RunSettingsResponseMetadataType0.from_dict(data)

                return metadata_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | RunSettingsResponseMetadataType0 | Unset, data)

        metadata = _parse_metadata(d.pop("metadata", UNSET))

        _metadata_keys = d.pop("metadata_keys", UNSET)
        metadata_keys: list[RunSettingsResponseMetadataKeysItem] | Unset = UNSET
        if _metadata_keys is not UNSET:
            metadata_keys = []
            for metadata_keys_item_data in _metadata_keys:
                metadata_keys_item = RunSettingsResponseMetadataKeysItem.from_dict(
                    metadata_keys_item_data
                )

                metadata_keys.append(metadata_keys_item)

        prompt_model_auto_rollback_enabled = d.pop(
            "prompt_model_auto_rollback_enabled", UNSET
        )

        def _parse_prompt_model_auto_rollback_triggers(
            data: object,
        ) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                prompt_model_auto_rollback_triggers_type_0 = cast(list[str], data)

                return prompt_model_auto_rollback_triggers_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        prompt_model_auto_rollback_triggers = (
            _parse_prompt_model_auto_rollback_triggers(
                d.pop("prompt_model_auto_rollback_triggers", UNSET)
            )
        )

        prompt_model_auto_upgrade_strategy = d.pop(
            "prompt_model_auto_upgrade_strategy", UNSET
        )

        def _parse_slack_form(
            data: object,
        ) -> list[RunSettingsResponseSlackFormType0Item] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                slack_form_type_0 = []
                _slack_form_type_0 = data
                for slack_form_type_0_item_data in _slack_form_type_0:
                    slack_form_type_0_item = (
                        RunSettingsResponseSlackFormType0Item.from_dict(
                            slack_form_type_0_item_data
                        )
                    )

                    slack_form_type_0.append(slack_form_type_0_item)

                return slack_form_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                list[RunSettingsResponseSlackFormType0Item] | None | Unset, data
            )

        slack_form = _parse_slack_form(d.pop("slack_form", UNSET))

        slack_include_invoker_email = d.pop("slack_include_invoker_email", UNSET)

        slack_notify_failure_after_answer = d.pop(
            "slack_notify_failure_after_answer", UNSET
        )

        slack_visibility = d.pop("slack_visibility", UNSET)

        run_settings_response = cls(
            accepted_attachments=accepted_attachments,
            allow_empty_input=allow_empty_input,
            default_input=default_input,
            email_skips_parser_named_files=email_skips_parser_named_files,
            input_=input_,
            input_content_type=input_content_type,
            metadata=metadata,
            metadata_keys=metadata_keys,
            prompt_model_auto_rollback_enabled=prompt_model_auto_rollback_enabled,
            prompt_model_auto_rollback_triggers=prompt_model_auto_rollback_triggers,
            prompt_model_auto_upgrade_strategy=prompt_model_auto_upgrade_strategy,
            slack_form=slack_form,
            slack_include_invoker_email=slack_include_invoker_email,
            slack_notify_failure_after_answer=slack_notify_failure_after_answer,
            slack_visibility=slack_visibility,
        )

        run_settings_response.additional_properties = d
        return run_settings_response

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
