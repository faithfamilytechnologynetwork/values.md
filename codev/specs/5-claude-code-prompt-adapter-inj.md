# Specification: Claude Code prompt adapter — a package's prompt and reminder through hooks

<!--
SPEC vs PLAN BOUNDARY:
This spec defines WHAT and WHY. The plan defines HOW and WHEN.
Keep implementation phases, file paths, code, and "first we will… then we will…"
out of the spec — those belong in codev/plans/<id>-*.md.
-->

Issue: #5. Protocol: SPIR. It depends on the standard (issue #1), which is merged.

"The standard" means `spec/specification.md`, version 0.1. "Part N" means its part N, "V1" to
"V10" its validity rules, and "H1" to "H11" its host requirements (part 15). "The
compatibility note" is `spec/compatibility.md`. "The checker" is the program in
`spec/checker/`.

The design starts from part 11 of the issue #2 spec as it stood at commit `eb71f72`. That part
was reviewed twice and is carried forward here, with three changes: what a real session showed
on 2026-12-16 (see Current State), the open point from its last review (finding the adapter's
last placement after a compaction), and the decisions it left to the plan, which are made here.

Terms used below:

- **The adapter**: the program this project builds.
- **Text**: one of the three texts of part 4 (the wrapper, the reminder, the preamble) as the
  checker renders it for a package.
- **Placement**: a text as it sits in a conversation after the adapter emitted it.
- **Transcript**: the session file whose path Claude Code gives a hook as `transcript_path`. It
  holds one JSON object per line.
- **Hook output**: the one string a single hook run returns to Claude Code as
  `additionalContext`.
- **Compaction boundary**: the entry Claude Code writes into a transcript when it compacts the
  conversation into a summary.

## Problem Statement

A Claude Code user can install a values package folder as a plugin. They then get its skills
and its MCP servers and nothing of the value system itself: no wrapper, no body, no reminder,
no check, and no display of the steward. Claude Code does not read `VALUES.md`. The
compatibility note records this as observed. The body is the part that tells the model when to
use the tools, so the tools arrive without the text that says what they are for. Two of the
four packages in `values/` hold nothing Claude Code reads beyond a `VALUES.md`, and they give
it nothing at all.

Who is affected:

- **People who use Claude Code** and want it to answer from a value system. Today the only way
  is to paste the body in by hand, which gives no wrapper, no reminder and no check.
- **Authors.** A package that works in a conforming host does not work in Claude Code as its
  author wrote it.
- **The collection.** A marketplace entry for a package (issue #3) installs its tools and
  skills and not its prompt. Attaching this adapter to the entries is the follow-on once the
  adapter works.

The standard already makes room for this. Part 4 lets an adapter that cannot reach an agent's
system prompt place the wrapper once at the start of the conversation, provided it tells the
user that it is there (H11). The compatibility note names Claude Code's hooks as the way to do
it, and lists where a hook adapter still departs from the standard. Nothing has been built,
and nothing the note took from documentation has been tried.

## Current State

**The standard** is merged. What this project relies on:

- Part 4: the three texts, the rendering rules, and the allowance for an adapter outside the
  host. H11 restates the allowance as a requirement a test can observe.
- Part 5: reminders. A count per value system that starts at zero when its wrapper is
  injected. Everything added to the conversation counts, apart from the system prompt, tool
  definitions and a value system's own reminder. A host with no tokenizer counts characters and
  takes four as one token. A reminder is due at a boundary when the count reaches the interval
  (`persistence.reinject.every-tokens`, default 5,000). The user-message boundary is required.
  The tool-result boundary is optional.
- Part 8: a host checks a package before installing it, and shows the user its name,
  description, steward and claim, version, source and declared models before activating it.
- Part 10: several value systems. The preamble comes first, then one wrapper each, in
  activation order. Two packages with the same name are never active together.

**The checker** reads a package, applies V1 to V10 and renders the texts. It is a library as
well as a command, it makes no network call, and it runs from a checkout, finding the prompt
files and schemas by path. It is not a loader.

**The compatibility note** (written from documentation read on 2026-11-21, with Claude Code
2.1.330) describes the hook adapter: a `SessionStart` hook for the wrapper, which looks at the
`source` of the session start, and a `UserPromptSubmit` hook for the reminder, with a count
estimated from the transcript. It lists five departures that remain once the wrapper is
allowed in the conversation: exactness, once, a reminder lost to a timeout, a hook that fires
for messages the user did not type, and the order of several hooks' outputs. It records the
10,000-character cap on a hook's text and what happens above it. None of it was run.

**The starting design** (#2 spec, part 11) adds: no state of its own, the last placement found
by looking in the transcript for the adapter's own output, refusal of invalid packages and of
texts over the cap, one hook output for each text, and configuration printed for the user to
put in place. Its last review found that looking for the last placement misfires when a session
that was compacted is resumed or forked, because an earlier wrapper before the compaction is
still in the file.

**What real sessions showed** on 2026-12-16 (UTC), with Claude Code 2.1.350 on macOS. One
session in print mode (`claude -p`) had a probe hook on `SessionStart` and `UserPromptSubmit`
that returned JSON carrying `additionalContext` and `systemMessage`. The same session was then
resumed with `/compact` and forked with `--fork-session`. The transcripts and the requests
Claude Code recorded were read afterwards. The shapes of messages, tool calls and tool results
were also read from the transcript of the builder's own interactive session.

| Subject | What was seen | Status |
|---|---|---|
| Hook text in the transcript | Each hook output is written as an entry with `type` `attachment`, whose `attachment.type` is `hook_additional_context`, `attachment.hookEvent` names the event, and `attachment.content` is a list of strings holding the exact text. A `systemMessage` is written as a separate `hook_system_message` entry. | Observed |
| Order in the transcript | The `SessionStart` output is written before the first user message. The `UserPromptSubmit` output is written after the entry of the prompt it goes with, and before the assistant's reply. | Observed |
| User messages | An entry with `type` `user`. `message.content` is a string, or a list of blocks: `text` blocks with `text`, and `tool_result` blocks whose `content` is a string or a list of blocks. A user entry carries `promptId`. The entry of a typed prompt has the `prompt_id` the `UserPromptSubmit` hook is given, and the tool results of the turn that follows carry the same one. Claude Code's own messages, such as a slash command's output, are user entries too. | Observed |
| Assistant messages | An entry with `type` `assistant`, one entry for each content block: `text` with `text`, `thinking` with `thinking` (empty when the thinking is not shown), and `tool_use` with `input`. | Observed |
| Subagents | Every entry carries `isSidechain`, and it was false on all of them. A subagent run from the interactive session wrote nothing into that session's transcript. | Observed |
| Compaction | Compaction writes an entry with `type` `system` and `subtype` `compact_boundary`, then the summary as a user entry, then Claude Code's record of the command, and then the `SessionStart` hook's output for source `compact`. So the wrapper placed at a compaction comes after the boundary. | Observed, for a compaction run with `/compact` |
| Resume | The resumed session keeps its session id and its transcript file. The `SessionStart` hook gets source `resume`, and its output is added to the same file. | Observed |
| Fork | The fork gets a new session id and a new transcript file. The file holds a copy of the conversation from the latest compaction boundary on, the wrapper placed at that compaction included, and then the fork's own `SessionStart` output. | Observed, for a fork of a compacted session |
| Where the model got the texts | The request recorded for the first turn holds the user's message and then one system-role message that contains both hook texts, each with Claude Code's own prefix (`SessionStart hook additional context: ` and `UserPromptSubmit hook additional context: `). So the wrapper reached the model after the first user message, and not before it as part 4 places it. The hooks reference says instead that the string is wrapped in a system reminder at the point where the hook fired. | Observed in print mode only. An interactive session has not been tried. |
| The model saw both | Asked to quote the probe lines in its context, the model quoted both. | Observed |
| `/clear` | | Not tried |

**The hooks reference**, read again on 2026-12-16, says that a session start's `source` is
`startup`, `resume`, `clear`, `compact` or `fork`; that the hooks matching one event run in
parallel, and it does not say in what order their outputs reach the model; that the same
handler defined in more than one settings file runs once; that a `UserPromptSubmit` hook has a
default timeout of 30 seconds, and its output is discarded when it times out; that
`systemMessage` is a warning shown to the user; that exit code 2 on `SessionStart` shows the
error and carries on, while on `UserPromptSubmit` it blocks the prompt; and that a hook's text
is capped at 10,000 characters, without saying what it counts as a character. Part of that page
was read through a summarising fetch. Every passage the adapter's README quotes is read again
word for word before it is quoted.

## Desired State

### 1. What is delivered

- **The adapter**, in a directory of its own at the repository root, `claude-code-adapter/`:
  a Python package run with `uv` and `python -m`, with a Typer command line, its README and
  its tests. It uses the checker for reading, validity and rendering, as a dependency by path.
  It copies nothing from `spec/`.
- **One row** in the root README's table of where things are, naming the directory.
- **Its tests** run with the repository's other checks: in porch's tests check and in the
  GitHub workflow.
- Nothing under `spec/`, `values/`, `reference/` or `browser/` changes. A finding that bears
  on the standard or the compatibility note goes to the architect.

### 2. What it is, and what it is not

The adapter supplies a package's wrapper and reminder to Claude Code through hooks. With a
package installed as a plugin, Claude Code then has the tools and skills from the plugin and
the prompt from the adapter. The adapter works without a plugin too, for a package that is a
`VALUES.md` alone.

**It does not make Claude Code a conforming host**, and nothing this project writes says that
it does. It places the wrapper in the conversation, as part 4 allows an adapter to, and it
departs from the standard where the compatibility note says a hook adapter does, and wherever
real sessions show more.

It runs on the user's own machine, from a checkout of this repository, with their own Claude
Code. It makes no network call, starts no model and writes no file.

### 3. Commands

The adapter has three commands. A `PACKAGE` is the path of a package folder or of a
`VALUES.md` file.

| Command | Run by | What it does |
|---|---|---|
| `config PACKAGE...` | The user, once, to install | Checks each package, shows what it is, and prints the hook configuration for the list. |
| `hook PACKAGE` | Claude Code, on `SessionStart` and on `UserPromptSubmit` | Emits the package's wrapper or reminder when one is due, and nothing otherwise. |
| `preamble PACKAGE...` | Claude Code, on `SessionStart`, when two or more packages are installed | Emits the preamble naming the packages in the order given. |

`hook` and `preamble` read the hook input that Claude Code writes to standard input. `hook`
decides what to do by its `hook_event_name`, so one command serves both events. Both answer in
the JSON form the hooks reference defines: `hookSpecificOutput`, with `hookEventName` set to
the event and `additionalContext` holding the text, and `systemMessage` for anything the user
is told. They always exit with code 0 unless the adapter itself fails (see 9).

Hook input that is not a JSON object, or lacks a field the adapter needs (`hook_event_name`,
`source` on a session start, `transcript_path`, `prompt_id` on a user message), is a failure
of the adapter. A command run for an event it does not handle (`hook` on anything but those
two, `preamble` on anything but a session start) emits no text and tells the user so.

### 4. Reading a package

Every run of every command reads and checks each package it is given afresh, with the
checker, at the scope the path calls for: a folder against V1 to V9, a file against V1 to V6,
as part 8 has a host do.

- **Valid:** the adapter goes on, and uses the checker's renderings unchanged.
- **Invalid:** refused, naming every rule that failed. `config` also prints the checker's
  description of each failure. A hook names the rules and the checker command that gives the
  descriptions, so that its message stays under the cap (5, 9).
- **Unsupported version:** refused, saying which version of the standard the package targets
  and that the adapter implements 0.1.
- **The checker could not judge it:** refused, with the checker's reason.
- **The path does not exist:** refused, saying so.

Nothing is truncated or repaired. A refused package has nothing emitted for it. Because a hook
reads the package on each run, an edit to `VALUES.md` during a session reaches the next
reminder, and the wrapper already in the conversation stays as it was placed.

### 5. The size cap

Before emitting any text, the adapter measures it in UTF-16 code units. A text of more than
10,000 is refused, naming the package, the text, its size and the cap. The hooks reference does
not say what it counts, so the adapter counts the stricter way.

The largest wrapper a valid package can render is 9,432 code points (part 4), so a wrapper is
refused only when characters outside the Basic Multilingual Plane, which count as two units
each, take it over. The preamble is refused when it names enough packages to pass the cap.

The cap applies to every string a hook returns, `systemMessage` included. The adapter's
messages are kept under it by how they are built: they name a package by its name, or by a
path of at most 4,096 characters (`config` refuses a longer one), and a refusal names the
rules that failed by identifier and sends the user to the checker for the details. The tests
build the longest message each can be and measure it.

### 6. The wrapper, at a session start

`hook` on `SessionStart` decides by the session start's `source`:

| `source` | What the adapter does |
|---|---|
| `startup` | Emits the wrapper. |
| `clear` | Emits the wrapper. The conversation that held it is gone. |
| `compact` | Emits the wrapper. The conversation that held it has been replaced by a summary. |
| `resume`, `fork` | Emits the wrapper only if the conversation does not already hold it. |
| anything else | Emits nothing, and tells the user that the session start was of a kind it does not know. |

**The conversation holds the wrapper** when, among the transcript's entries after the latest
compaction boundary (all of them, when there is none), a hook output entry holds a string that
begins with the wrapper's opening tag for that package: `<value-system name="`, the name, and
`" steward="`. Only hook output entries are searched. Text a user typed or a tool returned,
such as a fixture file read while working in this repository, is never mistaken for a
placement.

Searching only after the latest compaction boundary settles the open point from the last
review: a wrapper placed before a compaction is no longer in what the model sees, and finding
it must not stop the adapter from placing the wrapper again. The sessions in Current State
show the rule working: the wrapper placed at a compaction is after the boundary, a resume
finds it in the same file, and a fork finds it in the copy.

**Telling the user** (part 4, H11). Each time the adapter emits a wrapper, it also tells the
user, with a `systemMessage`:

```
values.md: "{name}", vouched for by {steward} ({claim}), from {path}, is placed in this conversation by a hook and not in the system prompt.
```

`{claim}` is `steward.claim`, and `{path}` is the package path as the configuration gives it.
This also shows the steward, the kind of claim and the source whenever the value system is
placed, which part 9 asks a host to keep available.

### 7. The reminder, at a user message

`hook` on `UserPromptSubmit` works out the count from the transcript, as follows.

1. **The window.** It takes the transcript's entries after the latest compaction boundary (all
   of them, when there is none) and before the entry of the prompt now being submitted: the
   first entry whose `promptId` equals the hook's `prompt_id`. When that entry is not in the
   file yet, the window runs to the end of the file.
2. **The placement.** It finds the latest placement for the package in the window: a hook
   output entry holding a string that begins with the package's wrapper opening tag (as in 6)
   or with its reminder opening tag, `<value-system-reminder name="`, the name, and `">`.
3. **The start of the count.** After a wrapper, the count starts with the entry after the one
   that holds it. After a reminder, it starts with the user message that the reminder went
   with, the nearest user entry before the reminder, and that message is counted. So the user's
   message at a reminder counts toward the next interval, and so does any other package's
   reminder at that boundary, as parts 5 and 10 ask.
4. **The count** is the number of characters of counted text from the start to the end of the
   window, leaving out the package's own placements.
5. A reminder is due when the count is equal to or greater than four times the package's
   interval. Then the adapter emits the reminder. Otherwise it emits nothing.

Ending the window before the current prompt's entry does two things. It decides at the
boundary before the user's new message is counted, as part 5 does. And since Claude Code
writes the hook outputs for a prompt after that prompt's entry (observed, Current State), the
hooks of other packages
running at the same boundary can never see each other's reminders. Which packages are due is
therefore decided from the counts as they stood before any reminder at that boundary, as part
10 requires, by construction and not by timing.

**Counted text**, by the shapes in Current State:

- a user entry: its content when that is a string, and otherwise the `text` of its text blocks
  and the content of its tool results (a string, or the `text` of its text blocks);
- an assistant entry: the `text` of a text block, the `thinking` of a thinking block, and the
  `input` of a tool call, written as compact JSON;
- a hook output entry: each string in it. This counts the other packages' wrappers, reminders
  and preamble, and any other hook's added context, as part 5 asks.

Nothing else is counted: no metadata, no entry of another kind, no block of another kind (an
image counts as nothing), and no entry whose `isSidechain` is true. Characters are code points,
as the standard counts them. The count is an estimate, as part 5 allows a host with no
tokenizer.

**No placement found.** When the window holds no placement for the package, the adapter places
no reminder: the value system's wrapper is not in the conversation, and a reminder for it would
claim otherwise. It counts the same counted text over the whole window. When that count reaches
four times the interval, it tells the user, with a `systemMessage`:

```
values.md: "{name}" is not in this conversation as far as its transcript shows, so no reminder was placed. Start a new session to place it.
```

The warning comes only once a reminder would have been due. So it does not appear at the first
prompts of a session, where the transcript can lag, and it does appear if Claude Code stops
writing hook outputs the way the adapter reads them.

**A reminder that is not in the transcript yet.** If a reminder has not been written to the
transcript by the next prompt, the count still runs from the placement before it, so the
reminder is placed again at that prompt. In the sessions observed, a prompt's hook outputs are
written before the assistant's reply, so this needs the next prompt to arrive before the
reply. A change in how Claude Code writes `UserPromptSubmit` outputs, but not `SessionStart`
outputs, would repeat the reminder at every prompt past the interval. Both are accepted and
named in the README as departures. A live check confirms that reminders are not repeated.

**Reading the transcript.** The adapter reads the file at `transcript_path` line by line. A
file that does not exist yet is read as holding no entries. A last line without a line feed is
still being written and is ignored. Any other line that is not a JSON object, and any entry of
a counted kind whose fields do not have the shapes above, is a failure of the adapter (see 9).
Entries of kinds the adapter does not count are skipped. This is chosen deliberately: a
transcript the adapter cannot read makes every later prompt show a hook failure. That is
louder than the warning above, and it reports the problem as what it is, a failure.

**No state of its own.** Everything the adapter decides comes from the package and the
transcript. It keeps nothing between runs, so a restart cannot put it out of step, and two
hooks running at once only read.

### 8. Several value systems

`config` with two or more packages configures the preamble and one `hook` per package. The
order given is the activation order of part 10.

- The preamble names the packages in that order. `preamble` emits it on the same rule as a
  wrapper (6), recognising an earlier preamble as a hook output string that begins with
  `<value-systems>` and a line feed. It tells the user nothing of its own.
- Each package keeps its own count and its own interval. The window of 7 ends before the
  current prompt, so which packages are due is decided from the counts as they stood before any
  reminder at that boundary, as part 10 requires. Another package's reminder is counted text,
  so it can make a package due at the next boundary and never at the same one.
- `config` refuses two packages with the same `name`.
- The configuration lists the preamble first and then the packages in order. Claude Code runs
  the hooks in parallel and does not say in what order their outputs reach the model, so the
  adapter does not promise the order of part 10. Real sessions show what happens, and the
  README reports it.

### 9. What the user sees, and failures

| When | What the user sees |
|---|---|
| `config` | On standard error, for each package: name, description, version, steward with claim and `url`, the absolute path it was found at, and its declared models (provider, base and `prompt`) or "none". On standard output, the configuration and nothing else. |
| A wrapper is placed | The notice in 6. |
| A reminder is placed | Nothing. |
| A package or text is refused by `hook` or `preamble` | A `systemMessage`: `values.md: "{label}" was not placed: {reason}.`, where `{label}` is the name when it could be read and the path otherwise. `{reason}` is one short clause: the rules it breaks by identifier, with the checker command that gives the details; the version it targets; that the path does not exist; or the text, its size and the cap. Nothing reaches the model, and the user's prompt is not blocked. |
| No placement where a reminder would be due | The warning in 7. |
| The adapter fails | Claude Code's own report of a failed hook. The adapter exits with code 1 and writes its traceback to standard error. A failure is a bug to surface, not a refusal, as with the checker. |
| `config` refuses | The reason on standard error, exit code 1, and nothing on standard output. |

A refusal reaches the user as a `systemMessage` with exit code 0, and not through exit code 2,
because exit code 2 on `UserPromptSubmit` blocks the user's prompt. A broken package stops its
value system and nothing else.

### 10. The printed configuration

`config` prints one JSON object, ready to merge into a Claude Code settings file:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          { "type": "command", "command": "<preamble, with the packages in order>", "timeout": 30 },
          { "type": "command", "command": "<hook, first package>", "timeout": 30 },
          { "type": "command", "command": "<hook, second package>", "timeout": 30 }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          { "type": "command", "command": "<hook, first package>", "timeout": 30 },
          { "type": "command", "command": "<hook, second package>", "timeout": 30 }
        ]
      }
    ]
  }
}
```

- With one package there is no preamble entry.
- No `matcher` is given, so `SessionStart` runs for every source and the adapter reads it.
- Each command runs the adapter from this checkout with `uv run`, with syncing and network
  access turned off (`--no-sync` and `--offline`), so a hook command installs nothing and
  reaches no network. The adapter's environment is installed when the user runs `config`, and a
  hook run without it fails visibly.
- The adapter's directory and each package are given as absolute paths, each quoted for a
  POSIX shell so that it reaches the adapter as one argument whatever it holds: spaces,
  quotes, `$`, backticks, semicolons or non-ASCII letters. An absolute path cannot begin with a
  hyphen. `config` refuses a path that holds a line feed or a carriage return, or is longer
  than 4,096 characters.
- The timeout is 30 seconds for every entry, the default the hooks reference gives
  `UserPromptSubmit`.

Nothing is installed by the adapter. The user puts the configuration in a settings file
themselves, and that is the explicit installation part 8 requires. The README recommends the
user's own settings, or a project's local settings, which are not shared. A project's shared
settings would install the value system for everyone who opens the project, which is the
ambient activation part 8 rules out, and the absolute paths would not work for them anyway.

To remove it, the user deletes the entries. The adapter wrote nothing else.

### 11. The README

The adapter's README is public and states, in plain words:

- what the adapter does, and that it does not make Claude Code a conforming host;
- that the wrapper is placed in the conversation and not in the system prompt, as part 4 asks
  an adapter to say;
- how to install it: the checkout, `uv`, `config`, where to put the configuration and where
  not to, and how to remove it;
- where it departs from the standard: the compatibility note's five points, with the
  compatibility note linked; a reminder repeated when it is not yet in the transcript (7); a
  count that is an estimate from the transcript; and whatever real sessions add, such as where
  the texts reached the model;
- what Claude Code still does not do with the adapter in place: check the package when it is
  installed as a plugin, show the steward and the claim on its install screen, ask for consent
  to a server in the standard's terms, use declared models, tell the model about `references/`,
  and place a reminder at a tool-result boundary;
- what real sessions showed, with the Claude Code version and date, and what was not tried.

### 12. Tried in real sessions

The adapter is run in real Claude Code sessions before it is called done. Every check below
gates completion. Each result is recorded with the Claude Code version, the mode (interactive
or print) and the date, in the README and in the review. If a check cannot be run, the
architect is told why and decides. It is not quietly marked "not verified".

1. **Named.** In an interactive session with `example-islam` installed as a plugin from a
   temporary copy and the adapter's hooks in place, the model, asked what value system is
   installed, names it and its steward, and the user sees the notice.
2. **Where the texts reach the model.** From the requests Claude Code records, where the
   wrapper and a reminder sit, in an interactive session and in print mode.
3. **Reminders.** With a temporary copy of a package whose interval is the smallest allowed
   (1,000 tokens), a reminder is placed once the conversation passes 4,000 characters, not
   before, and not again at the next prompt.
4. **Session starts.** After `resume`, `fork`, `clear` and `compact`, what the transcript and
   the request hold, and whether the wrapper is in the conversation exactly once.
5. **Two packages.** The order in which the preamble and the wrappers reach the model.
6. **A refusal.** The message the user sees for an invalid package, in an interactive session.

The time to read a transcript of 50 megabytes is measured once, on the machine the checks run
on, and reported in the review.

## Success Criteria

Offline, by the adapter's own tests, with no network:

- [ ] For every valid fixture in `spec/fixtures/`, `hook` on a session start with source
      `startup`, `clear` or `compact` emits, as `additionalContext`, exactly that fixture's
      `expected/wrapper.txt`, byte for byte, with `hookEventName` set, and a `systemMessage`
      with the notice of 6.
- [ ] With source `resume` or `fork`, it emits the wrapper when the transcript holds no wrapper
      for the package after its latest compaction boundary, including when one is held only
      before that boundary, and emits nothing when one is held after it.
- [ ] With an unknown source, or run for an event it does not handle, it emits no text and a
      `systemMessage`. Hook input that is not a JSON object, or lacks a needed field, fails the
      run with exit code 1.
- [ ] `hook` on a user message emits nothing while the count is under four times the interval,
      and exactly the fixture's `expected/reminder.txt` once it reaches it, by the rules of 7:
      the window ends before the current prompt's entry; the count starts after a wrapper's
      entry, or at the user message a reminder went with; the package's own placements and
      subagent entries are left out; other packages' placements are counted; and
      `persistence.reinject.every-tokens` is honoured.
- [ ] Hook output strings written to the transcript after the current prompt's entry, such as
      another package's reminder at the same boundary, do not change the decision.
- [ ] A wrapper's text anywhere but in a hook output entry, such as inside a tool result, is
      not taken for a placement.
- [ ] With no placement in the window, no reminder is emitted, and the warning of 7 is shown
      only when the count over the window has reached four times the interval.
- [ ] A missing transcript is read as empty, and an unfinished last line is ignored. Any other
      line that is not a JSON object, or a counted entry of the wrong shape, fails the run with
      exit code 1.
- [ ] Every invalid fixture is refused, naming each rule its manifest lists. An
      unsupported-version fixture is refused naming its version. A missing path is refused.
      None of them has any text emitted.
- [ ] A valid package whose wrapper is at most 10,000 code points and more than 10,000 UTF-16
      code units, built by the tests, is refused, with nothing emitted. So is a preamble over
      the cap. The longest message of each kind the adapter can show is under the cap.
- [ ] `preamble` with two packages emits the preamble with their names in the order given, on
      the same rule as a wrapper.
- [ ] `config` prints configuration of the shape in 10 for one package and for three, with the
      preamble entry only for three. It refuses an invalid package, two packages with the same
      name, and a path with a line break or over 4,096 characters, each with nothing on
      standard output. It shows each package's details on standard error.
- [ ] Each printed command, run by a POSIX shell, gives the adapter each path as a single
      argument, for paths holding spaces, quotes, `$`, backticks, semicolons and non-ASCII
      letters.
- [ ] A run of `hook` or `preamble` creates no file.
- [ ] The adapter's tests run in porch's tests check and in the GitHub workflow, beside the
      existing four, and pass with the network blocked.

Documents:

- [ ] The README covers every point of 11. Nothing in the README, the adapter or the pull
      request says that the adapter makes Claude Code a conforming host.
- [ ] The root README lists the adapter's directory.
- [ ] Nothing under `spec/`, `values/`, `reference/` or `browser/` changed.

Live, in real Claude Code sessions (12):

- [ ] Each of the six checks of 12 has been run and its result recorded, with version, mode and
      date, in the README and the review. Any check that could not be run has gone to the
      architect, whose decision is recorded.
- [ ] In particular: the model names `example-islam` and its steward when asked, the user sees
      the notice, and a reminder is placed after the interval, not before and not twice.
- [ ] Every finding that bears on the standard or the compatibility note has been sent to the
      architect.

## Constraints

The issue has no Baked Decisions section. The architect's instructions for this project, sent
on 2026-12-16, are fixed:

- Do not touch `reference/` (the chatbot, issue #2), `browser/` (the collection browser and
  marketplace file, issue #3), `spec/` or `values/`.
- Python with `uv` and Typer, run as `python -m`, no wrapper scripts. Fail fast with a clear
  error, and no fallbacks.
- Reuse the checker for reading and rendering.
- Keep it small. Settle edge cases with the simplest deterministic option.
- The repository is public. Nothing in tracked files about accounts, keys or private remarks.
  Builder notes and review records stay untracked.

From the issue:

- Out of scope: changes to the standard, adapters for other agents, and attaching the hooks to
  the collection's marketplace entries.

Further:

- The standard's own rules on tests hold here too: an expected output is not the program's own
  output. The expected renderings are the fixtures' `expected/` files, which were made
  independently of the checker.
- The adapter runs where the checker runs: from a checkout, with `uv` and Python 3.11 or later.
  It has been tried on macOS. Linux is covered by the GitHub workflow's offline tests. Windows
  is not tried.
- The transcript's format is Claude Code's and is not documented. The adapter relies on the
  shapes observed and named in Current State, and the README records the version they were
  observed with.
- Claude Code: tried with 2.1.350 and later versions as they come. No earlier version is
  claimed.
- What a hook is trusted with: it runs as the user, reads one package and the session's
  transcript, and gives Claude Code text. The transcript holds the user's conversation. The
  adapter reads it on the user's machine and sends it nowhere. A body is third-party prompt
  text (part 13), and the adapter places it as the standard renders it and judges nothing in it.

## Assumptions

- Claude Code keeps writing each hook output into the transcript as an entry of its own,
  holding the exact string, in versions after 2.1.350. If it does not, reminders stop and the
  warning of 7 says so.
- Claude Code goes on writing a compaction boundary as observed. If it stops, the search
  covers the whole transcript, and a resumed or forked session that was compacted may have its
  wrapper held back while the model no longer sees it: the misfire 6 exists to prevent. The
  README records the version the boundary was observed with, and the live check of a
  compaction is repeated on each version the README names.
- An automatic compaction writes the same boundary as `/compact` does. The live checks include
  one if a session can be made to reach it.
- A transcript is read within the 30-second timeout. A transcript of tens of megabytes is read
  in a few seconds. The measurement in 12 confirms it.
- The estimate of four characters to a token is close enough for the interval, which part 5
  makes approximate.
- The user has a checkout of this repository and `uv`, and keeps the checkout where the
  configuration says it is.

## Solution Approaches

### Approach 1: Hooks that read the transcript and keep no state (recommended)

A `SessionStart` hook places the wrapper and a `UserPromptSubmit` hook the reminder. Both work
out what to do from the package and the transcript alone, as Desired State describes.

- **For:** nothing to keep in step and nothing to clean up. Restarts, forks and two hooks at
  once need no handling. The one fact it rests on, that hook outputs are in the transcript, was
  observed.
- **Against:** it depends on an undocumented file format, which Claude Code can change. It
  reads the whole transcript at every prompt.
- **Risk:** low to medium. A format change stops reminders loudly, through the warning.

### Approach 2: Hooks that keep a small state file

The same hooks, keeping for each session and package where the last placement was and the
count at that point.

- **For:** less of the transcript to read, and less depends on the format.
- **Against:** a fork or a resume carries a different session, so the state has to be found or
  copied. Two hooks at once need locking. Files pile up and need cleaning, and the adapter then
  writes outside its own directory. It still needs the transcript for the count.
- **Risk:** medium. The #2 design kept this only as a fallback in case hook outputs were not in
  the transcript, and they are.

### Approach 3: A forced output style for the wrapper

A plugin output style, forced on, whose text is the rendered wrapper, with or without a
reminder hook.

- **For:** the text goes with Claude Code's instructions, nearer to where the standard puts it.
- **Against:** one style at a time, so one value system. It overrides the style the user chose
  and drops Claude Code's coding instructions unless told to keep them. It is a generated file
  that goes stale when `VALUES.md` changes. It needs a file added to the package.
- **Risk:** medium, and it changes Claude Code's behaviour beyond the value system.

### Approach 4: Hook files inside each package

Each package folder carries its own hook configuration, so installing it as a plugin installs
the prompt.

- **For:** one step for the user.
- **Against:** it changes `values/`, which this project may not touch, puts a copy of the
  adapter's configuration in every package, and does nothing for a package installed from
  elsewhere. The collection's marketplace entries can carry the hooks inline instead, which is
  the follow-on named in the issue.

### Approach 5: The wrapper as the session's first user message

A `SessionStart` hook can also return `initialUserMessage`, which the compatibility note names
beside `additionalContext` in its passage on the cap. As its name says, and as the hooks
reference describes it (read through a summary on 2026-12-16), it is sent as a user message.

- **For:** it would put the wrapper before anything else in the conversation, which is what
  open question 1 is about.
- **Against:** it attributes the wrapper to the user. The wrapper's own first paragraph says
  the text was not written by the user, so the model would be told two contradicting things.
  It may also start a turn the user did not ask for.
- **Risk:** it misstates who wrote the text, which the standard's wrapper exists to make clear.
  Rejected.

### Decisions inside Approach 1

- **What is counted.** Adopted: the text of the conversation's own content, as 7 defines it.
  Rejected: every character of each transcript line, which counts identifiers, timestamps and
  paths, several hundred characters per entry, and would bring reminders on far too early.
  Rejected: `context_tokens`, which a hook is given only on a resume or a fork.
- **How the user is told.** Adopted: a `systemMessage` at each placement of the wrapper, and
  the README. Rejected: the README alone. Part 4 asks for the user to be told that the wrapper
  is in the conversation, and a user may never read the README.
- **How a refusal is shown.** Adopted: a `systemMessage`, exit code 0, no text. Rejected:
  exit code 2, which blocks the user's prompt on `UserPromptSubmit`. Rejected: any other
  non-zero exit code, which the reference treats as a failure of the hook and which is kept for
  real failures.
- **Tests.** Adopted: a test command inside the adapter, run with `python -m`, like the
  checker's own `fixtures` and `selftest`, with transcripts built in the tests from the
  observed shapes. No test runner is added to the repository.
- **Where it lives.** Adopted: `claude-code-adapter/` at the root. It is a program for one
  product, like `reference/` and `browser/`, and not part of the standard, so it stays out of
  `spec/`.

## Open Questions

**Critical** (blocks progress): none.

**Important** (shapes the design), for the owner:

1. **Where the wrapper reaches the model.** In the one session tried, Claude Code sent the
   wrapper after the user's first message, inside a message of its own, and not before the
   first message as part 4 places it. If interactive sessions show the same, the adapter cannot
   change it. The one hook output that would come first, `initialUserMessage`, presents the
   wrapper as written by the user, which the wrapper itself denies (Approach 5). Recommended:
   ship the adapter, and say so plainly in its README as one more departure. The other choice
   is to hold the adapter until Claude Code changes.
2. **A notice at every session start.** The user sees one line for each value system each time
   a session starts, clears, compacts, or resumes without the wrapper. That is how the adapter
   tells the user what part 4 asks. Recommended: keep it. The other choice is to say it only in
   the README.

**Nice-to-know** (does not block):

3. The directory's name, `claude-code-adapter/`.
4. How `/clear` names its transcript. A resume keeps its file and a fork gets a new one with
   a copy (Current State). The rule in 6 emits on a clear whatever the file, and live check 4
   shows which.
5. Whether `systemMessage` shows in an interactive session as the reference says. If it does
   not, the plan comes back with the alternative before building on it.

## Test Scenarios

Offline, in the adapter's tests:

1. **Start-up, clear, compaction.** For each valid fixture, the wrapper is exactly the
   expected file, and the notice names the package, steward, claim and path.
2. **Resume and fork.** Transcripts with: no wrapper; a wrapper; a wrapper only before a
   compaction boundary; a wrapper for another package only; the wrapper's text inside a tool
   result only. The adapter emits for all but the second.
3. **First reminder.** A transcript with a wrapper and counted text one character under four
   times the interval: nothing. One character more: the expected reminder.
4. **Later reminders.** A reminder restarts the count, and the user message it went with is
   counted toward the next one. A wrapper placed after a compaction restarts the count too.
5. **What is counted.** The same character count spread over user text, tool results,
   assistant text, thinking, tool call input and another package's wrapper reaches the same
   decision. Metadata, other kinds of entry, other kinds of block and subagent entries do not
   count.
6. **The window.** The prompt being submitted does not count. Hook outputs written after its
   entry, such as another package's reminder at the same boundary, do not change the decision.
   With the prompt's entry not yet written, the window runs to the end of the file.
7. **Two packages at one boundary.** Both due: both emit. One due, and its reminder would take
   the other past its interval: the other emits at the next boundary and not at this one.
8. **Interval.** A package with `every-tokens: 1000` becomes due at 4,000 characters.
9. **No placement.** Nothing below the interval. The warning and no text above it.
10. **Reading.** A missing transcript. An unfinished last line. A line that is not JSON, and a
    counted entry of the wrong shape, each failing the run with exit code 1.
11. **Hook input.** Not JSON, a missing field, an unknown source, the wrong event.
12. **Refusals.** Every invalid and unsupported-version fixture, by its manifest. A missing
    path. A wrapper over the cap in UTF-16 units and under it in code points. A preamble over
    the cap. The longest message of each kind, measured.
13. **Preamble.** Two packages, in order. Emitted at start-up; held back on a resume that
    already holds one.
14. **Configuration.** One package and three. Duplicate names. An invalid package. A path with
    a line break, and one over 4,096 characters. Paths holding spaces, quotes, `$`, backticks,
    semicolons and non-ASCII letters, each printed command run through `sh -c` and checked to
    pass the path as one argument.
15. **No files written.** A run in an empty directory leaves it empty.

Live, in real sessions: the items of 12, with results in the README and the review.

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Claude Code changes how it writes hook outputs or compaction boundaries into the transcript. | Medium | Medium | The README records the version tried. If no placement can be read, reminders stop with a warning to the user. If wrappers can be read and reminders cannot, reminders repeat at every prompt past the interval, which the README names as a departure. An entry of a counted kind in a shape the adapter does not know fails the hook visibly. |
| A reminder not yet in the transcript at the next prompt is placed again. | Low | Low | Observed order makes it need a prompt sent before the previous reply. Named in the README; live check 3 confirms no repeat. |
| Claude Code places the wrapper after the first user message, which part 4 does not allow. | Observed once | Medium | Reported in the README as a departure, and put to the owner (open question 1) and the architect. |
| The adapter is taken to make Claude Code a conforming host. | Medium | Medium | The README says it does not and lists the departures. A success criterion checks that nothing claims otherwise. |
| A reminder is lost to the hook timeout. | Low | Low | A 30-second timeout and a read of the transcript that takes seconds. The README lists the loss as a departure. |
| A configuration is committed to a shared project, activating the value system for everyone who opens it. | Low | Medium | The README says where to put the configuration and where not to. |
| The other projects running now edit the root README, porch's tests check or the GitHub workflow at the same time. | High | Low | The changes are one line each, and a conflict is resolved at merge. |
| Hooks for one event run in parallel, so the preamble and wrappers may arrive out of order. | Medium | Low | Not promised. Observed and reported. |

## References

- `spec/specification.md`: parts 4, 5, 8, 9 and 10, and H1, H6 and H11 in part 15.
- `spec/compatibility.md`: "Supplying the prompt", "Hooks", "The hook size cap" and "Hooks in
  a marketplace entry".
- `spec/checker/`: the reading, validity and rendering this adapter reuses.
- Issue #2's spec at commit `eb71f72`, part 11, with its success criteria and test scenarios
  for the adapter.
- Claude Code hooks reference: https://code.claude.com/docs/en/hooks.md and hooks guide:
  https://code.claude.com/docs/en/hooks-guide.md, read on 2026-12-16.
- Claude Code plugins reference: https://code.claude.com/docs/en/plugins-reference.md.
