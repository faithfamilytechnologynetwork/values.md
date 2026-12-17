# Plan: Reference implementation — a public side-by-side chatbot on Inkling 2 Small

**Specification**: [codev/specs/2-reference-implementation-inkli.md](../specs/2-reference-implementation-inkli.md)

## Executive Summary

The spec's adopted approach is a small Python web service that holds the provider key, keeps
conversations in memory, and serves one page with no build step. It runs as one instance on
Railway. The host reads, checks and renders packages through the standard's own checker,
used as a library from `spec/checker`. The only code the host adds is for what happens at
run time.

The work is six phases. Each is one commit and builds on the ones before it:

1. **Panes**: reading the collection and building what each pane sends. No network.
2. **Turns with the model**: calling the model in every pane at once, within the turn's
   deadlines.
3. **Tools**: connecting to a package's tool servers, with the address check made on the
   connection itself.
4. **Spending and limits**: the daily totals, the limits on use, and the log.
5. **The page**: the web front a visitor uses, with disclosure, privacy and security.
6. **Deployment**: the container, the operator's guide, the README, and the checks in CI.

The public deployment comes after the pull request merges, because Railway deploys from
`main`. It is done in the verify phase, with the owner's hosting account and on the owner's
say-so. That is where the spec's (service) criteria are met.

**What a visitor will see.** A page with four panes side by side and one box to type in:

- the plain model with nothing installed;
- then the Islam, Roman Catholic and principled pluralism examples.

At the head of each pane are the value system's name, steward, kind of claim and source, and
the model answering. The Islam pane also says that its questions go to Ansari, at
`https://mcp.ansari.chat/mcp`.

Notices say three things: that this is an experiment, not advice or a ruling; that the
examples are not endorsed; and where what is typed goes.

A visitor can add or remove panes, up to five. One pane they can add is the Islam example's
fine-tuned model, without the prompt; before it starts, it says what running without the
prompt gives up. Each pane can open a view of exactly what its model was sent.

**What it costs.**

- Railway: about $5 to $20 a month.
- The model: the service's own limits stop it at $5.00 a day for all visitors together. That
  is at most about $150 a month, and in practice much less.
- One question in the four first panes costs about 1 to 2 cents. A visitor's $0.50 a day
  covers about thirty.
- The provider account is paid in advance. That caps the bill even if the service's own limit
  fails.

**The two Railway facts, confirmed from Railway's own documentation on 2026-12-16**, as the
architect asked before planning:

- Deploying on a push: "automatically deploy when new commits are pushed to the connected
  branch" (docs.railway.com/guides/github-autodeploys).
  - Watch paths limit which changes deploy (docs.railway.com/guides/build-configuration).
  - A Dockerfile outside the repository root is named with the `RAILWAY_DOCKERFILE_PATH`
    variable (docs.railway.com/guides/dockerfiles).
  - Documented, not yet observed.
- How long a response may stay open: "HTTP requests can run for up to 15 minutes if data
  keeps transferring … and are otherwise closed after 5 minutes with no data transferred"
  (docs.railway.com/networking/public-networking/specs-and-limits). A turn has 240 seconds,
  so it fits. Documented, not yet observed.

Five more facts from Railway's pages shape the plan:

- Railway's proxy gives the visitor's address in `X-Real-IP`. The pages do not say whether
  the proxy replaces a value a client sends.
- A deployment from GitHub has the commit in `RAILWAY_GIT_COMMIT_SHA`
  (docs.railway.com/reference/variables).
- Config-as-code files (`railway.json`) are deprecated and closed to new services. So the
  service is configured in Railway's settings, which the operator's guide lists, and nothing
  for Railway lives outside `reference/`.
- The variables page names no `PORT` variable, so the port is a setting of the service's
  own.
- The documentation does not say in so many words that a volume's data survives a redeploy.

Phase 6 and the verify phase check what is not documented.

## Phases (Machine Readable)

```json
{
  "phases": [
    {"id": "phase_1", "title": "Panes: the collection and what each pane sends"},
    {"id": "phase_2", "title": "Turns with the model"},
    {"id": "phase_3", "title": "Tools"},
    {"id": "phase_4", "title": "Spending and limits"},
    {"id": "phase_5", "title": "The page"},
    {"id": "phase_6", "title": "Deployment, documentation and checks"}
  ]
}
```

## Facts this plan relies on, and how each was checked

| Fact | How it was checked |
|---|---|
| `values_checker.rules.check_collection(directory)` returns a `Report` per folder. It has `outcome` (`valid`, `invalid`, `unsupported-version`), `failures`, `rules`, `frontmatter`, and, for a valid package, the trimmed `body` and `core`. | Read in `spec/checker/values_checker/rules.py` on this branch. |
| `values_checker.render.wrapper(name, steward, body)` and `render.reminder(name, core)` give the normative texts. `render.PROMPTS_DIR` and the schema path are found from the checker's own files (`parents[2]`), and the checker's wheel holds only `values_checker`. So the checker must be installed **editable** from `spec/checker`. A copied install would lose the prompts and the schemas. | Read in `render.py`, `rules.py` and `spec/checker/pyproject.toml`. A phase 1 test renders through the installed checker, so a wrong install fails at once. |
| Each valid fixture in `spec/fixtures/fixtures.json` has `expected/wrapper.txt` and `expected/reminder.txt` beside it. | Read in `spec/fixtures/fixtures.json` (its description) and the fixture folders. |
| The MCP Python SDK, version 2.3.0, takes a caller-supplied HTTP client: `streamable_http_client(url, *, http_client=...)` and `sse_client(url, ..., httpx_client_factory=...)`. That client is an `httpx2.AsyncClient`. | Observed by inspecting the installed SDK on 2026-12-16. |
| The SDK follows a redirect within the server's origin **itself**, whatever the client's `follow_redirects` says (`stream_within_origin` in `mcp/shared/_httpx_utils.py`). So switching redirects off in the client is not enough, and the host's transport must refuse every redirect response. | Read in the installed SDK on 2026-12-16. |
| `httpcore2.AsyncConnectionPool` takes a `network_backend`, and a backend's `connect_tcp(host, port, ...)` is called with the server's name for each new connection. TLS is then started on that connection with the name. That is where the address check can sit, on the connection actually made. | Signatures observed on 2026-12-16. That TLS gets the name is inferred from httpcore's design, and phase 3's first test confirms it. |
| The provider endpoint, the checkpoint's addressing, and Ansari's server answer as the spec's Current State says. | Called on 2026-11-21, as recorded in the spec. |
| Docker 29, uv 0.9 and the Railway command-line tool are on this machine. | Observed on 2026-12-16. |

## Layout

Everything goes under `reference/` except the checks in CI and porch (phase 6):

- `reference/pyproject.toml` and `reference/uv.lock`: the project.
  - `values-checker` is an editable path dependency on `../spec/checker`.
  - Its other dependencies: the MCP SDK and the HTTP libraries it uses, Starlette and uvicorn
    for the web front, and Typer for the command line.
  - Tests use pytest and pytest-socket.
- `reference/values_host/`: the package. Each phase names its modules.
- `reference/values_host/static/`: the page. It is one HTML file, one script and one
  stylesheet, served by the service itself.
- `reference/tests/`: the tests.
  - Live tests are marked `live` and need the key.
  - Every other test runs with sockets disabled by pytest-socket. So "the tests pass with
    the network blocked" is enforced, not assumed.
- `reference/Dockerfile`, `reference/README.md` and `reference/OPERATING.md` (phase 6).

The program starts with `uv run --project reference python -m values_host serve`.

Settings come from environment variables, each with the default the spec gives. Four settings
are not in the spec:

- `HOST` and `PORT`: where the service listens. The defaults are `127.0.0.1` and `8000`, and
  the container sets `0.0.0.0`.
- `REPOSITORY_URL`: the repository's public address, for the commit and source links.
- `CLIENT_ADDRESS_HEADER`: unset by default, so the address is the connection's own. The
  operator's guide sets it to `X-Real-IP` on Railway.

The key is supplied in the environment as `TINKER_API_KEY`, and the program refuses to start
without it.

Some decisions are the host's own, and the standard and the spec leave them open: the
mechanisms below, and the gaps they show. These are part 9's finding 4. Each is sent to the
architect as it is found, and the review collects them. Finding 3, loading from a second
account, is recorded as not verified unless a second account is provided.

## Phase Breakdown

### Phase 1: Panes: the collection and what each pane sends

**Dependencies**: None

#### Objective

This phase covers everything a pane decides before anything is sent:

- which packages are offered;
- what each kind of pane puts in front of the model;
- when a reminder is due;
- whether a request fits.

It is pure logic with no network, so the standard's rules are tested here on their own.

#### Files to Create / Modify

- `reference/pyproject.toml`, `reference/uv.lock`
- `reference/values_host/__init__.py`, `__main__.py` (the Typer command line, with `serve`)
- `reference/values_host/settings.py`: every setting and its default, read from the
  environment.
- `reference/values_host/collection.py`:
  - Lists the collection through `check_collection`.
  - Turns each report into an offer: valid, refused with its rule identifiers, or cannot be
    judged.
  - Lists the matching declared models (provider `tinker`, exact `base`) whose `prompt` is
    `omit` or `optional`, unless the operator has switched declared models off.
- `reference/values_host/pane.py`: the three kinds of pane (plain, a package in mode A, a
  declared model in mode C). Each holds its conversation and builds its request: the system
  prompt (the rendered wrapper, or none), the tool definitions, the messages, and the
  generation settings.
  - **Counting.** Mode A keeps a count, at four characters to a token, of the user's
    messages, the model's replies, tool calls and tool results. It does not count the system
    prompt, the tool definitions or the reminder.
  - **The reminder.** At a user message, the count is read first. If it has reached the
    interval, the rendered reminder goes in as the message's first content block, with the
    user's text unchanged in the block after it, and the count starts again.
  - **Reasoning.** A reply's reasoning is dropped before the reply is kept.
  - **Size.** The size check adds the request's size, by the same count, to the reply limit,
    and compares the sum with the pane's window. The window is a setting of 65,536, or for a
    declared model the smaller of that and its `context-window`.
- `reference/tests/conftest.py` (sockets disabled, the `live` marker),
  `reference/tests/test_collection.py`, `reference/tests/test_panes.py`

#### Deliverables

- [ ] The project and its lock file, with the checker as an editable path dependency.
- [ ] Listing the collection, and offers for each folder and each matching declared model.
- [ ] The three kinds of pane and the requests they build.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] Fixtures (spec scenario 1):
  - [ ] For every valid fixture, the system prompt equals `expected/wrapper.txt` and the
        reminder equals `expected/reminder.txt`.
  - [ ] Every invalid fixture is refused with its rules.
  - [ ] The unsupported-version fixtures are listed as not judged.
- [ ] The collection (2):
  - [ ] The four example packages are listed.
  - [ ] A folder added to a copy of the collection appears at the next listing.
  - [ ] A broken folder beside them is refused while the rest load.
- [ ] A plain pane has no system prompt, no tools and no reminder. (3, criterion H11)
- [ ] Reminder timing (4 to 7, host test 31):
  - [ ] No reminder just under the interval.
  - [ ] One at the next user message after the interval, as the first content block.
  - [ ] The count then restarts.
  - [ ] The system prompt, the tool definitions and the reminder are not counted.
  - [ ] One tool result many times the interval gives one reminder, at the next user message.
  - [ ] A package's own `every-tokens` and `section` are honoured.
  - [ ] `example-principled-pluralism`'s reminder carries its whole body.
- [ ] Declared models (8 to 10, host tests 33, 38 and 39):
  - [ ] An entry whose `base` is the host's model is offered.
  - [ ] With any other model name it is not, and the package runs in mode A.
  - [ ] An entry with `prompt: required`, or with no `prompt`, is never offered.
  - [ ] None is offered when declared models are switched off.
  - [ ] A mode C pane sends nothing from the package and keeps its tools.
- [ ] Size (17):
  - [ ] A request that would not fit is refused before it is sent, and nothing earlier is
        dropped.
  - [ ] A declared `context-window` larger than the setting does not enlarge the window.
- [ ] Reasoning is in no later request. (20)
- [ ] `reference/` holds no copy of a package, the schema or a normative text. A test looks
      for each normative text and each example body in the files git tracks under
      `reference/`. (43)

#### Test Plan

Unit tests run against the real `spec/fixtures/` and `values/` on this branch. They also run
against small packages the tests write into a temporary directory, for:

- `prompt: required` and `prompt: optional`;
- a custom interval;
- a large `context-window`;
- a broken package.

No network, no key.

### Phase 2: Turns with the model

**Dependencies**: Phase 1

#### Objective

A turn sends one message to every pane at once. Each pane calls its model and hands on its
reply as soon as it is complete. Everything runs inside the spec's deadlines. This phase also
makes the two live checks that need only the model.

#### Files to Create / Modify

- `reference/values_host/provider.py`: the Tinker client.
  - It sends the request built in phase 1 to `/chat/completions`, with the key and a client
    name of its own.
  - It reads `content`, `tool_calls`, `reasoning_content` and `usage` (prompt, completion and
    cached tokens), and fails loudly on anything else.
  - A 404 for a declared model is a failure to load.
  - Each request has 180 seconds.
- `reference/values_host/turn.py`: runs one turn in every pane at once, each pane on its own
  task.
  - A declared model that fails to load turns its pane into that package in mode A, and the
    pane says so.
  - A pane that fails stops alone.
  - The turn ends at 240 seconds, and the panes still working stop and say so.
  - Each pane's result is handed on as soon as it is complete.
  - Before each model request, the turn asks a spending gate whether it may go on. Here the
    gate is a plain function; phase 4 supplies the real one.
  - Tool calls get their place in the loop in phase 3. Here a pane has no tools.
- `reference/tests/standins.py`: a stand-in model. It is an HTTP transport that answers from
  a script of replies, failures, 404s and delays.
- `reference/tests/test_turns.py`, `reference/tests/test_live.py`

#### Deliverables

- [ ] The provider client and the turn.
- [ ] The stand-in model.
- [ ] Tests for this phase, and the live checks run once. Their dates are recorded in the
      thread file and later in the review.

#### Acceptance Criteria

- [ ] A model that fails to load: the pane names it and goes on in mode A, with the wrapper
      and reinjection. (11, host test 34)
- [ ] A provider refusal as too long is shown, and the pane stops. (17)
- [ ] Failures and deadlines (18):
  - [ ] One pane failing, or not answering within the model deadline, does not stop the
        others.
  - [ ] A turn that reaches its deadline stops the panes still working.
  - [ ] The finished panes keep their answers.
- [ ] Live, with the key:
  - [ ] Inkling 2 Small answers with a system prompt (the first half of 37).
  - [ ] The fine-tuned pane loads its checkpoint from `base` and `adapter`, and answers. (39)
  - [ ] The provider's reported usage shows how cached tokens relate to the input count.
        Phase 4's cost rule relies on that.

#### Test Plan

The 180- and 240-second deadlines are settings. The tests set them to fractions of a second
and use the stand-in's delays, so no test waits long and no clock is replaced. Live tests run
only with `-m live` and the key present, a handful of calls in all.

### Phase 3: Tools

**Dependencies**: Phase 2

#### Objective

Connect a package's remote tool servers and use them in a turn, without ever letting the
service reach an address it should not.

#### Files to Create / Modify

- `reference/values_host/netguard.py`: what the host puts under every MCP connection. It has
  three parts.
  - **The address check.** This is a function that says whether an address is public. It
    refuses these:
    - IPv4 and IPv6 loopback, private and unique-local addresses;
    - link-local addresses, shared (carrier) addresses and unspecified addresses;
    - multicast and reserved addresses;
    - IPv4 written inside IPv6.
  - **A network backend for the connection pool.**
    - For each new connection, `connect_tcp(name, port)` resolves the name once and checks
      every address returned, IPv4 and IPv6.
    - If any address fails the check, nothing is connected.
    - Otherwise it connects to one of the addresses it checked, never to the name. TLS is
      then started with the name, so the certificate is checked against the name.
    - Because the address connected to is the address checked, a second lookup that answers
      differently can make no difference.
  - **A transport** built on that pool. It turns any redirect response (3xx) into an error
    before the SDK sees it, because the SDK follows a redirect within the origin by itself.
    The client built on this transport is the only one handed to the SDK.

  Building the transport on a pool with a backend of the host's own uses one internal
  attribute of `httpx2`'s transport. Versions are fixed by the lock file, and a test fails if
  a request ever reaches the network without going through the backend.
- `reference/values_host/tools.py`:
  - Connects a package's remote servers (`http`, including when no `type` is given, and
    `sse`) through the SDK, with the client from `netguard`.
  - Connecting and listing tools has 30 seconds, and each call has 120 seconds.
  - A local server is not started.
  - The host offers a server no capabilities.
- `reference/values_host/turn.py`: the tool loop.
  - A pane makes at most eight tool calls, in the order the model gives them.
  - A failed call is reported to the model as failed.
  - Each tool call and result is kept for the view of what was sent.
- `reference/tests/standins.py`: a stand-in MCP server of each type. It runs in the process
  through the SDK's own server, and is reached through a backend whose lookup answers and
  connections the test chooses.
- `reference/tests/test_netguard.py`, `reference/tests/test_tools.py`, and additions to
  `reference/tests/test_live.py`

#### Deliverables

- [ ] The address check, the backend, the transport, the tool connections and the tool loop.
- [ ] Stand-ins for a tool server of each type.
- [ ] Tests for this phase, and the live tool checks run once.

#### Acceptance Criteria

- [ ] The address check gives the right answer for a table of addresses that covers every
      class above. The table includes IPv4 written inside IPv6, and a public address of each
      family.
- [ ] The backend:
  - [ ] It connects only to an address it checked.
  - [ ] A name that resolves to one public and one private address is refused.
  - [ ] A lookup that answers public and then private is resolved once, and the private
        answer is never connected to.
  - [ ] TLS is started with the name.
- [ ] A redirect is refused, whether to another origin or within the same origin. The server
      is shown as not connected. (14)
- [ ] A server is shown as not connected, and the pane goes on, when it (14):
  - [ ] cannot be reached;
  - [ ] does not answer within the connect deadline;
  - [ ] resolves to a loopback or private address.
- [ ] A local server is not started, and the pane says so. (13)
- [ ] A pane with a connected tool carries a line with the server's name and address. Nothing
      is asked of anyone before a call. (12, host test 37)
- [ ] Tool round trip for `http` and `sse` (15):
  - [ ] The call reaches the stand-in.
  - [ ] The result goes back only as a tool result, and both are kept for display.
  - [ ] The ninth call stops the pane's turn with a message.
  - [ ] A call with no answer within the call deadline is reported to the model as failed.
- [ ] A package with `skills/` and `references/` (`example-roman-catholic`) activates with
      both ignored and its prompt complete. (16, host test 35)
- [ ] Live, with the key:
  - [ ] Inkling 2 Small calls a tool (the second half of 37).
  - [ ] The Islam pane calls `answer_islamic_question` for a ruling and builds on the
        result. (38)

#### Test Plan

The backend is tested with a stand-in lookup and stand-in connections, so no socket is
opened. The SDK round trip and the redirect cases use the stand-in servers. As in phase 2,
the deadlines are settings set short. The live checks are a few calls.

### Phase 4: Spending and limits

**Dependencies**: Phase 3

#### Objective

This phase covers the money and the limits on use. They are kept apart from the web front so
that they can be tested directly:

- the reservation made before each request;
- the daily totals, which survive a restart;
- the admission of a turn;
- a log with no visitor text in it.

#### Files to Create / Modify

- `reference/values_host/ledger.py`: the day's totals, in SQLite in the data directory. The
  data directory is a setting; on Railway it is the volume.
  - **What it holds.** For each day in UTC: the day's random key; the service's total; one
    total for each visitor, kept under the visitor's address in its stored form (an HMAC of
    the address with the day's key); and each tool server's call count.
  - **Reserving.** Before each model request, the ledger reserves the most the request could
    cost against both totals: the request's size at the input price plus the reply limit at
    the output price. It refuses if either total would pass its limit.
  - **Correcting.** When usage is reported, the reported cost replaces the reservation:
    cached input at its own price, and the rest at the input price.
  - **No usage.** When no usage comes, for any reason (a failure, or a deadline that cut the
    request off), the reservation stays.
  - **Writes.** One SQLite connection does all the writing, under one lock. Each reservation
    and each correction is one transaction, so a restart never leaves half of one.
  - **Midnight UTC.** At the first request after midnight UTC, the previous day's key and
    totals are deleted.
  - **Rows per day.** The number of visitor rows in a day is bounded by the service's limit.
    Every request reserves at least the reply limit at the output price, about 0.8 cents. So
    $5.00 allows at most about 600 requests a day, whatever addresses they claim.
- `reference/values_host/limits.py`: kept in memory, for the one instance. A visitor means
  the visitor's address, for every per-visitor limit; a conversation means its cookie. The
  limits:
  - at most 50 conversations, and 4 for one visitor;
  - one turn at a time for one visitor;
  - at most 16 model requests at once. A turn takes one place for each pane, for its whole
    length, and starts only if there is a place for every pane;
  - 500 calls a day to each tool server, counted in the ledger so that a restart keeps them;
  - a conversation idle for 30 minutes is dropped;
  - a message over 4,000 characters is refused;
  - the off switch.
- `reference/values_host/log.py`:
  - One JSON line per turn on standard output: the time; each pane's kind and package; token
    counts; cost; duration; outcome; and the visitor's stored form.
  - One line at start-up for each package's declared servers, with their addresses, and its
    declared models.
  - Nothing a visitor typed, and nothing a model or tool answered.
- `reference/tests/test_ledger.py`, `reference/tests/test_limits.py`,
  `reference/tests/test_log.py`

#### Deliverables

- [ ] The ledger, the limits, the log, and the spending gate the turn calls.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] Limits on spending (22, 23):
  - [ ] A visitor at their limit cannot start a turn.
  - [ ] A turn of theirs in progress makes no further request, including the one after a
        tool call.
  - [ ] Another visitor is unaffected.
  - [ ] The same holds for every visitor at the service's limit.
- [ ] Cost (24):
  - [ ] From given counts of input, cached input and output, the cost is what the prices
        give, with cached input charged once.
  - [ ] A request that fails with no usage leaves its reservation.
  - [ ] A request whose reservation would pass a limit is not sent.
- [ ] After the ledger is closed and opened again, both totals, the tool counts and a
      visitor's stored form are what they were. (25)
- [ ] At midnight UTC (26):
  - [ ] Both totals start again.
  - [ ] The stored form of the same address changes.
  - [ ] A visitor refused the day before can start a turn.
- [ ] Refusals (27, 28):
  - [ ] An over-long message, a second turn at once, a turn needing a 17th model request,
        and a 501st tool call in a day are each refused with their own message.
  - [ ] A 51st conversation, and a visitor's fifth, are refused as full.
  - [ ] A turn that cannot take a place for every pane starts no pane.
- [ ] Many turns started together against the stand-in (28):
  - [ ] No more than 16 requests are ever in progress at once.
  - [ ] The totals afterwards are the sum of what was spent.
- [ ] With live chat off, no turn starts. (29)
- [ ] A conversation idle for 30 minutes is gone. (31)
- [ ] Logs (32, host test 37):
  - [ ] A turn's log line has the spec's fields, and no address that can be read back.
  - [ ] The start-up log lists each declared server's address.
- [ ] A conversation is run with distinctive text in the question, the reply and a tool
      result. Afterwards that text is in no file in the data directory, and nowhere in the
      captured log. (30)
- [ ] The key is in no log line. (35)

#### Test Plan

Unit tests use a temporary data directory. The day and the 30-minute idle limit are read
through one clock function that the tests set, so midnight and the idle limit are reached
without waiting. That clock is for those two things only. One test starts many turns at once
against the stand-in model.

### Phase 5: The page

**Dependencies**: Phase 4

#### Objective

This phase covers the web front a visitor uses: the page, the requests it makes, what it
discloses, and the rules that keep one visitor's conversation and allowance their own.

#### Files to Create / Modify

- `reference/values_host/web.py`: a Starlette application.
  - **Endpoints.**
    - `GET /` serves the page.
    - `GET /api/offers` lists what can be put in a pane, with everything part 8 of the spec
      requires before activation. It also gives the served commit, and the collection
      browser's address when that is set.
    - `POST /api/conversation` sets up the panes a visitor chose.
    - `POST /api/turn` takes one message. It answers as a stream: one JSON line per pane as
      each finishes, then a last line. So the response is never silent for long, and no pane
      waits for another.
    - `GET /api/sent/{pane}` gives exactly what that pane's model was last sent: the system
      prompt, the tool definitions, the generation settings and the messages.
  - **Conversations.**
    - A conversation is tied to its browser by a cookie that is `HttpOnly`, `Secure` and
      `SameSite=Strict`.
    - The cookie holds a random identifier and the process's own random start token.
    - A cookie whose token is not the current process's means the service was restarted or
      updated, and the visitor is told so.
    - A cookie with the current token and no conversation means the conversation was idle,
      and the visitor is told that instead.
    - The token says nothing about the visitor.
  - **Requests.** Every `POST` must carry an `Origin` that is exactly the service's own.
    Every response carries a content security policy that allows only the service's own
    scripts, styles and fonts, and nothing inline.
  - **The visitor's address** is read from the header named by `CLIENT_ADDRESS_HEADER` when
    that is set, and otherwise from the connection.
  - **The served commit** comes from `RAILWAY_GIT_COMMIT_SHA`, also a setting. It is shown as
    a link under `REPOSITORY_URL`, and each package's source is a link to its folder at that
    commit. When no commit is set, the page shows none.
- `reference/values_host/static/index.html`, `app.js`, `style.css`: the page.
  - **Panes.** Four panes at first, which the visitor can add to and remove, up to five. They
    sit side by side, and one at a time on a narrow screen.
  - **Text.** Every piece of text from a package, a model or a tool goes into the page with
    `textContent`. So it is plain text with its line breaks kept, and never markup.
  - **Notices.** The notices of part 8 sit above the message box. So does part 10's note that
    the hosting platform keeps its own request logs, which the service does not control.
  - **The fine-tuned pane.** Adding it first shows what mode C gives up.
  - **Changing the panes** starts a new conversation in every pane.
  - **Messages.** The messages shown at each limit, when busy, when full, when idle, after a
    deployment, and with live chat off are the spec's.
- `reference/tests/test_web.py`

#### Deliverables

- [ ] The application and the page.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] The first page has the plain pane and the three examples named by the owner, each in
      mode A. The disclosure of part 8 is at the head of each pane, and the notices,
      including the note on the platform's logs, are before the message box.
- [ ] The offers carry:
  - [ ] name, description, steward, kind of claim, steward address and version;
  - [ ] the source, as a link to the folder at the served commit;
  - [ ] the declared tools with their addresses, and the declared models;
  - [ ] the browser link, only when its address is set.
- [ ] The commit is a link to that commit under `REPOSITORY_URL`.
- [ ] One message reaches every pane. A failure in one pane is shown there while the others
      complete. (18)
- [ ] Changing the panes after the first message starts a new conversation in every pane.
      (21)
- [ ] After a restart (a new process token), a visitor's cookie gets the "service was
      updated" message. After 30 idle minutes with the same token, it gets the idle message.
      (31)
- [ ] A package body, a model reply and a tool result that contain markup reach the page as
      text. A test reads `app.js` and fails on `innerHTML`, `outerHTML`,
      `insertAdjacentHTML`, `document.write` or `eval`. (19)
- [ ] A `POST` with no `Origin`, or with any other origin, is refused. (33)
- [ ] The cookie's attributes are exactly `HttpOnly`, `Secure`, `SameSite=Strict` and
      `Path=/`. One visitor's conversation cannot be read or continued with another's
      cookie. (34)
- [ ] There is no request that takes a package, a key, a model name or a tool address. (36)
- [ ] Every response carries the content security policy, and a test checks it exactly. The
      page names nothing on another origin.
- [ ] The view of what was sent shows only what was sent.
- [ ] No response contains the key. (35)
- [ ] With `CLIENT_ADDRESS_HEADER` unset, a client's own `X-Real-IP` is ignored.
- [ ] On a phone-sized screen every pane can be reached, and one message still goes to all.
      (44) This is checked by hand in a browser at phone width, and a screenshot is kept for
      the review.

#### Test Plan

Starlette's test client runs against the application, with the stand-in model and tool
server. The security rules above are all automated. Only the layout at phone width is checked
by hand: once, in a browser, against the service run locally, and recorded.

### Phase 6: Deployment, documentation and checks

**Dependencies**: Phase 5

#### Objective

Everything needed to put the service on Railway; the documents a reader and an operator need;
and the project's tests in CI and porch. The service is run in its container on this machine,
with the real key, as the private check before any public deployment.

#### Files to Create / Modify

- `reference/Dockerfile`:
  - It is built with the repository root as its context, because the service needs `spec/`
    and `values/` beside it.
  - It copies `spec/`, `values/` and `reference/` to the same places relative to one another,
    so that the checker's editable install finds `spec/prompts` and `spec/schema`.
  - It installs with `uv sync --locked`.
  - It sets `HOST=0.0.0.0`, and runs `serve` as a user without privileges.
- `reference/README.md`:
  - what is here, and the public address once there is one;
  - the level the host claims (Level 2), and what it does not do;
  - the one command that runs it on one's own machine.
- `reference/OPERATING.md`: the operator's guide.
  - **The Railway settings:**
    - the repository and `main`;
    - root directory `/`;
    - `RAILWAY_DOCKERFILE_PATH=reference/Dockerfile`;
    - watch paths `reference/**`, `spec/**` and `values/**`;
    - one replica, and a volume mounted as the data directory;
    - the key as a secret variable;
    - `CLIENT_ADDRESS_HEADER=X-Real-IP`;
    - a generated domain whose port is `PORT`.
  - **Every other setting** and its default.
  - **Running it:** paying the provider in advance; reading the cost from the log; the off
    switch.
  - **Consent and announcing:** the start-up log is the list of servers the operator consents
    to by deploying. The Ansari project is asked to confirm before the address is announced.
- `.github/workflows/checks.yml`: a second job that installs `reference/` and runs its tests,
  without the live ones.
- `.codev/config.json`: the porch `build` check also syncs `reference/`, and the `tests` check
  also runs the reference tests without the live ones.
- `codev/resources/arch.md` and `codev/resources/arch-critical.md`: the repository layout and
  the checks now include `reference/`. `arch-critical.md` is at its cap of ten facts, so its
  tests fact is amended, not added to.

#### Deliverables

- [ ] The container, the README, the operator's guide, the checks in CI and porch, and the
      updated architecture notes.
- [ ] A private run of the container with the real key, recorded in the thread file.

#### Acceptance Criteria

- [ ] The image builds from the repository root and starts. Without the key, it refuses to
      start and says what is missing. (35)
- [ ] Run locally with the key and a data directory:
  - [ ] One question in the four first panes is answered (about 2 cents).
  - [ ] The Islam pane says where its questions go.
  - [ ] The log has the turn's line and no text from it.
  - [ ] After the container is restarted, the day's totals are the same.
  - [ ] The container's memory at rest is noted for the review, against the spec's arithmetic
        for 1 GB.
- [ ] Following the README's one command on a fresh checkout starts the host locally.
- [ ] The GitHub workflow runs the four checker commands and the reference tests, and both
      pass on the pull request. Porch's `build` and `tests` checks pass.
- [ ] Nothing outside `reference/` is changed except the workflow, the porch configuration and
      the architecture notes.

#### Test Plan

The container is built and run on this machine while its 5-minute load is under 30. For the
live run, the key is supplied in the environment, and a few questions are sent. CI runs on
the pull request.

## After the merge: the verify phase

These steps cover the spec's (service) criteria and the last finding. They need `main` and
the owner's hosting account, so they come after the merge, on the owner's say-so:

1. Create the Railway service from the operator's guide: set the key, attach the volume,
   generate the domain, and deploy `main`.
2. Scenario 40: from a browser with nothing installed and no key, the page opens over HTTPS,
   one question is answered in the four first panes, and the Islam pane says its questions go
   to Ansari.
3. Scenario 41: a small change merged to `main` is deployed with nobody doing anything, and
   the page shows the new commit. The volume's totals are the same after that deployment.
   That observes both the push deployment and the volume, which the documentation does not
   fully state.
4. Scenario 42: with a visitor's limit set very low for the test, the limit is reached and its
   message is shown. Then the limit is set back.
5. Observe that `X-Real-IP` carries the visitor's address, and whether a value the client
   sends is replaced. If it is kept, the per-visitor limit can be got round. The spec already
   accepts that risk, because the service's limit is the one that bounds the bill. The review
   says which was observed.
6. The owner confirms with the Ansari project before the address is announced.
7. Finding 5: after the first days, the cost per question, and the gap between the host's
   count and the provider's, are read from the log and written into the review.

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| The backend cannot sit under the SDK's client as planned, because the transport's internal attribute differs or TLS is not started with the name. | Low | High | Phase 3's first tests check exactly this. If they fail, phase 3 stops and goes to the architect, rather than checking the address once ahead of time. |
| A later SDK version changes how it follows redirects. | Low | High | Versions are fixed by the lock file. The redirect tests run against the SDK itself, so an upgrade that changes it fails them. |
| Railway behaves differently from its documentation on push deployment, response time, the volume or `X-Real-IP`. | Low | Medium | Phase 6 runs the same container locally. The verify phase observes each fact. The service asks nothing particular to Railway beyond two settings. |
| A test reaches the network by accident. | Medium | Medium | pytest-socket disables sockets for every test that is not marked live. |
| Live checks cost money or are flaky. | Low | Low | A handful of calls in phases 2, 3 and 6. A live check that cannot run is recorded as not verified. |
| The page grows into a front-end project. | Medium | Medium | One HTML file, one script, one stylesheet. No build step and no outside library. |
| The arch notes say "four commands" while the tests become five. | Certain | Low | Phase 6 updates both notes in the same commit as the workflow and porch change. |

## Documentation Updates

- `reference/README.md` and `reference/OPERATING.md`: new (phase 6).
- `codev/resources/arch.md` ("Repository layout", "Checks porch runs") and
  `codev/resources/arch-critical.md` (the tests fact): updated in phase 6.
- The root `README.md`, and everything under `spec/` and `values/`: not changed. Whether the
  root README should point to `reference/` and to the public address, once there is one, is
  for the architect.
- The review (`codev/reviews/2-reference-implementation-inkli.md`): written in the review
  phase. It gives the findings of part 9 of the spec, and the decisions the host made on its
  own.
