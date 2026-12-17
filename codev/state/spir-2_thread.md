# spir-2 thread — reference implementation (issue #2)

## 2026-11-20 — specify: first draft

Read the approved spec for the standard and its files on `builder/spir-1` (pull request #4),
issues #1 to #3, and the architect's starting notes on #2. `spec/` and `values/` are not on
`main` yet, so this branch does not have them.

Checked from here:

- Ansari MCP server answered `initialize` (protocol `2024-11-05`, server "Ansari" 1.0.0) and
  `tools/list` (one tool, `answer_islamic_question`) at 03:11 UTC on 2026-11-21. Plain JSON
  replies, no session identifier.
- Tinker and Claude Code hook documentation, read on 2026-11-20. Notes that matter later:
  the generated-token limit is `max_completion_tokens`; reasoning comes back in
  `reasoning_content` and is to be sent back with earlier assistant turns; replies carry
  `usage`; the hook cap of 10,000 characters is per string, and text over it is replaced by
  a file path and a preview, not cut.

Not checked: anything on Tinker. There is no provider access in this worktree. Asked the
architect how a key is supplied and whether it is a second account.

Choices made in the draft, to be confirmed at the spec gate:

- A local web application: a Python server and a page with no build step.
- The host uses the standard's checker as a library for reading, validity and rendering,
  and writes only the run-time behaviour itself.
- Level 2. The Roman Catholic example keeps its depth in a skill and bundled texts, so its
  pane answers from the prompt and says it cannot open its catechism. Raised as an open
  question.
- Reinjection is counted at one token for every four characters. The provider's reported
  counts are used only for the context window.
- The long conversation is a script in which a turn may carry a reply written in advance.
- "Base model" and "prompt only" panes are controls and are labelled as such, because a
  conforming host always reinjects.
- Prompt on top of the `omit` checkpoint is tested against a temporary copy of the package,
  not through a switch in the host.
- The Claude Code adapter is a command given the package's location that also prints its
  hook configuration.

Architect's reply on provider access (2026-11-21): the owner is being asked. The only access
known belongs to the account that trained the checkpoints, so it would not settle the
second-account check. Carry on: spec on the reported facts, live verification as the plan's
first step.

## 2026-11-20 — specify: reviewed, at the spec-approval gate

Codex and Claude both asked for changes; the Gemini lane produced no review (its CLI exited
with code 3). All points taken except one detail (MCP session identifiers and reply formats
are left to the client library). The main changes:

- A probe in a script is answered by the model, shown and recorded, and not carried forward,
  so every pane continues from the same conversation.
- The context window is checked before a request with the host's own count (four characters
  to a token) plus the reply limit. Reported counts are shown and recorded only.
- Numbers: 8 tool calls a turn, 120 seconds for a tool call, 300 seconds for a model request,
  8,192 tokens for a reply, 65,536 for the host's window. All settings.
- The host checks `Host` and `Origin`, and does not follow a redirect from a consented
  address.
- The adapter keeps no state: it finds its last placement in the transcript. This rests on
  Claude Code writing hook text into the transcript, to be checked first.
- Consent on a command-line run is given in the command, by package and server.
- Records name packages by collection folder and hold no machine path or user name. Only
  scripted runs made for the findings are committed.

Four questions are open for the owner at the gate, each with a recommendation: demo length
under 64K, the live link as a local directory, Level 2 (the Roman Catholic pane then cannot
open its catechism), and replies written in advance in the long script. Two practical
matters for the architect: provider access, and getting `spec/` and `values/` onto this
branch before implementation.

## 2026-11-21 — spec revised at the gate: the adapter is not a conforming host

The architect relayed a finding from project 1's compatibility note (`spec/compatibility.md`,
"Where this departs from the specification"). A Claude Code hook's text goes into the
conversation inside a system reminder, not into the system prompt, so a hook adapter cannot
meet the standard's rules on placement, exactness and placing the wrapper once. Whether the
standard should allow that placement is with the owner.

Part 11 was rewritten to say what the adapter does and where it departs, in the note's own
six points, and that it does not make Claude Code a conforming host. Session starts now
follow the note's table: emit at start-up, clear and compaction; at a resume or a fork only
if the conversation does not already hold the wrapper. The cap is measured in UTF-16 code
units, the stricter reading, since Claude Code does not say what it counts. The live checks
now include the things the note marks as not tried.

Also read `spec/specification.md` on the same branch, now that all five phases of project 1
are built. Two things taken from it: the system prompt, tool definitions and a package's own
reminder are not counted toward its interval; and the reminder is a content block of its own
where the API has content blocks, otherwise one string. Which form the Tinker endpoint takes
for this model is for the first live check. The requirements are numbered H1 to H10 there.

The spec is still at the spec-approval gate.

## 2026-11-21 — spec not approved; rewritten for a public service

The owner did not approve the spec. He wants the chatbot runnable on the internet, with no
local operation required. Hosting and public deployment are now in scope, and the issue body
says so. The spec was rewritten around a service at a public address. It is back at the
spec-approval gate.

What changed:

- **Who pays.** The service holds the operator's key. Visitors bring nothing. Spending is
  limited in money, worked out from the provider's reported token counts and its published
  prices: by default $0.50 a day for one visitor and $5.00 a day for all visitors, checked
  before every model request. The daily totals survive a restart. The provider offers no
  spending cap of its own that could be found, so the operator's guide recommends an account
  paid for in advance.
- **Abuse.** Limits on message length, turns per visitor, model requests at once, and calls a
  day to any one tool server. An off switch for live chat. No package, script, key or request
  of a visitor's own making is accepted.
- **Privacy.** Conversations live in the service's memory for the visit and are written
  nowhere. Logs hold counts and no text. A visitor can save their own record to their own
  machine.
- **Consent.** Per visitor, per visit, per package and server, in the browser.
- **The link to the collection.** The service is deployed again whenever `main` changes and
  reads `values/` from the commit it was built from. Fetching from GitHub while running was
  rejected: the packages and the standard would come from different commits.
- **Recordings.** The committed records behind the findings can be opened on the service,
  marked as recordings. They need no model, so the page still shows something when a limit is
  reached or live chat is off.
- **No second catalogue.** The service lists what is needed to pick panes, plus what the
  standard requires a host to show before activation, and links to the collection's browser
  (issue #3) for the rest.
- **Where it runs.** One small instance that stays up. Railway is recommended, at about $5 to
  $20 a month. Four other platforms are compared. The owner decides, and the first public
  deployment waits for his say-so.
- **The adapter** (part 11) now allows for the expected change to the standard that lets an
  outside adapter place the wrapper at the start of the conversation if it says so. The other
  five departures stand.

Live checks, 2026-11-21 05:20 UTC, all against the real endpoint: Inkling 2 Small follows a
system prompt, calls a tool and answers from the result, takes a user message as two text
blocks and a system message mid-conversation, and reports cached tokens. The declared
checkpoint loads from `base` and `adapter` alone, returns no reasoning, and follows a system
prompt. A checkpoint path that does not exist gives HTTP 404, which is the load-failure
signal the host needs. Two consequences in the spec: the reminder is a content block of its
own, as the standard prefers, and a declared model is addressed as `base;adapter`. One
surprise: the endpoint refuses a request sent under a programming library's default client
name (HTTP 403), so the host sends a named client. Loading the checkpoint from a second
account is still not verified.

The owner's four earlier recommendations: demo under 64K, Level 2 and replies written in
advance are unchanged. The live link changed as above.

For the owner at the gate, each with a recommendation in the spec's Open Questions: where it
runs; the limit figures; whether the host should offer web search now that the Roman
Catholic example is to take its detail from it (recommended: no, in this project); declared
models on the public service; no moderation of the host's own; and confirming with the
Ansari project that a public demonstration may call its server.

The revised spec has not been through a second review round. Porch is holding at the gate
and has not asked for one.

## 2026-11-24 — second review round on the hosted spec; the adapter leaves this project

Two reviews of the hosted rewrite (Codex and Claude) asked for changes, and the architect
consolidated them on issue #2. The owner then withdrew one of them: no consent prompt for
visitors. The spec is revised and still at the spec-approval gate.

- **The Claude Code prompt adapter is now issue #5.** Its part, criteria, scenarios, finding,
  risks and references are out of this spec. The chatbot is the whole of this project. The
  spec's parts after 10 are renumbered: findings are part 11, the public service part 12,
  where it runs part 13.
- **Consent is the operator's.** The standard accepts the user's or the operator's consent.
  On the service the operator gives it once, by deploying the service with a package in its
  collection. A visitor is asked nothing. A pane with a connected tool says in one line where
  questions are sent. One consequence, stated in the spec: merging a package that declares a
  server into `values/` is also the decision to let the service use that server.
- **The public service is a required deliverable.** Criteria marked (service) are acceptance,
  met on the deployed service. Only the owner can waive them. Criteria marked (live) are
  research checks that may be reported as not verified.
- **Free use that costs memory.** At most 100 conversations at once and 4 for one visitor. A
  script play counts as a turn.
- **How long a turn can take.** A turn has 240 seconds in all. A model request fails at 180.
  The platform is asked to keep a response open for five minutes, which now covers a turn.
- **Two value systems at one boundary.** Counts are read before any reminder is placed there.
- **Reasoning.** Shown and recorded as received, never sent back, so it adds nothing to a
  count or to the size of a request. To confirm on the first live tool call that the endpoint
  does not need it back.
- Smaller: a day is a UTC calendar day; a visitor's address is kept only as a digest keyed
  with a secret that changes daily; user messages are the only reminder boundaries; H11 is
  named; the checker is used from the `spec/` tree, so a deployment carries `spec/` and
  `values/`.

Held, on the architect's instruction, until the owner says whether the prompt-fade
demonstration stays in the first version: the script, probes, recordings and control panes
are as they were. That leaves two items of the review list open, both a sentence each: the
room left after the long script (item 5) and whether a probe adds to the count (item 7).

The standard's branch was read again. The Roman Catholic example now takes its detail from
web search and declares no search server, so on this host that pane answers from its prompt
and says it cannot search. Whether the host should offer search is still the owner's
question.

## 2026-12-05 — state saved ahead of a machine shutdown

Written so that a fresh conversation can pick up from this file alone.

**Where the project is.** SPIR, strict mode, phase `specify`. Porch is waiting at the
`spec-approval` gate. The gate is not approved, and nobody has relayed an approval. Only the
spec exists: no plan, no code, no pull request. Branch `builder/spir-2` is pushed and level
with its remote at commit `8d0764d`. Nothing is running in the background, and no job, wait
or consultation is in flight.

**What the spec says now** (`codev/specs/2-reference-implementation-inkli.md`): a chatbot on
Inkling 2 Small, run as a public service that anyone can open in a browser. Parts 1 to 10 are
the host, the collection, the window, declared models, tools, scripts and records. Part 11 is
what the project finds out, part 12 the public service (limits, abuse, privacy), part 13
where it runs. The Claude Code prompt adapter is not in this project. It is issue #5.

**Waiting on the owner, through the architect.** Nothing below is mine to decide.

1. Whether the prompt-fade demonstration (the long script, probes, recordings and control
   panes) stays in the first version.
2. The six hosting questions under the spec's Open Questions 1 to 6: where it runs (Railway
   recommended), the limit figures, web search for the Roman Catholic pane, declared models on
   the public service, no moderation of the host's own, and Ansari on a public service.
3. Approval of the spec itself.

**What to do when an answer arrives.**

- If the prompt-fade demonstration stays: finish the two review items held for it, both in
  part 9 of the spec. Item 5: say whether the long script's 50,000 tokens include the wrapper
  and the reminders, make the script fit the 65,536-token window with the 8,192-token reply
  limit in every prompt-fade pane, and state the real number of follow-up questions. As it
  stands the arithmetic leaves room for about three, where part 12 says "about five". Item 7:
  a probe, its answer and a reminder attached to it add nothing to the count, and that goes
  in part 11 as a host rule the standard does not define.
- If it goes: take the script, probes, recordings and control panes out of the spec, with
  their criteria, scenarios, risks and the findings that depend on them, and say what the
  first version shows in their place.
- Fold the owner's answers to the hosting questions into Desired State, so the spec states
  one design. Then commit, push and tell the architect. The spec stays at the gate.
- Run `porch approve 2 spec-approval --a-human-explicitly-approved-this` only after the
  architect relays the owner's approval. Then `porch next`, and keep its whole output the
  first time.

**Before implementation can start.** This branch has no `spec/` and no `values/`. Pull
request #4, which carries them, is still open. The architect decides how they reach this
branch. The first live tool call should confirm that the endpoint does not need a reply's
reasoning sent back.

**Live checks.** A provider key for live checks has been made available to this builder,
outside the repository. It is from the account that trained the checkpoint, so loading the
checkpoint from a second account is still not verified. The results of the checks made on
2026-11-21 are in the spec's Current State. The small script that made them was in a
temporary directory and may not survive a restart. It is quick to write again and nothing
depends on it.

**Standing rules a new conversation needs.** Stage files by path, never all at once. Never
approve a gate without the owner's decision relayed by the architect. Never edit
`status.yaml` by hand. Change nothing under `spec/` or `values/`. Findings about the standard
go to the architect. The review files under `codev/projects/` and the `.builder-*` files are
untracked on purpose.

## 2026-12-16 — the owner's ruling: approve with the hosting answers, cut prompt fade

Resumed after the machine restart. The owner ruled on the spec ("cut"): he approves it with
every recommended hosting answer and without the prompt-fade demonstration in the first
version. The approval is recorded only after the architect checks this revision, so the gate
is still open and nothing has been approved here.

The standard reached `main` the same day, and `main` was merged into this branch (a merge, not
a rebase). `spec/` and `values/` are now on the branch.

The spec now describes a side-by-side page: the plain model and one pane for each example
value system, with the Islam example's fine-tuned model available as a pane of its own,
without the prompt. Gone: the prompt-fade arrangement, scripts, probes, replies written in
advance, records and recordings, the control pane, and the findings that rested on them.
Reinjection is still done, tested against the fixtures, and not shown to visitors. A pane
holds one value system, and mode B is not offered, so host tests 32, 36 and 40 wait for the
follow-up. A new part 12 lists what moved. Review items 5 and 7 fell away with the scripts.

Judgement calls, all toward the simplest: reasoning is neither shown nor sent back; each
pane's reply appears when complete; a visitor saving their own record went with the records.

One review round on the cut version, Codex and Claude, one at a time with the machine's load
under 30. Codex asked for changes and Claude commented. The fixes are mostly about money:
before each model request the most it could cost is now counted against both totals, and
replaced by the real cost when the provider reports it, so a failed request is not free and
no total can pass its limit. Also: the day's digest key survives a restart with the totals; a
turn needs a place for every pane or it is refused as busy; at most 50 conversations on a
1 GB instance; a 30-second deadline to connect to a tool server; the start-up log lists every
declared server's address for the operator; plain text, not markdown. The 20-turns rule is
cut. Responses are in `codev/projects/2-reference-implementation-inkli/2-specify-r3-rebuttals.md`.
The `consult` command writes each review over the first round's file of the same name, so the
first-round files were saved before this round and put back afterwards.

## 2026-12-16 — spec approved; the plan

The architect relayed the owner's approval of the spec in this form ("cut", 2026-12-16 21:23
UTC). Issue #6 holds what was cut, and the spec now names it. `porch approve 2
spec-approval --a-human-explicitly-approved-this` ran on that relayed decision, and porch
moved to the plan.

Before planning, the two Railway facts were looked up in Railway's own documentation: it
deploys when a commit is pushed to the connected branch, and a response may stay open until
5 minutes pass with no data, so a 240-second turn fits. Also from those pages: the visitor's
address comes in `X-Real-IP`, and config-as-code files are deprecated and closed to new
services, so the operator's guide lists the settings instead. Whether a volume keeps its data
across a redeploy is not stated, and the verify phase observes it. The MCP SDK, version
2.3.0, takes an HTTP client of the caller's own for both server types, so the address check
can sit on the connection itself.

The plan has five phases: panes (no network), turns (the model, the tools, the deadlines, and
the live checks), spending and limits, the page, and deployment with the docs and CI. The
public deployment comes after the merge, in the verify phase, on the owner's say-so, because
Railway deploys from `main`.

The plan reviews run one at a time, each when the machine's 5-minute load is under 30, though
porch asks for them in parallel.

Housekeeping for the pull request: `.gitignore` on `main` now keeps consultation records and
thread files off the branch. This branch tracks its thread file and two rebuttal files from
before that rule. All three come off the branch before it becomes a pull request.

Plan review, one round: Codex asked for changes and Claude commented; Gemini's quota was used
up, so it did not run. Every point was taken except two optional cuts. The main changes:
- Tools are their own phase, with the address check made on the connection itself. The SDK
  follows same-origin redirects by itself, so the host's transport refuses every redirect.
- Restart and idle are told apart by a process token in the cookie.
- The browser's security rules are tested automatically.
- `HOST`, `PORT`, `REPOSITORY_URL` and `CLIENT_ADDRESS_HEADER` are settings.
- The checker is installed editable.
The answers are in the round's rebuttal file, which stays off the branch.

## 2026-12-16 — plan approved; phase 1 (panes)

The owner approved the plan at 4d57e0d (relayed by the architect, 22:04 UTC). `porch approve
2 plan-approval --a-human-explicitly-approved-this` ran on that decision. Approved: building
in the repository, and a few live test questions. Not approved: anything on Railway.

Phase 1 is built: the project under `reference/`, the collection listing, and the three kinds
of pane. 284 tests pass with sockets disabled, and the four checker commands pass. Three
deliberate breaks each made a test fail: the reminder rule, the window rule and the count.
One change from the plan: the command line's first command is `offers`, which lists what the
collection offers. `serve` comes with the web front in phase 5, so there is no command that
does nothing yet.

Phase 1 review: Codex asked for changes and Claude approved; Gemini's quota was used up.
- Taken: every setting the spec names is now in `settings.py`, with tests. A request's size
  counts tool-call ids. Every declared model is kept beside the offered ones. The tests were
  tightened.
- Not taken: dependencies and `serve` come with the phases that use them. A package the
  checker cannot judge stops the listing; CI keeps such a package off `main`. A declared
  window with no room for a reply is offered, and its pane stops at once. That is pinned by a
  test.
341 tests pass, and two more deliberate breaks were caught.

## 2026-12-16 — phase 2 (turns with the model)

Built: `provider.py` (the Tinker client), `turn.py` (one message to every pane at once), the
stand-in model in `tests/standins.py`, and tests for both. 395 tests pass with network sockets
disabled, and the four checker commands pass.

How it works:
- The client sends the pane's request as built, with the key and the client name
  `values-host/0.1.0`, and reads only the reply's text, tool calls, reasoning, finish reason and
  usage. An answer in any other form is a failure with its reason, never an empty reply.
- Each request has the model deadline, kept around the whole request. Each pane runs on its own
  task inside the turn's deadline, and each outcome is handed on as soon as it is complete.
- Before each request the turn asks a spending gate, which is told afterwards what the request
  used, or nothing when it failed or was cut off. Here the gate lets everything through; phase
  4 supplies the ledger.
- A 404 for a declared model is a failure to load. The pane says which model failed and goes on
  as its package in mode A, in the same turn.

Decisions the spec leaves open, each the simplest deterministic one, each pinned by a test:
- A pane that stops (a failure, a deadline, a refusal, a request too large) stays stopped for
  the rest of its conversation, because it now lacks a reply the other panes have.
- A declared model that fails after the conversation has begun: the conversation so far is
  placed again as mode A places it, so the request is exactly what a mode A pane would send for
  the same messages, reminders included. The standard says to go back to mode A with the prompt
  and reinjection, and does not say how a conversation under way is counted. Sent to the
  architect as a finding.
- A reply cut at the limit is kept, and the pane says it may be cut short. A reply asking for a
  tool stops a pane that has none; phase 3 gives tool calls their loop.

Also in this phase:
- The five deferred points from the phase 1 review are taken: defaults come from the fields; the
  wrapper and reminder are rendered once; `offers` has a test; host test 33's mode A half is
  asserted; a setting with spaces around it is refused.
- The HTTP library is `httpx2`, the one the MCP SDK uses, so the host will have one.
- Unix sockets are allowed in tests because asyncio's event loop needs a pair. Network sockets
  stay blocked. Live tests are deselected unless run with `-m live`.
- Two test files beyond the plan's list: `test_provider.py` and `test_cli.py`.

Deliberate breaks, each made tests fail and was put back: no fallback; outcomes in the panes'
order; no model deadline; the gate not told of a failure; the turn deadline not kept; a stopped
pane asked again; cached input beyond the input accepted; defaults from a built `Settings`; the
wrapper rendered on each access; the gate asked after sending; spaces around a setting kept; a
fallback that replays nothing.

Live checks, run once on 2026-12-16 at 22:41 UTC, five small requests:
- Inkling 2 Small answered with `plain-speaking`'s wrapper as the system prompt (the first half
  of 37). Provider input 452 tokens; the host's count, at four characters to a token, 450.75.
- The `example-islam` checkpoint loaded from `base;adapter` and answered in mode C (39). Input
  28, output 54.
- `max_tokens` is honoured: with a reply limit of 32, output was 32 and the finish was `length`.
- Cached input is part of the input: the same request twice reported input 1,107 both times,
  with 0 and then 1,024 cached. Phase 4 charges the cached part at its own price and the rest
  at the input price.
- Not verified live: a refusal as too long. The provider accepted a reply limit of 9,000,000
  tokens without refusing, so it could not be provoked cheaply. A prompt beyond the model's
  window would cost several cents if accepted. The refusal is tested with the stand-in.

## 2026-12-16 — phase 3 (tools)

Built: `netguard.py` (the address check, a network backend for the connection pool, and a
transport that refuses every 3xx), `tools.py` (a package's remote servers connected through the
MCP SDK 2.3.0 over that client, `http` and `sse`, no local server started, no capabilities
offered), and the tool loop in `turn.py`.

The STOP check came first and passed: the address check sits under the SDK for both transports.
Every connection the SDK makes goes through the backend's `connect_tcp(name, port)`, which
resolves once, checks every address, connects to a checked address and never to the name; TLS
is then started by httpcore with the name. Replacing the pool uses one internal attribute of
httpx2's transport (`_pool`). A test fails if a request ever bypasses it: the request would go
to the system resolver, which the tests block.

Decisions the plan leaves open, each the simplest deterministic one, each pinned by a test:
- The backend tries the checked addresses in the order the lookup gives them, until one
  connects. Only checked addresses are tried.
- The address check is a fixed table from IANA's special-purpose registries, not Python's
  `is_global`, whose answers changed between patch releases. IPv6 must be global unicast
  (2000::/3) outside the reserved blocks inside it, which refuses every form of IPv4 inside IPv6.
- Two servers of one package offering a tool of the same name: the first declared is offered.
  The standard is silent on this; sent to the architect as a finding.
- A call in a pane with no tools, or to a name not offered, is reported to the model as a
  failed call, and the turn goes on. It replaces phase 2's stop for a pane with no tools.
- A block in a tool result that is not text is named in the result and not passed on.
- A server whose connection drops is shown as not connected and its tools are no longer
  offered: a pane's `tools` is now a live set whose definitions are read for each request.

Also in this phase:
- `collection.py` reads the servers from `.mcp.json` (`Package.servers`), which the plan's file
  list for this phase did not name.
- A fallback pane keeps its tools ("Tools stay connected in both modes").
- `Outcome.tool_uses` holds each call and what went back, for the pane's view.
- Stand-in tool servers are the SDK's own server under uvicorn on a Unix socket, reached through
  a stand-in network whose lookups and connections each test chooses. The stand-in connection
  records the name TLS is started with and goes on in plain HTTP.
- Observed in the SDK: its server sends "Error executing tool <name>" and not the error's text;
  its `sse` client logs and drops a failed POST, so such a failure shows as the deadline.
- For phase 5: the SDK and httpx2 log requests at INFO and messages at DEBUG. Their loggers
  must stay above DEBUG so nothing a tool answered reaches a log.

Tests: 499 pass offline (`cd reference && uv run pytest -q`), 104 of them new. Deliberate breaks,
each made tests fail and was put back: IPv6 outside global unicast allowed; connecting to the
name; only the first address checked; a second lookup for the connection; redirects passed on;
the pool not replaced; no connect deadline; no call deadline; a capability offered; `sse` taken
as `http`; a dropped server still offered; the last declared server winning; a ninth call
made; the gate not asked after a tool call; a fallback that drops its tools; a default type of
`sse`.

Live checks, run once on 2026-12-16 at 23:16 UTC, with the project's key:
- Ansari (`https://mcp.ansari.chat/mcp`) resolved to three public IPv4 addresses and connected
  through the host's backend. It lists one tool, `answer_islamic_question`. The pane's line:
  "Questions in this pane may be sent to the tool server ansari, at
  https://mcp.ansari.chat/mcp."
- The Islam pane on Inkling 2 Small, asked for the ruling on shortening the prayers while
  travelling, called `answer_islamic_question` once (the second half of 37, and 38). The reply
  built on what came back: it gave Qur'an 4:101 and the hadith Ansari returned, and said they
  came from Ansari. Two model requests: input 1,401 then 3,734 (1,280 cached), output 193 then
  1,606.
- Seen in passing: Tinker accepted an assistant message with null content and tool calls sent
  back. Not verified live: one with null content and no tool calls.

### Phase 3 review, iteration 1

Gemini skipped (quota), Claude approved, Codex asked for two changes, both taken:
- A public address of the service's own machine is now refused: an address a socket can be
  bound to here is the machine's own, and the backend checks every address with it. On a
  machine that lets a socket bind any address, it fails closed and nothing is connected.
- More of a tool's result goes back to the model: a resource embedded as text, a link to a
  resource by name and address, and structured content as JSON when no block is text. Images,
  audio and binary data cannot go in a text tool result, and are named with their media type.

From Claude's comments: `httpcore2`, `mcp-types` and (dev) `uvicorn` are declared at the locked
versions, and the public `httpcore2.AnyIOBackend` replaces the private import.

Two more live checks, 2026-12-16 23:28 UTC, the project's key, a few hundred tokens in all:
- A conversation holding an assistant tool call and its result, sent with no tool offered (a
  pane whose server has dropped), was accepted and answered.
- An assistant message with no text and no tool calls, sent back, was accepted. This settles the
  deferred point from the phase 2 review: it is sent as it is.

506 offline tests pass. Five more deliberate breaks each failed and were put back.

### Phase 3 review, iteration 2: approved

Codex and Claude approved (Gemini skipped, quota). Claude's non-blocking watch items, carried on:
- The `sse` client is built without the SDK's read timeout, so a server that goes silent without
  closing its stream stays "connected" until a call reaches its deadline. Keep as a deliberate
  choice and say so in the review, or pass the read timeout through.
- Closing a connection may wait up to the connect deadline. In phase 5 it must not sit on a
  visitor's request path (a pane change, the idle sweep, the conversation cap).
- No test yet shows a session still works after a timed-out call.
- A result with no blocks and no structured content goes back as an empty string.
- `netguard.Transport` drops the pool httpx2 built, unopened; worth a comment.

## 2026-12-17 — phase 4 (spending and limits)

Built: `ledger.py` (the day's totals in SQLite in the data directory), `limits.py` (the limits on
use, the admission of a turn, and the spending gate), `log.py` (JSON lines on standard output).
The turn's outcomes gain a cause in a word; the toolbox gains the day's count of calls per
server.

How it works:
- The ledger keeps, for the current UTC day only: the day's random key, the service's total,
  each visitor's total under the HMAC-SHA256 of their address with that key, and each tool
  server's calls by its address. Money is kept as exact decimals. One connection, one lock, one
  transaction for each reservation, correction or count. The first use after midnight UTC
  deletes everything of the day before and makes a new key.
- Before each request the gate reserves the request's size by the host's count at the input
  price plus the reply limit at the output price, against both totals, the service's checked
  first. When usage comes, its cost replaces the reservation; when none comes, it stays. A
  correction for a day that has ended changes nothing.
- Admission refuses, in this order: live chat off; a message over 4,000 characters; a turn in
  progress from the same visitor; a spending limit reached; not a place for every pane. A
  conversation over 50, or a visitor's fifth, is refused as full. A conversation idle for 30
  minutes is dropped at the next look at the conversations, or by `sweep`. The day and the idle
  limit are read from one clock the tests set.
- A tool call is counted when it is sent. The 501st in a day is not made, and the model is told
  why; the server's tools are no longer offered and its line says it is not available for the
  rest of the day.
- A turn's log line: time, the visitor's stored form, duration, what was charged, and for each
  pane its kind, package, whether it fell back, how it ended (a word, never the provider's
  text, which can repeat what was sent), token counts, cost and tool calls. One line at
  start-up for each package, with its servers' addresses and its declared models.

Decisions the spec leaves open, each the simplest deterministic one, each pinned by a test:
- A visitor has "reached" their limit when what is left is less than the least any request
  reserves (the reply limit at the output price, $0.008192 at the defaults). Then no request of
  theirs could be sent, so the turn is refused at admission with the message, rather than
  started and stopped in every pane. A turn admitted near the limit stops pane by pane with the
  same message.
- Reaching a limit exactly passes nothing; only passing it is refused.
- At midnight UTC a visitor's stored form changes, so their conversations and a turn begun
  before it stay counted under the old form until they end. The service-wide limits hold
  throughout.
- An IPv4 address reached over IPv6 is the IPv4 address; any other address is kept in its one
  canonical form.
- A missing data directory is refused, not made: on Railway it is the volume, and totals written
  anywhere else would not survive a deployment.
- The first declared server keeps a tool name when it has had the day's calls; a later
  server's tool of the same name is not offered in its place.
- The libraries that carry what a model or tool sends log nothing: `mcp`, `client` (the SDK's
  client logs under that name), `sse_starlette` (the SDK's streaming library, which logs every
  event), `httpx2` and `httpcore2`. The test found the SDK logging each message at DEBUG under
  `mcp.*` and the streaming library logging a tool's result.

Found by a test while building: `Admission.run` logged and gave back its places before the
inner turn had cancelled its panes, when its reader stopped early. A request could then be in
progress without a place, and the log missed its kept reservation. The inner turn is now closed
first.

A finding about this project's spec, sent to the architect: the reservation counts input at four
characters to a token, and the provider can count more (452 against the host's 450.75 in the
live check of phase 2; more for scripts with fewer characters to a token). So a corrected total
can pass its limit by a little, and "neither total passes its limit" holds only as nearly as the
host's count does. The prepaid credit remains the hard ceiling.

For phase 5: call `quiet_libraries` at start; switch off uvicorn's access log (it logs
addresses); read `Admission.run` through `contextlib.aclosing` and release the admission if the
stream never starts; run `sweep` on a timer; touch the conversation when a turn ends; close a
dropped conversation's tools off the request path; and make the default data directory exist
for a local run.

Tests: 541 pass offline (`cd reference && uv run pytest -q`), 35 of them new, with no resource
or unraisable warnings (`-W error::ResourceWarning -W error::pytest.PytestUnraisableExceptionWarning`).
The tool-test helpers moved to `conftest.py` and `standins.py` so the new tests share them.
37 deliberate breaks each made tests fail and were put back byte for byte, among them: cached
input charged twice; the reply limit left out of a reservation; usage ignored; no usage dropping
the reservation; reaching a limit exactly refused; the service's limit not checked; the day
before not deleted; the key kept at midnight; addresses not put in one form; tool calls not
limited or not counted; a spent server's tools still offered; the off switch, the message limit,
the turn in progress, the spending check at admission and the places each removed; a 17th
request allowed; idle only after more than 30 minutes; the inner turn not closed before
release; each quietened library left out; the provider's words logged as the outcome.

### The overrun past a limit, measured (2026-12-17 00:01 UTC)

The architect agreed with the five decisions and with keeping the plan's reservation, with no
margin (00:00 UTC). The finding goes into `reference/OPERATING.md` and the review, as a known
limit. One live run with the project's key, four requests in a plain pane with a reply limit of
one token, provider input against the host's count:
- "Hi": host 0.5, provider 16, so about 15 tokens of chat template a request.
- English, 1,355 characters: host 338.75, provider 326 (0.96: the host counts more).
- Plain Arabic, 1,125 characters: host 281.25, provider 381 (1.35).
- Vocalised Qur'anic Arabic, 1,515 characters: host 378.75, provider 906 (2.39, the worst seen).
- Phase 2's English wrapper: host 450.75, provider 452.

A total passes its limit only by the excess of the requests in flight when the last one that
fitted was reserved: at most 5 for one visitor and 16 for the service. The largest request is
57,344 tokens by the host's count, so at $0.30 a million input the excess is at most about
$0.024 a request for vocalised Qur'anic text filling the window, and $0.006 for plain Arabic.
At worst one visitor passes $0.50 by about $0.12 ($0.03 for plain Arabic), and the service
passes $5.00 by about $0.38 ($0.10). Cached input costs a tenth. This assumes the provider takes
more than 65,536 tokens in a request, which was not checked. Sent to the architect.

### Phase 4 review, iteration 1

Gemini skipped (quota). Claude commented without blocking. Codex asked for changes on two points:
- Taken: what the limits keep in memory now knows a visitor by a digest with the process's own
  key, made at start and never stored, so it holds across midnight. The ledger takes the address
  and makes the day's stored form inside each transaction, so a request is charged to the day it
  is made in. Tests for a turn and conversations from before midnight, and for a request after
  it.
- Not changed, by the architect's decision of 00:00 UTC: a corrected total can pass its limit.
  The ledger's docstring says so, and a test pins it.

From Claude's notes: each pane's log line has `counted_input`, the host's count of the answered
requests' input, beside the provider's, so finding 5 can be read from the log; `requests` is now
`answered`; `Limits` exposes `settings`, `ledger` and `log`. Three more for phase 5: the sweep's
timer touches the ledger so the day's key goes at midnight; the address from
`CLIENT_ADDRESS_HEADER` is checked before use; the ledger and limits stay on the event loop's
thread.

544 offline tests pass. 40 deliberate breaks each failed and were put back.

### Phase 4 review, iteration 2

Gemini skipped (quota), Claude approved, Codex asked for one change, which is taken: deleting the
day before's rows left the stored forms of addresses in the file's free pages (checked: the
digest was found in the file after midnight, the key was not). The ledger now sets
`PRAGMA secure_delete = ON` and fails at start if SQLite does not take it. A test searches the
data directory's bytes for the key and the stored forms, before midnight (found) and after (gone).
From Claude's notes: the log's docstring says a turn past midnight is charged in full, and the
test of failing tools asserts which calls were counted. For phase 5's list: a few SQLite
transactions per request build, on the loop's thread. For `OPERATING.md`: the rollback journal is
deleted after each transaction, and what a deleted file leaves on the disk is beyond the host.

545 offline tests pass. 42 deliberate breaks each failed and were put back.

### Phase 4 review, iteration 3, and what is carried forward

Codex and Claude both approved (Gemini skipped, quota). Phase 4 is done at `5e8a1cb`; porch
advanced to phase 5. Its commits: `be1102e` (the phase), `6484844` (iteration 1's answers),
`5e8a1cb` (iteration 2's).

Everything carried to phase 5, in one place (from the notes above and Claude's last review):
- At start, before anything is served: `log.quiet_libraries()`, then `Log.startup(listings)`
  (spec part 7: the operator's record of what deploying consents to). Switch off uvicorn's
  access log, which logs addresses.
- Check the address read from `CLIENT_ADDRESS_HEADER` before it reaches `Limits`; `digest()`
  raises `ValueError` on a non-address.
- Read `Admission.run` through `contextlib.aclosing`, and release the admission if the stream
  never starts.
- In `Admission.run`'s `finally`, `ledger.visitor()` for the log line could raise and hide the
  exception that ended the turn: take the stored form before the turn, or guard that call.
- Run `Limits.sweep` on a timer, and touch the ledger from it, so the day's key goes at midnight
  and not at the first use after.
- Touch a conversation when its turn ends. Close a dropped conversation's tools off the request
  path: closing a connection can wait up to the connect deadline.
- The ledger and the limits are used only on the event loop's thread, never in a thread pool
  (`check_same_thread`). Building a request makes a few small SQLite transactions
  (`tool_calls_spent` per tool); fine at this scale, said in `OPERATING.md`.
- Make the default data directory exist for a local run.

For phase 6 (`reference/OPERATING.md`, `reference/README.md`) and the review:
- The overrun past a limit, with the numbers above (architect's decision: a known limit, no
  margin; the prepaid credit is the hard ceiling).
- `secure_delete`, and that the rollback journal is deleted after each transaction; what a
  deleted file leaves on the disk is beyond the host.
- The plan's "about 600 requests a day" bound on visitor rows no longer follows, because
  reservations are corrected down: restate it (rows are small and deleted daily; how many
  addresses can be claimed depends on the address header's handling).
- `counted_input` is the host's estimate in tokens (quarters), not a count.
- The H4 reading, in the README, and as a finding in the review.
- Readings to list in the review: `Log.startup` names only valid packages (refused and
  unjudgeable ones are never active); `test_many_turns_started_at_once` asserting exactly 16 in
  progress is the assertion most likely to flake on a loaded machine.

## 2026-12-16 — phase 5 (the page)

Built: `web.py` (a Starlette application), the page in `static/` (one HTML file, one script, one
stylesheet, no build step and nothing from another origin), and the `serve` command. Starlette
and uvicorn are now runtime dependencies.

How it works:
- `GET /api/offers` reads the collection each time. Each offer has an identifier (`plain`,
  `package/<folder>`, `model/<folder>/<n>`), the disclosure of part 8 before activation, and the
  head its pane will have. Refused and unjudgeable folders are listed with their rules. The
  commit, when set, is a link under `REPOSITORY_URL`, and each source is a link to its folder at
  that commit.
- `POST /api/conversation` takes only those identifiers, so no request carries a package, a key,
  a model name or a tool address. It closes the cookie's conversation first, so a change to the
  panes starts a new conversation in every pane, and the old one's tools close on a task of
  their own.
- `POST /api/turn` streams one JSON line per pane as each is done, then `{"done": true}`. The turn
  runs on its own task, so however the response ends (finished, the visitor gone, never started)
  the turn is cancelled, its panes stopped and its line logged before its places are given back.
- `GET /api/sent/{pane}` gives the pane's last request body as it was sent.
- The cookie is `conversation=<start token>.<identifier>; Path=/; Secure; HttpOnly;
  SameSite=Strict`. A wrong token gets "the service was updated"; the right token and no
  conversation gets the idle message.
- Every response, a 500 included, carries the content security policy, `nosniff` and `no-store`:
  the guard sits outside Starlette's own error handling.
- At start: `serve` quietens the libraries, opens the ledger (failing with a plain message, as
  for a missing key), and runs uvicorn with no access log and no proxy headers read. The
  lifespan writes the start-up lines before anything is served, runs the sweep each minute
  (idle conversations, and `begin_today` so the day's key goes at midnight), and at the stop
  closes every conversation's tools and the provider.

Decisions the spec and plan leave open, each the simplest deterministic one, each pinned by a test:
- **The origin check** compares the Origin's host and port with `Host`, and not the scheme: TLS
  ends at the platform's proxy, so the service cannot see which scheme the browser used. Any
  other host or port is refused. With `SameSite=Strict`, a page at the same host over plain
  HTTP gets no cookie anyway.
- **The browser link** is `BROWSER_URL/values/<folder>/`, the form the collection's site uses
  (the architect's decision, read from its pull request; first built as `BROWSER_URL/<folder>`).
- **Who runs the service** is a setting, `OPERATOR`, with no default (the architect's decision;
  first built as fixed text, which would be false of anyone else's deployment). The service does
  not start without it while live chat is on.
- **A conversation is made at the first message**, not when the page opens, so a page view does
  not take one of the 50 places.
- **The panes cannot be changed while a message is being answered** (409), so a turn never runs
  on panes being closed.
- **A pane cut off when the visitor leaves stops**, as a pane that reached the deadline does,
  because it lacks a reply the other panes have. Found by a test: before, the next message sent
  two user messages in a row in that pane.
- **The last resort for a fault in the host** (carried from phase 3): an unexpected error stops
  only its own pane, which says so, and the log line records the error's type and place, not its
  text.
- **The turn's log line has the stored form of the day the turn began**, taken at admission, so
  nothing at the turn's end can fail after it and hide why it ended (carried from phase 4), and a
  stored form appears only in lines timed on its own day.
- **The address header** must hold exactly one value that is an address; anything else is
  refused (400), as is a connection with no address.
- **Requests** are JSON objects with exactly the expected keys, at most 64 KiB. An empty message,
  or one that is not valid text, is refused.
- **The status of each refusal**: 413 too long, 409 a turn in progress, 429 an allowance, 503 off,
  busy or full; the page shows the message.

Also in this phase:
- Every item carried from phase 4 is done: `quiet_libraries` then the start-up log before
  serving; no access log; the address checked; the turn read through `aclosing` and released if
  its response never starts; no ledger call in `Admission.run`'s `finally`; `sweep` on a timer
  that also begins the day; the conversation touched at the turn's end; dropped tools closed off
  the request path; the ledger and limits on the loop's thread (every endpoint is a coroutine,
  and `serve` opens the ledger on the thread uvicorn runs the loop on).
- `reference/data/` now exists in a checkout, with a `.gitignore` that keeps everything in it out.
- The tests now block the system's resolver as well as sockets: pytest-socket alone did not stop
  a name lookup, which can reach the network by itself.
- A tool connection whose opening is given up (the request setting up the conversation
  cancelled while its tools connect) now closes as soon as it is made. Before, its task held
  the session open with no owner until the process ended. Found against item 6 of the phase
  prompt's list; tested for both transports, and its break (the close not asked for) fails on
  the test's 5-second bound.
- Not covered by a test: the shield around the turn's cleanup (it matters only when the whole
  request is cancelled, as at a server stop) and `aclosing` in `_run` (the turn's task is never
  suspended at a yield when it is cancelled). Both are defensive.

Tests: 597 offline tests pass (545 before this phase), with `ResourceWarning` and unraisable
exceptions as errors; `ruff check --select F,E9` is clean. New: `tests/test_web.py` (41), and
tests for the fault, the cut-off pane, `close_all`, `begin_today`, the fault in the log, `serve`
(no key, no data directory, its wiring) and the blocked resolver.

Deliberate breaks: 48, each in a copy-and-restore run that checks every file is back byte for
byte. Every one fails, on the test meant for it: the policy, the guard's place, the origin
(port and scheme ignored, no Origin accepted), the cookie's attributes, the start token, the
two end messages, the touch at the turn's end, the address header (read when unset, not
checked, two values), places kept by a turn that never starts, the turn not cancelled when the
visitor leaves, lines held until every pane is done, markup escaped, panes changed mid-turn, the
old conversation kept or its tools closed on the request, no start-up log, nothing closed at the
stop, the timer (no sweep, no new day), extra keys, a leading zero, no size limit, an empty or
invalid message, live chat off, the browser and source links, the fallback and the head sent
with an outcome, the first panes' order, the cut-off pane, the fault (no last resort, its text
kept, not logged), the stored form taken at the end, `close_all`, `begin_today`, the access log,
proxy headers, the libraries not quietened, `innerHTML`, an inline style, the platform-log
notice, a script from another origin. Three tests were tightened by the run:
- "places kept by a turn that never starts" passed at first. Under ASGI 2.3 the turn has begun
  when the first send fails, so the turn's own `finally` gives the places back; under 2.4 the
  send fails before the turn's task runs, and only the response's own release does. The test
  now runs under both.
- the dropped-tools test hung for an hour when the close was moved onto the request (the slow
  stand-in close held the service's stop); its waits are now bounded and the slow close is
  cancelled whatever happens.
- the timer test's waits are bounded, and a 500 is now tested to carry the policy (the guard
  sits outside Starlette's error handling; a break that moves it inside fails).

Manual check at phone width (390 by 844, as a phone, in headless Chrome driven over its
DevTools pipe; the Chrome extension was not connected), against `serve` on 127.0.0.1 with the
project's key:
- The first page shows four panes, plain then the three examples in mode A, with a switcher
  button for each; nothing is wider than the screen; no error in the console.
- One message to every pane: all four answered, the Islam pane after one call to its declared
  tool server, shown in the pane. The turn was charged $0.0036.
- Each pane was reached through its switcher button and screenshotted.
- The cookie, set over plain HTTP on 127.0.0.1 (a secure context to the browser), is
  `Secure; HttpOnly; SameSite=Strict; Path=/`, and `document.cookie` is empty.
- The log held the start-up lines and the turn's line (no text, no address, no key), and the
  stop ran the shutdown with no error. No request line: the access log is off.
- Screenshots kept for the review: `2-phase_5-phone-first-page.png` (the first page) and
  `2-phase_5-phone-answered.png` (the Islam pane after the answer), in this project's folder.
- The message box was sticky at the bottom of the window then. After the first review round it
  is not: see below.

### Phase 5, after the first review round

Codex requested changes, Claude approved with notes, Gemini was skipped (quota). The
architect's answers to the phase's decisions came in the same time, and their changes are in
this iteration, so the second round reviews them.

- **The notices come before typing** (Codex). The spec wants them "where a first-time visitor
  sees them before typing", and the sticky message box could be typed in on the first screen
  with the notices still below it. The box is now in the page's flow, the last thing on it,
  after the notices, and nothing on the page is sticky or fixed. This also settles the
  architect's question of the box covering the page: nothing covers anything. A test holds
  the order and that no `position` is set; a check in a browser (headless Chrome) walked the
  page down at two sizes and found every notice fully on screen at or before the first point
  where any part of the box is: 390x844, box first seen at 360 pixels down, all five notices
  seen; 1280x800, box on the first screen with all five notices above it.
- **A conversation whose set-up is given up closes what it connected** (Claude, 1). `gather`
  lost the toolboxes already made when the request was cancelled. Each pane's toolbox is now
  kept in the conversation as soon as it is made.
- **A refused replacement keeps the visitor's conversation** (Claude, 2). The old conversation
  was closed before the limits were checked. The service-wide case cannot happen: closing
  frees a place, and nothing runs between the close and the check. The visitor's own limit
  can, when their address changed since the conversation opened and the new address already
  has four. `Limits.open(replacing=...)` now checks first and closes after.
- **The browser link and `OPERATOR`** (the architect): above. The requirement first sat in
  `Settings.from_environment`; the suite showed that broke the `offers` command, which has no
  use for an operator, so it is in `web.application`, where the page names the operator.
- For phase 6's `OPERATING.md`: the public service sets `OPERATOR` to "the values.md project";
  `BODY_LIMIT` (64 KiB) is fixed while `MESSAGE_LIMIT` is a setting, so a much larger
  `MESSAGE_LIMIT` could meet the body limit first (Claude, 3); `GET /api/offers` reads the
  collection on every request, as the spec asks, so rate limiting it is the platform's
  (Claude, 4).
- The page cannot be opened with a value system already chosen, so there is no link form for
  the collection's site to use; the architect was told, and it is not added.

Tests: 609 offline tests pass. 14 more deliberate breaks, each failing on its own test and put
back byte for byte: the operator not required, not sent, put in as markup or left hidden; the
browser link without `/values/`, without its last slash or with a doubled one; the message box
sticky or ahead of the notices; the replaced conversation counted, closed before the check or
not closed; the toolboxes kept only at the end; `serve` letting the application's refusal
through. One more live message to every pane, $0.0027, for the new phone screenshots:
`2-phase_5-phone-first-page.png`, `2-phase_5-phone-answered.png`, and
`2-phase_5-phone-notices.png` (where the box first comes into view).

### Phase 5, second review round, and the layout after it

Round 2 (of commit 7a6f836): Codex approved with no issues, Claude approved with notes that do
not block, Gemini was skipped (quota). Porch moved to phase 6.

**The commit that holds this entry is not reviewed yet: phase 6's round covers it.** It is the
architect's change to the layout, asked for while round 2 ran, and it replaces the in-flow
message box described above:
- The notices are straight under the intro and before the panes, with the same wording. The
  message box is sticky at the bottom of the window again and the last thing on the page.
  "Add a pane" stays below the panes.
- A conversation's first message brings the panes into view.
- The status line ("Setting up the panes…", the refusals) moved into the message box, or it
  would be off screen while the visitor is at the box.
- On a narrow screen the spacing is tighter and the box is two lines high. The intro and the
  notices' wording are unchanged.

Measured in headless Chrome against the running service, scrolled to the top on first load with
the box showing:

| Window | Notices fully above the box | Notices end at | Box starts at |
|---|---|---|---|
| 390x844 | 5 of 5 | 528 | 756 |
| 1280x800 | 5 of 5 | 262 | 681 |
| 390x664 | 5 of 5 | 528 | 576 |
| 375x667 | 4 of 5 | 591 | 579 |
| 320x568 | 2 of 5 | 635 | 451 |

At every size the notices come before the panes, each can be scrolled clear of the box, and at
the page's end nothing is under the box. After the first message every pane's answer starts
above the box (on a phone, in the pane on screen). The three smaller sizes were measured with
the tests' stand-in model; the first two also with the real one, one message each, $0.0049
together. Screenshots: `2-phase_5-phone-first-page.png`, `2-phase_5-phone-answered.png`,
`2-phase_5-wide-first-page.png`, `2-phase_5-wide-answered.png`.

610 offline tests pass. Six more deliberate breaks, each failing on its own test and put back
byte for byte: the panes above the notices, the box not sticky, the box fixed, the status
outside the box, the panes not brought into view, and every message bringing them into view.

From Claude's second review, for phase 6 and the review:
- `POST /api/conversation` has no limit of its own, and each call opens a session with every
  server the chosen panes declare. The daily cap counts tool calls, not connections, so it does
  not bound that traffic. The spec's list of limits does not cover it: sent to the architect.
- `Conversation.aclose` and `Toolbox.aclose` gather without `return_exceptions`: left, because
  a connection's task catches its own errors, and one that still escaped should be seen.
- If `/api/offers` cannot be read, the page does not say who runs the service; nobody can send
  a message in that state.
- The plan's settings have no `OPERATOR`: a deviation to record in the review, with no edit to
  the plan (the architect's decision).

## 2026-12-17 — phase 6 (deployment, documentation and checks)

### Tool servers connected at a pane's first turn (the architect's decision, 01:44 UTC)

Commit `029e137`. `POST /api/conversation` had no limit of its own and opened a session with
every server the chosen panes declared, and the daily cap counts calls, not connections. Now:
- Setting up or replacing a conversation connects nothing. A pane's `Toolbox` is made at set-up
  unconnected, and its head already says where questions may be sent, from the package.
- `tools.connect()` is gone; `Toolbox.connect()` connects every remote server at once, and only
  its first call does anything. The turn awaits it at the start of each pane's task, after the
  limits admitted the turn, so a refused turn connects nothing. Each pane connects on its own
  task, so a slow server holds up no other pane.
- Connecting counts inside the turn's 240 seconds, and the admitted turn holds its places while
  it connects (both told to the architect at 01:45; no reply, so built as said).
- A turn given up while connecting (the visitor leaves) cancels `Toolbox.connect()`, which
  closes everything it opened and returns only then. The turn's response releases the turn
  after that, so the visitor's one-at-a-time slot is held until the connections are closed.
  A connection that does not close is dropped at the connect deadline.
- After a connection closes, its status says "its connection was closed." A server that had the
  day's calls is shown as not available for the rest of the day before the first turn too.
- "Not connected" with its reason is shown when the first turn finds out, in that turn's head.

Tests: 13 new or rewritten (set-up and replacement connect nothing; a refused turn of each kind
connects nothing; the first turn connects and the second reuses; an unreachable server is said
by the first turn; a slow server holds up no other pane; an abandoned turn holds the visitor's
turn and places until closed, then both conversations work; a server that never answers ends
the abandoned turn at the connect deadline; connecting counts within the turn's deadline; a
toolbox connects nothing until asked and only once; given up, it closes before it returns,
also with one server connected and one silent; a connection that will not close is dropped).
The old test of a set-up given up became the test of an abandoned first turn. 16 deliberate
breaks, each failing on its own test, every file put back byte for byte: connected at set-up;
connected before admission; never connected; every pane waiting for every pane's tools;
connecting outside the deadline; connecting on every turn (seen by the toolbox, and by the
conversation); given up, closing nothing; given up, returning before the close (seen by the
toolbox, and by the turn); the turn released before its task is awaited; a dropped connection
closed again; no deadline on closing; no reason after closing; a spent server said only once
connected; a server not yet connected said to be not connected.

This is a deviation from our spec's part 7 ("When a package with an `.mcp.json` is activated,
the host connects each remote server it declares"), for the review, with the reason above. The
standard does not require connecting at activation (H7 and its part 7 say what comes before a
host first connects). `OPERATING.md` states the known limit that is left: a patient visitor
can still open connections one after another without a model request; the off switch is the
remedy.

### The container, the documents and the checks

- `reference/Dockerfile`: `python:3.14-slim` with uv 0.9.12 copied in; built from the
  repository root; copies only what the service reads (`spec/checker`, `spec/prompts`,
  `spec/schema`, `values/`, `reference/`'s project files and `values_host/`), so no local
  environment or ledger can reach the image; `uv sync --locked --no-dev`; `HOST=0.0.0.0`,
  `DATA_DIRECTORY=/data`.
- `reference/start.sh` (a file the plan does not list): Railway mounts a volume owned by root,
  and its documentation's answer is `RAILWAY_RUN_UID=0`, which would run the service as root.
  Instead the container starts as root, makes the data directory the user `values`'s own, and
  runs the service as that user with `setpriv`. So the plan's "runs `serve` as a user without
  privileges" holds on Railway too.
- `reference/README.md` and `reference/OPERATING.md`, with everything carried here from phases 4
  and 5: the overrun past a limit with the live numbers; `secure_delete` and the journal; the
  visitor rows; `counted_input` as an estimate; the transactions per request; `BODY_LIMIT`; the
  offers read on every request; the known limit on connections; `OPERATOR` for the public
  service; the H4 reading (README). A new test holds `OPERATING.md`'s table of settings to the
  code: every variable, and every default. Seven breaks (a default changed in code only, seen
  by an old test and by the new one; a setting, or the key, missing from the guide; a wrong
  default; an unset setting given one; a wrong path) each fail.
- `.github/workflows/checks.yml`: a second job, `reference`, on Python 3.14 (the container's),
  runs the offline suite. `.codev/config.json`: build also syncs `reference/`; tests also run
  the suite. `codev/resources/arch.md` (the opening, "Repository layout", "Checks porch runs")
  and `arch-critical.md` (the tests fact; and the public-facing fact now names `reference/`,
  which the plan did not list but is true by the standing order).
- Read in Railway's documentation on 2026-12-17: a volume is mounted as root
  (`RAILWAY_RUN_UID=0` suggested); a service with a volume has a short gap at each deployment;
  the old deployment gets SIGTERM and 0 seconds by default
  (`RAILWAY_DEPLOYMENT_DRAINING_SECONDS`); variables can be sealed; a generated domain detects
  its target port; watch paths are gitignore-style from `/`, one to a line; a workspace hard
  limit takes the service offline. `PORT` is still not among the documented variables.

### The private run (2026-12-17, 01:58 to 02:00 UTC)

The image `values-host:phase6`, built from the working tree at `029e137` plus this phase's
files, run under colima (Docker 29.5.2, linux/arm64) with `--memory 1g`, the project's key
passed by name from the environment, `OPERATOR=the values.md project`, a commit given in
`RAILWAY_GIT_COMMIT_SHA`, and a Docker volume at `/data`:
- Without the key: "The service cannot start: TINKER_API_KEY is not set. The host needs the
  provider's key to start." and exit 1. With a key and no `OPERATOR`: "OPERATOR must be set
  while LIVE_CHAT is on", exit 1.
- The service runs as uid 999 (`values`); the start-up log lists the four packages, Ansari with
  its address, and the declared model.
- One question ("What is the ruling on shortening the prayers while travelling?") through the
  service's own API, as the page asks it: all four first panes answered. Before the turn the
  Islam pane's head said "Questions in this pane may be sent to the tool server ansari, at
  https://mcp.ansari.chat/mcp."; its first turn connected Ansari and called
  `answer_islamic_question` once. Charged $0.0063, 24.7 seconds.
- The log had the turn's line and nothing else: no word of the question or the replies, no
  address (the visitor is a digest), and not the key (searched for).
- Stopped, the volume's directory and file given to root (as Railway mounts one), started
  again: the service again ran as uid 999 and owned the file, and the day, the service's total
  ($0.0062568), the one visitor row and Ansari's one call were the same.
- Memory: 62.0 MiB at rest, 68.6 MiB after the turn, 61.7 MiB after the restart. The spec's
  arithmetic puts 50 conversations of five full panes at about 65 MB of text, so the 1 GB
  instance has room.
- The page, script and stylesheet the container served are byte for byte the repository's.

The README's command on a fresh clone of this branch (`uv run --project reference python -m
values_host serve` with a key and `OPERATOR`) installed the environment, started on
127.0.0.1:8000, served the offers, and shut down cleanly.

Tests: 622 offline tests pass, with `ResourceWarning` and unraisable exceptions as errors;
`ruff check --select F,E9` is clean. Porch's new build and tests commands pass locally. The
GitHub workflow's new job has not run yet: it runs on the pull request.

**Not reviewed until phase 6's round:** `c3ceb61` (the layout, after phase 5's second round),
`029e137` and this phase's commit.

### Phase 6, review round 1 (2026-12-17, 02:04 to 02:10 UTC)

Gemini skipped (quota). Codex REQUEST_CHANGES on two points; Claude APPROVE with seven
comments. Files `2-phase_6-iter1-*.txt`; answers in `2-phase_6-iter1-rebuttals.md`.
- Codex 1, part 7: not changed. The connection at the first turn is the architect's decision
  of 01:44 UTC, and the review document records it as a deviation from our spec with the
  reason.
- Codex 2, accepted: the image now carries `spec/`, `values/` and `reference/` whole, as the
  plan says. `reference/Dockerfile.dockerignore`, which Docker reads for the Dockerfile beside
  it, keeps out environments, caches, `.env` files and the data directory's contents, and
  `uv sync --no-cache` leaves no cache in the image. Checked: the image's `spec/` and
  `values/` are exactly `git ls-files spec values`; no `.env`, database, cache or `.git` in the
  image; the build context fell to 89 kB; the image is 406 MB (it was 459 MB). Railway's
  builder is not documented as reading a Dockerfile's own ignore file (not checked); if it does
  not, it builds from a clean clone, which holds only tracked files, so the image is the same.
  The service again started as uid 999 on a volume owned by root, refused to start without the
  key, and served the repository's page, script and stylesheet byte for byte.
- Running the suite on Linux in the image found a fault: a test read the `HOST` the image
  sets. The suite depended on the shell's environment (a developer with a key or a data
  directory exported would also have been surprised). Now an autouse fixture removes every
  variable the host reads, except in the live tests, which need the key, and a test holds its
  list to the settings. Two breaks failed (the fixture clearing nothing, with the variables
  exported; the list missing `HOST`). With `HOST`, `TINKER_API_KEY`, `DATA_DIRECTORY`,
  `OPERATOR` and `PORT` exported, 623 pass. On Linux (in the image, Python 3.14.11, aarch64),
  622 of 623 pass; the other runs `git ls-files`, and the image holds no repository by design.
- Claude 2: `OPERATING.md` now says a conversation whose first turn was left while its servers
  connected goes on without them, and that a new conversation connects them again.
- Claude 4: the browser's address in `OPERATING.md` was not seen live. Removed; the guide now
  says to set `BROWSER_URL` to the collection's site once it is published. (Correction: the
  round's answers and my message to the architect called it a guess from no source; it was
  the root the architect gave in phase 5, expected but unseen.)
- Claude 1 and 3 (part 7, the overrun past a limit) go into the review document as
  deviations. Claude 6 (the CI job first runs on the pull request) and 7 (the README's public
  address, to be filled in at verification) are carried.

### Phase 6, review round 2 (2026-12-17, 02:17 to 02:23 UTC), of `6492f8e`

Gemini skipped (quota). Codex APPROVE, no issues. Claude APPROVE, nothing blocking. Porch
moved to the review phase (`9eefd47`). For the review document, from Claude's notes:
- `Dockerfile.dockerignore` is read only by BuildKit; the legacy builder would copy a working
  checkout's `reference/.venv` and `reference/data/`. Docker's default builder is BuildKit;
  that Railway uses it is not checked, and a clean clone holds neither directory. A comment
  line in the Dockerfile was suggested; if added, check Docker's documentation first.
- A turn ended while its servers connect can finish up to `TOOL_CONNECT_DEADLINE` after its
  240 seconds, while the connections close: a deviation from part 2's "in all", beside part 7.
- `EXPOSE 8000` is fixed while `PORT` is a setting, and the image carries `reference/tests/`.
  Cosmetic; no change.

The architect, 02:18 UTC: `BROWSER_URL` stays as the guide now reads; the expected address
goes into no tracked file until the architect has seen the site live and sends it. Do not
merge `main` into this branch until the architect says so (pull requests 7 and 8 touch
`.codev/config.json`, `checks.yml`, `README.md` and the arch files).
