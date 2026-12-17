# The reference host

A host for the [values.md standard](../spec/specification.md), run as a web page. One message
box sends the same question to up to five panes side by side. Each pane has a value system
installed, or none, so the answers can be compared.

The public address will be given here once the service is deployed.

## What it does

- The model is Inkling 2 Small, from Thinking Machines, through the OpenAI-compatible
  endpoint of its Tinker service.
- The page opens with four panes: the plain model with nothing installed, then
  `example-islam`, `example-roman-catholic` and `example-principled-pluralism`, each on the
  service's own model with the prompt and reinjection (mode A).
- A visitor can add and remove panes, from one to five. A pane can be the plain model, any
  valid package in [`values/`](../values/) in mode A, or a fine-tuned model that a package
  declares, run without the prompt (mode C) where the package allows that.
- Each pane shows what is installed, who vouches for it, which model is answering and where a
  visitor's questions are sent. Each can show exactly what its model was last sent.
- The collection is read from `values/` each time it is listed. The host keeps no copy of a
  package, and uses the standard's own checker, from `spec/checker`, to read and judge one.
- The service limits what one visitor and all visitors together can spend in a day, and keeps
  no conversation after the visit. [`OPERATING.md`](OPERATING.md) gives the limits.

## The level it claims

Level 2. It reads `VALUES.md`, injects the wrapper, reinjects the core as the package's
interval says, shows what is installed and who vouches for it, and connects the remote MCP
servers a package declares. Consent to those servers is the operator's, given by running the
host with the package in its collection.

It does not:

- offer `skills/` or `references/` to the model (Level 3);
- start a local MCP server, which its pane shows as not started;
- run a declared model with the prompt (mode B), or put more than one value system in a pane;
- give the model instructions or tools of its own, or filter what is typed or answered.

## Where the standard leaves a choice

The host takes the simplest reading that gives the same result every time, and a test holds
it. One that a host developer comparing behaviour will meet:

- **A declared model that fails to load after the conversation has begun** (H4). The standard
  says that the host continues on its own model with the wrapper and reinjection, and does
  not say how the conversation so far is counted. This host places the conversation again as
  a mode A pane would have placed it from the start, so the request is exactly what a mode A
  pane would send after the same messages, reminders included.

## Running it on your own machine

It needs [uv](https://docs.astral.sh/uv/) and a Tinker API key. From the root of the
repository:

```
TINKER_API_KEY=<your key> OPERATOR="<your name>" uv run --project reference python -m values_host serve
```

Then open <http://127.0.0.1:8000> in a browser that accepts a secure cookie from
`127.0.0.1`, as Chrome does. `OPERATOR` is who the page says runs the service. Without a key
the host does not start, and says what is missing. The day's totals are kept in
`reference/data/`. Every setting is listed in [`OPERATING.md`](OPERATING.md).

The tests need no key and no network:

```
uv run --directory reference pytest
```

The checks against the real provider and tool server cost a few cents, need the key, and run
with `-m live`.

## What is here

| Path | What it is |
|---|---|
| `values_host/` | The host: reading the collection, the panes, turns with the model, tools, the limits, the log and the web service. |
| `values_host/static/` | The page: one HTML file, one script and one stylesheet, with no build step. |
| `tests/` | The tests, with stand-ins for the model and for tool servers. |
| `Dockerfile`, `Dockerfile.dockerignore`, `start.sh` | The container the service runs in. |
| [`OPERATING.md`](OPERATING.md) | The operator's guide: deploying, the settings, the limits, the log and the off switch. |

The host is under the MIT licence, in the repository's [`LICENSE`](../LICENSE).
