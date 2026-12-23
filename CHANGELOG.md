# Changelog

## [1.12.0] - 2026-12-22

### Changed

- Sync the bundled OpenAPI spec, adding 5 paths and 11 schemas. The generated models gain `version_id`, `version_named`, `version_tag` and `version_was_live` on `AgentRunResponse`; `latest_change_id`, `live_change_id` and `run_settings` on `AgentDefinitionResponse`; and `change_id`, `live_change_id` and `version_warnings` on `AgentSummaryResponse`, `AcceptedAttachmentsResponse`, `MetadataKeysResponse` and `SlackTriggerConfigApiResponse`
- Move `LATEST_API_VERSION` to `2026-12-05`. A client built with `api_version=LATEST_API_VERSION` also opts into `2026-12-04` and `2026-12-05`: `get_non_manual_evaluation_summary()` raises `SeclaiAPIStatusError` with status 400 for a `start_date` after `end_date`, or after today (UTC) when `end_date` is omitted, rather than returning an all-zero summary; `update_agent_definition()`, and an `agent_definition` import that carries no `exported_at`, are refused when they newly enable provider tools, media generation or a cloud drive on a `prompt_call` whose model has no tool use, where older versions save them; and `list_models()` and `get_model()` list no tools for such a model
- Note API behavior that changed on every API version, whatever `Seclai-Version` a client sends: an API key bound to an organization member (formerly viewer) is refused with a 403 by `remove_agent_email_optout()`, `accept_governance_ai_plan()`, `decline_governance_ai_plan()`, `mark_model_alert_read()`, `mark_all_model_alerts_read()`, `create_experiment()`, `cancel_experiment()` and `delete_experiment()`; `cancel_agent_run()` with such a key now cancels a run that member started, where it was refused for every run, and is still refused with a 403 for any other; `create_experiment()` answers 429 when 10 experiments (3 on a trial) are already pending or running across the account and the organizations it pays for; `update_agent_definition()` also answers 409 when a newer version changed only a trigger's settings; and an agent-definition write is refused when it newly enables, on a `prompt_call`, built-in tools its model cannot use because it has no tool use, or, on a model with tool use, a provider tool the model does not support, alone or beside the step's other tools

### Added

- Add `list_agent_versions()`, `promote_agent_version()` and `list_agent_version_history()` to list an agent's versions, make one live, and list the moves of its live version and tags, returning `AgentVersionListResponse`, `AgentVersionPromoteResponse` and `AgentVersionLedgerResponse`. They, the tag methods below, naming a version other than `live` to run or read, and saving with `auto_promote` off require a plan with agent versioning; the API answers 403 without one
- Add `set_agent_version_tag()`, `remove_agent_version_tag()` and `list_version_tag_names()` to name a version with a tag such as `prod`, move or remove the tag, and list the names the account uses
- Accept `version_id` in the bodies of `run_agent()`, `run_streaming_agent()` and the helpers built on them, to run a version ID, a tag or `latest` instead of the live version, and as an option of `get_agent_definition()`, to read one
- Add the `version_id` filter to `list_agent_runs()`, `list_evaluation_results()`, `list_agent_evaluation_results()`, `list_evaluation_runs()` and `list_alerts()`, and as a key of the `search_agent_runs()` body, to keep only what ran on one version
- Add `auto_promote` and `expected_change_id` to `set_accepted_attachments()` and `set_metadata_keys()`, and as keys of the `update_agent()` and `set_slack_trigger_config()` bodies, to save a change to what a version holds without making it live, and to refuse it when a newer version exists. A version holds the workflow, the trigger settings a run reads and the model upgrade and rollback settings; other fields of those bodies, such as an agent's name or a Slack alias, take effect at once. `update_agent_definition()` accepts `auto_promote` as well
- Add `ApiVersion` members for `2026-12-04` and `2026-12-05`, so each can be selected without `allow_unknown_api_version`

### Fixed

- Document the `update_agent_definition()` body as the API takes it: `definition` and `expected_change_id`, the `latest_change_id` from `get_agent_definition()`. The docstring and the README named `change_id`

## [1.11.1] - 2026-11-27

### Changed

- Time out `run_agent()`, `list_agent_runs()`, `get_agent_run()`, `delete_agent_run()`, `list_sources()`, `get_content_detail()`, `delete_content()` and `list_content_embeddings()` when no `timeout` is passed to `Seclai(...)` or `AsyncSeclai(...)`, as most other methods do: after 30 seconds on the client the SDK builds, or after the timeout of a supplied `http_client`. They waited without limit. A `timeout` passed to the constructor still applies to them. `upload_file_to_source()` and `upload_file_to_content()` still wait without limit unless one is passed
- Stop `run_streaming_agent()` after a `done` event whose data decoded, as the server closes the stream after it; after a `done` whose data is not JSON it keeps reading. 1.11.0 read until the server closed the stream

### Fixed

- Apply a `timeout` passed to `Seclai(...)` or `AsyncSeclai(...)` to every method when an `http_client` is supplied. `request()`, the methods built on it, `upload_agent_input()`, `download_agent_run_attachment()`, `download_content_attachment()` and `download_source_export()` used the supplied client's own timeout instead
- Raise `SeclaiStreamingError` from `run_streaming_agent_and_wait()` when the server sends an `error` event, with the server's error text in the message and the latest snapshot in `run`, and when it sends a `timeout` event, with the latest snapshot in `run`. By default it returned the unfinished snapshot with no error, so a run that failed on the server came back looking like an unfinished success; with `raise_on_incomplete=True` it raised a generic error without the server's message
- Return the `done` run from `run_streaming_agent_and_wait()`, or with `return_on_result=True` the `result` one, when its lines were read before the connection was cut, rather than raising the `httpx` error. `run_streaming_agent()` likewise yields the event read so far at a cut (a cut JSON object shows as `{"raw": ...}`), then raises the error unless that event was a `done` whose data decoded
- Read a plain JSON reply to a streaming run as the run: `run_streaming_agent()` yields it as one `done` event, and `run_streaming_agent_and_wait()` returns it, or, with `raise_on_incomplete=True` and a run that has not finished (nor, with `return_on_result`, reported its result), raises `SeclaiStreamingError` with it in `run`. `run_streaming_agent()` yielded nothing, and `run_streaming_agent_and_wait()` raised `SeclaiStreamingError` with no snapshot
- Put the server's error text in the message of the `SeclaiStreamingError` that `run_streaming_agent()` raises for an `error` event, rather than the event's raw JSON data
- Check the `timeout` of `run_streaming_agent()` and `run_streaming_agent_and_wait()` when a chunk arrives, so an event that has begun arriving, including one in the first chunk after the `timeout`, is read on, at most until the first chunk that arrives more than one more `timeout` past the deadline, which is the last one read; each read can wait up to `timeout`. They stopped at the first line read after it passed, which dropped an event arriving then: `run_streaming_agent_and_wait()` could raise `SeclaiStreamingError` for a run whose `done` was arriving. When the timeout passes, `run_streaming_agent()` yields the event read so far (a cut JSON object shows as `{"raw": ...}`), then raises `SeclaiError` unless that event was a `done` whose data decoded. Time the caller spends handling a yielded event does not count against the timeout ([#23](https://github.com/seclai/seclai-python/issues/23))
- Keep any line break but CR, LF and CRLF (such as U+2028, U+2029, U+0085, `\x0b`, `\x0c` and `\x1c` to `\x1e`) inside an SSE data line from `run_streaming_agent()` and `run_streaming_agent_and_wait()`; only CR, LF and CRLF end a line. The stream was split at them, so an event whose data held one was cut short: `run_streaming_agent()` yielded it as `{"raw": ...}` and `run_streaming_agent_and_wait()` ignored it
- Strip exactly one space after the colon of an SSE data line in `run_streaming_agent()` and `run_streaming_agent_and_wait()`, as the SSE format does, rather than all leading whitespace, so an indented line of a text payload keeps its indentation
- Read a data line that arrived in full but without its line ending when the connection is then cut or the `timeout` passes, in `run_streaming_agent()` and `run_streaming_agent_and_wait()`. A `done` sent that way was dropped: `run_streaming_agent_and_wait()` raised the transport error instead of returning the run
- Skip a byte order mark (U+FEFF) opening the stream, and read a `data` or `event` line with no colon as that field with an empty value, in `run_streaming_agent()` and `run_streaming_agent_and_wait()`, as the SSE format says. A byte order mark hid the first event
- Stream without a time limit from `run_streaming_agent()` and `run_streaming_agent_and_wait()` on a client built with `timeout=None`, unless the call passes its own `timeout`. They raised `TypeError`

## [1.11.0] - 2026-11-27

### Changed

- Sync the bundled OpenAPI spec. It adds no paths or schemas; the generated models gain `include_commentary` on `AgentRunStreamRequest`, `aspect_ratios` on `GenerationTierResponse`, and the `cancelled` member of `PendingProcessingCompletedFailedStatus`, the `status` of an agent run, its steps and its attempts
- Move `LATEST_API_VERSION` to `2026-11-19`. A client built with `api_version=LATEST_API_VERSION` also opts into `2026-11-08` to `2026-11-19`: a run cancelled with `cancel_agent_run()` or `cancel_queued_email_runs()` ends with status `cancelled` rather than `failed`; `list_agent_examples()` reads `query` as what the agent should do and ranks entries by how well they match its words and meaning, best first, rather than listing only entries containing every word; `run_agent()`, `run_streaming_agent()` and the helpers built on them raise `SeclaiAPIStatusError` with status 409, and start no run, for an agent whose definition fails to validate, rather than returning the run already failed with the validation error as its cause; and `create_alert_config()` accepts the agent alert type `step_failure_continued`
- Stop `run_agent_and_poll()` at status `cancelled`, as it stops at `completed` and `failed`
- Note API behavior that changed on every API version, whatever `Seclai-Version` a client sends: `cancel_agent_run()` also cancels a `pending`, `waiting_human` or `waiting_scheduled` run, and cancelling a run started by another agent's `call_agent` step that is still waiting for it ends the outermost calling run, and every run below it that has not reported its result
- Describe a run's answer as the output of the step carrying `run_result`, as the API reference now does, in place of a `streaming_result` or `display_result` step: `include_reasoning` and `include_commentary` apply to a `prompt_call` whose `run_result` enables `show_reasoning` or `show_commentary`, and from `2026-11-04` a new or changed evaluation criterion's `step_id` must name the step carrying `run_result`

### Added

- Add `include_commentary` as an optional key of `AgentRunStreamRequest`, to receive `stream_commentary` events from `run_streaming_agent()` carrying the text a model on OpenAI's Responses API writes outside its final answer, for a `prompt_call` whose `run_result` enables `show_commentary`. `run_streaming_agent_and_wait()`, which keeps only the `init`, `result` and `done` events, removes it from the body before sending, as it does `include_reasoning`
- Add `range_start`, `range_end` and `range_suffix` to `download_agent_run_attachment()`, to fetch one byte range of the file, answered with 206 and `Content-Range`. A combination that is not one byte range (`range_end` without `range_start`, `range_suffix` with either, a negative value, a `range_suffix` of 0, an end before the start, or a value that is not an `int`, a `bool` included) raises `ValueError` without sending a request; a range that starts at or past the end of a non-empty file raises `SeclaiAPIStatusError` with status 416
- Add `headers` to `SeclaiAPIStatusError` and `SeclaiAPIValidationError`, the response headers of the failed request as `httpx.Headers`, empty when unknown. A 416 from a ranged `download_agent_run_attachment()` carries the file size in `Content-Range` (`bytes */<size>`)
- Add `ApiVersion` members for `2026-11-08`, `2026-11-09`, `2026-11-14` and `2026-11-19`, so each can be selected without `allow_unknown_api_version`

### Fixed

- Decode an agent run, step or attempt whose `status` is `cancelled`. An account pinned server-side to API version `2026-11-08` or later, or a client built with `allow_unknown_api_version=True`, got a `ValueError` from `get_agent_run()`, `run_agent_and_poll()` and the other methods returning one; `run_streaming_agent_and_wait()` instead dropped the `done` event and returned the earlier, unfinished snapshot, or with `raise_on_incomplete=True` raised `SeclaiStreamingError`

## [1.10.0] - 2026-11-05

### Changed

- Sync the bundled OpenAPI spec, adding 2 paths and 9 schemas. The typed models gain `result_reported_at` on an agent run and `alias` on the Slack trigger config and its update body
- Move `LATEST_API_VERSION` to `2026-11-04`. A client built with `api_version=LATEST_API_VERSION` also opts into `2026-11-02` and `2026-11-04`, which refuse requests that were accepted before: an agent-definition or sampling-rule write that references a metadata key no trigger declares is refused rather than declaring the key optional (400 from `update_agent_definition()`, 422 from `update_agent()` setting `sampling_config`); and each with a 400, `create_evaluation_result()` refuses `retry_triggered: true`, `update_agent()` refuses `evaluation_mode` `eval_and_retry`, and a new or changed evaluation criterion's `step_id` must name a `display_result` or `streaming_result` step
- Deprecate `input` in the `set_slack_trigger_config()` body. The API ignores the trigger's input template; a run's input is the text after `/seclai <alias>`, or the message the shortcut was used on. A body that still sets `input` is sent as before, and the generated `SetSlackTriggerConfigApiRequest` model keeps its `input_` attribute, documented as ignored
- Default `evaluation_mode` on the generated `AgentSummaryResponse` to `sample_and_flag`, as the API now declares, rather than `eval_and_retry`. A model built, or parsed from a payload, without `evaluation_mode` reports `sample_and_flag`
- Note API behavior that changed on every API version, whatever `Seclai-Version` a client sends: a run whose `metadata` has a custom key the trigger does not declare, or lacks a required one, is refused with a 400; an agent definition holding a `gate` or `retry` step is rejected (use `if_else`, or `repeat_until` to run steps again); the `agent_eval_fail` rollback trigger is accepted, never fires, and is no longer in the default rollback triggers (`governance_block` and `agent_run_failed` when none are set); and `max_retries` and `retry_on_failure` are accepted and have no effect
- Accept the generated `AcceptedAttachmentSlot` models, as well as dicts, in `set_accepted_attachments()`, so the slots a previous call returned can be edited and sent back
- Return the `result` snapshot from `run_streaming_agent_and_wait()` when the stream ends after the `event: result` the API now sends but before `done`, as the latest snapshot, rather than the `init` one

### Added

- Add `get_metadata_keys()` and `set_metadata_keys()` to read and replace the run metadata keys an agent trigger declares, returning `MetadataKeysResponse`. `set_metadata_keys()` takes dicts or the `MetadataKeyDeclaration` models `get_metadata_keys()` returns
- Add `get_knowledge_base_metadata_key_stats()` to count the item-metadata keys on a knowledge base's content per time window, returning `KnowledgeBaseMetadataKeyStats`
- Document `alias` in the `set_slack_trigger_config()` body, the name people type after `/seclai` to run the agent
- Add `ApiVersion` members for `2026-11-02` and `2026-11-04`, so each can be selected without `allow_unknown_api_version`
- Add `return_on_result` to `run_agent_and_poll()` and `run_streaming_agent_and_wait()`, to return as soon as a run reports its result (`result_reported_at` is set, or the `result` event arrives) instead of waiting for a terminal status or `done`. That run may still be in progress and can still fail
- Add `raise_on_incomplete` to `run_streaming_agent_and_wait()`. It raises `SeclaiStreamingError` when the stream ends, or is cut by a transport error such as `httpx.ReadError`, before the `done` event, instead of returning a run that has not finished or letting the `httpx` error through, with the latest snapshot in the error's `run`. It will become the default in the next major version
- Add `run` to `SeclaiStreamingError`, the latest run snapshot when `run_streaming_agent_and_wait()` times out, or with `raise_on_incomplete` gives up before `done`. The timeout error of `run_streaming_agent_and_wait()` is now this `SeclaiError` subclass; `run_streaming_agent()` still raises `SeclaiError`
- Export `Unset` and `UNSET` from `seclai`, to test for a response field the API omitted without importing a private module

### Fixed

- Return the run from a `done` event whose `event:` and `data:` lines `run_streaming_agent_and_wait()` had read when its `timeout` passed, even though the closing blank line had not arrived, rather than raising a timeout error
- Fetch the run with its step outputs in `run_agent_and_poll()` with `include_step_outputs=True` when the `run_agent()` response would already end the poll. A response that was already terminal was returned as is, without the step outputs asked for

## [1.9.0] - 2026-10-31

### Changed

- Sync the bundled OpenAPI spec, adding 2 paths and 8 schemas. The typed models gain the new fields, including `decision` on an agent run step, the run limits, `created_resources` and `solution_id` on an agent, `create_missing_resources` and `resource_bindings` on agent create, `apply_import_run_limits` and the `max_*` and `set_max_*` run limits on agent update, the `max_credits_per_period`, `spend_cap_action`, `spend_cap_delete_order` and `spend_cap_reached` spend-limit fields on a source and its update body, and `release_waiting_reason` on a content status
- Move `LATEST_API_VERSION` to `2026-10-28`. A client built with `api_version=LATEST_API_VERSION` also opts into it: an `if_else` or `switch` step's `output` is the result of the arm it took rather than the `{"branch": ...}` marker. The arm is in the step's `decision` on every version
- Make `agent_id` optional on `get_non_manual_evaluation_summary()`, as the API declares it. Leave it out for the account-wide summary

### Added

- Add `list_agent_examples()` to list the agent gallery, filtered by `query` and `use_case`. Pass an entry's `key` as `agent_template` to `create_agent()`
- Add `set_slack_trigger_config()` to configure an agent's `SLACK_COMMAND` trigger
- Add the query filters the API declares to existing list methods, each sent only when given: `status`, `flagged_only`, `time_from` and `time_to` on `list_evaluation_results()`; those and `step` on `list_agent_evaluation_results()`; `status`, `step`, `time_from` and `time_to` on `list_evaluation_runs()`; `started_after` on `list_compatible_runs()`; `days`, `start_date` and `end_date` on `get_non_manual_evaluation_summary()` and `get_memory_bank_stats()`; `limit` and `offset` on `get_ai_assistant_memory_bank_history()` and `get_memory_bank_ai_last_conversation()`; `limit` on `list_governance_ai_conversations()`; `agent_id`, `source_connection_id`, `time_from` and `time_to` on `list_alerts()`; `agent_id`, `source_connection_id` and `scope` on `list_alert_configs()`; `organization_id` and `include_defaults` on `list_organization_alert_preferences()`; `agent_id` and `unread_only` on `list_model_alerts()`; `type` on `list_memory_banks()`; `search` on `list_solutions()`; `supports_input_media` and `supports_output_media` on `list_models()`; and `require_tool_use`, `require_structured_output`, `require_thinking`, `min_context_tokens` and `min_output_tokens` on `get_model_recommendations()`
- Add an `ApiVersion` member for `2026-10-28`, so it can be selected without `allow_unknown_api_version`

## [1.8.0] - 2026-10-21

### Changed

- Sync the bundled OpenAPI spec, adding 6 paths and 10 schemas. The typed models gain the new fields, including `accepted_attachments` on agent create and definition requests and on the attachment-reference contract, `trigger_id` on an agent, `include_reasoning` on a streaming run, `run_on_attachment_mismatch` on an email trigger, the `cloud_drive_*`, `document_images`, `email_allowed_senders`, `feed_attachments` and `email_address` source fields, `held_for_review` on a content status, `skipped_attachments` on a content item, `error` on `NonManualEvaluationSummaryResponse` and `NonManualEvaluationModeStatResponse`, and `status` on `TestDraftEvaluationResponse`
- Move `LATEST_API_VERSION` to `2026-10-21`. A client built with `api_version=LATEST_API_VERSION` also opts into `2026-10-05` to `2026-10-21`: a content item held for review reports `content_status` `completed` rather than `failed` (read `held_for_review` instead), `create_source()` and `update_source()` refuse an unknown `media_types` kind, or any on a source other than a website or RSS feed, with a 400, `create_source()` refuses `polling_max_items` on a source other than an RSS feed with a 400, `upload_agent_input()` accepts any file type, `ready` at once, `get_non_manual_evaluation_summary()` leaves results whose evaluator returned no verdict out of `failed` and the pass and failure rates (read `error` instead), `get_evaluation_criteria_summary()` averages `average_score` over passed and failed results only, and `test_draft_evaluation()` returns `score` and `passed` as `None` for an `error` result instead of 0.5 and `False`
- Make `input` and `metadata` optional keys of `AgentRunStreamRequest`, and let `metadata` be `None`, as the API schema does. A run on an uploaded file no longer needs `"input": None, "metadata": {}` as filler to satisfy a type checker

### Added

- Add `list_content_attachments()`, `get_content_attachment()`, `list_content_attachment_embeddings()` and `download_content_attachment()` to read the files attached to a content item, with their indexing status. The first three return the generated `ContentAttachmentsListResponse`, `ContentAttachmentDetailResponse` and `ContentEmbeddingsListResponse` models; the download returns a streaming `httpx.Response` the caller closes. `get_content_attachment()` sends `start` and `end` only when given, including `end=0`
- Add `set_accepted_attachments()` to declare the input attachments an agent trigger accepts, returning `AcceptedAttachmentsResponse`
- Add `list_email_source_rejections()` to list the mail an email content source refused, and why, returning `EmailSourceRejectionListResponse`
- Add `include_reasoning`, `input_upload_id`, `input_upload_ids` and `replay_of_run_id` as optional keys of `AgentRunStreamRequest`. `include_reasoning` asks `run_streaming_agent()` for `stream_reasoning` events; `run_streaming_agent_and_wait()`, which keeps only the `init` and `done` events, removes it from the body before sending
- Add `ApiVersion` members for `2026-10-05`, `2026-10-13`, `2026-10-16`, `2026-10-18`, `2026-10-19` and `2026-10-21`, so each can be selected without `allow_unknown_api_version`

### Fixed

- Make the generated `InsufficientCreditsResponse` read the 402 body the API sends, `{"error": {"code", "message", "account_id"}}`. It expected `{"detail": {"error": ...}}`, so `from_dict` raised `KeyError` on a real body. `run_agent()` was unaffected: it raises `SeclaiAPIStatusError` before the model is read
- Release the connection and raise `SeclaiAPIStatusError` from `download_agent_run_attachment()` and `download_source_export()` when reading an error response's body fails. The connection leaked, and the caller got the transport error instead of the status. The status error has no response text and keeps the transport error as its `__cause__`
- Raise `SeclaiAPIStatusError` from `run_streaming_agent()` and `run_streaming_agent_and_wait()` when reading an error response's body fails, with the transport error as its `__cause__`. The caller got the transport error, or `SeclaiError` for a read timeout, instead of the status
- Correct the streaming-download examples of `download_agent_run_attachment()` and `download_source_export()`. They closed the response with `with response:`, which raises `TypeError` because an `httpx.Response` is not a context manager; they now close it in a `finally` block

## [1.7.2] - 2026-10-05

### Fixed

- Apply a `timeout` passed to `Seclai(...)` or `AsyncSeclai(...)` to `run_agent()`, `list_agent_runs()`, `get_agent_run()`, `delete_agent_run()`, `list_sources()`, `get_content_detail()`, `delete_content()`, `list_content_embeddings()`, `upload_file_to_source()` and `upload_file_to_content()`. They sent through a second HTTP client that had no timeout, so the value was ignored and a stalled connection never returned. Without a `timeout` argument they still wait without limit: the 30-second default does not apply to them, so an upload that worked before still does
- Send those ten methods through a supplied `http_client`. They ignored it, so its transport, proxy, certificates, default headers and `base_url` did not apply to them, and they went to `SECLAI_API_URL` whatever its `base_url` said. Its timeout still does not apply to them. A supplied client with no `base_url` still reaches the Seclai API from these methods, as it did before
- Apply the unknown-version guard on each of those ten calls to a `Seclai-Version` in a supplied `http_client`'s default headers, which they now send. A value set on the client after `Seclai(...)` was built, and that this release was not built against, raises `SeclaiConfigurationError` unless `allow_unknown_api_version=True`

## [1.7.1] - 2026-10-05

### Changed

- Raise `SeclaiError` from every version-gated list method when a 200 response is not a list: an error-shaped object, text, `null` or an empty body. Most of these methods returned such a body unchanged, and `list_evaluation_criteria()` and `list_run_evaluation_results()` returned `[]` for an empty one
- Read `{"data": null}` as an empty list in every version-gated list method: a list method returns `[]` and a dict method holds `[]` under its documented key. Most of them returned `{"data": None}` unchanged
- Return `{key: [...]}`, under the method's documented key, from a dict-returning version-gated list method that is answered with a bare array. It returned the array, except from `list_evaluation_criteria_page()` and `list_run_evaluation_results_page()`, which already wrapped it
- Change when `paginate()` stops. It now also stops after a page that reports `pagination.has_next` as false or that reaches the `total` the body reports, so a walk whose last page is full can make one request fewer, and after a page holding more than `limit` items unless the body says more exist. A page identical to the one before it is not yielded: the walk raises `SeclaiError` if that page reports more items, and ends if it reports no paging information. Two consecutive pages that are legitimately identical are treated the same way
- Raise `ValueError` from `paginate()` when `limit` is not a positive integer, before any request

### Fixed

- Return the list from `get_agent_callers()`, `list_inbound_email_rejections()`, `list_solution_conversations()`, `list_governance_ai_conversations()`, `list_models()`, `list_memory_bank_templates()` and `get_agents_using_memory_bank()` when `api_version` is `2026-07-27` or later. They returned the `{data, pagination}` object, four of them from a method annotated `list`
- Keep the items under the documented key when `api_version` is `2026-07-27` or later, in `list_knowledge_bases()`, `list_memory_banks()`, `list_agent_email_optouts()`, `list_blocked_email_senders()`, `set_auto_block_mode()`, `list_organization_alert_preferences()`, `list_email_domains()`, `list_alert_configs()`, `list_model_alerts()`, `list_experiments()`, `get_generation_tiers()`, `list_embedding_models()` and `list_reranker_models()`. The items were only under `data`, so `result["knowledge_bases"]` raised `KeyError`. `data` and `pagination` are still present
- Fill the flat `total`, `page` and `limit` a method documents from `pagination` when `api_version` is `2026-07-27` or later. They were absent from the four evaluation listings, the knowledge-base and memory-bank listings and every listing with a `total`
- Declare `attrs` as a runtime dependency. The generated client imports it, so `import seclai` failed with `ModuleNotFoundError` unless another installed package happened to provide `attrs`
- End `paginate()` on an endpoint that ignores `page` and `limit`. `client.paginate("GET", "/alerts/configs", items_key="configs")` never ended on the default API version once an account had 50 alert configs
- Raise `SeclaiError` from `paginate()` when an endpoint that pages by `offset` is walked with the default `param_style="page"` on the default API version. Every request returned the first page, so the walk never ended
- Send one `authorization` and one `x-account-id` on the first typed-method call, such as `list_sources()` or `run_agent()`, when the client uses a bearer-token provider or an SSO profile and `default_headers` spells either header in another case. Both values were sent on that call; later calls sent only the resolved credential, which is now the one sent every time
- Apply the unknown-version guard to a `Seclai-Version` in the default headers of a supplied `http_client`, at construction and on each request. This is a new rejection: a value this release was not built against was sent unchecked and now raises `SeclaiConfigurationError`, as the same value in `default_headers` does. `allow_unknown_api_version=True` permits any value
- Correct the documentation of `list_alert_configs()`: on the default API version it ignores `page` and `limit` and returns every configuration. The README said it paged

## [1.7.0] - 2026-10-05

_Documentation-only release: the `content_version_ids` guidance of `list_source_contents()` now says to keep a request to about 100 ids, since they travel in the query string._

## [1.6.0] - 2026-10-04

### Changed

- Sync the bundled OpenAPI spec, adding 10 paths and 18 schemas. The typed models gain the new response fields, including `attachments` on a run and on each step
- Move `LATEST_API_VERSION` to `2026-10-03`

### Added

- Add `list_cloud_drives()`, `get_cloud_drive()`, `update_cloud_drive()`, `disconnect_cloud_drive()`, `delete_cloud_drive()`, `list_cloud_drive_providers()`, `get_agents_using_cloud_drive()` and `list_cloud_drive_rejections()` for cloud-drive connections. The list methods return the items on either response shape
- Add `list_source_contents()` and `get_source_content_status()` to read the indexing status of a source's content, keyed by the `content_version_id` the upload methods return
- Add `list_embedding_models()` and `list_reranker_models()`, with the pricing and defaults that sit beside each list
- Add `ApiVersion` members for `2026-08-03`, `2026-08-21`, `2026-09-28`, `2026-09-30` and `2026-10-03`, so each can be selected without `allow_unknown_api_version`
- Add a `param_style` argument to `paginate()` for endpoints that page by `offset` rather than `page`

### Fixed

- Read the body of an error response in the streaming methods. A 422 from `run_streaming_agent_and_wait()` escaped as `httpx.ResponseNotRead`, a 422 from `run_streaming_agent()` lost its field-level detail, and every streaming error had an empty `response_text`
- Raise `SeclaiAPIStatusError` on a 422 whose `detail` is a plain string, from every method including the typed ones and the uploads. Decoding it as field-level validation raised `ValueError` from inside the generated models
- Apply the unknown-version guard to a `Seclai-Version` passed in a per-request `headers` argument, on `request()` and the streaming methods. Any value was sent
- Replace a header case-insensitively when a per-request `headers` argument or the auth layer supplies one the client already set. Both spellings were sent
- Yield the items from `paginate()` when the endpoint answers with a bare array, or under `data` while a per-resource `items_key` was given. It yielded nothing in both cases, and now raises `SeclaiError` on a shape it cannot read
- Copy `default_headers` at construction. Mutating the mapping afterwards put an unvalidated `Seclai-Version` on the wire
- Reject an empty `Seclai-Version` in `default_headers`. It was read as absent, sent anyway, and suppressed `api_version`

## [1.5.0] - 2026-07-27

### Changed

- Document the version-gated top-level key on `list_alert_configs()`, `list_model_alerts()`, `list_experiments()` and `get_generation_tiers()`. All four flip from a per-resource key to the canonical `{data, pagination}` envelope once `api_version` is `2026-07-27` or later
- Note on `get_non_manual_evaluation_summary()` that `agent_id` scoping is part of the `2026-07-27` changeset. On the legacy baseline the API ignores it and returns the account-wide rollup, which is indistinguishable from a scoped result in the payload
- Accept either wire shape from `list_run_evaluation_results()`, and return the results rather than an envelope. It was annotated `dict` while the default API returns a bare array
- Stop sending `severity` from `list_alerts()`. `GET /alerts` declares no such filter, so it never filtered, and it becomes a 422 once `api_version` is `2026-07-27` or later. The argument is still accepted and ignored
- Accept either wire shape from `list_evaluation_criteria()`. The endpoint answers with a bare list by default and the canonical `{data, pagination}` envelope once opted in, so the client reads both and keeps returning a list
- Sync the bundled OpenAPI spec with the API fixes found while updating the SDKs: `agent_id` is now declared on the non-manual evaluation summary, and `page`/`limit` on the evaluation and alert-config listings

### Added

- Add the `ApiVersion` string enum plus `DEFAULT_API_VERSION` and `LATEST_API_VERSION`. An `api_version` this release was not built against raises `SeclaiConfigurationError`, since a newer version can reshape responses this client would mis-decode; pass `allow_unknown_api_version=True` to override
- Add `list_evaluation_criteria_page()` and `list_run_evaluation_results_page()` for the canonical `{data, pagination}` envelope, which those endpoints emit once `api_version` is `2026-07-27` or later
- Add an `api_version` client option, sent as the `Seclai-Version` header, opting into dated API changes released on or before that date. Omitted by default, so upgrading the SDK alone never changes response shapes
- Add `get_api_version()` and `update_api_version()` to read the version a request resolves to and to pin or clear the account's version. `update_api_version()` applies the same unknown-version guard as the client option, since the pin is account-wide and affects every header-less caller
- Add `unwrap_items()`, which reads a version-gated list response in either shape so a call site does not have to branch on the API version

### Fixed

- Validate the `Seclai-Version` that survives the header merge, and drop every differently-cased duplicate. Two spellings in `default_headers` previously bypassed the guard and put two values on the wire
- Validate a `Seclai-Version` supplied through `default_headers`, not just the `api_version` argument. `default_headers` is applied last so it wins, which left the unknown-version guard one header away from being bypassed
- Raise `SeclaiAPIValidationError` rather than a bare `SeclaiAPIStatusError` on a 422 from any method built on `request()` — most of the SDK. Only the generated-client path distinguished the two, so field-level validation detail was being discarded everywhere else
- Send `step_type` from `get_agent_ai_conversation_history()`, along with `step_id`, `limit` and `offset`. The API marks `step_type` required and the method had no way to supply it, so every call answered 422. Omitting it now raises `ValueError` naming the argument instead of deferring to a 422 naming the wire parameter
- Raise from `unwrap_items()` on a list response in a shape the client cannot read, rather than returning `[]`. Reporting "no results" for an unrecognised envelope is indistinguishable from a genuinely empty page
- Floor the `list_model_alerts()` page translation at zero. `offset` is declared `minimum: 0`, so `page=0` turned a previously-ignored parameter into a hard 422
- Paginate `list_model_alerts()` with the `offset` the endpoint declares instead of `page`, which it does not accept — every page after the first returned page 1
- Request `GET /sources` rather than `GET /sources/`. The trailing-slash form is no longer declared by the API
- Send `q` rather than `query` from `search()`. The API requires `q`, so every search call had been failing validation since 1.1.0
- Cancel a run with `DELETE /agents/runs/{run_id}`. `cancel_agent_run()` posted to `/agents/runs/{run_id}/cancel`, a path the API has never exposed, so cancelling always failed

## [1.4.0] - 2026-07-25

### Changed

- Sync the bundled OpenAPI spec, adding 22 paths and 22 schemas

### Added

- Add `get_me()` returning the authenticated user's account id and organization memberships
- Add `disable_agent()`, `enable_agent()`, and `get_agent_callers()` to pause and resume an agent across every trigger path
- Add `set_email_trigger_config()` to set the alias, sender allowlist, and inbound-handling flags on an `EMAIL_RECEIVED` trigger
- Add agent-email opt-out methods `list_agent_email_optouts()` and `remove_agent_email_optout()`
- Add inbound sender blocklist methods `list_blocked_email_senders()`, `block_email_sender()`, `unblock_email_sender()`, and `set_auto_block_mode()`
- Add inbound-email observability methods `list_inbound_email_rejections()`, `get_inbound_email_status()`, `cancel_queued_email_runs()`, and `resume_inbound_email()`
- Add email domain management: `list_email_domains()`, `add_email_domain()`, `remove_email_domain()`, `verify_email_domain()`, `set_primary_email_domain()`, `use_shared_email_domain()`, `send_email_domain_test_email()`, and `get_dmarc_summary()`
- Add `get_generation_tiers()` mapping each media-generation modality and tier to its model and cost
- Add `search_docs()` for keyword or semantic search over the Seclai documentation

## [1.3.0] - 2026-06-05

### Added

- Add `get_agent_attachment_references()` to read an agent's static attachment-reference contract before staging uploads ([#9](https://github.com/seclai/seclai-python/pull/9))
- Add `download_agent_run_attachment()` for a file emitted by a run step ([#9](https://github.com/seclai/seclai-python/pull/9))
- Add `delete_experiment()` to soft-delete a model playground experiment ([#9](https://github.com/seclai/seclai-python/pull/9))

## [1.2.0] - 2026-05-22

### Added

- Add `preview_import_agent()` to dry-run an agent definition import and surface unresolved entity refs ([#8](https://github.com/seclai/seclai-python/pull/8))

## [1.1.4] - 2026-04-24

### Added

- Add `list_models()` and `get_model()` for the model catalog ([#7](https://github.com/seclai/seclai-python/pull/7))
- Add model playground methods `list_experiments()`, `create_experiment()`, `get_experiment()`, and `cancel_experiment()` ([#7](https://github.com/seclai/seclai-python/pull/7))

## [1.1.3] - 2026-04-02

### Added

- Add `export_agent()` returning a portable JSON snapshot of an agent definition ([#6](https://github.com/seclai/seclai-python/pull/6))

## [1.1.2] - 2026-03-27

### Changed

- Default the SSO domain, client id, and region so a profile only needs `sso_account_id` ([#5](https://github.com/seclai/seclai-python/pull/5))

### Added

- Add `GET /me` to the bundled OpenAPI spec; the corresponding `get_me()` client method arrived in 1.4.0 ([#5](https://github.com/seclai/seclai-python/pull/5))

## [1.1.1] - 2026-03-26

### Added

- Add OAuth SSO authentication with `~/.seclai/config` profiles, an on-disk token cache, and automatic refresh ([#4](https://github.com/seclai/seclai-python/pull/4))
- Add an `account_id` option, sent as the `X-Account-Id` header, to switch organization account context ([#4](https://github.com/seclai/seclai-python/pull/4))

## [1.1.0] - 2026-03-23

### Added

- Expand endpoint coverage to knowledge bases, memory banks, sources, source exports, embedding migrations, content, solutions, alerts, governance, evaluations, and the AI assistants ([#3](https://github.com/seclai/seclai-python/pull/3))
- Add `run_streaming_agent()`, an async generator yielding every SSE event of a run ([#3](https://github.com/seclai/seclai-python/pull/3))
- Add `run_agent_and_poll()` for environments where SSE is impractical ([#3](https://github.com/seclai/seclai-python/pull/3))
- Add `paginate()` to iterate a paginated endpoint automatically ([#3](https://github.com/seclai/seclai-python/pull/3))
- Add `search()` across all resource types in an account ([#3](https://github.com/seclai/seclai-python/pull/3))

## [1.0.6] - 2026-01-30

### Added

- Add `upload_file_to_content()` to replace existing content with a file upload ([`e0d353a`](https://github.com/seclai/seclai-python/commit/e0d353a))
- Add a `metadata` argument to the upload methods ([`e0d353a`](https://github.com/seclai/seclai-python/commit/e0d353a))

### Fixed

- Correct type annotations on the upload and content methods ([`206e020`](https://github.com/seclai/seclai-python/commit/206e020))

## [1.0.5] - 2026-01-27

### Changed

- Accept a run id alone in `get_agent_run()` and `delete_agent_run()`; the agent id is no longer required ([`51926b8`](https://github.com/seclai/seclai-python/commit/51926b8))

## [1.0.4] - 2026-01-27

### Added

- Add an `include_step_outputs` argument to `get_agent_run()` ([`d3b4501`](https://github.com/seclai/seclai-python/commit/d3b4501))

## [1.0.3] - 2026-01-27

### Added

- Add `run_streaming_agent_and_wait()` to block until a streaming run completes ([`f7850df`](https://github.com/seclai/seclai-python/commit/f7850df))

### Fixed

- Drop the `/api` prefix from request paths so they match the deployed API ([`4a33852`](https://github.com/seclai/seclai-python/commit/4a33852))
- Correct the file upload endpoint ([`ea50e25`](https://github.com/seclai/seclai-python/commit/ea50e25))

## [1.0.2] - 2026-01-12

### Removed

- Remove build artifacts that had been committed to the repository ([`d946d55`](https://github.com/seclai/seclai-python/commit/d946d55))

## [1.0.1] - 2026-01-12

### Added

- Add a documentation homepage link to the package metadata ([`cc8e28f`](https://github.com/seclai/seclai-python/commit/cc8e28f))

## [1.0.0] - 2026-01-12

_Stable release. Packaging, CI, and documentation deployment only; no API changes since 0.0.1._

## [0.0.1] - 2026-01-12

_Initial release._

[1.12.0]: https://github.com/seclai/seclai-python/releases/tag/1.12.0
[1.11.1]: https://github.com/seclai/seclai-python/releases/tag/1.11.1
[1.11.0]: https://github.com/seclai/seclai-python/releases/tag/1.11.0
[1.10.0]: https://github.com/seclai/seclai-python/releases/tag/1.10.0
[1.9.0]: https://github.com/seclai/seclai-python/releases/tag/1.9.0
[1.8.0]: https://github.com/seclai/seclai-python/releases/tag/1.8.0
[1.7.2]: https://github.com/seclai/seclai-python/releases/tag/1.7.2
[1.7.1]: https://github.com/seclai/seclai-python/releases/tag/1.7.1
[1.7.0]: https://github.com/seclai/seclai-python/releases/tag/1.7.0
[1.6.0]: https://github.com/seclai/seclai-python/releases/tag/1.6.0
[1.5.0]: https://github.com/seclai/seclai-python/releases/tag/1.5.0
[1.4.0]: https://github.com/seclai/seclai-python/releases/tag/1.4.0
[1.3.0]: https://github.com/seclai/seclai-python/releases/tag/1.3.0
[1.2.0]: https://github.com/seclai/seclai-python/releases/tag/1.2.0
[1.1.4]: https://github.com/seclai/seclai-python/releases/tag/1.1.4
[1.1.3]: https://github.com/seclai/seclai-python/releases/tag/1.1.3
[1.1.2]: https://github.com/seclai/seclai-python/releases/tag/1.1.2
[1.1.1]: https://github.com/seclai/seclai-python/releases/tag/1.1.1
[1.1.0]: https://github.com/seclai/seclai-python/releases/tag/1.1.0
[1.0.6]: https://github.com/seclai/seclai-python/releases/tag/1.0.6
[1.0.5]: https://github.com/seclai/seclai-python/releases/tag/1.0.5
[1.0.4]: https://github.com/seclai/seclai-python/releases/tag/1.0.4
[1.0.3]: https://github.com/seclai/seclai-python/releases/tag/1.0.3
[1.0.2]: https://github.com/seclai/seclai-python/releases/tag/1.0.2
[1.0.1]: https://github.com/seclai/seclai-python/releases/tag/1.0.1
[1.0.0]: https://github.com/seclai/seclai-python/releases/tag/1.0.0
[0.0.1]: https://github.com/seclai/seclai-python/releases/tag/0.0.1
