- Text-protocol tool calling for models without native function
  calling (fixes #31). Providers carry a `supports_native_tool_calls`
  capability flag; `--text-tool-calls`, `text_tool_calls: true` in
  `.hukix.json`, or `HUKIX_TEXT_TOOL_CALLS=1` clears it. A
  text-protocol model gets no `tools` payload: the system prompt
  carries the tool catalogue and one documented format (a fenced
  `tool_call` JSON block per call), history renders past calls as
  blocks and results as `[tool result: <name>]` text, and replies
  are parsed back into the internal tool-call format on all three
  providers (streaming buffers the protocol blocks instead of
  showing them). An unparseable block becomes a malformed call, so
  the loop's existing capped re-ask handles it and nothing
  unparseable executes. Native-tool models are completely
  unaffected. 10 new selftests, including a full scripted turn
  against a fake text-protocol model.
