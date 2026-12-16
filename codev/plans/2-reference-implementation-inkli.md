# Plan: Reference implementation — a public side-by-side chatbot on Inkling 2 Small

**Specification**: [codev/specs/2-reference-implementation-inkli.md](../specs/2-reference-implementation-inkli.md)

## Executive Summary

The spec's adopted approach is a small Python web service that holds the provider key, keeps
conversations in memory, and serves one page with no build step. It runs as one instance on
Railway. The host reads, checks and renders packages through the standard's own checker,
used as a library from `spec/checker`, and writes itself only what happens at run time.

The work is five phases, each one commit, each built on the ones before it:

1. **Panes**: reading the collection and building what each pane sends. No network.
2. **Turns**: calling the model and the tools, with the limits and deadlines of a turn.
3. **Spending and limits**: the daily totals, the limits on use, and the log.
4. **The page**: the web front a visitor uses, with disclosure, privacy and security.
5. **Deployment**: the container, the operator's guide, the README, and the checks in CI.

The public deployment itself is made after the pull request merges, because Railway deploys
from `main`. It is done in the verify phase, with the owner's hosting account and on his
say-so. That is where the spec's (service) criteria are met.

**What a visitor will see.** A page with four panes side by side and one box to type in: the
plain model with nothing installed, then the Islam, Roman Catholic and principled pluralism
examples. At the head of each pane are the value system's name, steward, kind of claim and
source, and the model answering. The Islam pane also says that its questions go to Ansari, at
`https://mcp.ansari.chat/mcp`. Notices say that this is an experiment, not advice or a ruling,
that the examples are not endorsed, and where what is typed goes. A visitor can add or remove
panes, up to five. One of the panes they can add is the Islam example's fine-tuned model,
without the prompt. Before it starts it says what running without the prompt gives up. Each
pane can open a view of exactly what its model was sent.

**What it costs.** About $5 to $20 a month for Railway. The model is capped by the service's
own limits at $5.00 a day for all visitors together, so at most about $150 a month, and in
practice much less. One question in the four first panes costs about 1 to 2 cents, and a
visitor's $0.50 a day covers about thirty. The provider account is paid for in advance, which
puts a ceiling on it even if the service's limit fails.

**The two Railway facts, confirmed from Railway's own documentation on 2026-12-16**, as the
architect asked before planning:

- Deploying on a push: "automatically deploy when new commits are pushed to the connected
  branch" (docs.railway.com/guides/github-autodeploys). Watch paths limit which changes
  deploy, and a Dockerfile outside the repository root is named with the
  `RAILWAY_DOCKERFILE_PATH` variable (docs.railway.com/guides/build-configuration,
  docs.railway.com/guides/dockerfiles). Documented, not yet observed.
- How long a response may stay open: "HTTP requests can run for up to 15 minutes if data
  keeps transferring … and are otherwise closed after 5 minutes with no data transferred"
  (docs.railway.com/networking/public-networking/specs-and-limits). A turn has 240 seconds,
  so it fits. Documented, not yet observed.

Two more facts from the same pages shape the plan. Railway's proxy gives the visitor's address
in `X-Real-IP`. And config-as-code files (`railway.json`) are deprecated and closed to new
services, so the service is configured in Railway's settings, listed in the operator's guide,
and nothing for Railway lives outside `reference/`. Railway's documentation does not say in
so many words that a volume's data survives a redeploy. Phase 5 and the verify phase check it.

## Phases (Machine Readable)

```json
{
  "phases": [
    {"id": "phase_1", "title": "Panes: the collection and what each pane sends"},
    {"id": "phase_2", "title": "Turns: the model, the tools and the deadlines"},
    {"id": "phase_3", "title": "Spending and limits"},
    {"id": "phase_4", "title": "The page"},
    {"id": "phase_5", "title": "Deployment, documentation and checks"}
  ]
}
```

## Facts this plan relies on, and how each was checked

| Fact | How it was checked |
|---|---|
| `values_checker.rules.check_collection(directory)` returns a `Report` per folder, with `outcome` (`valid`, `invalid`, `unsupported-version`), `failures`, `rules`, `frontmatter`, and for a valid package the trimmed `body` and `core`. | Read in `spec/checker/values_checker/rules.py` on this branch. |
| `values_checker.render.wrapper(name, steward, body)` and `render.reminder(name, core)` give the normative texts. `render.PROMPTS_DIR` is `spec/prompts`, found relative to the checker's own files, so the checker is used from the `spec/` tree as a path dependency and never installed as a copy. | Read in `spec/checker/values_checker/render.py`. |
| Each valid fixture in `spec/fixtures/fixtures.json` has `expected/wrapper.txt` and `expected/reminder.txt` beside it. | Read in `spec/fixtures/fixtures.json` (its description) and the fixture folders. |
| The MCP Python SDK, version 2.3.0, takes a caller-supplied HTTP client: `streamable_http_client(url, *, http_client=...)` and `sse_client(url, ..., httpx_client_factory=...)`. That client is an `httpx2.AsyncClient`. So the host can put its own transport under every MCP connection, which is where the address check and the refusal of redirects go. | Observed by inspecting the installed SDK's signatures on 2026-12-16. |
| The provider endpoint, the checkpoint's addressing, and Ansari's server answer as the spec's Current State says. | Called on 2026-11-21, as recorded in the spec. |
| Docker 29, uv 0.9 and the Railway command-line tool are on this machine. | Observed on 2026-12-16. |

## Layout

Everything is under `reference/` except the checks in CI and porch (phase 5):

- `reference/pyproject.toml` and `reference/uv.lock`: the project, with `values-checker` as a
  path dependency on `../spec/checker`. Its other dependencies are the MCP SDK, the HTTP
  client library the SDK uses, Starlette and uvicorn for the web front, and Typer for the
  command line. Tests use pytest and pytest-socket.
- `reference/values_host/`: the package. Modules are named in each phase.
- `reference/values_host/static/`: the page: one HTML file, one script and one stylesheet,
  served by the service itself.
- `reference/tests/`: the tests. Live tests are marked `live` and need the key. All other tests
  run with sockets disabled by pytest-socket, so "the tests pass with the network blocked" is
  enforced and not assumed.
- `reference/Dockerfile`, `reference/README.md`, `reference/OPERATING.md` (phase 5).

The program is started with `uv run --project reference python -m values_host serve`. Settings
come from environment variables, each with the default the spec gives. The key is read from
`TINKER_API_KEY`, and the program refuses to start without it.

## Phase Breakdown

### Phase 1: Panes: the collection and what each pane sends

**Dependencies**: None

#### Objective

Everything a pane decides before anything is sent: which packages are offered, what each kind
of pane puts in front of the model, when a reminder is due, and whether a request fits. It is
pure logic with no network, so the standard's rules are tested here in isolation.

#### Files to Create / Modify

- `reference/pyproject.toml`, `reference/uv.lock`
- `reference/values_host/__init__.py`, `__main__.py` (the Typer command line, with `serve`)
- `reference/values_host/settings.py`: every setting and its default, read from the
  environment.
- `reference/values_host/collection.py`: lists the collection through `check_collection`, and
  turns each report into an offer: valid, refused with its rule identifiers, or cannot be
  judged. Lists the matching declared models (provider `tinker`, exact `base`) whose `prompt`
  is `omit` or `optional`, unless the operator has switched declared models off.
- `reference/values_host/pane.py`: the three kinds of pane (plain, a package in mode A, a
  declared model in mode C). Each holds its conversation and builds its request: the system
  prompt (the rendered wrapper, or none), the tool definitions, the messages, and the
  generation settings. Mode A keeps a count at four characters to a token of the user's
  messages, the model's replies, tool calls and tool results, not of the system prompt, the
  tool definitions or the reminder. At a user message the count is read first. If it has
  reached the interval, the rendered reminder goes in as the message's first content block,
  with the user's text unchanged in the block after it, and the count starts again. A reply's
  reasoning is dropped before the reply is kept. The size check adds the request's size by
  the same count to the reply limit and compares it with the pane's window: a setting of
  65,536, or for a declared model the smaller of that and its `context-window`.
- `reference/tests/conftest.py` (sockets disabled, the `live` marker),
  `reference/tests/test_collection.py`, `reference/tests/test_panes.py`

#### Deliverables

- [ ] The project and its lock file, with the checker as a path dependency.
- [ ] Listing the collection, and offers for each folder and each matching declared model.
- [ ] The three kinds of pane and the requests they build.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] Every valid fixture: the system prompt equals `expected/wrapper.txt` and the reminder
      equals `expected/reminder.txt`. Every invalid fixture is refused with its rules. The
      unsupported-version fixtures are listed as not judged. (Spec scenario 1.)
- [ ] The four example packages are listed. A folder added to a copy of the collection appears
      at the next listing, and a broken one beside them is refused while the rest load. (2)
- [ ] A plain pane has no system prompt, no tools and no reminder. (3, criterion H11)
- [ ] Reminder timing: none just under the interval; one at the next user message after it,
      as the first content block; the count restarts; the system prompt, tool definitions and
      reminder are not counted. One tool result many times the interval gives one reminder,
      at the next user message. A package's own `every-tokens` and `section` are honoured.
      `example-principled-pluralism`'s reminder carries its whole body. (4 to 7, host test 31)
- [ ] Matching: an entry whose `base` is the host's model is offered; with any other model
      name it is not, and the package runs in mode A. An entry with `prompt: required` or no
      `prompt` is never offered, and none is offered when declared models are switched off.
      A mode C pane sends nothing from the package and keeps its tools. (8 to 10, host tests
      33, 38 and 39)
- [ ] A request that would not fit is refused before it is sent, and nothing earlier is
      dropped. A declared `context-window` larger than the setting does not enlarge the window.
      (17)
- [ ] Reasoning is in no later request. (20)
- [ ] `reference/` holds no copy of a package, the schema or a normative text. A test looks
      for each normative text and each example body under `reference/`. (43)

#### Test Plan

Unit tests against the real `spec/fixtures/` and `values/` on this branch, and against small
packages the tests write into a temporary directory (for `prompt: required`, `optional`, a
custom interval, a large `context-window`, a broken package). No network, no key.

### Phase 2: Turns: the model, the tools and the deadlines

**Dependencies**: Phase 1

#### Objective

A turn: one message sent to every pane at once, each pane calling its model and its tools
until it has a reply, inside the limits and deadlines of the spec. This phase also makes the
live checks against the real provider and Ansari.

#### Files to Create / Modify

- `reference/values_host/provider.py`: the Tinker client. It sends the request built in phase
  1 to `/chat/completions` with the key and a client name of its own, reads `content`,
  `tool_calls`, `reasoning_content` and `usage` (prompt, completion and cached tokens), and
  fails loudly on anything else. A 404 for a declared model is a failure to load. Each request
  has 180 seconds.
- `reference/values_host/tools.py`: connects a package's remote servers (`http`, also when no
  `type` is given, and `sse`) through the MCP SDK, with an HTTP client of the host's own. That
  client's transport resolves the server's name, refuses the connection if the address it is
  about to connect to is the machine's own or private, and never follows a redirect.
  Connecting and listing tools has 30 seconds, and each call has 120. A local server is not
  started. The host offers a server no capabilities.
- `reference/values_host/turn.py`: runs one turn in every pane at once, each pane on its own
  task. A pane makes at most eight tool calls, in the order the model gives them, and reports
  a failed call to the model as failed. A declared model that fails to load turns its pane
  into that package in mode A, which says so. A pane that fails stops alone. The turn ends at
  240 seconds and the panes still working stop and say so. Each pane's result is handed on as
  soon as it is complete. Before each model request the turn asks a spending gate, a plain
  function here and the real one in phase 3, whether it may go on.
- `reference/tests/standins.py`: a stand-in model (an HTTP transport that answers from a
  script of replies, failures, 404s and delays) and a stand-in MCP server of each type, run
  in process through the SDK's own server and reached through the host's transport with
  addresses the test chooses.
- `reference/tests/test_turns.py`, `reference/tests/test_tools.py`,
  `reference/tests/test_live.py`

#### Deliverables

- [ ] The provider client, the tool connections and the turn.
- [ ] Stand-ins for the model and for a tool server of each type.
- [ ] Tests for this phase, and the three live checks run once with their dates recorded in
      the thread file and later in the review.

#### Acceptance Criteria

- [ ] A model that fails to load: the pane names it and goes on in mode A with the wrapper and
      reinjection. (11, host test 34)
- [ ] A pane with a connected tool carries a line with the server's name and address. Nothing
      is asked of anyone before a call. (12, host test 37)
- [ ] A local server is not started and the pane says so. (13)
- [ ] A server that cannot be reached, does not answer within 30 seconds, redirects, or
      resolves to a loopback or private address is shown as not connected, and the pane goes
      on. (14)
- [ ] Tool round trip for `http` and `sse`: the call reaches the stand-in, the result goes
      back only as a tool result, and both are kept for display. The ninth call stops the
      pane's turn with a message. A call with no answer in 120 seconds is reported to the
      model as failed. (15)
- [ ] A package with `skills/` and `references/` (`example-roman-catholic`) activates with
      both ignored and its prompt complete. (16, host test 35)
- [ ] A provider refusal as too long is shown and the pane stops. (17)
- [ ] One pane failing, or not answering in 180 seconds, does not stop the others. A turn that
      reaches 240 seconds stops the panes still working, and the finished ones keep their
      answers. (18)
- [ ] Live, with the key: Inkling 2 Small answers with a system prompt and calls a tool (37);
      the Islam pane calls `answer_islamic_question` for a ruling and builds on the result
      (38); the fine-tuned pane loads its checkpoint from `base` and `adapter` and answers
      (39). The provider's reported usage confirms that cached tokens are part of the input
      count, which phase 3's cost rule relies on.

#### Test Plan

Deadlines are tested with the stand-ins and a clock the tests control, so no test waits for
minutes. Live tests run only with `-m live` and the key present, a handful of calls in all.

### Phase 3: Spending and limits

**Dependencies**: Phase 2

#### Objective

The money and the limits on use, kept apart from the web front so that they can be tested
directly: the reservation before each request, the daily totals that survive a restart, the
admission of a turn, and a log with no visitor text in it.

#### Files to Create / Modify

- `reference/values_host/ledger.py`: the day's totals in SQLite in the data directory (a
  setting; on Railway, the volume). For each day in UTC it holds the day's random key, the
  service's total, and one total for each visitor's address in its stored form, an HMAC of the
  address with the day's key. Before each model request it reserves the most the request could
  cost (its size at the input price, the reply limit at the output price) against both totals,
  and refuses if either would pass its limit. When usage is reported it replaces the
  reservation with the reported cost, cached input at its own price and the rest at the input
  price. When no usage comes, the reservation stays. Each reservation and each correction is
  one transaction, so a restart never leaves half of one. At the first request after midnight
  UTC, the previous day's key and totals are deleted.
- `reference/values_host/limits.py`: in memory, for the one instance. At most 50
  conversations and 4 per visitor; one turn at a time per visitor; at most 16 model requests,
  a turn taking one place per pane for its whole length and starting only if all are free;
  500 calls a day to each tool server, counted in the ledger so that a restart keeps them; a
  conversation idle for 30 minutes is dropped. A message over 4,000 characters is refused.
  The off switch.
- `reference/values_host/log.py`: one JSON line per turn on standard output: time, each
  pane's kind and package, token counts, cost, duration and outcome, and the visitor's
  stored form. Also one line at start-up for each package's declared servers, with their
  addresses, and its declared models. Nothing a visitor typed or a model or tool answered.
- `reference/tests/test_ledger.py`, `reference/tests/test_limits.py`,
  `reference/tests/test_log.py`

#### Deliverables

- [ ] The ledger, the limits, the log, and the spending gate the turn calls.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] A visitor at their limit cannot start a turn, and a turn of theirs in progress makes no
      further request, including the one after a tool call. Another visitor is unaffected. The
      same for every visitor at the service's limit. (22, 23)
- [ ] Cost from given counts of input, cached input and output is what the prices give, with
      cached input charged once. A request that fails with no usage leaves its reservation.
      A request whose reservation would pass a limit is not sent. (24)
- [ ] After the ledger is closed and opened again, both totals and a visitor's stored form are
      what they were. (25)
- [ ] At midnight UTC both totals start again, the stored form of the same address changes,
      and a visitor refused the day before can start a turn. (26)
- [ ] An over-long message, a second turn at once, a turn needing a 17th model request, and a
      501st tool call in a day are refused with their own messages. A 51st conversation, and
      a visitor's fifth, are refused as full. A turn that cannot take a place for every pane
      starts no pane. (27, 28)
- [ ] With many turns started together against the stand-in, no more than 16 requests are in
      progress at once and the totals afterwards are the sum of what was spent. (28)
- [ ] With live chat off, no turn starts. (29)
- [ ] A conversation idle for 30 minutes is gone. (31)
- [ ] A turn's log line has the spec's fields and no address that can be read back, and the
      start-up log lists each declared server's address. (32, host test 37)
- [ ] After a conversation with distinctive text in the question, the reply and a tool result,
      that text is in no file in the data directory and nowhere in the captured log. (30)
- [ ] The key is in no log line. (35)

#### Test Plan

Unit tests with a temporary data directory and a clock the tests set, so midnight and the
30-minute idle limit are reached without waiting. One test starts many turns at once against
the stand-in model.

### Phase 4: The page

**Dependencies**: Phase 3

#### Objective

The web front a visitor uses: the page, the requests it makes, what it discloses, and the
rules that keep one visitor's conversation and allowance their own.

#### Files to Create / Modify

- `reference/values_host/web.py`: a Starlette application. `GET /` serves the page. `GET
  /api/offers` lists what can be put in a pane, with everything part 8 of the spec requires
  before activation, the served commit, and the collection browser's address when it is set.
  `POST /api/conversation` sets up the panes a visitor chose. `POST /api/turn` takes one
  message and answers as a stream of one JSON line per pane as each finishes, then a last
  line, so that the response is never silent for long and no pane waits for another. `GET
  /api/sent/{pane}` gives exactly what that pane's model was last sent: system prompt, tool
  definitions, generation settings and messages. A conversation is tied to its browser by a
  random identifier in a cookie that is `HttpOnly`, `Secure` and `SameSite=Strict`. Every
  `POST` must carry the service's own `Origin`. Every response carries a content security
  policy that allows only the service's own scripts, styles and fonts. The visitor's address
  is read from `X-Real-IP`, a setting, as Railway's proxy gives it. The served commit comes
  from Railway's `RAILWAY_GIT_COMMIT_SHA` variable, also a setting, and when it is not set
  the page shows no commit.
- `reference/values_host/static/index.html`, `app.js`, `style.css`: the page. Four panes at
  first, added and removed up to five, side by side and one at a time on a narrow screen. Every
  piece of text from a package, model or tool goes into the page with `textContent`, so it is
  plain text with its line breaks kept and never markup. The notices of part 8 sit above the
  message box. Adding the fine-tuned pane first shows what mode C gives up. Changing the panes
  starts a new conversation in every pane. The messages at each limit, when busy, when full,
  when idle, after a deployment, and with live chat off are the spec's.
- `reference/tests/test_web.py`

#### Deliverables

- [ ] The application and the page.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] The first page has the plain pane and the three examples named by the owner, each in mode
      A, with the disclosure of part 8 at the head of each pane, and the notices before the
      message box.
- [ ] The offers carry name, description, steward, kind of claim, steward address, version,
      source as a link to the folder at the served commit, declared tools with addresses,
      declared models, and the browser link only when its address is set.
- [ ] One message reaches every pane, and a failure in one pane is shown there while the others
      complete. (18)
- [ ] Changing the panes after the first message starts a new conversation in every pane. (21)
- [ ] A package body, a model reply and a tool result containing markup reach the page as
      text, and the page puts them in with `textContent` only. (19)
- [ ] A `POST` from another origin is refused. (33)
- [ ] One visitor's conversation cannot be read or continued with another's cookie. (34)
- [ ] There is no request that takes a package, a key, a model name or a tool address. (36)
- [ ] Every response has the content security policy, and the page loads nothing from another
      origin.
- [ ] The view of what was sent shows only what was sent.
- [ ] No response contains the key. (35)
- [ ] On a phone-sized screen every pane can be reached and one message still goes to all.
      (44, checked by hand in a browser at phone width, with a screenshot kept for the
      review.)

#### Test Plan

Starlette's test client against the application with the stand-in model and tool server. The
page's behaviour at phone width and the `textContent` rule are checked by hand in a browser,
once, against the service run locally, and recorded.

### Phase 5: Deployment, documentation and checks

**Dependencies**: Phase 4

#### Objective

Everything needed to put the service on Railway, the documents a reader and an operator need,
and the project's tests in CI and porch. The service is run in its container on this machine,
with the real key, as the private check before any public deployment.

#### Files to Create / Modify

- `reference/Dockerfile`: built with the repository root as its context, because the service
  needs `spec/` and `values/` beside it. It copies `spec/`, `values/` and `reference/`,
  installs with `uv sync --locked`, and runs `serve` as a user without privileges.
- `reference/README.md`: what is here, the public address once there is one, the level the
  host claims (Level 2), what it does not do, and the one command that runs it on one's own
  machine.
- `reference/OPERATING.md`: the operator's guide. The Railway settings: the repository and
  `main`; root directory `/`; `RAILWAY_DOCKERFILE_PATH=reference/Dockerfile`; watch paths
  `reference/**`, `spec/**` and `values/**`; one replica; a volume mounted as the data
  directory; the key as a secret variable; a generated domain. Every other setting and its
  default. Paying the provider in advance. Reading the cost from the log. The off switch. The
  start-up log as the list of servers the operator consents to by deploying. Confirming with
  the Ansari project before the address is announced.
- `.github/workflows/checks.yml`: a second job that installs `reference/` and runs its tests
  without the live ones.
- `.codev/config.json`: the porch `build` check also syncs `reference/`, and the `tests`
  check also runs the reference tests without the live ones.
- `codev/resources/arch.md` and `codev/resources/arch-critical.md`: the repository layout and
  the checks now include `reference/`.

#### Deliverables

- [ ] The container, the README, the operator's guide, the checks in CI and porch, and the
      updated architecture notes.
- [ ] A private run of the container with the real key, recorded in the thread file.

#### Acceptance Criteria

- [ ] The image builds from the repository root and starts. Without the key it refuses to
      start and says what is missing. (35)
- [ ] Run locally with the key and a data directory: one question in the four first panes is
      answered (about 2 cents), the Islam pane says where its questions go, the log has the
      turn's line and no text from it, and after the container is restarted the day's totals
      are the same. The container's memory at rest is noted for the review.
- [ ] Following the README's one command on a fresh checkout starts the host locally.
- [ ] The GitHub workflow runs the four checker commands and the reference tests, and both
      pass on the pull request. Porch's `build` and `tests` checks pass.
- [ ] Nothing outside `reference/` is changed except the workflow, the porch configuration and
      the architecture notes.

#### Test Plan

The container is built and run on this machine, with the machine's 5-minute load under 30. The
live run uses the key in the local `.env` file, which stays out of git, and sends a few
questions. CI runs on the pull request.

## After the merge: the verify phase

These are the spec's (service) criteria and the last finding. They need `main` and the
owner's hosting account, so they come after the merge, on the owner's say-so:

1. Create the Railway service from the operator's guide, set the key, attach the volume,
   generate the domain, and deploy `main`.
2. Scenario 40: from a browser with nothing installed and no key, the page opens over HTTPS,
   one question is answered in the four first panes, and the Islam pane says its questions go
   to Ansari.
3. Scenario 41: a small change merged to `main` is deployed with nobody doing anything, and
   the page shows the new commit. The volume's totals are the same after that deployment.
   That observes both the push deployment and the volume, which the documentation does not
   fully state.
4. Scenario 42: with a visitor's limit set very low for the test, the limit is reached and the
   message shown, then the limit is set back.
5. `X-Real-IP` is observed to carry the visitor's address.
6. The owner confirms with the Ansari project before the address is announced.
7. Finding 5: after the first days, the cost per question and the gap between the host's
   count and the provider's are read from the log and written into the review.

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| The MCP SDK's client does not let the address check sit on the connection it really makes. | Low | High | Its signatures take a client of the host's own (checked). If the check cannot be made at connection time, phase 2 stops and goes to the architect, rather than checking the address once ahead of time. |
| Railway behaves differently from its documentation on push deployment, response time or the volume. | Low | Medium | Phase 5 runs the same container locally. The verify phase observes each fact. The service asks nothing particular to Railway. |
| A test reaches the network by accident. | Medium | Medium | pytest-socket disables sockets for every test that is not marked live. |
| Live checks cost money or are flaky. | Low | Low | A handful of calls in phase 2 and phase 5, under the service's own limits when run through it. A live check that cannot run is recorded as not verified. |
| The page grows into a front-end project. | Medium | Medium | One HTML file, one script, one stylesheet, no build step, no outside library. |
| The arch notes say "four commands" while the tests become five. | Certain | Low | Phase 5 updates both notes in the same commit as the workflow and porch change. |

## Documentation Updates

- `reference/README.md` and `reference/OPERATING.md`: new (phase 5).
- `codev/resources/arch.md` ("Repository layout", "Checks porch runs") and
  `codev/resources/arch-critical.md` (the tests fact): updated in phase 5.
- The root `README.md` and everything under `spec/` and `values/`: not changed. Whether the
  root README should point to `reference/` and the public address once there is one is for
  the architect.
- The review (`codev/reviews/2-reference-implementation-inkli.md`): written in the review
  phase, with the findings of part 9 of the spec.
