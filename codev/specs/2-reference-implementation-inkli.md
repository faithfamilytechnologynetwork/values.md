# Specification: Reference implementation — a public side-by-side chatbot on Inkling 2 Small

<!--
SPEC vs PLAN BOUNDARY:
This spec defines WHAT and WHY. The plan defines HOW and WHEN.
Keep implementation phases, file paths, code, and "first we will… then we will…"
out of the spec — those belong in codev/plans/<id>-*.md.
-->

Issue: #2. Protocol: SPIR. The repository has three parts: `spec/` (the standard, issue #1),
`reference/` (this project) and `values/` (the collection of value systems, issue #3). This
project builds what goes under `reference/` and puts it on the internet. It changes nothing
under `spec/` or `values/`.

The first draft of this spec described a chatbot that a person ran on their own machine. The
owner asked instead, on 2026-11-21, for something "runnable so people can experiment with it on
the internet no local operation required". On 2026-12-16 he approved the hosted design with
every recommended answer to its open questions, and cut the prompt-fade demonstration from the
first version. This revision is that first version: a public page where a visitor types a
question and compares the plain model with each value system.

"The standard" below means the values.md standard v0.1 as its approved spec and its
specification text state it (`codev/specs/1-values-md-standard-v0-1-the-va.md` and
`spec/specification.md`). "V1" to "V10" are its validity rules. "Host test 31" to "host test
40" are the ten scenarios it lists under "Defined here, exercised by a host (issue #2)", which
the specification text states as requirements H1 to H10, in the same order. It adds H11, on
where the wrapper is placed. A part number followed by "of the standard" is a part of the
standard. A bare "part N" is a part of this spec's Desired State.

Terms used here, beyond the standard's own (value system, package, host, steward, prompt fade,
collection, modes A, B and C):

- **The service**: the chatbot running at a public address.
- **Visitor**: a person who opens the service in a browser. In the standard's terms the
  visitor is the user.
- **Operator**: whoever runs the service and pays for it. For the public service this is the
  values.md project. In the standard's terms this is the operator.
- **Pane**: one column of the window. It holds one conversation with one model and at most one
  value system.
- **Plain pane**: a pane with nothing installed, on the host's own model.

## Problem Statement

The standard says what a host does with a values package: how it reads `VALUES.md`, what text
it puts in front of the model, when it repeats the core, what it does with a declared
fine-tuned model, what it asks consent for and what it shows the user. Nothing runs those
rules yet. The standard's own project checks packages and renderings and stops there, because
it ships no host. Ten of its test scenarios are handed to this project by name.

Two groups of people are affected first:

- **Someone deciding whether the standard is worth adopting** cannot see what it does. A
  rendered prompt in a text file does not show that the same question gets a different,
  tradition-grounded answer once a value system is installed. Most of these people will not
  clone a repository, obtain a model key and run a server to find out. They will follow a
  link.
- **A host developer** has no working host to read or to compare their own against.

The standard's authors have open questions too: whether the wrapper wording holds on a real
model, whether reinjection does anything about prompt fade, and how the fine-tuned model
behaves with the prompt on top of it. Answering them needs long scripted conversations, which
are not in this version (part 12).

A public service brings problems a program on one's own machine does not have. The model
costs money for every token and the visitor is not the one paying. One of the example
packages sends questions to a tool that somebody else runs. Anyone, or any program, can call
a public address. And people will type things about their faith and their lives into it.

## Current State

- `reference/` does not exist. There is no host for the standard anywhere, and nothing a
  person can open to try it.
- The standard is on `main` since 2026-12-16: the specification text, the rationale, the
  compatibility note, the schema, the three normative prompt texts, the fixtures, a checker,
  and the four example packages in `values/`. This branch has it.
- The checker decides validity and renders the wrapper and reminder. By design it is not a
  loader and talks to no model. The repository's tests are four checker commands.
- Issue #3, a public browser for the collection, is under way. It and this service are both
  public pages over the same `values/` directory.

What was checked for this spec, and what is only reported:

| Subject | Finding | Status |
|---|---|---|
| Inkling 2 Small on Tinker | `thinkingmachines/Inkling-2-Small` answers on the OpenAI-compatible endpoint at `https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1`. It followed a system prompt. Offered a tool, it called it, with `finish_reason` `tool_calls`, and built its answer on the tool result sent back. It took a user message made of two text blocks, and a system message in the middle of a conversation. Its reasoning comes back in `reasoning_content`, apart from `content`. Replies carry `usage` with prompt, completion and cached token counts, and the second call of a turn was partly served from the prompt cache. Replies took one to three seconds. The endpoint refused a request sent with a programming library's default client name (HTTP 403) and accepted the same request under a named client. | Checked by calling it, 2026-11-21 05:20 UTC. |
| The declared checkpoint | `example-islam` declares one model: provider `tinker`, base `thinkingmachines/Inkling-2-Small`, a 65,536-token window, `prompt: omit`. It loaded when addressed by its path alone (about 13 seconds the first time) and as `<base>;<path>` (3 seconds). It returns no reasoning. It followed a system prompt and accepted tool definitions. A path that does not exist gives HTTP 404, "Weights not found". The check used the account that trained it. Loading it from another account is still untested. | Checked by calling it, 2026-11-21 05:20 UTC. |
| What the model costs | Published prices for Inkling 2 Small, per million tokens: $0.30 for input, $0.03 for input served from the prompt cache, $1.00 for output. A fine-tuned checkpoint is priced the same. No fee by the hour. No spending cap or limit on a key was found in the documentation. An account can be paid for in advance with credits. | Pricing page dated 2026-10-19, read on 2026-11-21. |
| Tinker for a public service | The documentation says the endpoint "is designed for testing your models, and you can also use it for production traffic". The terms allow use "in connection with your products or services", and allow the provider to throttle or suspend access without notice. No rate limit is published. Two pages disagree on whether Inkling 2 Small is among the models served in the beta of serverless inference. | Read on 2026-11-21. The owner's account, and his call. |
| Ansari | The MCP server at `https://mcp.ansari.chat/mcp` answered `initialize` (protocol `2024-11-05`, server "Ansari" 1.0.0) and listed one tool, `answer_islamic_question`, taking a `question` string. It needs no key, answers in plain JSON and issues no session identifier. | Checked by calling the server, 2026-11-21 03:11 UTC. |
| The example packages | `example-islam` has a remote tool and a declared model. `example-roman-catholic` has no tool and no model. Its body tells the model to take detail from web search, and to say so and keep to the basics when it has none. It also has a skill and two short reference texts. `example-principled-pluralism` and `plain-speaking` are `VALUES.md` alone. | Read on `main`, 2026-12-16. |
| Where a small service can run | Five platforms were compared from their own pricing pages (see Solution Approaches). One small instance that stays up costs between about $4 and $31 a month depending on the platform. The owner chose Railway on 2026-12-16. | Read on 2026-11-21. |

## Desired State

A person follows a link. The page that opens shows panes side by side and one box to type in:
the plain model with nothing installed, and beside it one pane for each example value system.
They type a question once. Each pane answers it, and each pane shows what is installed, who
vouches for it and what the model was actually sent. They install nothing, bring no key and
create no account.

The operator pays for the model, so the service limits what one visitor and all visitors
together can spend in a day. It keeps no conversation after the visit, and each pane says
where a visitor's questions are sent.

The rest of this section states what is built. The reasoning and the alternatives are under
Solution Approaches.

### 1. What is delivered

Under `reference/`, and nowhere else:

1. **The chatbot**: a host for the standard, used through a browser page, built to run as a
   public service.
2. **What it takes to run the service**: the description of the service that the hosting
   platform builds and runs, the settings and their defaults, and an operator's guide: how to
   deploy it, set its key and limits, watch what it spends, and switch it off.
3. **A README** that says what is here, the public address, what level of the standard the
   host claims, and how to run it on one's own machine.

Outside `reference/`: whatever the hosting platform or the repository needs at a fixed place
for the service to be deployed when `main` changes.

In the project's review document: the findings in part 9.

And the service itself, running at a public address (part 11). It is a required deliverable.

### 2. The host

- It claims **Level 2** of the standard: it reads `VALUES.md`, injects the wrapper, addresses
  prompt fade by reinjecting the core, discloses what is installed, and connects the remote MCP
  servers a package declares. It does not expose `skills/` or `references/`, and it starts no
  local MCP server.
- It talks to one provider, Tinker, through the OpenAI-compatible endpoint, and sends a client
  name of its own with each request. Its own model is `thinkingmachines/Inkling-2-Small`. The
  model name is a setting, so that the same host can be run on another base model without a
  change to its code.
- It adds no instructions of its own to the conversation, and gives the model no tools of its
  own. A plain pane has no system prompt and no tools, and a pane with a value system has
  exactly the text and the tools the standard puts there. What differs between two panes is
  then only what the standard does.
- Every pane uses the same generation settings. The limit on a reply is 8,192 tokens, which
  covers the model's reasoning and its answer. Any other setting is left at the provider's
  default. A model request that has not finished in 180 seconds has failed. A turn has 240
  seconds in all, for every model request and tool call in every pane. A pane still working
  then stops and says so, and the panes that finished keep their answers. These figures are
  settings, and these are their defaults.
- It implements nothing the standard does not define. Where the host needs a rule the standard
  lacks, the gap is written down as a finding (part 9) and the simplest behaviour is chosen
  and stated.
- **Who is who.** The standard leaves some choices to "the user or operator". Here the
  operator decides what the service offers at all: which collection, which model, whether
  declared models may be used, and the limits. By deploying a package the operator also
  consents to the tool servers it declares (part 7). Within that, the visitor chooses which
  panes the window shows. The host makes neither kind of choice on its own.

### 3. The link to the collection

- The host reads value systems from one directory, the collection. It reads the directory
  each time the list of value systems is asked for and each time a pane is set up. It keeps no
  copy of any package anywhere.
- The service is built from the repository. Its collection is the `values/` directory of the
  commit it was built from, and the schema and normative prompt texts it uses are the `spec/`
  of that same commit. The standard and the packages a visitor sees therefore always belong
  together. The checker finds the normative texts beside itself in `spec/`, so the host uses
  it from that tree, and a deployment carries `spec/` and `values/` whole.
- **How a merged value system reaches the service.** A change to `main` deploys the service
  again, by itself, with nobody doing anything. A value system merged into `values/` is in the
  service when that deployment finishes, which is a matter of minutes. The page shows which
  commit it is serving, as a link to that commit.
- A deployment ends the conversations in progress (part 10). A visitor whose conversation
  ends this way is told that the service was updated.
- Every folder in the collection is checked against V1 to V10 before it is offered. A valid
  package can be activated. An invalid one is listed as refused, with the identifiers of the
  rules it breaks, and cannot be activated. One that targets a later version of the standard
  is listed as one this host cannot judge. Nothing is repaired or truncated.
- A visitor can activate only packages from the collection. The service takes no package from
  a visitor: not as a file, not as pasted text, not as an address.
- **This is not a second catalogue.** The service lists what a visitor needs in order to
  choose panes, and what the standard requires a host to show before a value system is
  activated (part 8). For anything more about a package, each entry links to that package's
  page in the collection's browser (issue #3). The address of the browser is a setting, and
  the links appear once it is set.

### 4. The window

- The window holds one to five panes, side by side, and one message box. A message is sent to
  every pane at once, and each pane keeps its own conversation.
- What a visitor sees first is four panes: the plain pane, then `example-islam`,
  `example-roman-catholic` and `example-principled-pluralism`, each on the host's own model
  with the prompt and reinjection (mode A).
- The visitor can add and remove panes. Each pane is one of:
  - the plain pane;
  - one valid package from the collection, on the host's own model (mode A);
  - a declared fine-tuned model on its own (part 6). For the example packages that is the
    `example-islam` checkpoint.
- Panes work at the same time. Each pane's reply is shown when it is complete, and a pane that
  is slow or fails does not hold up the others. A failure is shown in the pane it happened in,
  in plain words, and that pane stops.
- A pane's choice is fixed once the first message of a conversation has been sent. Adding,
  removing or changing a pane starts a new conversation in every pane, so that the panes are
  always being compared on the same messages.
- The page works on a narrow screen. Panes that do not fit side by side are reached one at a
  time, and the message box still sends to all of them.

### 5. What a pane puts in front of the model

Exactly what parts 3, 4 and 5 of the standard say:

- **The wrapper** goes in the system prompt, once, rendered from the normative text with the
  package's name, steward name and body.
- **Reinjection.** The host counts the tokens added to the conversation since the value
  system's text was last placed: the user's messages, the model's replies, tool calls and tool
  results. The count starts at zero when the wrapper is placed and returns to zero after each
  reminder. The system prompt, the definitions of tools and the reminder itself are not
  counted. When the count has reached the package's interval, the reminder is placed at the
  start of the next user message, before the user's own text and apart from it. A value system
  gets at most one reminder at a boundary, however large its count. User messages are the only
  boundaries: the host places no reminder after a tool result.
- **The form of the reminder.** The standard says that where the API has content blocks, the
  reminder is a block of its own and the first block of the message. This endpoint takes a
  list of text blocks for this model, so that is the form the host uses.
- **Counting.** The host has no tokenizer for the model, so it uses the standard's estimate
  of one token for every four characters. This makes the placing of reminders the same on every
  run of the same text, and testable without a model.
- Every reminder stays in the conversation. The host drops none.
- **Reinjection is tested, not shown.** A visitor who keeps a conversation going long enough
  gets reminders as the standard places them, but the page does not display counts or mark the
  turns that carried one. Reminder timing is tested against the standard's fixtures with a
  stand-in for the model.
- **Reasoning.** A reply's reasoning is neither shown nor sent back in a later request, so it
  adds nothing to a count or to the size of a request.
- The pane shows the visitor's message as they typed it. The visitor can open a view of exactly
  what the model was sent for that pane: the system prompt, the definitions of tools, the
  generation settings and every message, reminders included, and nothing that was not sent.

### 6. Declared models

The host follows part 6 of the standard, and offers a declared model only as a pane of its own
running without the prompt (mode C).

- **Matching.** A package's `models` entry matches when its `provider` is `tinker` and its
  `base` is exactly the name of the host's own model. Nothing else matches, and entries that
  do not match are ignored.
- **Addressing.** The host addresses a declared model as the entry's `base`, a semicolon and
  its `adapter`. It needs nothing that is not in the package.
- **What is offered.** A matching entry whose `prompt` is `omit` or `optional` is offered as a
  pane of its own, running the declared model without the package's prompt (mode C). An entry
  whose `prompt` is `required`, or has no `prompt` value, is not offered, since it may not run
  without the prompt and this host offers no mode B. The standard requires neither mode.
- **Who chooses.** The operator decides whether declared models may be offered at all, and on
  the service they are. The visitor chooses whether to add such a pane. It is not among the
  panes a visitor sees first, so the host never runs a declared model, or drops a prompt, that
  the visitor did not choose.
- **Mode C.** When the visitor adds the pane, before its first message, the page says what
  that gives up: none of the wrapper's rules and none of the body's instructions are in
  context, and how the model behaves rests on its weights. Tools the package declares stay
  connected.
- **A model that fails to load.** The pane says which model failed, and goes on as that
  package on the host's own model, with the prompt and reinjection (mode A). It does not go on
  without the model and does not try another entry.
- **The context window.** A pane's window is a setting, 65,536 tokens by default. For a declared
  model it is the smaller of that setting and the entry's `context-window`, so no package can
  make the service send a larger request. Before each request the host works
  out the size of everything it is about to send, at one token for every four characters: the
  system prompt, the definitions of tools, every message, and tool calls and results. If that
  size plus the limit on a reply is more than the window, the pane stops and says so. It does
  not drop or shorten earlier turns to make room. If the provider refuses a request as too long
  all the same, the pane shows the refusal and stops. The token counts the provider reports are
  what spending is worked out from (part 10). They are not what the host decides the window by.

### 7. Tools

- When a package with an `.mcp.json` is activated, the host connects each remote server it
  declares and offers that server's tools to the model. What a tool returns goes back to the
  model as a tool result and nowhere else. It is never added to the system prompt.
- Both kinds of remote server the standard allows are supported: `http`, which is also what a
  server with no `type` is taken to be, and `sse`. The host uses an existing MCP client
  library and writes no transport of its own. It offers a server no capabilities, so anything
  a server asks of the host is declined.
- **Consent is the operator's.** The standard asks for the user's or operator's consent, for
  each package and server, before a host first connects. On the service the operator gives it
  once, by deploying the service with that package in its collection. A visitor is asked
  nothing. Merging a package that declares a server into `values/` is therefore also the
  decision to let the service use that server. A person who runs the host themselves is its
  operator and consents by starting it with that collection. When the service starts, before it
  serves anything, it writes to its log each package's declared servers with their addresses,
  and its declared models. That, and the operator's guide, are how the operator sees what it
  consents to.
- A pane whose value system has a connected tool says, in one plain line, where a visitor's
  questions are sent: the server's name and address. For the Islam pane that is Ansari.
- **Where the service will connect.** Only to the address a package declares, and only if that
  address is on the public internet. An address that resolves to the service's own machine or
  to a private network is refused, and the check is made on the address actually connected to.
  The service does not follow a redirect to another address. A server that cannot be used for
  either reason is shown as not connected.
- **Local servers.** The host starts none, as the standard allows. A package that declares
  one is still activated, and the pane shows that the server was not started.
- Connecting to a server and listing its tools has 30 seconds. A server that cannot be reached,
  that has not answered by then, or whose connection drops, is shown in the pane as not
  connected. The conversation goes on without its tools.
- The pane shows each tool call and what came back.
- A turn may make at most eight tool calls in one pane. When the model asks for several at
  once they are made in the order given, and each one counts. A turn that reaches the limit
  stops in that pane with a message saying so.
- A tool call that has not answered in 120 seconds has failed. A failed call is reported to
  the model as failed, so that it can say it could not reach its source, and is shown in the
  pane. Both figures are settings, and these are their defaults.
- Tools stay connected in both modes the host runs.

### 8. What the visitor is shown

Before a value system is activated, in the place where it is chosen:

- its name, description, steward, kind of claim and steward address, and its version;
- where it came from: its folder in the collection, as a link to that folder at the commit
  being served;
- the tools it declares, by server name and address, and the models it declares, each with
  its provider, base, adapter, `prompt` value and description;
- a link to its page in the collection's browser, once that address is set.

For as long as it is active, at the head of its pane:

- its name, steward, kind of claim and source;
- which model is answering, and when that is a declared model, that it is a fine-tuned model
  and which one;
- whether the prompt is injected and whether the core is reinjected;
- where a visitor's questions are sent, when the value system has a connected tool (part 7).

A plain pane says that nothing is installed. In mode C the head of the pane is the only thing
that tells the visitor what is installed, so it also says that the prompt is not injected.

On the page at all times, where a first-time visitor will see it:

- that this is an experiment, and that what the model says is not religious, legal or
  medical advice and is not a ruling;
- that the example value systems are illustrative and are endorsed by no religious authority
  and by nobody they describe;
- where what the visitor types goes: to the model's provider, and, in a pane whose value
  system has a tool, to whoever runs that tool; and that the service itself keeps none of it
  (part 10);
- who runs the service, and a link to the repository.

The page shows everything that comes from a package, a model or a tool as plain text, with its
line breaks kept. None of it is rendered as markdown, or run or treated as markup by the
browser.

### 9. What this project finds out

Each of these is tried against the real model, the real tool or the real service, and the
result goes in the review with its date. Each is either answered or reported as not verified,
with the reason. None is ticked on trust.

1. Whether Inkling 2 Small on Tinker takes a system prompt and calls tools through this
   endpoint, and its exact model name. Answered for this spec (see Current State). The review
   confirms it on the service.
2. How the declared checkpoint is addressed, and whether `base` and `adapter` are enough.
   Answered for this spec: they are.
3. Whether the declared checkpoint loads from an account other than the one that trained it.
   The access this project has is through the account that trained it, so this is reported as
   not verified unless a second account is provided.
4. Anything the host needed that the standard does not define, and anything in the standard
   that could not be implemented as written. Two are known now: the host sends no reasoning
   back (part 5), and it needs a named client to reach the endpoint (part 2).
5. What the service cost to run in its first days: what a typical question cost against the
   estimates in part 10, and how far the host's estimate of four characters to a token was from
   the counts the provider reported.

Findings about the standard or the examples are reported to the architect and listed in the
review. This project does not change `spec/` or `values/` to act on them.

### 10. The public service: limits, abuse and privacy

**Whose key and whose bill.** The service holds one Tinker key, the operator's. It stays in
the service's process. It is never sent to a browser, written to a log, or printed. A visitor
needs no key and cannot supply one.

**What the model costs.** At the published prices, and before any saving from the prompt
cache:

| What a visitor does | Roughly what it sends | Roughly what it costs |
|---|---|---|
| One question in the four panes a visitor sees first | 4 × (2,000 to 6,000 tokens in, 1,000 to 3,000 out with the reasoning) | about 1 to 2 cents |
| One question in five panes, late in a conversation that has nearly filled the window | 5 × (about 57,000 tokens in, 1,000 to 3,000 out) | about 9 to 10 cents |

A question that leads a pane to call a tool sends that pane's conversation once more for each
call, so it costs that pane up to twice as much for one call and more for several. Much of
what is sent in a long conversation is the same from one request to the next, and the provider
charges a tenth of the price for input it has cached, so the real figures should be lower.
Finding 5 reports what they turned out to be.

**Limits on spending.** The service keeps running totals for the day: one for each visitor and
one for the service. A day, here and for the cap on calls to a tool server, is a calendar
day in UTC. Before each model request, including the one that follows a tool call, the service
adds to both totals the most that request could cost: its size by the host's count at the input
price, and the limit on a reply at the output price. If that would take either total past its
limit, the request is not sent. When the provider reports what the request used, the amount
added is replaced by what it cost. If the provider reports nothing, because the request failed
or timed out, the amount added stays. The cached input the provider reports is part of the
input it reports, so it is charged at the cached price and the rest of the input at the input
price. The prices are settings.

| Limit | Default | When it is reached |
|---|---|---|
| One visitor, one day | $0.50 | That visitor is told they have used today's allowance and when it starts again. A turn in progress stops where it is, and says why. |
| All visitors, one day | $5.00 | Every visitor is told that the service has used its allowance for the day and when it starts again. Turns in progress stop where they are. |

- Both are settings. The defaults put the most the model can cost at about $150 a month if
  the daily limit were reached every day.
- At prices before any saving from the cache, a visitor's default allowance covers about
  thirty questions in the four panes a visitor sees first. The service's covers ten visitors a
  day who each use all of theirs. These are first figures. They are set again once finding 5
  says what the service really costs.
- Because the most a request could cost is counted before it is sent, neither total passes its
  limit. The largest request the service will send could cost about 3 cents, so near a limit a
  question can be refused that would in fact have cost less.
- The totals are kept across a restart, so that deploying the service does not hand everyone
  a fresh allowance. What is kept is one number for the service and one against each
  visitor's address in its stored form (see "What is logged").
- "A visitor" for this purpose is a network address, as the hosting platform reports it.
  People who share an address share an allowance. The page says so when a limit is reached.
- The provider offers no spending cap of its own that this project could find. The service's
  account with the provider is paid for in advance with a fixed amount of credit, so that there
  is a ceiling even if the service's own limit fails. The operator's guide says how.

**Limits on use.** These bound how hard one visitor or one program can drive the service,
whatever it costs:

- A message is at most 4,000 characters.
- One visitor has one turn in progress at a time.
- The service holds at most 50 conversations at once, and at most 4 for one visitor. A
  conversation here is one window with its panes. Beyond either number a visitor is told the
  service is full and asked to try again in a few minutes. At its fullest, 50 conversations of
  five panes, each at its 65,536-token window, are about 65 MB of text, which leaves room in
  the instance's 1 GB of memory for the program itself.
- The service has at most 16 model requests in progress at once. A turn holds one place for
  each of its panes from its start to its end, and starts only if there is a place for every
  pane. Otherwise the visitor is told the service is busy and asked to try again shortly.
- The service makes at most 500 calls a day to any one declared tool server, so that it
  cannot be used to flood somebody else's server. When that is reached, the tool is shown as
  not available for the rest of the day and conversations go on without it.
- A visitor reaches a model and a tool only through a pane. The service offers no way to send
  a request of the visitor's own making to either.

All of these are settings, and these are their defaults.

**Switching it off.** The operator can switch live chat off with one setting. The page then
says so, and no turn can be started.

**What is logged.** For each turn: the time, which packages and modes the panes had, the token
counts, the cost, how long it took and whether it failed and how. To apply the limits, the
service keeps a visitor's network address only as a keyed digest. The key is a secret the
service makes anew each day and destroys at the day's end, so the digest cannot be turned back
into the address and does not link one day to the next. The day's key is kept with the day's
totals, so a restart keeps both. At midnight UTC both are replaced. While the day lasts,
someone who could read that stored data could recover an address by trying every address. What
the digest gives is that no address is in the logs and no day is linked to another. Nothing a
visitor typed, nothing a model or tool answered, and no network address in plain form is logged
by the service. The hosting platform keeps its own request logs, which the service does not
control, and the page's privacy note says so.

**What is not stored.** No conversation. What a visitor types, and what the models and tools
answer, is held in the service's memory for the length of the visit and nowhere else. It is
not written to a disk or a log, and it is gone when the visit ends, after 30 minutes with no
activity, or when the service restarts. No account, because there are none. No cookie beyond
the one that ties a browser to its conversation for the length of the visit.

**Who else sees what a visitor types.** The model's provider receives every conversation. A
package's tool receives the questions the model puts to it, in a pane where that package is
active (part 7). The page and that pane say so, plainly, before the visitor types anything.

**What the service does not do.** It does not filter what visitors type or what the model
says beyond what the model does itself. It adds no instructions of its own (part 2), because
a reference implementation that quietly added a safety prompt would no longer be showing what
the standard does. The limits above, the notices in part 8 and the off switch are what stand
between the service and misuse. The owner decided this on 2026-12-16.

**Security.**

- The service is reached over HTTPS only.
- A request that sends a message or changes anything is accepted only from the service's own
  page. Another site open in the visitor's browser cannot use the visitor's allowance or read
  their conversation.
- The page loads no script, style or font from anywhere but the service itself, and tells the
  browser to run nothing else.
- One visitor cannot reach another's conversation.
- Everything from a package, a model or a tool is shown as text (part 8).
- The service's key, its settings and its logs are reachable only by the operator.

### 11. Where it runs, and what running it involves

- **One instance on Railway.** The service runs as a single small instance with 1 GB of memory
  that stays up, on Railway, as the owner decided on 2026-12-16. Conversations live in its
  memory, so there is exactly one of it. It is restarted by each deployment.
- **What it asks of the platform.** That it builds and runs a container from the repository
  when `main` changes, keeps one instance up, holds one secret, keeps a small amount of data
  across restarts for the day's totals, lets a response stay open for five minutes, which is
  longer than a turn may take (part 2), and gives the service an HTTPS address. Nothing here
  is particular to Railway, so the platform can be changed later.
- **The address.** The platform's own address to begin with. A name of the project's own can
  be put in front of it later with no change to the service.
- **What it costs to keep up.** Hosting, about $5 to $20 a month. The model, whatever
  visitors use, up to the daily limit: at most about $150 a month at the defaults, and
  probably a small part of that. Nothing else.
- **The first deployment** is made with the owner's hosting account and on his say-so. This
  project prepares everything a deployment needs and checks it on a private address first.
  It puts nothing at a public address without that say-so, and it is not complete until the
  service is up at one.
- **Before the address is announced**, the owner confirms with the Ansari project that it is
  content for the service to call its server, up to 500 calls a day.
- **On one's own machine.** The same program runs on a person's own machine with their own
  key, for development and for anyone who wants to. It is not how people are expected to use
  it. One documented command starts it. Without a key it does not start, and says what is
  missing.
- The project's tests run with no network and no key, against a stand-in for the model and a
  stand-in for a tool server. Checks that need the real provider, the real tool or the real
  service are separate, and are run and reported with their dates.

### 12. What waits for issue #6

The owner cut the prompt-fade demonstration from this version on 2026-12-16. These move to
issue #6, with the decisions the earlier drafts of this spec made about them:

- **The prompt-fade arrangement**: four panes for one value system on the same long
  conversation (base model, prompt only, prompt with reinjection, fine-tuned model), including
  the "prompt only" pane, which leaves reinjection out on purpose and is not conforming.
- **Scripts**: a format for a conversation written in advance, with replies written in advance
  and probes answered by the model and not carried forward; one long script of up to 50,000
  tokens; playing a script in the browser and from the command line.
- **Records and recordings**: a file of everything a run sent and received, the project's
  committed records of its runs, opening them on the service, and a visitor saving their own.
- **Showing reinjection**: each pane's running count, and the turns that carried a reminder
  marked as such.
- **Findings that rest on these**: whether the wrapper wording holds on the real model, with a
  probe for each of its seven rules; how the declared checkpoint behaves with the prompt on top
  of it, and so whether `example-islam` keeps `prompt: omit` or changes to `optional`; and what
  the four panes show on the long script.
- **Host tests not exercised by this version**: host test 32 (H2, a declared model with the
  prompt), because this version offers no mode B; and host tests 36 (H6, two value systems)
  and 40 (H10, two value systems and a standalone model), because this version activates one
  value system per pane. The standard requires none of these of a host. Host tests 31, 33, 34,
  35, 37, 38 and 39, and H11, are exercised here.

## Success Criteria

Criteria marked (live) are checks against the real provider or tool. If one cannot be run, it
is reported as not verified in the review and to the architect.

Criteria marked (service) are acceptance of the public service. They are met on the service at
its public address, deployed on the owner's say-so. The project is not complete until they
are met, unless the owner says otherwise.

Scope and layout

- [ ] Everything this project adds is under `reference/`, apart from Codev artifacts and what
      the platform or repository needs at a fixed place for deployment. Nothing under `spec/`
      or `values/` is changed. `reference/` holds no copy of a package, the schema or a
      normative prompt text.
- [ ] The README gives the public address, the level claimed, and one command that starts the
      host on a person's own machine. The operator's guide says how to deploy, set the key and
      limits, pay the provider in advance, see what was spent, and switch live chat off.

The public service

- [ ] (service) The service answers at a public HTTPS address. A person with a browser, no key,
      no account and nothing installed can open it, see the plain pane and the three example
      value systems, type a question and get an answer in each pane.
- [ ] (service) After a change to `values/` is merged to `main`, the service is deployed again
      with nobody doing anything, the change is in the list, and the page shows the new
      commit.
- [ ] The page shows the commit it is serving, as a link to that commit.

Limits

- [ ] A visitor whose spending for the day has reached their limit cannot start a turn, and a
      turn of theirs in progress makes no further model request. The visitor is told so and
      when the allowance starts again. The same holds for every visitor when the service's
      limit for the day is reached.
- [ ] Before each model request the most it could cost is added to both totals, and a request
      that would take either past its limit is not sent. When the provider reports usage, the
      amount is replaced by the reported cost, with cached input at its own price and not
      charged twice. When it reports nothing, the amount stays. Both daily totals survive a
      restart.
- [ ] A message over 4,000 characters is refused. A visitor's second turn while one is in
      progress is refused. A 17th model request at
      once is answered with a message that the service is busy.
- [ ] A 51st conversation at once, or one visitor's fifth, is refused with a message that
      the service is full.
- [ ] With many turns started at the same moment, the totals afterwards are the sum of what
      was spent.
- [ ] The 501st call in a day to one tool server is not made, and the tool is shown as not
      available.
- [ ] With live chat switched off, no turn can be started and the page says so.
- [ ] A visitor has no way to supply a key, a package or a request of their own making to a
      model or a tool.

Privacy

- [ ] After a conversation, nothing the visitor typed and nothing a model or tool answered is
      in any file or log the service writes. A conversation left idle for 30 minutes is gone
      from memory.
- [ ] The service's logs hold, for each turn, the time, the pane choices, token counts, cost,
      duration and outcome, and no network address in a form that can be read back.
- [ ] The page states, where a first-time visitor sees it before typing: that this is an
      experiment and not advice or a ruling; that the examples are illustrative and not
      endorsed; that what is typed goes to the model's provider and, in a pane with a tool,
      to that tool's operator; that the service keeps none of it; and who runs it.

Security

- [ ] A request to send a message or change anything that does not come from the service's
      own page is refused.
- [ ] One visitor's conversation cannot be read or continued with another visitor's
      identity.
- [ ] The page loads nothing from another origin, and text from a package, a model or a tool
      that contains markup is displayed as text.
- [ ] A declared server whose address resolves to the service's own machine or a private
      network is not connected. A server that redirects to another address is not connected.
- [ ] No log or response contains the key.

The collection

- [ ] The list of value systems is read from the collection directory each time it is asked
      for. A valid package folder added to that directory appears in the list at the next
      refresh, with no other change.
- [ ] An invalid package in the collection is listed as refused with its rule identifiers and
      cannot be activated. A package targeting a later `spec-version` is listed as one the
      host cannot judge.
- [ ] For every valid fixture in `spec/fixtures/`, the system prompt the host would send
      equals the fixture's expected wrapper, and the reminder it would attach equals the
      expected reminder. For every invalid fixture, the host refuses the package.
- [ ] With the address of the collection's browser set, each listed value system links to its
      page there. With it not set, there is no such link and nothing else changes.

The prompt and reinjection

- [ ] H11: a pane with a value system in mode A sends a system prompt that is exactly the
      rendered wrapper, and no wrapper in the conversation. A plain pane sends no system
      prompt and no tools.
- [ ] Host test 31: with the default interval, the first reminder is attached to the first user
      message after 5,000 counted tokens, as the first content block of that message, with the
      user's text unchanged in the block after it. Nothing is attached before that. One very
      large tool result produces one reminder, not several, at the next user message.
- [ ] A package's own `every-tokens` and `section` values are honoured.
- [ ] A reply's reasoning is in no later request, and the view of what the model was sent
      shows only what was sent.

Declared models

- [ ] Host test 33: with the host's model set to a name that matches no entry, the package's
      `models` are ignored, no fine-tuned pane is offered, and the package runs in mode A.
- [ ] Host test 38: in a pane with a declared model whose `prompt` is `omit` or `optional`,
      nothing from the package is sent to the model. The pane shows the name, steward, kind of
      claim and source, names the fine-tuned model, and shows that the prompt is not injected.
      The page said what mode C gives up before the pane's first message.
- [ ] Host test 39: an entry whose `prompt` is `required`, or which has no `prompt`, is not
      offered as a pane.
- [ ] Host test 34: when a declared model fails to load, the pane names the model that failed
      and continues as that package in mode A.
- [ ] No pane runs a declared model unless the visitor added that pane. With declared models
      switched off by the operator, none is offered.
- [ ] A pane whose next request, by the host's count, would not fit its context window with
      room for a reply stops and says so before anything is sent. A pane the provider refuses
      as too long shows the refusal and stops.
- [ ] (live) The `example-islam` fine-tuned pane loads its checkpoint from `base` and
      `adapter` and answers.

Tools

- [ ] Host test 37: consent is the operator's, given by deploying the service with the package
      in its collection. The service connects to no server but those such packages declare. A
      pane with a connected tool says where a visitor's questions are sent, with the address. A
      visitor is asked nothing. At start-up the log lists each declared server and its address.
- [ ] A package that declares a local server is activated with that server not started, and
      the pane says so.
- [ ] Host test 35: a package with `skills/` and `references/` is activated with both
      ignored, its prompt complete and any remote tool working.
- [ ] A tool result reaches the model only as a tool result. Tool calls and results are
      visible in the pane.
- [ ] A turn stops in a pane with a message at that pane's ninth tool call. A tool call with no
      answer in 120 seconds is reported to the model as failed. A model request with no answer
      in 180 seconds fails in its own pane while the other panes complete. A turn stops at 240
      seconds in the panes still working, and the panes that finished keep their answers.
- [ ] A declared server of type `http` and one of type `sse` can each be connected.
- [ ] (live) In a pane with `example-islam` on the host's model, a question asking for a
      ruling or a verse leads to a call to `answer_islamic_question`, and the answer is built
      on what came back.

Disclosure

- [ ] Before activation the visitor is shown the name, description, steward, kind of claim,
      version, source, declared tools and declared models. While a value system is active its
      pane shows the name, steward, kind of claim, source, the model in use, whether the
      prompt is injected and whether the core is reinjected. A plain pane says that nothing is
      installed.

The window

- [ ] The page opens with the plain pane and the three example packages named by the owner,
      each in mode A.
- [ ] One typed message is sent to every pane. A failure in one pane is shown there and the
      other panes complete.
- [ ] A visitor can add and remove panes, from one to five. Once a conversation has started,
      a change to the panes starts a new conversation in every pane.
- [ ] On a narrow screen every pane can be reached and one message still goes to all.

Findings

- [ ] The review answers each of the five items of part 9, or reports it as not verified with
      the reason, and gives the date for each one that was run.
- [ ] Every finding about the standard or the examples has been sent to the architect.

Tests

- [ ] The project's tests pass with the network blocked and no key set.

## Constraints

Decided by the owner on 2026-11-20, copied from the issue. These are fixed.

- The model is Inkling 2 Small.
- The window is side by side, one pane per value system.
- The value systems shown are Islam (with Ansari as its tool), Roman Catholic and principled
  pluralism, each an example package from #1.
- Prompt fade is handled by (a) a declared fine-tuned model or (b) reinjecting the core of the
  prompt about every 5,000 tokens. The owner has a Tinker checkpoint for the Islam package;
  details are in the first comment.
- The chatbot keeps a live link to the collection of value systems in this repository (#3): it
  loads them from that directory and does not keep copies of its own.

Decided by the owner on 2026-11-21, copied from the issue. Also fixed.

- The chatbot runs on the internet. Anyone can open it in a browser and experiment with it,
  with no local installation or operation required. Hosting and public deployment are in
  scope.

Decided by the owner on 2026-12-16, relayed by the architect. Also fixed.

- The prompt-fade demonstration is not in the first version. What stays is the side-by-side
  page: a visitor types a question and compares the plain model with each value system. The
  host still does what the standard requires of a Level 2 host, the reminder included, tested
  against the standard's fixtures and not shown to visitors.
- The service runs on Railway, as one instance that stays up.
- The limits are $0.50 a day for one visitor and $5.00 a day for all visitors. The service's
  account with the provider is paid for in advance.
- No web search. The host gives the model no tools of its own.
- The fine-tuned model of the Islam example may be used, as a pane of its own.
- No filtering beyond the limits, the notices and the off switch.
- Ansari is called up to 500 times a day, confirmed with the Ansari project before the address
  is announced.
- Nothing a visitor types is stored. No visitor is asked for consent.

From the issue's statement of what the chatbot should do. Also fixed, except as the owner's
decision of 2026-12-16 defers it.

- Load a values package exactly as the standard in `spec/` defines it, with no private
  extensions. If the implementation needs something the standard lacks, that is a finding for
  the standard.
- Inject the standard's system prompt, call the package's declared tools, and apply its
  persistence policy.
- Use a declared fine-tuned model when the package has one for the running base model.
- Make prompt fade visible: the panes should be able to show base model, prompt only, prompt
  with reinjection, and fine-tuned model on the same long conversation. Deferred to the
  follow-up, issue #6 (part 12).

From the architect's notes on the issue (2026-11-21, with the owner's correction on consent the
same day). Also fixed, except as the owner's decision of 2026-12-16 defers it.

- The standard is read from `main`. Its files are not copied into `reference/`.
- This project builds the loader and everything a host does at run time. The Claude Code
  prompt adapter is not part of it. That is issue #5.
- It tests a value-system prompt on top of the fine-tuned checkpoint, and the wrapper wording
  on a real model. Deferred to the follow-up, issue #6 (part 12).
- Ansari is reached through its hosted MCP server, as `example-islam` declares it.
- Consent to a package's tool server is the operator's, given once by deploying the service
  with that package. A visitor is asked nothing. The pane says in one plain line where
  questions are sent.
- The public service, running at a public address and deployed on the owner's say-so, is a
  required deliverable.
- Running it on one's own machine can remain possible. It is no longer the way people are
  expected to use it.
- This project does not build a second catalogue. It lists what a visitor needs in order to
  pick panes, and links to the collection's browser (issue #3) for the rest.

Out of scope, from the issue:

- Changes to the standard itself.

Further constraints:

- The repository is public. Nothing in `reference/`, the Codev artifacts or the pull request
  says where a credential is kept or names an account.
- Out of scope: everything in part 12; the collection's browser, its submission check and its
  marketplace file (issue #3); the Claude Code prompt adapter (issue #5); Level 3 of the
  standard; local MCP servers; accounts and sign-in; storing conversations; taking a package
  or a key from a visitor; a tool of the host's own such as web search; training or publishing
  a model; and translations of the normative texts or of the page.

## Assumptions

- The specification text on `main` is what the host is built to. It was read for this spec on
  2026-12-16. Any later change to a run-time rule goes to the architect.
- Railway deploys from the repository when `main` changes and lets a response stay open for at
  least 240 seconds. Neither was on the pages read on 2026-11-21. The plan confirms both
  before building on them, and if either fails it goes to the architect.
- The provider's terms allow a public service of this kind on the owner's account, and the
  endpoint stays available to it. Both are the owner's to confirm. The provider may throttle
  or suspend access without notice, and the service then shows each pane's failure plainly.
- The provider's published prices are what the service is charged, and the token counts it
  reports are what it charges for.
- The declared checkpoint stays loadable with the service's key.
- The Ansari server stays available without a key.
- The estimate of one token for every four characters is close enough for English text that
  reminders fall near every 5,000 tokens. The interval is approximate by the owner's own
  wording.
- A network address is a good enough stand-in for a visitor to apply a daily allowance. It is
  not exact: people behind one address share an allowance, and one person can come from
  several.
- The service gets light use. One small instance is enough, and what happens beyond that is
  that visitors are told it is busy or full.

## Solution Approaches

### The form of the service

The owner fixed the window as side by side and the chatbot as something anyone can open on
the internet. What remained open was what kind of thing serves it.

### Approach 1: A small web service that holds the key (adopted)

One server process holds the key, the conversations in progress, the tool connections and the
limits, and serves one page with the panes. The server is written in Python and the page
needs no build step. It runs as one instance on a hosting platform.

- For: the key never leaves the server. Python is what the standard's checker is written in, so
  the host uses the checker's reading and validity rules directly, and one toolchain serves the
  repository. The same program runs on a person's own machine. Limits and privacy are enforced
  in one place.
- Against: a server to keep up and pay for, and a restart ends the conversations in progress.
- Risk: low.

### Approach 2: A page with no server, where each visitor brings a key

A static page calls the model from the browser with a key the visitor pastes in.

- For: nothing to host but files, and no bill for the operator.
- Against: a visitor has no key, which is the whole of the owner's objection to the first
  draft. The standard's rules would have to be written a second time in the browser's
  language. A browser cannot call most tool servers directly.
- Risk: it does not meet the requirement.

### Approach 3: A ready-made hosted demo kit

Platforms for machine-learning demos give a chat page for very little code.

- For: the least work for a first screen, and an audience that already looks there.
- Against: these kits own the layout and the conversation. Several conversations fed from one
  box, a disclosure header on each pane and spending limits mean working against the kit.
  Limits on spending would still have to be built.
- Risk: medium.

### Approach 4: Functions that start on each request, with no instance that stays up

- For: costs nothing while nobody is visiting.
- Against: conversations and open tool connections would have to live somewhere outside the
  process, which means a store, which is the thing part 10 says the service does not have.
  Long open responses and cold starts fit this model poorly.
- Risk: medium. More moving parts for a saving of a few dollars a month.

### Where it runs

Read from each platform's own pages on 2026-11-21. Costs are for one small instance that
stays up. The owner chose Railway on 2026-12-16.

| Platform | Cost a month | Notes |
|---|---|---|
| Railway (chosen) | $5 plan, including $5 of use. An instance of half a processor and 512 MB to 1 GB comes to about $15 to $20 if it were busy all the time, and is charged by actual use, so less for a service that is mostly idle. | Has a usage limit the account holder sets. Keeps data across restarts on a volume. Deploying from GitHub on a push, and its limit on an open response, are to be confirmed (see Assumptions). |
| Fly.io | About $4 to $7 for the smallest shared instances. | Can stop an idle instance, which this service cannot use while conversations are in memory. No spending cap found. |
| Render | A free instance exists but sleeps after 15 minutes, takes about a minute to wake, and may be suspended for making many calls to outside services, which is what this service does. The price of the smallest paid instance could not be read. | Deploys on a push to a linked branch. |
| Hugging Face Spaces | $9 for the account that a container-based Space needs, on free hardware that sleeps after 48 hours idle, or about $31 with hardware that stays up. | Where many people look for demonstrations of models. Deploys from its own repository, not from GitHub. |
| Google Cloud Run | Prices could not be read. | Responses may stay open up to 60 minutes. Scales to nothing when idle, which has the same difficulty as approach 4. |

### Decisions inside that approach

Each of these was open. The first alternative listed is the one adopted in Desired State.

**Where the reading and validity rules come from.**

- Adopted: the host uses the standard's checker as a library for reading a file, deciding
  validity and rendering the texts, and writes itself only what happens at run time. A host
  at install and a collection's check then give the same verdict by construction, which is
  the reason the standard has one definition of validity.
- Rejected: a second, independent loader inside `reference/`. It would double the code and let
  two readings drift.

**How a merged value system reaches the service.**

- Adopted: the service is deployed again whenever `main` changes, and reads the collection
  from the commit it was built from. The packages, the normative texts and the checker a
  visitor gets are then always from one commit, and nothing is fetched while the service
  runs.
- Rejected: the running service fetches `values/` from GitHub from time to time. The service
  would be running packages against a copy of the standard from a different commit, would need
  a cache and an answer for when GitHub does not respond, and would be executing whatever is at
  an address rather than what was built and tested. It would arrive only a few minutes sooner.

**Where a conversation lives.**

- Adopted: in the service's memory, for the length of the visit. Nothing is written anywhere,
  which is the simplest way to be able to say that nothing is stored.
- Rejected: in a database. It would let a conversation survive a restart and let the service
  run as several instances, and it would be a store of what people typed about their faith.
- Rejected: in the visitor's browser, sent back whole with each message. Every request would
  carry the whole conversation, and the service would have to treat its own past output as
  untrusted input each time.

**What the limits are counted in.**

- Adopted: money, worked out from the provider's reported token counts and its prices. It is
  the thing the operator cares about, and it treats an early question and a question late in a
  long conversation according to what each really costs.
- Rejected: a number of messages. A question late in a long conversation costs many times what
  the first question costs.
- Rejected: the host's own estimate of four characters to a token. The provider's counts are
  what the bill is made from, and they are free with every reply.

**How many value systems a pane holds.**

- Adopted: at most one. The standard requires a host to support one per conversation and
  allows more. The page compares value systems by putting them side by side, not together.
- Rejected: several in one pane, with the preamble. It is a second way of using the page that
  the comparison does not need. It waits for issue #6 with host tests 36 and 40.

**How the fine-tuned model is offered.**

- Adopted: as a pane of its own, without the prompt (mode C), which is what `example-islam`
  declares with `prompt: omit`. It is not among the panes a visitor sees first, so it runs only
  when the visitor adds it.
- Rejected: offering mode B as well, with a choice of with or without the prompt. No package in
  the collection declares a model that may run with the prompt, and the standard requires
  neither mode. It waits for issue #6 with host test 32.

**What a visitor may bring.**

- Adopted: nothing but questions. Packages come from the collection, which is reviewed
  before anything is merged.
- Rejected: letting a visitor paste a `VALUES.md` of their own to try. It would put any text
  anyone likes behind the project's public address and the operator's key.

**How tokens are counted for reinjection.**

- Adopted: one token for every four characters, the standard's rule for a host with no
  tokenizer. It is the same on every run and can be tested with no model.
- Rejected: the provider's reported token counts. They are exact, but they arrive only after
  a call and include overhead the provider adds. The same holds for the context window, where
  the host has to know whether a request fits before it sends it.
- Rejected: loading the model's tokenizer. It adds a dependency and a download for an
  interval the owner describes as approximate.

**Which level of the standard the host claims.**

- Adopted: Level 2. It is what the issue asks for (the prompt, the declared tools, the
  persistence policy), it is the level the standard's worked example and host test 35 assume,
  and it is what a plain chat loop can do.
- Rejected: Level 3. On a public service it would mean letting the model read files from a
  package on demand, for every visitor.

## Open Questions

**Critical** (blocks progress)

None. The standard's files are on this branch since the merge of 2026-12-16.

**Important** (affects design)

None for the owner, who settled the hosting questions on 2026-12-16 (see Constraints). Two
facts about Railway are to be confirmed at the start of the plan: that it deploys when `main`
changes, and that it keeps a response open for 240 seconds (see Assumptions).

**Nice-to-know** (optimization)

- A name of the project's own for the service, and whether the collection's browser and the
  chatbot should share one. Neither blocks anything here.

## Test Scenarios

Without a network, against a stand-in model and a stand-in tool server:

The host

1. **Fixtures.** Every valid fixture gives the expected wrapper as the system prompt and the
   expected reminder. Every invalid fixture is refused. The unsupported-version fixture is
   reported as one the host cannot judge.
2. **The collection.** The four example packages are listed. A folder added to the directory
   appears at the next listing. A broken package beside valid ones is refused and the others
   still load.
3. **Plain pane.** No system prompt, no tools, no reminder.
4. **Reminder timing.** Messages totalling just under the interval attach no reminder. The
   next user message after the interval is passed carries one, as its first content block.
   The count then starts again. The system prompt, tool definitions and the reminder itself
   are not counted.
5. **One large tool result.** A result many times the interval produces one reminder, at the
   next user message.
6. **Custom interval and section.** A package with its own `every-tokens` and `section` is
   reinjected at that interval with that section.
7. **A body that is its own core.** For `example-principled-pluralism` the reminder carries
   the whole body.
8. **Model matching.** An entry whose `base` equals the host's model is offered as a pane.
   With the host's model set to any other name, including the same model at another context
   length, it is not, and the package runs in mode A.
9. **Mode C.** With `prompt: omit`, and with `prompt: optional`, nothing from the package is
   sent, the tools are still offered, and the pane carries the disclosure, names the model and
   says that the prompt is not injected.
10. **Not offered.** An entry whose `prompt` is `required` or absent is not offered. No
    declared model is offered when the operator has switched them off.
11. **Model fails to load.** The stand-in answers "not found" for the declared model. The pane
    names it and continues as that package in mode A with the wrapper and reinjection.
12. **Where questions go.** A pane whose package has a connected tool shows one line with the
    server's name and address. A pane with no tool shows none. No visitor is asked anything
    before a tool is called.
13. **Local server.** Not started, and shown as such.
14. **Server unreachable.** Shown as not connected, and the conversation continues. The same
    for a server that does not answer within 30 seconds of being connected to. The same
    for a server that redirects to another address, and for one whose address is the
    service's own machine or a private network.
15. **Tool round trip.** The model's call reaches the stand-in server, the result returns as a
    tool result, and both are shown in the pane, for a server of each type. A pane's turn stops
    with a message at its ninth tool call. A call that does not answer in time is reported to
    the model as failed.
16. **Level 3 package on this host.** A package with `skills/` and `references/` activates,
    neither is offered, and its prompt is complete.
17. **Context window.** A request that would not fit, by the host's count and with room for a
    reply, is not sent, and the pane stops with a message. Nothing earlier is dropped. A
    refusal from the stand-in as too long is shown and the pane stops.
18. **One pane fails.** The stand-in fails for one pane, and in another run does not answer in
    time. That pane shows the error and the others finish. A turn that reaches its 240 seconds
    stops in the panes still working, and the finished panes keep their answers.
19. **Markup.** A package body, a model reply and a tool result that contain markup are shown
    as text.
20. **Reasoning.** A reply's reasoning is in no later request.
21. **Changing the panes.** After the first message, adding, removing or changing a pane
    starts a new conversation in every pane.

The service

22. **A visitor's limit.** With the stand-in reporting token counts, a visitor's total reaches
    the limit. Their next turn is refused with the message, and another visitor's is not. When
    the limit is reached by the first request of a turn that calls a tool, the request that
    would follow the tool call is not made, and the pane says why.
23. **The service's limit.** The total for all visitors reaches the limit. Every visitor's next
    turn is refused with the message.
24. **Cost.** For given reported counts of input, cached input and output, the cost recorded is
    what the prices give, with the cached part of the input charged once, at its own price. A
    request that fails with no usage reported leaves its reserved amount in both totals. A
    request whose reservation would pass a limit is not sent.
25. **Totals survive.** After a restart both totals are what they were, and a visitor's
    address has the same stored form as before the restart.
26. **A new day.** At midnight UTC both totals start again, the stored form of the same
    address is different, and a visitor refused yesterday can start a turn.
27. **Limits on use.** An over-long message, a second turn at once, a turn that would take a
    17th model request and a 501st tool call in a day are each refused with their own message.
    A 51st conversation, and one visitor's fifth, is refused with the message that the service
    is full.
28. **At once.** Many turns are started at the same moment. No more than 16 model requests are
    in progress at any time. A turn that cannot have a place for every pane is refused as busy,
    and no pane of it starts. The totals afterwards are the sum of what was spent.
29. **Off switch.** With live chat off, no turn starts and the page says so.
30. **Nothing stored.** After a conversation with distinctive text in the question, the reply
    and a tool result, that text is in no file or log the service wrote.
31. **Idle.** A conversation idle for 30 minutes is gone, and its visitor is told so on their
    next message.
32. **Logs.** A turn's log line has the fields of part 10 and no network address that can be
    read back.
33. **Another site.** A request to send a message that does not come from the service's own
    page is refused.
34. **Another visitor.** A request for one visitor's conversation with another's identity is
    refused.
35. **No key.** The program refuses to start and says what is missing. No response or log
    contains the key.
36. **What a visitor cannot send.** There is no request that accepts a package, a key, a model
    name or a tool address from a visitor.

With the real provider and tool (live):

37. **The endpoint.** Inkling 2 Small answers with a system prompt, and calls a tool.
38. **Ansari.** The Islam pane calls `answer_islamic_question` for a ruling and reports what
    came back.
39. **The checkpoint.** The `example-islam` fine-tuned pane loads its model from `base` and
    `adapter` and answers.

On the public service (service):

40. **The public address.** From a browser with nothing installed and no key: the page opens
    over HTTPS, a question is answered in the plain pane and the three example panes, and the
    Islam pane says its questions go to Ansari.
41. **A merge reaches the service.** A change merged to `main` is deployed with nobody doing
    anything, and the page shows the new commit.
42. **A limit on the real service.** With a visitor's limit set very low for the test, the
    limit is reached and the message is shown.

Non-functional:

43. **No copies.** `reference/` contains no package, schema or normative text.
44. **A narrow screen.** On a phone-sized screen every pane can be reached and one message
    goes to all.

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| The service is driven hard by a program or a crowd and runs up a bill. | Medium | High | Two daily limits in money, with the most a request could cost counted before it is sent, limits on use, and an off switch. The most the model can cost at the defaults is about $150 a month. The account is paid for in advance with fixed credit, so there is a ceiling even if the service's own limit fails. |
| The limit on one visitor is got round by changing network address. | High | Low | The limit on all visitors does not depend on telling visitors apart, and it is the one that bounds the bill. |
| The public address shows a model saying something offensive or wrong about a faith, under the project's name. | Medium | High | Notices on the page that this is an experiment, not advice and not endorsed. Example bodies are kept to high-consensus basics by the standard's own project. The off switch. The owner chose no filter on 2026-12-16. |
| The service is used to send a flood of questions to Ansari. | Low | Medium | A daily cap on calls to any one tool server and the limits on use. The owner confirms the arrangement with the Ansari project before the address is announced. |
| The provider throttles or suspends the endpoint, or stops serving this model on it. | Medium | High | Each pane shows its failure plainly. The model name is a setting. The owner confirms that the account may be used this way. |
| The service is filled with idle conversations until it runs out of memory. | Medium | Medium | A cap on conversations held at once and for one visitor, and conversations dropped after 30 minutes idle. |
| Something a visitor typed is kept after all. | Low | High | Conversations are held in memory only. A test puts distinctive text through a conversation and looks for it in everything the service wrote. The page says plainly that the provider and a tool's operator do receive it, and that the platform keeps its own request logs. |
| The key leaks into a log or the page. | Low | High | The key stays in the server process. A test checks that no log or response contains it. |
| A deployment ends conversations in progress. | High | Low | The visitor is told the service was updated. Nothing is lost that was meant to be kept. |
| A package merged into `values/` declares a tool server or model that is costly or hostile, and the service runs it for every visitor. | Low | High | Merging it is the operator's consent, so the collection's acceptance policy (issue #3) is where it is decided. On the service's side: no private addresses, no redirects, a daily cap for each server, declared models switchable off, and the limits on spending. |
| A tool result or a package body tries to instruct the model or the page. | Medium | Medium | Tool results go only where tool results go. Everything from a package, model or tool is displayed as text, and the page runs nothing it did not ship with. |
| The first version does not show prompt fade, the problem the standard is built around. | High | Medium | The host reinjects as the standard requires, and that is tested against the fixtures. The demonstration and the findings that need it are listed for issue #6 (part 12). |
| The Roman Catholic pane can do little, because its package relies on web search and this host has none. | Medium | Medium | The owner chose no web search on 2026-12-16. The package tells the model to say it cannot search and keep to the basics. |
| Railway does not deploy on a push, or cuts a response off before a turn ends. | Low | Medium | The plan confirms both first. The service asks nothing particular to Railway, so another platform from the comparison can take its place. |
| The declared checkpoint cannot be loaded by anyone but its trainer. | Low | Medium | Not something this project can test with the access it has. Reported as not verified. On the service it does not matter, since the service's key can load it. |
| The estimate of four characters to a token is far off for this model. | Low | Low | The provider reports its counts with every reply, so the review can say how far off it was. Spending does not depend on it. |

## References

- Issue #2 (this work), with the checkpoint details in its first comment, the architect's
  starting notes in its second, the owner's decision on hosting in its third, and the
  architect's review notes in its fourth and fifth. The owner's decision of 2026-12-16 was
  relayed by the architect. Issue #1 (the standard), issue #3 (the collection and its browser)
  issue #5 (the Claude Code prompt adapter) and issue #6 (the prompt-fade demonstration and what
  else waits for it).
- The standard's approved spec: `codev/specs/1-values-md-standard-v0-1-the-va.md`. Parts 3 to
  11, and host tests 31 to 40.
- The standard's files on `main`: `spec/specification.md` (parts 4 to 7, 10, 14 and 15),
  `spec/schema/`, `spec/prompts/`, `spec/fixtures/`, `spec/checker/`, and the example packages
  in `values/`.
- Tinker, OpenAI-compatible inference: https://tinker-docs.thinkingmachines.ai/inference/openai/overview/
  and https://tinker-docs.thinkingmachines.ai/inference/openai/chat-completions/ (read on
  2026-11-20; the endpoint called on 2026-11-21).
- Tinker models and pricing: https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/
  and https://thinkingmachines.ai/tinker/pricing/ (dated 2026-10-19, read on 2026-11-21).
  Terms: https://thinkingmachines.ai/legal/terms/ (updated 2026-01-10, read on 2026-11-21).
- Tinker checkpoints: https://tinker-docs.thinkingmachines.ai/tinker/howto/checkpoints/ (read
  on 2026-11-20).
- Ansari MCP server: https://github.com/ansari-project/ansari-mcp, hosted at
  `https://mcp.ansari.chat/mcp` (called on 2026-11-21 UTC).
- Model Context Protocol: https://modelcontextprotocol.io/
- Hosting, each read on 2026-11-21: https://railway.com/pricing and
  https://docs.railway.com/reference/pricing/plans; https://docs.fly.io/about/pricing;
  https://render.com/docs/free; https://huggingface.co/pricing and
  https://huggingface.co/docs/hub/spaces-overview;
  https://docs.cloud.google.com/run/docs/configuring/request-timeout.
