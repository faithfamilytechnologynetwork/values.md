# Spec 2, review of the cut version (2026-12-16): responses

One round, two reviewers: Codex (REQUEST_CHANGES) and Claude (COMMENT). Gemini was not run;
its command-line tool is not signed in. Both reviewed commit `eeffdd4`. The fixes are in the
commit that follows it.

## Fixed

| Point | Raised by | What the spec now says |
|---|---|---|
| A request that fails without a usage report costs nothing in the totals. | Codex, Claude | Before each model request, the most it could cost is added to both totals, and a request that would pass a limit is not sent. When usage is reported, the amount is replaced by the reported cost. When none is reported, it stays. Neither total can pass its limit, so the overshoot figures are gone. |
| Cached input could be charged twice. | Codex | Cached input is part of the reported input. It is charged at the cached price and the rest at the input price. |
| A declared `context-window` larger than 65,536 breaks the cost bounds. | Codex | A pane's window is a setting, 65,536 by default. A declared model gets the smaller of that and its `context-window`. |
| The daily digest key is destroyed, yet the per-visitor totals survive a restart. | Codex, Claude | The day's key is kept with the day's totals and both are replaced at midnight UTC. The spec now says what that gives up while the day lasts. |
| Connecting to a tool server has no deadline. | Codex | Connecting and listing tools has 30 seconds. A server not ready by then, or whose connection drops, is shown as not connected. |
| The view of what was sent omits tool definitions and settings. | Codex | It shows the system prompt, the definitions of tools, the generation settings and every message. |
| Is the 16-request cap applied per turn or per pane? | Claude | Per turn. A turn holds one place for each pane and starts only if there is a place for every pane. Otherwise the visitor is told the service is busy. |
| 100 conversations may not fit the instance. | Claude | At most 50 conversations, on an instance with 1 GB of memory, with the arithmetic stated. |
| The operator never sees the addresses it consents to. | Claude | At start-up, before serving, the service logs each package's declared servers with their addresses, and its declared models. |
| Cost estimates assume about 1,000 output tokens from a reasoning model. | Claude | Estimates use 1,000 to 3,000 output tokens, reasoning included. A visitor's allowance is about thirty questions, not fifty. |
| Markdown or plain text? | Claude | Plain text with line breaks kept. Nothing is rendered as markdown. |
| The Railway facts are only assumptions. | Claude | Named under Open Questions as two facts to confirm at the start of the plan. |
| Too many limiters. | Claude | The 20-turns-in-10-minutes rule is cut. One turn at a time and the money limits bound a visitor. The per-visitor conversation cap stays, so one address cannot take every conversation. |

## Not changed

| Point | Raised by | Why |
|---|---|---|
| Drop the second-account finding. | Codex | It costs nothing. The standard's own spec relies on that report, and the review says "not verified" if it cannot be run. |
| Lower the reply limit from 8,192 to 2,048 tokens. | Claude | Reasoning counts toward the limit, and too low a cap cuts answers off. Finding 5 reports real output sizes and times, and the limit is a setting. |
| The fine-tuned pane is where the live risk is. | Claude | Noted. It is the owner's decision, and it falls back to mode A if the model fails to load. |
