# Operating the reference host

This guide is for the operator: whoever runs the service, holds the provider's key and pays for
what the model costs. For the public service, that is the values.md project.

The service is one container, built by [`Dockerfile`](Dockerfile), and exactly one instance of
it. Conversations are held in that instance's memory and nowhere else, so a second instance
would not share them.

## Deploying on Railway

Create a service from the GitHub repository, and set:

| Where | What |
|---|---|
| Source | This repository, branch `main`. Railway deploys each commit pushed to it. |
| Root directory | `/`. The container is built from the repository's root, because the host reads `spec/` and `values/` beside `reference/`. |
| Variable | `RAILWAY_DOCKERFILE_PATH=reference/Dockerfile` |
| Watch paths | `/reference/**`, `/spec/**` and `/values/**`, one to a line, so that a change to anything else deploys nothing. |
| Replicas | One. |
| Volume | One volume, mounted at `/data`, which is the container's data directory. It keeps the day's totals across deployments. |
| Variable | `TINKER_API_KEY`, the provider's key. Seal it, so that its value is never shown again. |
| Variable | `OPERATOR=the values.md project`, the name the page gives for who runs the service. |
| Variable | `CLIENT_ADDRESS_HEADER=X-Real-IP`, the header Railway's proxy gives the visitor's address in. |
| Variable | `BROWSER_URL`, the address of the collection's site, once it is published. Until then leave it unset. |
| Networking | Generate a domain, with its port set to `8000`, the port the service listens on (`PORT`). |

Leave `RAILWAY_RUN_UID` unset. Railway mounts the volume owned by root. The container starts
as root only to make the data directory its own ([`start.sh`](start.sh)), then runs the
service as the user `values`, which has no other privileges.

Railway gives each deployment the commit it was built from, in `RAILWAY_GIT_COMMIT_SHA`. The
page shows that commit, as a link, and each package's source at it.

**What a deployment does.** A service with a volume is not run twice at once, so a deployment
stops the instance before the new one starts, and the service is away for a short time.
Railway sends the old instance a stop signal, and unless
`RAILWAY_DEPLOYMENT_DRAINING_SECONDS` gives it longer, ends it at once. A turn in progress is
cut off, and what its requests reserved stays in the day's totals. Every conversation ends,
and a visitor's next message is told that the service was updated.

**What it needs.** The instance has 1 GB of memory. The container uses about 62 MiB at rest
and about 69 MiB after one question in the four first panes. At its fullest, 50 conversations
of five panes each at its 65,536-token window hold about 65 MB of text.

## Settings

Each setting is an environment variable. A value the host cannot use stops it at start, with
a message that names the setting. Amounts of money are in US dollars, and prices are per
million tokens.

| Variable | Default | What it is |
|---|---|---|
| `TINKER_API_KEY` | unset | The provider's key. The host does not start without it. |
| `OPERATOR` | unset | Who runs the service, as the page names them. Required while live chat is on. |
| `LIVE_CHAT` | `on` | `off` is the off switch (below). |
| `COLLECTION` | the repository's `values/` | The directory the value systems are read from. |
| `MODEL` | `thinkingmachines/Inkling-2-Small` | The service's own model. |
| `DECLARED_MODELS` | `on` | Whether a package's fine-tuned model may be offered as a pane of its own. |
| `CONTEXT_WINDOW` | `65536` | A pane's window, in tokens. A declared model's own window, when smaller, is used instead. |
| `REPLY_LIMIT` | `8192` | The most a reply may be, in tokens, reasoning included. |
| `MODEL_DEADLINE` | `180` | Seconds a model request has before it fails. |
| `TURN_DEADLINE` | `240` | Seconds a turn has in all, in every pane, its tools' connecting included. |
| `TOOL_CONNECT_DEADLINE` | `30` | Seconds a tool server has to connect and list its tools. |
| `TOOL_CALL_DEADLINE` | `120` | Seconds a tool call has before it fails. |
| `TOOL_CALLS_PER_TURN` | `8` | Tool calls a pane may make in one turn. |
| `TOOL_CALLS_PER_DAY` | `500` | Calls a day the service makes to any one tool server. |
| `VISITOR_DAILY_LIMIT` | `0.50` | What one visitor may spend in a day. |
| `SERVICE_DAILY_LIMIT` | `5.00` | What all visitors together may spend in a day. |
| `INPUT_PRICE` | `0.30` | The provider's price for input. |
| `CACHED_INPUT_PRICE` | `0.03` | The provider's price for input it has cached. |
| `OUTPUT_PRICE` | `1.00` | The provider's price for output. |
| `MESSAGE_LIMIT` | `4000` | The most characters a message may have. |
| `CONVERSATIONS` | `50` | Conversations the service holds at once. |
| `CONVERSATIONS_PER_VISITOR` | `4` | Conversations one visitor may hold at once. |
| `MODEL_REQUESTS` | `16` | Model requests in progress at once. A turn holds one place for each of its panes. |
| `IDLE_MINUTES` | `30` | Minutes without activity after which a conversation is let go. |
| `DATA_DIRECTORY` | the repository's `reference/data/`; `/data` in the container | Where the day's totals are kept. It must exist. |
| `HOST` | `127.0.0.1`; `0.0.0.0` in the container | The address the service listens on. |
| `PORT` | `8000` | The port the service listens on. |
| `REPOSITORY_URL` | `https://github.com/faithfamilytechnologynetwork/values.md` | The repository, for the links to the commit and to each package's source. |
| `BROWSER_URL` | unset | The collection's site. When set, each package links to its page there. |
| `CLIENT_ADDRESS_HEADER` | unset | The request header that holds the visitor's address. Unset, the address is the connection's own. |
| `RAILWAY_GIT_COMMIT_SHA` | unset | The commit being served, which Railway sets. Unset, the page names no commit. |

## Paying for it

**The model.** Pay for the provider's account in advance with a fixed amount of credit, and
if the account can top itself up, switch that off. The credit is then a ceiling on what the
model can cost, even if the service's own limits fail. This project found no spending cap
offered by the provider. At the defaults the service stops itself at $5.00 a day, so at most about $150 a
month.

**The hosting.** Railway's usage limits can set a hard limit for the workspace, past which
Railway takes the service offline.

## The limits

The two daily limits are counted in money, worked out from the token counts the provider
reports and the prices above. A day is a calendar day in UTC. Before each model request, the
most it could cost is reserved against both totals: its size by the host's count at the input
price, and `REPLY_LIMIT` at the output price. A request that would take either total past its
limit is not sent. When the provider reports what the request used, its cost replaces the
reservation, with cached input at its own price. When the provider reports nothing, because
the request failed or was cut off, the reservation stays.

**A total can pass its limit by a little.** The host counts four characters to a token, and
the provider's count can be higher, so a request can cost more than was reserved for it.
Measured with the provider on 17 December 2026, the provider's count against the host's was
0.96 for English, 1.35 for plain Arabic and 2.39 for vocalised Qur'anic Arabic, the most seen,
and each request carries about 15 tokens of the provider's own. A total passes its limit only
by the excess of the requests already in flight when the last one that fitted was reserved:
at most five for one visitor, and 16 for the service. With vocalised Arabic filling a pane's
window, that is at most about $0.12 past a visitor's $0.50 and $0.38 past the service's
$5.00, and for plain Arabic about $0.03 and $0.10. Cached input costs a tenth of that. These
figures assume the provider accepts a request of more than 65,536 tokens, which was not
checked. The credit paid in advance is the hard ceiling.

**A visitor is a network address.** People who share an address share an allowance, and the
page says so when it is reached. One person can come from several addresses, so the limit on
all visitors, which does not depend on telling them apart, is the one that bounds the bill.
Whether Railway's proxy replaces an `X-Real-IP` header a client sends with its own is not
stated in its documentation, and is to be observed once the service is deployed. If it does
not, a client can claim any address, and the limit on one visitor does not hold.

**Tool servers.** Setting up panes connects nothing. A pane's tool servers are connected in
its first turn, once the limits have admitted it, so a refused message connects none, and a
visitor has one turn in progress at a time. A turn whose visitor leaves while its servers are
connecting ends only when they are closed, and for the rest of that conversation those panes
say that the connection was closed and go on without their tool servers; a new conversation
connects them again. A patient visitor can still open connections one
after another without a model request, by leaving each first turn while it connects. This is
a known limit, and the off switch is the remedy. Calls, as distinct from connections, are
limited to `TOOL_CALLS_PER_DAY` for each server.

A tool server is connected only at a public address that is not this machine's own, and an
address is the machine's own when a socket can be bound to it. On a machine set to let a
socket bind any address (on Linux, `net.ipv4.ip_nonlocal_bind` or `net.ipv6.ip_nonlocal_bind`
set to 1), every address counts as its own, so every tool server is shown as not connected,
with its address named as one of this machine's.

**Other limits.** A request's body may be at most 64 KiB, which is not a setting. At the
default `MESSAGE_LIMIT` a message always fits. A `MESSAGE_LIMIT` above about 5,400 characters
could let a long message be refused as too large before its length is checked. The list of
what can be put in a pane is read from the collection on every request for it, and so is
the collection when a conversation is set up or replaced. The service does not limit how often
either is asked. Each costs the instance some processor time, not money or connections, and
the off switch is the remedy.

## The log

The service writes JSON lines to standard output, which Railway shows as the deployment's
logs. Nothing a visitor typed, nothing a model or a tool answered, no network address and no
key is written. The web server's own access log is off. Railway keeps its own logs of the
requests made to the service, which the service does not control, and the page says so.

At start, before anything is served, there is one line for each package that can be
activated, with `"event": "package"`. It names each tool server the package declares, with
its address, and each model it declares.

After each turn, there is one line with `"event": "turn"`:

- `time`, when the turn began, and `duration`, in seconds;
- `visitor`, the visitor's stored form for that day: a digest of the address with the day's
  key, which is different every day and does not give the address to anyone without that key;
- `charged`, what the turn added to the day's totals;
- for each pane, `kind` and `package`; `fell_back`, true when a declared model failed to load;
  `outcome`, a word for how it ended; `answered`, the model requests the provider answered;
  `input`, `cached_input` and `output`, the provider's token counts for those requests;
  `counted_input`, the host's own estimate of the same input in tokens, at four characters to
  a token, which is not a count; `cost`, what those requests cost; `tool_calls`; and `fault`,
  the type and place of a fault in the host that stopped the pane.

A day's spending is the sum of `charged` over the day's turn lines. A turn's `charged` can be
more than the sum of its panes' `cost`, because a request that reported nothing keeps its
reservation. The gap between the host's count and the provider's is `input` against
`counted_input`.

## The data directory

The data directory holds one SQLite file, `ledger.sqlite3`: the day, its key, the service's
total, each visitor's total against the stored form of their address, and the calls made to
each tool server. Each change is one transaction, so a stop never leaves half of one. Building
a model request makes a few such transactions, which at this service's scale is no concern.

At the first minute after midnight UTC, everything kept for the day before is deleted, and
SQLite overwrites what it deletes (`secure_delete`), so no day's key or stored forms are left
in the file. SQLite's rollback journal is deleted after each transaction. What the volume's
storage keeps of a deleted file, below the file system, is beyond the host.

While a day lasts, anyone who can read this file can recover an address from its stored form,
by trying every address with the day's key. Let nobody but the operator reach the volume.

There is one row for each address that sent a message that day. A row is small, and the rows
go at midnight. How many rows one person can make depends on the address header, above.

## The off switch

Set `LIVE_CHAT=off` and deploy. The page then says that live chat is switched off, no
conversation is set up and no turn starts, so no model request is made and no tool server is
connected. `OPERATOR` may be left unset while live chat is off.

## Consent and announcing

The standard asks for the operator's or user's consent before a host first connects to a
package's tool server. On this service the operator gives it, once, by deploying the service
with the package in its collection. A visitor is asked nothing. A pane whose package has a
tool server says where questions in it may be sent, with the server's address. Merging into
`values/` a package that declares a server is therefore also the decision to let the service
use that server.

The start-up lines in the log are the list of servers and models the operator consents to by
deploying. Read them after each deployment that changes `values/`.

Before the public address is announced, the Ansari project is asked to confirm that it is
content for the service to call its server, up to 500 calls a day.
