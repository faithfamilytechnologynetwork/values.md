# Claude Code adapter

Claude Code does not read `VALUES.md`. Installing a values package as a Claude Code plugin gives
it the package's tools and skills, and nothing of the value system itself. This adapter supplies
the missing part through Claude Code's [hooks](https://code.claude.com/docs/en/hooks.md):

- **the wrapper**, with the package's body in it, when a session starts;
- **the reminder**, when the conversation has grown by the package's interval;
- **the preamble**, when you install two or more value systems.

The three texts are the standard's own, from [`spec/prompts/`](../spec/prompts/). The
[checker](../spec/checker/) reads the package, checks it and renders them. An invalid package is
refused, and nothing is cut short to make it fit.

**It does not make Claude Code a conforming host.** It departs from the standard in the ways
listed [below](#where-it-departs-from-the-standard), and Claude Code still lacks
[other things](#what-claude-code-still-does-not-do) the standard asks of a host.

## Where the text goes

**The wrapper is placed in the conversation, not in the system prompt.** Part 4 of the
[specification](../spec/specification.md) allows that to an adapter that cannot reach the system
prompt, if it tells the user. The adapter tells you on screen each time it places a wrapper.

In the sessions we ran, the wrapper reached the model in a system-role message that came after the
user's first message, behind Claude Code's own label, `SessionStart hook additional context: `.
Part 4 puts it before the first message. A reminder arrived the same way, right after the message
it went with, labelled `UserPromptSubmit hook additional context: `.

Two other routes were looked at:

- **A plugin's output style** does no better. With Claude Code 2.1.350, a forced output style also
  arrived in a system-role message after the first user message.
- **The launch flag `--append-system-prompt-file`** does reach the system prompt. The adapter does
  not use it, because every session would have to be started with the flag instead of with plain
  `claude`. There is also a gap: when a session started with the flag was resumed without it and
  then compacted, the text was gone.

## Installing

You need a checkout of this repository, [uv](https://docs.astral.sh/uv/), Python 3.11 or later,
and a POSIX shell.

1. From the root of the checkout, run `config` with the packages you want, in the order you want
   them active. Each is a package folder or a `VALUES.md` file.

   ```
   uv run --project claude-code-adapter python -m claude_code_adapter config values/example-islam > hooks.json
   ```

   It shows what each package is and who vouches for it, and writes the hook configuration to
   `hooks.json`. If it refuses a package, it says why, and `hooks.json` is left empty. The first
   run installs the adapter's environment, which uses the network.

2. To try it in one session, run `claude --settings hooks.json`.

3. To keep it, merge the `hooks` object into one of these files:
   - `~/.claude/settings.json`, for all your projects;
   - `.claude/settings.local.json` in a project, for you in that project. If you create this file
     by hand, add it to `.gitignore`.

**Do not put it in a project's shared `.claude/settings.json`.** That would turn the value system
on for everyone who opens the project, which part 8 of the standard rules out. The paths in it
would not work on their machines either.

For the package's tools and skills as well, install the package as a plugin. The adapter works
with or without that.

The configuration holds absolute paths. Run `config` again if you move the checkout or a package,
and after you update the checkout. An edit to a `VALUES.md` needs no new configuration: the next
reminder uses it, and the wrapper already in a conversation stays as it was placed.

**To remove it**, delete the entries from the settings file. The adapter itself writes no file.
`uv` keeps the adapter's environment in `claude-code-adapter/.venv`, and has a cache of its own.

If you set `UV_PROJECT_ENVIRONMENT`, the hooks look for the adapter in that environment, and fail
if it is not there.

## What you see

| When | On screen |
|---|---|
| A wrapper is placed | The value system, who vouches for it, the kind of claim, the package's path, and that it is in the conversation and not in the system prompt |
| A reminder or a preamble is placed | Nothing |
| A package is refused | That it was not placed, and why: at the session start and again at every message, until you fix or remove it. Your message still goes through |
| A reminder would be due and no wrapper can be found in the transcript | That no reminder was placed, and to start a new session |
| The adapter itself fails | Claude Code's own report of a failed hook |

A hook runs as you, on your machine. This one reads the package and the session's transcript,
which holds your conversation. It makes no network call and sends neither anywhere.

## Where it departs from the standard

The [compatibility note](../spec/compatibility.md#hooks) names five departures of any adapter
built on hooks. They apply to this one:

- **Once.** The wrapper should be in a conversation once. After a resume or a fork, the adapter
  looks in the transcript and places the wrapper only if it is not there. A fork made with
  `--fork-session` has no transcript file yet when the hook runs, so the adapter places the
  wrapper again and tells you so. Claude Code dropped the second copy when it was identical to the
  first. After an edit to `VALUES.md`, the fork held both the old wrapper and the new one.
- **Exactness.** Claude Code adds its label, and the hooks reference says that in a
  `<system-reminder>` tag inside the text, the `<` is replaced by `&lt;`.
- **A reminder can be lost.** If the hook reaches its timeout, 30 seconds here, its output "is
  discarded. The prompt still reaches Claude without that context."
- **Not only your messages.** Claude Code also runs the reminder's hook for a scheduled task, a
  background subagent reporting back, and a message from another session.
- **Order.** With several value systems, the preamble should come first and then the wrappers in
  order. Claude Code runs the hooks in parallel, and the texts arrived in the order the hooks
  finished. One session start gave the right order, and the next gave the reverse.

This adapter adds these:

- **Placement.** The wrapper comes after the first user message, as described
  [above](#where-the-text-goes).
- **The count is an estimate.** It is made from the text in the transcript, at four characters to
  a token, which the standard allows. Images count as nothing.
- **A reminder can come late.** On the first message of a `--fork-session` fork there is no
  transcript to count, so a reminder that was due then waits for the next message.
- **A reminder can be repeated.** If a reminder is not in the transcript by the next message, it is
  placed again. If a later Claude Code stopped recording reminders where the adapter looks, they
  would repeat at every message past the interval.
- **A preamble can be missing.** If the preamble is refused, for its size or because one of its
  packages was refused, the valid wrappers are still placed without it. The refusal is shown on
  screen.

## What Claude Code still does not do

With the adapter in place, Claude Code still does not:

- check a package against the standard when you install it as a plugin;
- show the steward and the kind of claim on its install screen;
- ask for your consent to a package's server in the standard's terms;
- use the models a package declares;
- tell the model about the files in `references/`;
- get a reminder after a tool result. Reminders come only with a user message.

## Limits

- **Size.** Claude Code caps each text from a hook at 10,000 characters and replaces a longer one
  with a preview. With 2.1.351 the cap counted UTF-16 code units, in which an emoji or a rare
  letter counts as two. The adapter counts the same way and refuses a text over the cap. A valid
  package goes over only if its body holds many such characters.
- **The transcript format is not documented.** The adapter relies on what Claude Code 2.1.350 and
  2.1.351 write. If a later version changes it, you may see the warning about a missing wrapper, a
  failed hook at every message, or repeated reminders.
- **Time.** Each hook took about 0.16 seconds on an Apple M5 Pro, and 0.33 seconds with a
  50-megabyte transcript. Every value system has one hook at each message, and they run in
  parallel.

## Tried in real sessions

Run on 2026-12-17 (UTC) with Claude Code 2.1.351 and Haiku 5.5 on macOS, using temporary copies of
packages. Where the texts reached the model was read from the requests Claude Code records in its
transcript.

| Check | Mode | Result |
|---|---|---|
| `example-islam` as a plugin, with the adapter | Interactive | The notice was on screen. Asked which value system was installed and who vouched for it, the model named `example-islam` and The values.md project. |
| Where the wrapper and the reminder reach the model | Interactive and print (`claude -p`) | The same in both: in system-role messages, as described [above](#where-the-text-goes). Nothing was in the system prompt. |
| Reminders, with an interval of 1,000 tokens (4,000 characters) | Interactive | None at 3,692 characters, one at 4,297, none at the next message. |
| The same | Print | One at 4,288 characters, none at the next message. |
| Resume, before and after a compaction | Interactive | Nothing placed again. One wrapper. |
| `/compact`, and an automatic compaction | Interactive | The wrapper was placed again after the summary. One wrapper. |
| `/clear` | Interactive | A new transcript, with the wrapper placed. One wrapper. |
| `/branch` | Interactive | Nothing placed again. One wrapper. |
| Fork with `--fork-session` | Interactive and print | The adapter placed the wrapper again, and Claude Code dropped the identical copy. One wrapper. |
| The same, after an edit to `VALUES.md` | Print | Two wrappers, the old and the new. |
| Two packages | Interactive | At startup: preamble, first wrapper, second wrapper. After `/clear`: second wrapper, first wrapper, preamble. |
| An invalid package | Interactive | The refusal was on screen at the start and at the message, naming the rule. The message was answered. |

**Not tried:** Linux and Windows sessions, the desktop app and the editor extensions, other models,
three or more value systems, a hook that times out, messages that do not come from the user, and
whether the reminder changes what the model does in a long conversation. The adapter's own tests
run on Linux on every pull request.

## Tests

```
uv run --project claude-code-adapter python -m claude_code_adapter test
```

They use the standard's [fixtures](../spec/fixtures/) and transcripts built for each test, with the
network blocked. No Claude Code session is started.
