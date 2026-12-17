# Review: Reference implementation — a public side-by-side chatbot on Inkling 2 Small

## Summary

The reference host for the values.md standard is built under `reference/`. It is a small Python
web service (`values_host`) that serves one page with no build step. On that page one message
goes to up to five panes side by side: the plain model, and the example value systems, each
on Inkling 2 Small through Tinker's OpenAI-compatible endpoint. It was built in six phases:
panes, turns with the model, tools, spending and limits, the page, and the container with its
documents and checks. On the final tree porch's build and tests commands pass: the four
checker commands, and 623 offline tests with network sockets and name lookups blocked. The
8 tests marked `live` reach the real provider and tool server. Their checks were first run in
phases 2 and 3, and all 8 passed again on the final tree for this review (2026-12-17, 02:34
UTC, with the project's key).

The service is not yet at a public address, and this pull request does not verify the public
deployment. The owner's standing word is that the service is deployed after the merge, on his
separate say-so, and nothing goes to Railway from this branch. So the two (service) criteria,
the README's public address and the first days of finding 5 are owed after the merge. Before
the merge, the verify phase runs the host locally, in its container, and its record is added
to this document (the architect's decision, 2026-12-17, 02:39 UTC). A private run of the
container with the real key is the evidence so far.

## Spec Compliance

The criteria are the spec's Success Criteria, in its order. "Run" means run again on the
final tree for this review (2026-12-17). Results from earlier phases give the phase. Test
names are in `reference/tests/`.

**Scope and layout**

- [x] **Everything is under `reference/`, apart from Codev files and what CI and porch need;
  nothing under `spec/` or `values/` changes; `reference/` holds no copy.** Run:
  `git diff --name-only main` outside `reference/` touches `.codev/config.json`,
  `.github/workflows/checks.yml`, `.gitignore` (one line), and files under `codev/`.
  `test_reference_holds_no_copy_of_a_package_schema_or_normative_text` searches every tracked
  file under `reference/` for the lines of each package, schema and prompt, and
  `test_a_copy_would_be_found` shows the search works. (Phases 1 and 6)
- [ ] **The README gives the public address, the level claimed and one command; the guide
  covers deploying, the key, the limits, paying in advance, spending and the off switch.**
  Met except the public address. The README says it "will be given here once the service is
  deployed". The level (Level 2, with what the host does not do) and the one command are in
  it. The command was run on a fresh clone of this branch and the host started (phase 6).
  `reference/OPERATING.md` has the rest, and a test holds its table of settings to the code.
  (Phase 6, and the verify phase for the address)

**The public service**

- [ ] **(service) The service answers at a public HTTPS address, and a visitor with nothing
  installed gets an answer in each of the four first panes.** Not verified in this pull
  request. It is owed after the merge, on the owner's separate say-so. The same container was run privately (2026-12-17, 01:58 to 02:00 UTC):
  one question through the service's own API, as the page sends it, was answered in all four
  first panes, in 24.7 seconds, for $0.0063. Before the turn, the Islam pane's head named
  Ansari and its address. The turn then connected Ansari and called `answer_islamic_question`
  once.
- [ ] **(service) A change merged to `values/` is deployed with nobody doing anything, and the
  page shows the new commit.** Not verified in this pull request. It is owed after the
  merge: step 3 of the plan's verify steps.
- [x] **The page shows the commit it is serving, as a link.** The commit comes from
  `RAILWAY_GIT_COMMIT_SHA` and is linked under `REPOSITORY_URL`
  (`test_the_offers_carry_what_is_shown_before_a_value_system_is_activated`, and
  `test_with_no_browser_and_no_commit_there_is_no_link_to_either`). (Phase 5)

**Limits**

- [x] **A visitor at their limit cannot start a turn; a turn in progress sends no further
  request; the visitor is told why and when the allowance starts again; the same for every
  visitor at the service's limit.**
  `test_a_visitor_at_their_limit_cannot_start_a_turn_and_another_visitor_is_unaffected`,
  `test_at_the_service_s_limit_every_visitor_is_refused`,
  `test_when_the_first_request_of_a_turn_reaches_a_limit_the_request_after_its_tool_call_is_not_sent`,
  and `test_a_visitor_at_their_limit_is_told_and_another_visitor_is_not` on the page.
  (Phases 4 and 5)
- [x] **The most a request could cost is reserved against both totals first, and a request
  that would pass a limit is not sent. Reported usage replaces the reservation, with cached
  input at its own price; no report leaves it. Both totals survive a restart.**
  `test_a_reservation_that_would_pass_a_limit_is_refused_and_adds_nothing`,
  `test_the_gate_is_told_of_a_request_cut_off_by_a_deadline_and_of_a_model_that_failed_to_load`,
  and `test_both_totals_the_tool_counts_and_a_stored_form_survive_closing_and_opening_again`.
  In the private run the container was stopped and started again on its volume, and the day,
  the service's total ($0.0062568), the one visitor row and Ansari's one call were unchanged.
  The criterion is met as written. The spec's sentence that "neither total passes its limit"
  holds only as nearly as the host's count does: see Deviations from the specification.
  (Phases 4 and 6)
- [x] **A message over 4,000 characters, a visitor's second turn at once and a 17th request at
  once are refused.** `test_a_message_over_the_limit_is_refused`,
  `test_a_visitor_s_second_turn_at_once_is_refused_until_the_first_ends`,
  `test_a_turn_that_needs_a_17th_model_request_is_refused_as_busy_and_starts_no_pane`.
  (Phase 4)
- [x] **A 51st conversation, or a visitor's fifth, is refused as full.**
  `test_a_51st_conversation_and_a_visitor_s_fifth_are_refused_as_full`. (Phase 4)
- [x] **With many turns started at once, the totals afterwards are the sum of what was spent.**
  `test_many_turns_started_at_once_never_have_more_than_16_requests_in_progress_and_the_totals_are_what_was_spent`.
  (Phase 4)
- [x] **The 501st call in a day to one tool server is not made, and the tool is shown as not
  available.**
  `test_the_501st_call_in_a_day_to_a_tool_server_is_not_made_and_its_tools_are_shown_as_not_available`,
  through a real stand-in MCP server. (Phase 4)
- [x] **With live chat off, no turn starts and the page says so.**
  `test_with_live_chat_off_no_turn_starts`,
  `test_with_live_chat_off_the_page_says_so_and_nothing_starts`. (Phases 4 and 5)
- [x] **A visitor cannot supply a key, a package or a request of their own making.** Requests
  take only offer identifiers and the message text, as JSON objects with exactly the expected
  keys. `test_no_request_takes_a_package_a_key_a_model_name_or_a_tool_address` sends 17 such
  attempts, among them a model name, a tool address, a path out of the collection, a package
  pasted as text, no panes and six panes. All are refused, and the stand-in model receives
  nothing. (Phase 5)

**Privacy**

- [x] **Nothing typed or answered is in any file or log the service writes; an idle
  conversation is gone after 30 minutes.**
  `test_after_a_conversation_nothing_typed_or_answered_and_not_the_key_is_in_a_file_or_the_log`
  searches the data directory and the log. The libraries that carry what a model or tool sends
  are kept from logging (`log.quiet_libraries`), because a test found the MCP SDK and its
  streaming library logging messages and a tool's result. uvicorn's access log is off.
  `test_a_conversation_idle_for_30_minutes_is_gone` and
  `test_the_timer_lets_idle_conversations_go_and_begins_the_day`. In the private run the log
  held the turn's line and nothing else. (Phases 4, 5 and 6)
- [x] **The log holds, for each turn, the time, pane choices, token counts, cost, duration and
  outcome, and no address that can be read back.** The address is kept only as an HMAC-SHA256
  with a key made each day and stored with the day's totals. At midnight UTC both are
  replaced, and SQLite's `secure_delete` overwrites the day before's rows.
  `test_the_day_before_s_key_and_stored_forms_are_not_left_in_the_ledger_s_files` searches the
  files' bytes before midnight (found) and after (gone). How a pane ended is logged as a word,
  never in the provider's text, which can repeat what was sent. (Phase 4)
- [x] **The page states the five notices where a first-time visitor sees them before
  typing.** `test_the_page_has_every_notice_before_the_panes_and_the_message_box`. The notices
  sit under the introduction, before the panes. The message box is sticky at the bottom of
  the window, a layout the architect asked for after phase 5's second round. Measured in
  headless Chrome on first load, how many notices are fully on screen above the box: 5 of 5 at
  390×844, 1280×800 and 390×664; 4 of 5 at 375×667; 2 of 5 at 320×568. On the two smallest
  screens the box can be typed in before the last notices have been scrolled into view,
  though they come first on the page. Screenshots:
  `codev/projects/2-reference-implementation-inkli/2-phase_5-*.png`. (Phase 5)

**Security**

- [x] **A request to send or change anything that does not come from the service's own page
  is refused.** `test_a_post_with_no_origin_or_another_origin_is_refused`. The check compares
  `Origin`'s host and port with `Host`, and not the scheme. TLS ends at the platform's proxy,
  so the service cannot see the scheme, and the cookie is `SameSite=Strict` and `Secure`.
  (Phase 5)
- [x] **One visitor's conversation cannot be read or continued with another's identity.**
  `test_one_visitor_s_conversation_cannot_be_read_or_continued_with_another_s_cookie`.
  (Phase 5)
- [x] **The page loads nothing from another origin, and markup from a package, a model or a
  tool is shown as text.** `test_every_response_carries_the_content_security_policy` (a 500
  included), `test_the_page_runs_nothing_inline_and_names_nothing_on_another_origin`,
  `test_the_page_s_script_puts_nothing_in_as_markup`, and
  `test_markup_from_a_package_a_model_and_a_tool_reaches_the_page_as_text`. (Phase 5)
- [x] **A server resolving to this machine or a private network is not connected, nor is one
  that redirects.** The check sits in a network backend under the MCP SDK's HTTP client. It
  resolves once, checks every address against a fixed table from IANA's special-purpose
  registries, refuses an address a socket can be bound to on this machine, and connects only
  to a checked address. TLS is then started with the server's name. The transport refuses
  every 3xx, because the SDK follows redirects within an origin itself.
  `test_a_lookup_that_answers_public_then_private_is_resolved_once_per_connection`,
  `test_a_public_address_of_this_machine_is_refused`,
  `test_a_redirect_is_refused_within_the_origin_or_outside_it`, and
  `test_a_server_that_redirects_is_not_connected`. (Phase 3)
- [x] **No log or response contains the key.**
  `test_no_response_and_no_log_line_contains_the_key`; the private run's log was searched for
  it. (Phases 5 and 6)

**The collection**

- [x] **The list is read from the collection each time; a folder added appears at the next
  refresh.** `test_a_folder_added_to_the_collection_appears_at_the_next_listing`,
  `test_a_package_added_to_the_collection_is_offered_at_the_next_request`. (Phases 1 and 5)
- [x] **An invalid package is listed as refused with its rule identifiers and cannot be
  activated; a later `spec-version` is listed as one the host cannot judge.**
  `test_each_package_fixture_is_listed_as_the_standard_says`,
  `test_each_collection_fixture_is_listed_as_the_standard_says`,
  `test_a_refused_folder_is_listed_with_its_rules_and_cannot_be_activated`. (Phases 1 and 5)
- [x] **For every valid fixture the system prompt equals the expected wrapper, and the reminder
  the expected reminder, byte for byte; every invalid fixture is refused.**
  `test_each_package_fixture_is_listed_as_the_standard_says`. (Phase 1)
- [x] **With the collection's browser set, each value system links to its page there; unset,
  no link and nothing else changes.** The link is `BROWSER_URL/values/<folder>/`, the form the
  collection's site uses (the architect's decision).
  `test_the_browser_link_is_the_package_s_page_on_the_collection_s_site`,
  `test_with_no_browser_and_no_commit_there_is_no_link_to_either`. (Phase 5)

**The prompt and reinjection**

- [x] **H11: mode A sends exactly the rendered wrapper as the system prompt and no wrapper in
  the conversation; a plain pane sends no system prompt and no tools.**
  `test_the_wrapper_is_the_system_prompt_once`,
  `test_a_plain_pane_has_no_system_prompt_no_tools_and_no_reminder`. (Phase 1)
- [x] **Host test 31.** `test_no_reminder_just_under_the_interval`,
  `test_a_reminder_at_the_next_user_message_after_the_interval_then_the_count_restarts` (the
  reminder is the first content block, and the user's text is unchanged in the block after
  it), and `test_tool_calls_and_results_are_counted_and_a_large_result_gives_one_reminder`.
  (Phase 1)
- [x] **A package's own `every-tokens` and `section` are honoured.**
  `test_a_packages_own_interval_and_core_section_are_honoured`. (Phase 1)
- [x] **Reasoning is in no later request, and the view of what was sent shows only what was
  sent.** `test_reasoning_is_in_no_later_request_and_is_not_counted`,
  `test_a_replys_reasoning_is_in_no_later_request`,
  `test_the_view_of_what_was_sent_is_exactly_the_last_request`. (Phases 1, 2 and 5)

**Declared models**

- [x] **Host test 33.**
  `test_a_model_declared_for_another_base_is_not_offered_and_the_package_runs_in_mode_a`.
  (Phases 1 and 2)
- [x] **Host test 38.** `test_a_declared_model_pane_sends_nothing_from_the_package_and_keeps_its_tools`,
  `test_the_fine_tuned_pane_says_what_it_gives_up_and_is_not_among_the_first`. (Phases 1 and 5)
- [x] **Host test 39.** `test_a_model_that_needs_the_prompt_is_never_offered`. (Phase 1)
- [x] **Host test 34.** `test_a_declared_model_that_fails_to_load_is_named_and_the_pane_goes_on_in_mode_a`,
  `test_a_declared_model_that_fails_later_goes_on_in_mode_a_with_reinjection`,
  `test_a_fine_tuned_model_that_fails_to_load_changes_its_pane_s_head`. A failure after the
  conversation has begun is a reading of H4: see finding 4. (Phases 2 and 5)
- [x] **No declared model runs unless the visitor added its pane; with declared models
  switched off, none is offered.** `test_the_fine_tuned_pane_says_what_it_gives_up_and_is_not_among_the_first`,
  `test_no_declared_model_is_offered_when_the_operator_switches_them_off`,
  `test_with_declared_models_switched_off_no_fine_tuned_pane_is_offered`. (Phases 1 and 5)
- [x] **A request that would not fit its window with room for a reply is not sent; a refusal
  from the provider as too long is shown and the pane stops.**
  `test_a_request_that_would_not_fit_is_refused_and_nothing_is_dropped`,
  `test_a_provider_refusal_as_too_long_is_shown_and_the_pane_stops`. The refusal is tested with
  the stand-in only: see Not verified. (Phases 1 and 2)
- [x] **(live) The `example-islam` fine-tuned pane loads its checkpoint from `base` and
  `adapter` and answers.** 2026-12-16, 22:41 UTC: addressed as `base;adapter`, it answered in
  mode C (input 28 tokens, output 54). `test_the_declared_checkpoint_loads_from_base_and_adapter_and_answers`.
  (Phase 2)

**Tools**

- [x] **Host test 37.** Consent is the operator's, given by deploying the service with the
  package in its collection. A visitor is asked nothing. At start-up, before anything is
  served, the log lists each package's declared servers with their addresses, and its
  declared models (`test_the_packages_are_logged_before_anything_is_served`; seen in the
  private run). The Islam pane says: "Questions in this pane may be sent to the tool server
  ansari, at https://mcp.ansari.chat/mcp." The service connects only to servers that such
  packages declare. It connects them at a pane's first turn, not at activation: see
  Deviations from the specification. (Phases 3, 4, 5 and 6)
- [x] **A local server is not started, and the pane says so.**
  `test_a_local_server_is_not_started_and_the_pane_says_so`. (Phase 3)
- [x] **Host test 35.** `test_a_package_with_skills_and_references_activates_with_both_ignored_and_its_remote_tool_working`.
  (Phase 3)
- [x] **A tool result reaches the model only as a tool result; calls and results are shown in
  the pane.** `test_tool_calls_are_made_in_the_order_given_and_each_result_goes_back_as_a_tool_result`,
  and `Outcome.tool_uses`, which the page shows. (Phases 3 and 5)
- [x] **The ninth tool call, the 120-second call, the 180-second request and the 240-second
  turn.** `test_the_ninth_tool_call_in_a_turn_stops_the_pane_whether_asked_at_once_or_over_several_replies`,
  `test_a_call_with_no_answer_within_the_deadline_is_reported_to_the_model_as_failed`,
  `test_a_pane_not_answered_within_the_model_deadline_fails_while_the_others_complete`,
  `test_a_turn_that_reaches_its_deadline_stops_the_panes_still_working_and_the_others_keep_their_answers`.
  One exception to "240 seconds in all" is under Deviations from the specification.
  (Phases 2 and 3)
- [x] **A server of type `http` and one of type `sse` can each be connected.**
  `test_a_server_of_each_type_is_connected_and_its_tools_offered`. (Phase 3)
- [x] **(live) Asked for a ruling, the Islam pane calls `answer_islamic_question` and builds
  on what came back.** 2026-12-16, 23:16 UTC: asked for the ruling on shortening the prayers
  while travelling, it called the tool once. Its answer gave Qur'an 4:101 and the hadith that
  Ansari returned, and said they came from Ansari. Again in the private run, 2026-12-17.
  `test_the_islam_pane_calls_ansari_for_a_ruling_and_builds_on_what_came_back`. (Phase 3)

**Disclosure**

- [x] **What is shown before activation, at the head of an active pane, and in a plain pane.**
  `test_the_offers_carry_what_is_shown_before_a_value_system_is_activated`. Each offer carries
  the disclosure before activation and the head its pane will have. (Phase 5)

**The window**

- [x] **The page opens with the plain pane and the three examples in mode A.**
  `test_the_first_page_has_the_plain_pane_and_the_three_examples_in_mode_a`. (Phase 5)
- [x] **One message goes to every pane; a failure shows in its own pane and the others
  complete.** `test_one_message_reaches_every_pane_and_a_failure_shows_only_in_its_pane`.
  (Phases 2 and 5)
- [x] **One to five panes; a change after the first message starts a new conversation in every
  pane.** `test_changing_the_panes_after_a_message_starts_a_new_conversation_in_every_pane`.
  No panes, or six, are refused (`test_no_request_takes_...`). (Phase 5)
- [x] **On a narrow screen every pane can be reached and one message goes to all.** Checked by
  hand in headless Chrome at 390×844 against the running service with the real model: one
  switcher button for each pane, nothing wider than the screen, all four panes answered one
  message, and each was reached through its button. (Phase 5)

**Findings**

- [x] **The review answers each of the five items of part 9, or reports it as not verified,
  with dates.** Below. Item 5 is answered from the private runs. Its figures for the service's
  first days come after the public deployment.
- [x] **Every finding about the standard or the examples has been sent to the architect.**
  Most were sent as they were found. Three (finding 4, items e, f and g) were sent on
  2026-12-17, while this review was written.

**Tests**

- [x] **The tests pass with the network blocked and no key set.** Run: 623 pass. pytest-socket
  blocks network sockets, and a fixture also blocks the system's resolver, which pytest-socket
  does not. An autouse fixture removes every variable the host reads, so the suite does not
  depend on the shell's environment. On Linux, in the container (Python 3.14.11, aarch64), 622
  of 623 pass. The other runs `git ls-files`, and the image holds no repository by design.
  The project declares Python 3.11 or later. For this review the suite was also run on 3.11,
  3.12 and 3.13, and 623 pass on each. CI and the container use 3.14 only. (Every phase)

### What this project found out (part 9)

1. **Inkling 2 Small on Tinker takes a system prompt and calls tools through this endpoint;
   its name is `thinkingmachines/Inkling-2-Small`.** Confirmed. First checked on 2026-11-21 at
   05:20 UTC (the spec's Current State). Again on 2026-12-16: a system prompt at 22:41 UTC,
   and a tool call at 23:16 UTC. Then in the private container run on 2026-12-17 at 01:58
   UTC, and by the live tests on the final tree at 02:34 UTC. Confirming it on the public
   service waits for the deployment.
2. **How the declared checkpoint is addressed.** `base`, a semicolon and `adapter` load it,
   and nothing outside the package is needed. Checked 2026-11-21, and again on 2026-12-16 at
   22:41 UTC through the host.
3. **Loading the checkpoint from an account other than the one that trained it.** Not
   verified. The only key this project had is from the account that trained it.
4. **What the host needed that the standard does not define, and what could not be built as
   written.** Where the host made a choice, a test holds it.
   - a. **Reasoning.** The standard does not say whether a reply's reasoning goes back in
     later requests. The host sends none back. The provider accepted conversations without it,
     including an assistant message with no text and no tool calls (2026-12-16, 23:28 UTC).
     Known at the spec.
   - b. **A named client.** On 2026-11-21 the endpoint refused a request sent under a
     programming library's default client name (HTTP 403). The host sends `values-host/0.1.0`.
     This is a fact about the provider, not a gap in the standard. Known at the spec.
   - c. **H4, a declared model that fails after the conversation has begun.** The standard says
     to go on in mode A with the prompt and reinjection. It does not say how the conversation
     so far is counted. The host places the conversation again as a mode A pane would have
     placed it from the start, reminders included. This is stated in `reference/README.md`.
     Sent to the architect on 2026-12-16 (phase 2).
   - d. **Two servers of one package offering a tool of the same name.** The standard is
     silent. The first server declared answers. Sent on 2026-12-16 (phase 3).
   - e. **The estimate of four characters to a token.** The standard gives it for counting
     toward the interval. Measured against the provider on 2026-12-17 at 00:01 UTC, provider
     tokens over the host's estimate: English 0.96, plain Arabic 1.35, vocalised Qur'anic
     Arabic 2.39. Each request also carries about 15 tokens of the provider's own template.
     So for a package or a conversation in Arabic, the reminder comes after up to about 2.4
     times as many real tokens as its interval names. The numbers were sent to the architect
     at the time, as a matter of spending. What they mean for reinjection was sent on
     2026-12-17, while this review was written.
   - f. **A declared `context-window` smaller than the host's reply limit.** Such an entry is
     valid under the standard, but its pane can never answer. The host offers it, and the pane
     stops at its first request and says why. No rule was added that the standard does not
     ask for. Sent on 2026-12-17, while this review was written.
   - g. **Tool results that are not text.** The standard says a tool's output goes back to the
     model as a tool result. This endpoint takes only text there. The host passes on text
     blocks, resources embedded as text, links to resources (by name and address), and
     structured content as JSON when no block is text. It names an image, audio or binary
     data, with its media type, and does not pass it on. Sent on 2026-12-17, while this
     review was written.
   - h. **The Roman Catholic example's body tells the model to take detail from web search.**
     This host offers no search, by the owner's decision of 2026-12-16, so that pane answers
     from its prompt. Raised at the spec gate.

   Findings about this project's own spec, all sent to the architect and decided: a total can
   pass its limit by the estimate's error (below); setting up a conversation opened tool
   connections that no limit bounded, which led to connecting at the first turn (below); who
   runs the service had to be a setting, `OPERATOR`, because fixed text would be false of
   anyone else's deployment; and the page cannot be opened with a value system already
   chosen, so the collection's site has no link form to use.
5. **What the service cost.** From the runs so far, with the four first panes:

   | Run (2026-12-17 UTC) | Charged |
   |---|---|
   | Phase 5, phone width, the Islam pane calling Ansari once | $0.0036 |
   | Phase 5, phone width, after the first review round | $0.0027 |
   | Phase 5, two messages at two widths, after the layout change | $0.0049 for both |
   | Phase 6, private container run, the Islam pane calling Ansari once | $0.0063 |

   The spec estimated 1 to 2 cents for such a question, before any saving from the cache. The
   runs cost about a quarter to two thirds of the low end. The host's estimate against the
   provider's count is under item 4e. The phase 2 wrapper gave 450.75 by the host's count and
   452 by the provider's. Each pane's log line has `counted_input`, the host's estimate,
   beside the provider's `input`, so the first days on the service can be read from the log.
   Not yet run: the service's first days.

### Deviations from the specification

Each of these is the architect's decision, and by the architect's instruction it is recorded
here and the spec is not amended. The owner sees them at the `pr` gate.

1. **Tool servers are connected at a pane's first admitted turn, not when its package is
   activated** (our spec's part 7). The architect decided this on 2026-12-17 at 01:44 UTC.
   Setting up a conversation had no limit of its own, and it opened a session with every
   server the chosen panes declared, while the daily cap counts calls, not connections. Now a
   refused turn connects nothing. Each pane connects on its own task, so a slow server holds
   up no other pane, and connecting counts within the turn's 240 seconds. The standard does
   not require connecting at activation. One gap is left: a visitor who leaves first turns
   while servers connect can still open connections one after another, one attempt per pane
   and conversation. `OPERATING.md` says so, with the off switch as the remedy. A
   conversation whose first turn was left while its servers connected goes on without them,
   and a new conversation connects them again.
2. **A turn can end later than 240 seconds "in all"** (part 2). When a turn ends while its
   servers are still connecting, closing those connections can take up to
   `TOOL_CONNECT_DEADLINE` (30 seconds) more. The visitor's one turn at a time, and the turn's
   places, are held until then.
3. **A daily total can pass its limit by a little** (part 10, "neither total passes its
   limit"). The reservation counts input at four characters to a token, and the provider can
   count more (finding 4e). A total passes its limit only by the excess of the requests still
   in flight when the last one that fitted was reserved: at most 5 for one visitor and 16 for
   the service. At worst, with vocalised Qur'anic text filling every window, that is about
   $0.12 over a visitor's $0.50 and $0.38 over the service's $5.00. For plain Arabic it is
   about $0.03 and $0.10. This assumes the provider takes more than 65,536 tokens in a
   request, which was not checked. The architect decided to keep the planned reservation with
   no margin (2026-12-17, 00:00 UTC). The prepaid credit stays the hard ceiling, and
   `OPERATING.md` states the limit.

### Not verified

- Loading the checkpoint from a second account (finding 3).
- A refusal from the provider as too long. On 2026-12-16 the provider accepted a reply limit
  of 9,000,000 tokens without refusing, and a prompt beyond the model's window would have cost
  several cents if it had been accepted. The refusal is tested with the stand-in.
- Whether the provider takes a request of more than 65,536 tokens. This bounds the overrun in
  deviation 3.
- The start-up refusal when SQLite will not take `secure_delete`. This SQLite (3.50.4) takes
  it, and a refusing one would mean faking the database module.
- Whether Railway's builder reads `reference/Dockerfile.dockerignore`. Only BuildKit does. A
  clean clone holds neither `.venv` nor the data directory's contents, so a builder that
  ignores the file would build the same image from a clean clone.
- The public deployment, and with it the two (service) criteria and the plan's verify steps
  1 to 7. They are owed after the merge, on the owner's separate say-so.
- Railway's behaviour: deploying on a push, the volume across a redeploy, whether `X-Real-IP`
  replaces a value the client sends, and a response held open for a whole turn. The plan says
  which of these Railway documents. The verify phase observes each.
- Memory under load. In the private run it was 62.0 MiB at rest, 68.6 MiB after one turn and
  61.7 MiB after a restart. The spec's arithmetic puts 50 conversations of five full panes at
  about 65 MB of text. No load test was run.
- Two defensive pieces have no test: the shield around a turn's cleanup, which matters only
  when the whole request is cancelled, as at a server stop; and `aclosing` in the page's turn
  task, which is never suspended at a yield when it is cancelled.

### Commits no reviewer saw

Each plan phase's commits were reviewed in that phase's rounds. `c3ceb61` (the layout after
phase 5's second round) and `029e137` (connecting at the first turn) were in phase 6's
diff for both of its rounds. Made after phase 6's last round (of `6492f8e`): `924b8c4` and
`08192d3`, which change only the builder's thread file; porch's own commits; `d994d44`, this
review with the architecture and lessons notes; and `7cc4cb9`, which takes the builder's thread
and two spec-phase response files off the branch, as this repository keeps them off its
branches. The pull request's first review round saw all of these, at `5186779`.

After that round porch went to the `pr` gate with no second round, so two commits were seen by
no reviewer:

- `4d78aa1`, the answers to the first round and the architect's verify decision. It changes this
  review (the Summary, the (service) criteria, the Tests criterion, the opening of the
  deviations, Not verified, this section, the verify phase under Deviations from Plan, the
  round's feedback, the decisions, Methodology Improvements and Follow-up Items); two
  paragraphs of `reference/OPERATING.md` (the collection read when a conversation is set up,
  and a machine that lets a socket bind any address); two comments, in
  `reference/values_host/web.py` and `reference/tests/test_web.py`; and one blank line at the
  end of `reference/tests/test_settings.py`. No code that runs changed.
- The commit that adds this list, which changes only this section.

## Deviations from Plan

### Phase 1: Panes

- The first command is `offers`, which lists what the collection offers. `serve` came with the
  web front in phase 5, so no command did nothing in the meantime.
- Dependencies were added in the phase that first used them, not all in phase 1: the HTTP
  client in phase 2, the MCP SDK in phase 3, Starlette and uvicorn in phase 5. The plan's
  Layout describes the finished project. Codex asked for them in phase 1; the answer is in its
  first round below.
- `Package.models` keeps every declared entry, with `Package.offered_models` beside it, so the
  disclosure before activation can show entries that are not offered.

### Phase 2: Turns with the model

- The HTTP library is `httpx2`, the one the MCP SDK uses, so the host has only one.
- Two test files beyond the plan's list: `test_provider.py` and `test_cli.py`.
- Unix sockets are allowed in tests, because asyncio's event loop needs a socket pair. Network
  sockets stay blocked. Live tests run only with `-m live`.

### Phase 3: Tools

- `collection.py` reads a package's servers from `.mcp.json`. The phase's file list did not
  name it.
- The address check is a fixed table from IANA's registries, not Python's `is_global`, whose
  answers changed between patch releases. After the first review round it also refuses an
  address of this machine's own: one that a socket can be bound to here.
- `httpcore2` and `mcp-types` are declared as direct dependencies, at the locked versions.

### Phase 4: Spending and limits

- What the limits keep in memory knows a visitor by a digest with a key the process makes at
  start, and the day's stored form is made inside each ledger transaction. The phase was first
  built with the day's stored form for both, which changed at midnight (Codex, round 1).
- The ledger sets `PRAGMA secure_delete = ON` and refuses to start without it. The plan named
  no erasure.
- Each pane's log line gained `counted_input`, so finding 5 can be read from the log.
- The plan's bound of about 600 visitor rows a day no longer follows, because reservations are
  corrected down. `OPERATING.md` says it again: rows are small and deleted daily.

### Phase 5: The page

- `OPERATOR` is a setting the plan does not list. The service does not start without it while
  live chat is on (the architect's decision). The plan was not edited, by the architect's
  instruction.
- The browser link is `BROWSER_URL/values/<folder>/` (the architect's decision). It was first
  built as `BROWSER_URL/<folder>`.
- The layout changed twice. After the first review round the message box was put in the
  page's flow, after the notices. At the architect's request, after the second round, the
  notices moved before the panes and the box became sticky again (`c3ceb61`, reviewed in
  phase 6).
- The tests also block the system's resolver, since pytest-socket alone did not stop a name
  lookup.
- Decisions the plan left open, each pinned by a test: a conversation is made at the first
  message, not when the page opens; the panes cannot be changed while a message is being
  answered (409); a pane cut off when the visitor leaves stops; an unexpected error in the host
  stops only its own pane; the address header must hold exactly one valid address; request
  bodies are JSON objects with exactly the expected keys, at most 64 KiB.

### Phase 6: Deployment, documentation and checks

- Connecting tool servers at a pane's first turn (`029e137`) was built in this phase: see
  Deviations from the specification.
- `reference/start.sh`, not in the plan. Railway mounts a volume owned by root, and its
  documented answer is to run the service as root. Instead the container starts as root,
  gives the data directory to the user `values`, and runs the service as that user with
  `setpriv`. So the plan's "a user without privileges" holds on Railway too.
- `reference/Dockerfile.dockerignore`, not in the plan. After the first review round the image
  carries `spec/`, `values/` and `reference/` whole, as the plan says, and that file keeps out
  what a working checkout holds of its own. `uv sync` runs with `--no-cache`.
- An autouse fixture removes the host's variables in every test except the live ones. A test
  holds its list to the settings, and another holds `OPERATING.md`'s table of settings to the
  code.
- `arch-critical.md`'s fact on public-facing folders now names `reference/`.

### After the merge: the verify phase

The plan put the public deployment in the verify phase, after the merge, because the service
deploys from `main`. In porch's protocol, verify comes before the merge. The architect decided
on 2026-12-17 at 02:39 UTC: the verify phase runs the host locally, in its container, before
the merge, and its record goes in this document, not in the builder's thread. Nothing goes to
Railway from this branch. The plan's seven verify steps are owed after the merge, on the
owner's separate say-so.

## Consultation Feedback

Gemini gave no review in any round. In the first spec round its command-line tool exited with
code 3. In the third spec round it was not signed in. In every later round it was skipped
because its quota was used up, by the provider's message. Porch treats a skipped lane as not
blocking, so every round below had two reviewers, Codex and Claude, run one at a time while
the machine's load allowed. There was no `CONSULT_ERROR`. The full reviews and the answers
are in `codev/projects/2-reference-implementation-inkli/`, which git ignores.

### Specify Phase (Round 1, 2026-11-20): the first draft, a program run locally

#### Gemini (skipped)
- No review: its command-line tool exited with code 3.

#### Codex (REQUEST_CHANGES)
- **Concern**: Mode B and several packages. → **Addressed** then, and later **N/A**: mode B
  and two value systems in a pane went to issue #6.
- **Concern**: The context window cannot be enforced from usage reported after a request. →
  **Addressed**: the host's own count, at four characters to a token, plus the reply limit,
  before each request.
- **Concern**: Local web security: `Origin` and `Host`, and redirects from a consented address.
  → **Addressed**: the origin check, and no redirect is followed. Both are carried into the
  hosted spec.
- **Concern**: The Claude Code adapter's state. → **N/A**: the adapter moved to issue #5.
- **Concern**: Bounds on MCP and the tool loop. → **Addressed** in part: eight calls a turn,
  call and request deadlines, `http` and `sse`, no capabilities offered. **Rebutted** in part:
  session identifiers and JSON or SSE replies belong to the MCP client library.
- **Concern**: Privacy of committed records. → **Addressed** then, and later **N/A**: records
  went to issue #6.
- **Concern**: Open questions already treated as decided. → **Addressed**.
- **Concern**: Numbers for the limits. → **Addressed**.

#### Claude (REQUEST_CHANGES)
- **Concern**: Probe answers would make the panes diverge. → **Addressed** then, and later
  **N/A**: probes went to issue #6.
- **Concern**: Records against the no-copies rule. → **N/A** (issue #6).
- **Concern**: The adapter's last placement. → **N/A** (issue #5).
- **Concern**: Consent from the command line. → **Addressed** then; replaced by the operator's
  consent in round 2.
- **Concern**: The context window with replies written in advance. → **Addressed** (as Codex
  2), and the replies went to issue #6.
- **Concern**: Smaller points: the same generation settings in every pane, a number for the
  tool-call limit, a pane's choice fixed once a conversation starts, rate limits, `Origin`
  and `Host`. → **Addressed**.

### Specify Phase (Round 2, 2026-11-21): the hosted rewrite

Codex and Claude both asked for changes. The architect put the two reviews together into one
list on issue #2, which the spec answered.

- **Concern**: Ask a visitor's consent before connecting a tool server. → **N/A**: the owner
  withdrew it the same day. Consent is the operator's, given by deploying the package.
- **Concern**: The public service is acceptance, not a check that may go unverified. →
  **Addressed**: the (service) criteria.
- **Concern**: Use that costs memory but no money. → **Addressed**: a cap on conversations
  held at once (later 50).
- **Concern**: A turn could outlast the platform's five minutes. → **Addressed**: 240 seconds
  a turn, 180 a request.
- **Concern**: Room after the long script; probes and the count. → **N/A**: the
  demonstration went to issue #6.
- **Concern**: Two value systems at one boundary. → **Addressed** then, **N/A** now (one
  value system a pane).
- **Concern**: Whether reasoning is sent back. → **Addressed**: it is not.
- **Concern**: Smaller points: a UTC day, a daily key for the stored address, reminders at
  user messages only, H11 named, the checker used from `spec/`. → **Addressed**.

### Specify Phase (Round 3, 2026-12-16): the cut version

#### Gemini (skipped)
- No review: its command-line tool was not signed in.

#### Codex (REQUEST_CHANGES)
- **Concern**: Spending is counted only after usage is reported, so a failed request costs
  nothing. → **Addressed**: the most a request could cost is reserved before it is sent and
  replaced by the reported cost.
- **Concern**: A declared `context-window` larger than 65,536 breaks the cost bounds. →
  **Addressed**: a pane's window is the smaller of the setting and the declared value.
- **Concern**: The daily key is destroyed, yet the totals survive a restart. → **Addressed**:
  the day's key is kept with the day's totals, and both go at midnight UTC.
- **Concern**: No deadline for connecting to a tool server. → **Addressed**: 30 seconds.
- **Concern**: The view of what was sent leaves out tool definitions and settings. →
  **Addressed**.
- **Concern**: Cached input could be charged twice. → **Addressed**.
- **Concern**: Cut the second-account finding. → **Rebutted**: it costs nothing, and the
  standard's own spec relies on that report.

#### Claude (COMMENT)
- **Concern**: Failed requests are free (as Codex). → **Addressed**.
- **Concern**: The daily key and restarts (as Codex). → **Addressed**.
- **Concern**: Is the 16-request cap for each turn or each pane? → **Addressed**: a turn needs
  a place for every pane.
- **Concern**: 100 conversations may not fit the instance. → **Addressed**: 50, with the
  arithmetic.
- **Concern**: The operator never sees what it consents to. → **Addressed**: the start-up log.
- **Concern**: The cost estimates assume about 1,000 output tokens. → **Addressed**: 1,000 to
  3,000, reasoning included.
- **Concern**: Markdown or plain text. → **Addressed**: plain text.
- **Concern**: The Railway facts are assumed. → **Addressed**: confirmed from Railway's
  documentation at the start of the plan.
- **Concern**: Too many limiters. → **Addressed**: the 20-turns rule was cut.
- **Concern**: Lower the reply limit to 2,048. → **Rebutted**: reasoning counts toward it, and
  it is a setting.
- **Concern**: The fine-tuned pane carries the live risk. → **N/A**: the owner's decision, and
  the pane falls back to mode A.

### Plan Phase (Round 1)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: "Service updated" and "idle" cannot be told apart. → **Addressed**: the cookie
  carries the process's start token.
- **Concern**: The plan said where the key was kept for the live run. → **Addressed**: only
  "supplied in the environment".
- **Concern**: The address check must be proven on the address connected to. → **Addressed**:
  tools became their own phase, with the backend under the SDK, and the transport refusing
  every redirect.
- **Concern**: Security in the browser relied on a hand check. → **Addressed**: automated tests
  of the cookie, the origin, the policy and the absence of markup insertion.

#### Claude (COMMENT)
- **Concern**: The checker must be installed editable. → **Addressed**.
- **Concern**: `PORT` missing. → **Addressed**: `HOST` and `PORT` are settings.
- **Concern**: A replaced clock cannot drive asyncio's deadlines. → **Addressed**: the deadlines
  are settings, and the clock is used only for the day and idle.
- **Concern**: How the ledger's writes are serialised, and a reservation never answered. →
  **Addressed**.
- **Concern**: Name the address-pinning mechanism; split phase 2. → **Addressed**.
- **Concern**: `X-Real-IP` trusted unconditionally; rows without bound. → **Addressed**: the
  address header is a setting, unset by default.
- **Concern**: Which identity each limit uses. → **Addressed**.
- **Concern**: The platform-log note, `REPOSITORY_URL`, findings 3 and 4. → **Addressed**.
- **Concern**: Make the plain-text rule mechanical. → **Addressed**.
- **Concern**: Optional cuts: tool-call counts in memory; noting memory at rest. →
  **Rebutted**: the cap must survive deployments, and the reading checks the memory arithmetic.

### Phase 1 (Round 1)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: `settings.py` had five settings, not every one. → **Addressed**: every setting
  the spec names, with tests of each default and 23 refused values.
- **Concern**: A request's size left out tool-call ids. → **Addressed**.
- **Concern**: The planned dependencies and `serve` were missing. → **Rebutted**: each is added
  in the phase that first uses it.

#### Claude (APPROVE)
- **Concern**: `CouldNotJudge` stops the whole listing. → **Rebutted**: CI keeps such a package
  off `main`, and a checker limit is an error, not a verdict.
- **Concern**: Settings untested. → **Addressed**.
- **Concern**: Declared models not offered were dropped. → **Addressed**.
- **Concern**: A declared window smaller than the reply limit. → **Rebutted**: no rule the
  standard does not make; the pane stops at once, pinned by a test (finding 4f).
- **Concern**: The message list is the wire format only. → **N/A**: handled in phases 3 and 5.
- **Concern**: Minor test points. → **Addressed**.

### Phase 1 (Round 2)

#### Gemini (skipped, quota)

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: Non-blocking: the default collection is checked even when `COLLECTION` is set;
  the texts are rendered on each access; `offers` untested; host test 33's mode A half
  unasserted. → **Addressed** in phase 2.

### Phase 2 (Round 1)

#### Gemini (skipped, quota)

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: An unexpected exception in one pane cancels the turn. → **Addressed** in phase
  5: it stops only its own pane.
- **Concern**: A refusal at the gate stops a pane for good, so a service-wide limit should
  refuse at admission. → **Addressed** in phase 4.
- **Concern**: A reply with null content and no tool calls is sent back as it is. →
  **Rebutted**: checked live on 2026-12-16; the provider accepts it.
- **Concern**: `cached_tokens` is required. → **N/A**: the review itself calls this
  deliberate, and it was present in every live reply. No change.

### Phase 3 (Round 1)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: A public address of the service's own machine was not refused. → **Addressed**:
  an address a socket can be bound to here is refused, and the check fails closed.
- **Concern**: Non-text blocks of a tool result were replaced by a placeholder. → **Addressed**
  in part: embedded text, links and structured content are passed on. **Rebutted** in part:
  images, audio and binary data cannot go in a text tool result, so they are named (finding
  4g).

#### Claude (APPROVE)
- **Concern**: Undeclared direct dependencies and a private import. → **Addressed**.
- **Concern**: Tools withdrawn mid-conversation. → **Addressed**: checked live, and now a live
  test.
- **Concern**: Tool names passed to the provider unchecked. → **Rebutted**: a name the provider
  will not take shows as its refusal in that pane (Follow-up Items).
- **Concern**: SDK logging. → **Addressed** in phases 4 and 5.
- **Concern**: Addresses tried in resolver order; no keep-alive expiry. → **Rebutted**: the
  connect deadline bounds the whole, and a long-lived connection is wanted.

### Phase 3 (Round 2)

#### Gemini (skipped, quota)

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: The `sse` client drops the SDK's read timeout. → **N/A**: left as is; a silent
  server is caught by the call deadline (Follow-up Items).
- **Concern**: Closing may wait the connect deadline and must stay off a visitor's request. →
  **Addressed** in phase 5.
- **Concern**: No test of a session after a timed-out call; an empty result goes back as "". →
  **N/A**: carried (Follow-up Items).

### Phase 4 (Round 1)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: At midnight the in-memory limits changed identity. → **Addressed**: a process
  key for memory, and the day's form made inside each transaction.
- **Concern**: A corrected total can pass its limit. → **Rebutted** by the architect's decision
  (deviation 3). A test pins the behaviour.

#### Claude (COMMENT)
- **Concern**: The log could not answer finding 5. → **Addressed**: `counted_input`.
- **Concern**: `requests` counted only answered requests. → **Addressed**: renamed `answered`.
- **Concern**: The day's key goes only at the first use after midnight; the address header
  unchecked; SQLite's same-thread rule. → **Addressed** in phase 5.
- **Concern**: `Admission` reached into private fields. → **Addressed**.

### Phase 4 (Round 2)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: Deleted rows left the stored forms in SQLite's free pages. → **Addressed**:
  `secure_delete`, checked at start, and a test over the files' bytes.

#### Claude (APPROVE)
- **Concern**: A transaction for each tool when a request is built. → **N/A**: fine at this
  scale; said in `OPERATING.md`.
- **Concern**: What `charged` means past midnight; an unasserted count in a test. →
  **Addressed**.

### Phase 4 (Round 3)

#### Gemini (skipped, quota)

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: `Log.startup` not yet wired. → **Addressed** in phase 5.
- **Concern**: The bound on visitor rows no longer follows. → **Addressed** in `OPERATING.md`.
- **Concern**: A ledger call in `Admission.run`'s `finally` could hide an exception. →
  **Addressed** in phase 5.

### Phase 5 (Round 1)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: The notices were not visible before a first-time visitor could type. →
  **Addressed**: the box in the page's flow after the notices, with a browser check at two
  sizes. The architect later asked for the sticky box again, with the notices moved first
  (see the Privacy criteria for the measurements).

#### Claude (APPROVE)
- **Concern**: Tool connections lost when a set-up is cancelled. → **Addressed**.
- **Concern**: A conversation lost to a "full" refusal. → **Addressed**: the replacement is
  checked first and the old one closed after.
- **Concern**: `BODY_LIMIT` fixed while `MESSAGE_LIMIT` is a setting; the offers read on every
  request. → **Addressed** in `OPERATING.md`.

### Phase 5 (Round 2)

#### Gemini (skipped, quota)

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: Setting up a conversation has no limit and opens tool sessions that the daily
  cap does not count. → **Addressed** in phase 6, by the architect's decision (deviation 1).
- **Concern**: Typing a second message on a phone means scrolling past the transcripts. →
  **Addressed** by the architect's layout (`c3ceb61`).
- **Concern**: `aclose` gathers without `return_exceptions`. → **Rebutted**: a connection's task
  catches its own errors, and one that still escaped should be seen.

### Phase 6 (Round 1)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: Tool servers connected at the first turn, against part 7. → **Rebutted**: the
  architect's decision, recorded here as deviation 1.
- **Concern**: The image did not carry `spec/` and `reference/` whole. → **Addressed**.

#### Claude (APPROVE)
- **Concern**: Record the part 7 deviation and the overrun past a limit in the review. →
  **Addressed** (deviations 1 and 3).
- **Concern**: A first turn left while connecting keeps no tools. → **Addressed** in
  `OPERATING.md`.
- **Concern**: The browser's address in `OPERATING.md` had not been seen live. →
  **Addressed**: removed until the collection's site is published.
- **Concern**: `--no-cache` and the Dockerfile's own ignore file. → **Addressed**.
- **Concern**: The CI job runs first on the pull request; the README's address is a
  placeholder. → **N/A**: carried to the pull request and the verify phase.

### Phase 6 (Round 2)

#### Gemini (skipped, quota)

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: `Dockerfile.dockerignore` needs BuildKit. → **N/A**: recorded under Not
  verified. No comment line was added.
- **Concern**: A turn can exceed 240 seconds by the connect deadline. → **Addressed**:
  deviation 2.
- **Concern**: `EXPOSE 8000` is fixed while `PORT` is a setting, and the image carries the
  tests. → **N/A**: cosmetic, no change.

### Review Phase (Round 1, the pull request at `5186779`)

#### Gemini (skipped, quota)

#### Codex (REQUEST_CHANGES)
- **Concern**: The public-service criteria are unmet, so the project is incomplete. Verify them
  before the merge, or have the owner approve a spec change. → **Rebutted**: the owner's
  standing word, relayed by the architect at 02:39 UTC, is that the service is deployed after
  the merge, on his separate say-so, with nothing sent to Railway from this branch. The plan he
  approved puts the deployment there. The pull request refers to issue #2 and does not close
  it. The review now says the public deployment is not verified and is owed after the merge.
- **Concern**: The three deviations contradict the approved spec, and decisions recorded in the
  review do not amend it. → **Rebutted**: the architect's instruction is to record them in the
  review and not to amend the spec. The owner sees them at the `pr` gate. The deviations
  section now says so.
- **Concern**: An extra blank line at the end of `reference/tests/test_settings.py`. →
  **Addressed**.
- Codex also noted that both GitHub jobs passed on the pull request, the new `reference` job
  among them (run 49961034070, at `5186779`).

#### Claude (APPROVE)
- **Concern**: Setting up a conversation also reads the collection again, without a limit, and
  `OPERATING.md` names only the list of offers. → **Addressed** in `OPERATING.md`.
- **Concern**: The shutdown's `gather` has no `return_exceptions`, so a failed close could skip
  closing the provider's client. → **N/A**: the process is exiting, and an escaping error
  should be seen, as in phase 5's answer. No change.
- **Concern**: The declared floor of Python 3.11 is never exercised. → **Addressed** in part:
  the suite passes on 3.11, 3.12 and 3.13. The floor stays, and CI runs only 3.14 (Follow-up
  Items).
- **Concern**: The own-address check refuses every tool server on a machine that lets a socket
  bind any address. → **Addressed**: `OPERATING.md` names the setting and the symptom.
- **Concern**: Two comments under `reference/` say "the owner". → **Addressed**: they name the
  specification instead.

### Decisions by the architect and the owner during the build

- 2026-12-16: the spec approved in its cut form (owner); the plan approved at `4d57e0d`
  (owner); building and a few live test questions approved, and nothing on Railway.
- 2026-12-17, 00:00 UTC: keep the reservation with no margin, and state the overrun as a known
  limit (deviation 3).
- Phase 5: the browser link's form; `OPERATOR` as a setting with no default; no edit to the
  plan for it.
- Phase 5, after round 2: notices before the panes, and the sticky message box.
- 2026-12-17, 01:44 UTC: connect tool servers at a pane's first turn (deviation 1).
- 2026-12-17, 02:18 UTC: `BROWSER_URL` stays unset in the guide until the collection's site has
  been seen live; `main` is not merged into this branch until the architect says so.
- 2026-12-17, 02:39 UTC: the pull request refers to issue #2 and does not close it, since the
  issue closes when the public service is up; verify runs locally before the merge, with its
  record in this document; nothing goes to Railway from this branch.

## Lessons Learned

### What Went Well

- **Live checks early and cheap.** Each phase checked its assumptions against the real
  provider and the real tool server, for a few cents in all. They settled the client name,
  the checkpoint's address, the form of the reminder, cached input as part of input, a
  conversation sent without the tools it once had, and how far the token estimate was off.
- **A deliberate break for each behaviour.** Over 170 breaks across the six phases. Each was
  run on a copy that was then checked restored byte for byte, and each had to fail on the test
  meant for it. Several tests only became right this way. One break passed at first, because
  its test ran under only one ASGI version; the test now runs under both. Another hung for an
  hour, until the test's waits were bounded.
- **Reading the library before relying on it.** The MCP SDK follows redirects within an origin
  whatever the client is told. That was found in its source before the plan was approved, so
  the transport refuses every 3xx and the tests run against the SDK itself.
- **The reviews found real defects**, among them a public address of the service's own machine
  that was not refused, the in-memory limits changing identity at midnight, a day's digests
  left in SQLite's free pages, notices that could be scrolled past, tool connections leaked by
  a cancelled set-up, and an image that did not carry the standard whole.

### Challenges Encountered

- **The spec changed shape three times.** It went from a program run locally, to a hosted
  service with visitor consent, to the operator's consent with the adapter moved out, and then
  to the cut first version. It sat at the gate from 2026-11-20 to 2026-12-16. What had been
  checked live carried through each rewrite, and implementation started the day the spec was
  approved.
- **Cancellation and clean-up in asyncio.** Most defects found while building were about what
  happens when a request is given up. A connection whose opening was abandoned held its
  session open. `gather` lost toolboxes already made. Places were given back before a turn's
  panes were cancelled. A pane cut off when the visitor left sent two user messages in a row
  next time. Each now has a test with bounded waits.
- **Notices before typing, and a box in reach.** The two pull against each other on a small
  phone. The layout changed twice. The measurements are in the Privacy criteria.
- **Two reviewers, not three.** Gemini never ran, so every round rested on Codex and Claude.
- **The token estimate.** Four characters to a token is close for English and off by up to 2.4
  times for vocalised Arabic. That reaches both the spending limits and the standard's
  reinjection interval.

### What Would Be Done Differently

- Ask of every endpoint what bounds the outside connections it opens, not only the model
  requests it sends. Setting up a conversation was found to open tool sessions without limit
  only in phase 5's last review.
- Bound every wait in a test from the first line, so a break that hangs fails in seconds.
- Run the suite inside the container as soon as it is first built. The suite's dependence on
  the shell's environment showed only when it was run in the image, after phase 6's first
  review round.
- Check a requirement about what a visitor sees in a real browser before review, not by the
  order of the source.
- Measure the token estimate on each script the collection uses before setting limits from it.

### Methodology Improvements

- In the spec phase, the `consult` command writes each round's review over the last round's
  file of the same name, and the first round's files had to be saved and put back by hand.
  Naming files by round in every phase would avoid that.
- A lane that is skipped in every round is easy to stop noticing. Porch could say at each gate
  how many rounds a lane has missed.
- The protocol's verify phase expects the builder's thread to be committed on the branch,
  while this repository keeps thread files off it. Its verify phase also comes before the
  merge, where this plan's public deployment needs `main`. Here the architect settled both: the
  verify record goes in the review document, and the public deployment follows the merge. The
  protocol could name both choices, so that a plan meets them at the plan gate.

## Architecture Updates

- Routed: cold — `codev/resources/arch.md`, the opening, "Repository layout" and "Checks porch
  runs" — the reference host, its container and its tests (phase 6).
- Routed: hot — `codev/resources/arch-critical.md` — the tests fact names the reference host's
  suite, and the public-facing fact names `reference/` (phase 6). Both facts were amended in
  place, so the hot file stays at its cap of ten.
- Routed: cold — `codev/resources/arch.md`, a new section "The reference host" — the modules
  and what each owns; where the address check sits; the ledger's daily key and
  `secure_delete`; the libraries kept quiet so that no visitor text reaches a log; the settings
  table held to the code by a test. Added in this review.
- Routed: cold — `codev/resources/arch.md`, "Verified-Wrong Assumptions" — five entries from
  this project: the SDK's redirects, pytest-socket and name lookups, SQLite's deletes, the
  provider's refusal of a library's default client name, and Railway's volume owner. Added in
  this review.
- Routed: hot — the map in `arch-critical.md` gains "The reference host". No fact was added or
  demoted.

## Lessons Learned Updates

- Routed: hot, with its full entry in cold — Tests that can fail — [From 2] Test a claim where
  it is made: what a visitor sees in a real browser, what is erased in the file's bytes, what a
  library does in its source, and what runs in the container it runs in.
  - Applies when: a requirement is about a screen, a file, an outside library or a deployed
    image. Does not apply when: the claim is about the code's own return values.
  - Came from: something that went wrong (notices checked by source order; digests left in
    free pages; the suite reading the image's `HOST`), and something that went right (the
    SDK's redirect behaviour read before it was relied on).
- Routed: cold — Tests that can fail — [From 2] Bound every wait in a test.
  - Applies when: a test waits on a task, a server or a close. Does not apply when: the code
    under test is synchronous.
  - Came from: something that went wrong (a test hung for an hour under a deliberate break).
- Routed: cold — Tests that can fail — [From 2] A deliberate break must fail on the test meant
  for it, and every file must be checked restored byte for byte after the run.
  - Applies when: running breaks against a test suite. Does not apply when: a check has a
    single test.
  - Came from: something that went right (several tests were tightened when a break passed or
    failed elsewhere).
- Routed: cold — Building a service — [From 2] For every endpoint, name what bounds the outside
  connections it opens, as well as the money it spends.
  - Applies when: a request can make the service connect elsewhere. Does not apply when: it
    only reads local state.
  - Came from: something that went wrong (setting up a conversation opened tool sessions that no
    limit counted).
- Routed: cold — Building a service — [From 2] Give up a request on purpose in a test, at each
  point it can be given up, and check what is still open afterwards.
  - Applies when: work runs on tasks that outlive a request. Does not apply when: nothing is
    held across an `await`.
  - Came from: something that went wrong (leaks of connections, places and panes, found by
    tests that gave up a request part-way, and one by review).
- Routed: cold — Outside tools and sources — [From 2] Measure an estimate against the real
  count, on every script the inputs use, before setting limits from it.
  - Applies when: a token, size or cost estimate drives a limit. Does not apply when: the real
    count is available before the decision.
  - Came from: something that went wrong (four characters to a token was off by 2.39 times for
    vocalised Arabic).
- Routed: hot — the map in `lessons-critical.md` gains "Building a service", a new section of
  `lessons-learned.md`. The hot list goes from nine lessons to ten, its cap. Nothing was
  demoted.

## Flaky Tests

No flaky tests encountered. One to watch:
`test_many_turns_started_at_once_never_have_more_than_16_requests_in_progress_and_the_totals_are_what_was_spent`
(`reference/tests/test_limits.py`) asserts that exactly 16 requests are in progress at once.
It has not failed, but it is the assertion most likely to fail on a heavily loaded machine.

## Follow-up Items

- **The verify phase and the public deployment**, on the owner's say-so: create the Railway
  service from `OPERATING.md`; the plan's scenarios 40 to 42 (the page over HTTPS, a merge
  deployed by itself with the totals kept, a low visitor limit reached); observe `X-Real-IP`;
  write the public address into `reference/README.md`; set `BROWSER_URL` once the
  collection's site is live; and read finding 5's first days from the log. The owner confirms
  with the Ansari project before the address is announced. This is owed after the merge, on
  the owner's separate say-so. The verify phase before the merge runs the host locally only.
- **The daily limits** are to be set again once finding 5 says what the service really costs.
- **Issue #6**: the prompt-fade demonstration, and host tests 32, 36 and 40.
- **Issue #5**: the Claude Code prompt adapter.
- **Issue #3**: there is no link form that opens the page with a value system already chosen.
- **The root README** could point to `reference/` and, later, the public address: for the
  architect.
- **Findings 4a to 4h** for the standard's next version.
- **Python versions**: CI tests only Python 3.14, while the project declares 3.11 or later. The
  suite passed on 3.11 to 3.13 once, for this review.
- **Small items carried from the reviews**: the `sse` client has no read timeout; an empty tool
  result goes back as an empty string; `netguard.Transport` drops the pool httpx2 built, with
  no comment saying so; tool names are not checked before they are sent; no test shows a
  session working after a timed-out call; `EXPOSE 8000` is fixed while `PORT` is a setting;
  the image carries `reference/tests/`; a comment in the Dockerfile on BuildKit, after checking
  Docker's documentation.
