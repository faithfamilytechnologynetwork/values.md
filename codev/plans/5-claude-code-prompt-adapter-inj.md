# Plan: Claude Code prompt adapter — a package's prompt and reminder through hooks

**Specification**: [codev/specs/5-claude-code-prompt-adapter-inj.md](../specs/5-claude-code-prompt-adapter-inj.md),
approved by the owner on 2026-12-16 at commit `33d2451`.

## Executive Summary

The spec's Approach 1, as approved: hooks that read the package and the session's transcript
and keep no state of their own. A `SessionStart` hook places the wrapper in the conversation,
with a notice to the user. A `UserPromptSubmit` hook places the reminder when the count from
the transcript reaches the interval. A third command places the preamble when several value
systems are installed. A fourth prints the hook configuration for the user to put in place.
The adapter is a Python package in `claude-code-adapter/` at the repository root. It uses the
checker in `spec/checker/` as an editable path dependency for reading, validity and rendering.

The work is four phases, each one commit:

1. Reading a package and placing the wrapper at a session start, with the test command and
   the checks wired into porch and GitHub.
2. The reminder: the transcript window, the count, and the warning.
3. Several value systems and the printed configuration.
4. The README, the root README's row, and the six live checks of spec section 12.

Each phase ends with every earlier test still passing and the new behaviour tested. The order
follows what each phase needs: the reminder reuses phase 1's transcript reading and package
loading, and the configuration names the commands phases 1 to 3 provide.

### A route considered after the spec was approved

The owner asked why the spec did not consider Claude Code's `--append-system-prompt-file`
flag, which reaches the system prompt. It was looked at on 2026-12-16, with Claude Code
2.1.350 and the rendered `example-islam` wrapper, in print mode and in an interactive session.

| What was observed | Status |
|---|---|
| The flag's text is the last thing in the system prompt, byte for byte, after Claude Code's own instructions and a blank line, with no framing. The model named the value system and its steward. | Observed, print mode and interactive |
| It stays after `/compact` in a session started with the flag. | Observed, interactive |
| A resume or a fork without the flag still has it: Claude Code reuses the system prompt recorded with the conversation. | Observed, print mode |
| A `/compact` run on a resume without the flag drops it. The next request had no wrapper, and the model knew of the value system only from the summary. | Observed, print mode |
| For comparison: a plugin's forced output style (`keep-coding-instructions: true`) does not reach the system prompt. Its text arrives in a system-role message after the first user message, under a heading `# Output Style: <plugin>:<style>`, the same place as a hook's text. | Observed, print mode |

Rejected for this project. The owner accepts the wrapper in the conversation (his decision at
spec approval, 2026-12-16), and the flag would mean starting every session
through a launcher or an alias instead of the plain `claude` command, with the gap above when
a session is resumed the plain way and then compacted. The review and the README record it,
so that a later project can take it up.

## Phases (Machine Readable)

```json
{
  "phases": [
    {"id": "phase_1", "title": "Package reading and the wrapper at a session start"},
    {"id": "phase_2", "title": "The reminder at a user message"},
    {"id": "phase_3", "title": "Several value systems and the printed configuration"},
    {"id": "phase_4", "title": "README and the live checks"}
  ]
}
```

## Facts this plan relies on

Each was checked by reading or running the code on 2026-12-16.

- `values_checker.rules.check_file(path)` applies V1 to V6 and `check_folder(path)` V1 to V9.
  Both return a `Report` with `outcome` (`"valid"`, `"invalid"`, `"unsupported-version"`),
  `failures` (each with `code` and `message`), `rules` (sorted identifiers), `spec_version`,
  `frontmatter`, `body` and `core`. `check_folder` raises `rules.CouldNotJudge` for a
  `.mcp.json` nested too deeply to read. `check_file` lists the parent directory, so a path
  whose parent does not exist raises; the adapter checks that the path exists first.
- `values_checker.render.wrapper(name, steward, body)`, `reminder(name, core)` and
  `preamble(names)` render the three texts from `spec/prompts/`. The prompt directory is found
  from the module's own location, so the checker must be installed editable from the checkout.
  An editable path dependency declared in `[tool.uv.sources]` resolves it to `spec/prompts`
  (tried with a throwaway project and uv 0.9.12).
- `values_checker.fixtures.block_network()` makes any socket creation fail.
  `fixtures._built(fixtures_dir, entry)` is a context manager that yields a fixture's path,
  building the ones that need symbolic links in a temporary directory. `fixtures.EXPECTED` is
  `"expected"`: a file fixture's expected renderings are in `expected/` beside its `VALUES.md`,
  and a folder fixture's inside the folder. The manifest, `spec/fixtures/fixtures.json`, lists
  each fixture's `path`, `scope`, `outcome`, and for an invalid one its `rules`.
- Three valid fixtures set `persistence.reinject.every-tokens`: `every-field`,
  `bounds-minimum` and `bounds-maximum-lengths`. `size-budget` renders the largest wrapper,
  9,432 code points.
- `uv run --no-sync --offline --project <dir>` runs in an installed environment without
  syncing. With no environment, it creates an empty `.venv` in the project and the import
  fails, which is the visible failure spec section 10 asks for.
- Porch's build check is `uv sync --project spec/checker --locked` and its tests check is the
  four checker commands joined by `&&` (`.codev/config.json`). The GitHub workflow
  (`.github/workflows/checks.yml`) has one job with an install step and one step per command.
- The transcript shapes are those recorded in the spec's Current State, observed with Claude
  Code 2.1.350.
- A hook's `systemMessage` is shown on screen in an interactive session: at a session start as
  `SessionStart:startup says: <message>`, and at a user message as
  `UserPromptSubmit says: <message>`. Observed on 2026-12-16 with 2.1.350. This settles the
  spec's open question 5 before anything is built on it.

## Layout

```
claude-code-adapter/
  pyproject.toml            name claude-code-adapter; Python 3.11 or later; depends on typer
                            and values-checker (path ../spec/checker, editable)
  uv.lock
  .gitignore                .venv/ and __pycache__/
  README.md                 phase 4
  claude_code_adapter/
    __init__.py
    __main__.py             runs the Typer app
    cli.py                  the commands: config, hook, preamble, test
    package.py              reads and checks a package with the checker; renders its texts
    transcript.py           reads a transcript; the window, placements and the count
    hooks.py                what hook and preamble emit for a given input
    messages.py             the notice, the refusal and the warning; the size cap
    configuration.py        the printed configuration and the details shown at install
    checks.py               the adapter's tests, run by the test command
```

The adapter is run as `uv run --project claude-code-adapter python -m claude_code_adapter
<command>`. The hook commands it prints add `--no-sync --offline` to `uv run` and `-B` to
`python`, so a hook run installs nothing, reaches no network and writes no bytecode.

The tests are one command, `test`, in the style of the checker's own `fixtures` and
`selftest`. It blocks the network first, runs every check in `checks.py`, prints each failure,
and exits 1 if there was any. The block covers the checks run in its own process. A check that
needs a separate process for any other reason (an exit code, standard output) runs the module
with `python -c` after calling `block_network()` in that process. A check that must run the
exact command the configuration prints cannot add that call; it relies on `--offline` and on
the adapter having no network code, and says so. The transcripts the tests need are built in
temporary directories from the observed shapes, and each is sized by writing a known number
of characters into it, never by asking the adapter how much it would count. Packages the fixtures do not provide (an interval of
1,000 on a known body, a wrapper over the cap in UTF-16 units, 146 packages for the preamble)
are built the same way. Nothing in the tests reads the user's home directory, a real
transcript or a Claude Code setting.

## Phase Breakdown

### Phase 1: Package reading and the wrapper at a session start

**Dependencies**: None

#### Objective

`hook PACKAGE` answers a `SessionStart` exactly as spec section 6 says, refuses what spec
sections 4 and 5 say to refuse, and is tested on every fixture. The adapter's tests run in
porch and on GitHub from this phase on.

#### Files to Create / Modify

- Create `claude-code-adapter/pyproject.toml`, `uv.lock`, `.gitignore`.
- Create `claude-code-adapter/claude_code_adapter/__init__.py`, `__main__.py`, `cli.py`,
  `package.py`, `transcript.py`, `hooks.py`, `messages.py`, `checks.py`.
- Modify `.codev/config.json`: the build check also runs
  `uv sync --project claude-code-adapter --locked`, and the tests check also runs
  `uv run --project claude-code-adapter python -m claude_code_adapter test`.
- Modify `.github/workflows/checks.yml`: one step that installs the adapter's environment
  with `--locked`, and one that runs its `test` command. The comment at the top says the
  adapter's tests run here too.

#### Deliverables

- [ ] `package.py`: given a path, refuse it if it does not exist; otherwise check it with
      `check_folder` (a directory) or `check_file` (a file), catching `CouldNotJudge`. A valid
      package gives its name, description, version, steward (name, claim, `url`), declared
      models, interval (`every-tokens`, default 5,000), and its wrapper and reminder as the
      checker renders them. Anything else gives a refusal with a short reason.
- [ ] `messages.py`: the notice of spec section 6, the refusal of section 9, the warning of
      section 7, and the messages for an unknown source and an event not handled, in the
      spec's wording; a function that measures a string in UTF-16 code units; the cap, 10,000.
- [ ] `transcript.py`, the part phase 1 needs: read a transcript line by line (a missing
      file is empty, an unfinished last line is ignored, any other line that is not a JSON
      object raises); find the latest compaction boundary (`type` `system`, `subtype`
      `compact_boundary`); list hook output strings (`type` `attachment`, `attachment.type`
      `hook_additional_context`, `attachment.content` a list of strings, else raise); and
      find a string beginning with a package's wrapper opening tag after the boundary.
- [ ] `hooks.py`, the session start: read the input (a JSON object with
      `hook_event_name`, and `source` and `transcript_path` on a session start, else raise);
      by source, emit the wrapper or nothing; refuse an unknown source and any event but
      `SessionStart` and `UserPromptSubmit`; measure the text against the cap. The output is
      the JSON of spec section 3, with `hookSpecificOutput.hookEventName`. Until phase 2,
      `UserPromptSubmit` emits nothing.
- [ ] `cli.py`: `hook PACKAGE` reads standard input, writes the JSON to standard output and
      exits 0, or exits 1 with a traceback on a failure. `test` runs `checks.py`.
- [ ] Tests for this phase, in `checks.py` (below).

#### Acceptance Criteria

- [ ] Every check below passes in `test`, and `uv sync --locked` and the existing four
      checks still pass.
- [ ] Porch's build and tests checks, and the GitHub workflow, run the adapter's install and
      `test`. [SC 15]

#### Test Plan

Each is a named function in `checks.py`. The spec's success criteria (SC, numbered in the
order the spec lists them, 1 to 21) and test scenarios (TS) it covers are in brackets.

- `check_wrapper_on_every_valid_fixture`: for each valid fixture in the manifest, built with
  `fixtures._built`, and each of `startup`, `clear` and `compact`, the output's
  `additionalContext` equals the bytes of `expected/wrapper.txt`, `hookEventName` is
  `SessionStart`, and `systemMessage` is the notice with that package's name, steward, claim
  and path. [SC 1; TS 1]
- `check_resume_and_fork`: for both sources, transcripts holding no wrapper; this package's
  wrapper after the boundary; this package's wrapper only before the boundary; only another
  package's wrapper; the wrapper's text only inside a tool result; the wrapper's text only in a
  user's typed message. Only the second emits nothing. [SC 2, SC 6; TS 2]
- `check_unknown_source_and_event`: source `sideways` and event `PreToolUse` each give no
  text and a `systemMessage`. [SC 3]
- `check_bad_hook_input`: input that is not JSON, not an object, or without
  `hook_event_name`, `source` or `transcript_path`, run as a subprocess, exits 1 with nothing
  on standard output. [SC 3; TS 11]
- `check_refusals`: every invalid fixture gives no text and a refusal naming each rule in its
  manifest `rules`; every unsupported-version fixture names its version; a path that does not
  exist, and a folder whose `.mcp.json` is nested too deeply (built in the test), are refused.
  [SC 9; TS 12]
- `check_size_cap`: a package built with a body of 4,500 characters outside the Basic
  Multilingual Plane is valid, renders a wrapper of at most 10,000 code points and more than
  10,000 UTF-16 units, and is refused with no text. The longest message of every kind the
  adapter can show (the notice, each kind of refusal, the warning, the unknown source, the
  event not handled), built from a 64-character name, a 100-character steward, a
  4,096-character path and every rule identifier, is measured under the cap. [SC 10; TS 12]
- `check_transcript_reading`: a missing transcript is read as empty (a resume emits); an
  unfinished last line is ignored; a non-JSON line and a hook output entry whose `content` is
  not a list of strings each make the run exit 1. [SC 8; TS 10]
- `check_hook_writes_nothing`: `hook` run as the configured command would run it (a
  subprocess through `uv run --no-sync --offline`, `python -B`), with its working directory,
  the transcript's directory and the package's directory each a fresh temporary directory, for
  a startup and a resume; all three directories are unchanged afterwards. [SC 14; TS 15]
- The `test` command blocks the network before any check runs. [SC 15]

### Phase 2: The reminder at a user message

**Dependencies**: Phase 1

#### Objective

`hook PACKAGE` on `UserPromptSubmit` places the reminder exactly as spec section 7 says, and
the warning when there is no placement.

#### Files to Create / Modify

- Modify `claude-code-adapter/claude_code_adapter/transcript.py`, `hooks.py`, `checks.py`.

#### Deliverables

- [ ] `transcript.py`: the window (after the latest boundary; before the first entry whose
      `promptId` equals the hook's `prompt_id`, or to the end when there is none); the latest
      placement of a package (wrapper or reminder opening tag, in hook output strings); the
      start of the count (the entry after a wrapper's entry, or the nearest user entry before
      a reminder, which must be in the window: a reminder with no user entry before it in the
      window is a failure, since Claude Code writes a prompt before its hook outputs); the
      package's own placements left out of the count, which matters after a reminder because
      the reminder's own entry lies inside the counted range; counted text by the shapes of spec section 7, raising on a user or
      assistant entry, or a block of a counted kind, whose fields do not have those shapes;
      entries with `isSidechain` true are skipped.
- [ ] `hooks.py`: `UserPromptSubmit` requires `prompt_id` and `transcript_path`; emits the
      reminder when the count is at least four times the interval; with no placement, emits
      the warning when the count over the window reaches that, and nothing otherwise.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] Every check of phases 1 and 2 passes, and so do the existing four.

#### Test Plan

- `check_first_reminder_on_every_valid_fixture`: for each valid fixture, a transcript with
  its wrapper and counted text of four times its interval less one character gives nothing,
  and one more character gives exactly `expected/reminder.txt`, with `hookEventName`
  `UserPromptSubmit`. This includes `bounds-maximum-lengths`, whose interval of 1,000,000
  tokens needs two transcripts of about four megabytes; it is the only end-to-end test of the
  largest interval, and the time it adds is reported with phase 2's commit. [SC 4; TS 3]
- `check_own_reminder_not_counted`: after a reminder of known length, the next reminder falls
  exactly four times the interval after the user message the reminder went with, counting
  that message and not the reminder; one character less gives nothing. [SC 4; TS 4]
- `check_reminder_without_prompt`: a transcript whose window holds a reminder with no user
  entry before it makes the run exit 1. [SC 8; TS 10]
- `check_count_restarts`: after a reminder the count starts again, and the user message the
  reminder went with is counted toward the next; a wrapper placed after a compaction starts it
  again too. [SC 4; TS 4]
- `check_what_is_counted`: the same number of characters, spread over a string prompt, text
  blocks, a string tool result, a tool result of text blocks, assistant text, thinking, a tool
  call's input as compact JSON, and another package's wrapper, gives the same decision at the
  threshold; metadata, an entry of another kind, an image block and an entry with
  `isSidechain` true add nothing. [SC 4; TS 5]
- `check_window`: the prompt being submitted is not counted; another package's reminder
  written after the current prompt's entry does not change the decision; with the current
  prompt's entry absent, the window runs to the end of the file. [SC 5; TS 6]
- `check_two_packages_at_one_boundary`: both due, both emit; only the first due, and its
  reminder would take the second past its interval: the second emits nothing at this
  boundary and emits at the next. [SC 5; TS 7]
- `check_interval`: a package built with `every-tokens: 1000` is due at 4,000 characters and
  not at 3,999. [SC 4; TS 8]
- `check_no_placement`: with no placement in the window, nothing below four times the
  interval, and above it the warning with no text. [SC 7; TS 9]
- `check_reminder_reading_failures`: a user entry whose content is a number, an assistant
  text block without `text`, and a tool result whose content is neither a string nor a list
  each make the run exit 1. [SC 8; TS 10]
- `check_bad_prompt_input`: a `UserPromptSubmit` input without `prompt_id` exits 1. [SC 3;
  TS 11]
- `check_hook_writes_nothing` is extended to a user message.

### Phase 3: Several value systems and the printed configuration

**Dependencies**: Phases 1 and 2

#### Objective

`preamble PACKAGE...` places the preamble by the rule of spec section 8, and
`config PACKAGE...` shows what is being installed and prints the configuration of spec section
10, with commands that pass every path safely through a shell.

#### Files to Create / Modify

- Create `claude-code-adapter/claude_code_adapter/configuration.py`.
- Modify `claude-code-adapter/claude_code_adapter/cli.py`, `hooks.py`, `transcript.py`,
  `checks.py`.

#### Deliverables

- [ ] `hooks.py` and `transcript.py`: the preamble, for a session start only, on the wrapper's
      rule, recognised by a hook output string beginning `<value-systems>` and a line feed; a
      refusal when any package is refused, two share a name, or the text is over the cap.
- [ ] `configuration.py`: refuse a path holding a line feed or a carriage return, or longer
      than 4,096 characters, then a path that does not exist, then an invalid package, printing
      the checker's description of each failure, then a second package with a name already
      given; make each path absolute; print the details of
      spec section 9 for each package on standard error; print the JSON of spec section 10 on
      standard output: no `matcher`, a preamble entry first when there are two or more, a
      timeout of 30 on every entry; each command is `uv run --no-sync --offline --project
      <adapter> python -B -m claude_code_adapter <hook|preamble> <packages>`, with each path
      quoted by `shlex.quote`.
- [ ] `cli.py`: `preamble` and `config`. `config` exits 1 with the reason on standard error
      and nothing on standard output when it refuses.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] Every check of phases 1 to 3 passes, and so do the existing four.
- [ ] One live smoke check before the commit: `config` on a temporary copy of
      `example-islam`, the output given to an interactive session with `--settings`; the
      notice is on screen and the model names the value system. A shape Claude Code does not
      accept is found here and not after phase 4. The other live checks stay in phase 4.

#### Test Plan

- `check_preamble`: two packages give the preamble with their names in the order given at a
  startup; a resume whose transcript holds a preamble after the boundary gives nothing; one
  that holds it only before the boundary gives it; a user message gives no text and a
  message. [SC 11; TS 13]
- `check_preamble_refusals`: packages with 64-character names, built in the test, as many as
  it takes for the rendered preamble to pass 10,000 UTF-16 units, are refused as over the cap,
  and one fewer is accepted; the count is found by rendering, not fixed in the test. A list with
  an invalid package and a list with two equal names are refused. [SC 10, SC 11; TS 12]
- `check_config_shape`: for one package, `SessionStart` and `UserPromptSubmit` each have one
  entry and there is no preamble; for three, `SessionStart` has the preamble first and then
  the three in order; there is no `matcher`; every timeout is 30; standard output parses as
  JSON and holds nothing else; standard error holds each package's name, description,
  version, steward and claim, path and models. [SC 12; TS 14]
- `check_config_refusals`: an invalid package, two packages with one name, a path with a line
  feed, a path with a carriage return, a path of 4,097 characters and a path that does not
  exist each exit 1 with nothing on standard output. For the invalid package, standard error
  holds the code and message of each of the checker's failures. [SC 12; TS 14]
- `check_quoting`: for strings holding spaces, single and double quotes, `$`, backticks,
  semicolons, a leading hyphen and non-ASCII letters, `sh -c 'printf "%s\0" <quoted>'` gives
  back the string exactly, as one argument. [SC 13; TS 14]
- `check_config_commands_run`: copies of a valid fixture in directories named with each of
  those characters; each printed `SessionStart` command, run through `sh -c` with a startup
  input on standard input, emits that fixture's expected wrapper. One run is made from a
  working directory holding an unrelated `pyproject.toml` and `.python-version`, with
  `VIRTUAL_ENV` set to another environment, as a user's own project would be. [SC 13; TS 14]
- `check_hook_writes_nothing` is extended to `preamble`. [SC 14; TS 15]

### Phase 4: README and the live checks

**Dependencies**: Phases 1 to 3

#### Objective

A public README that says plainly what the adapter does and does not do, a row for it in the
root README, and the six live checks of spec section 12 run and recorded.

#### Files to Create / Modify

- Create `claude-code-adapter/README.md`.
- Modify `README.md` (root): one row in "Where things are".

#### Deliverables

- [ ] `claude-code-adapter/README.md`, covering every point of spec section 11:
  - what the adapter does, and that it does not make Claude Code a conforming host;
  - the placement, stated plainly: the wrapper goes into the conversation and not into the
    system prompt; what was observed of where a hook's text reaches the model (a system
    message after the user's first message, with Claude Code's own label); that a plugin's
    output style arrives in the same place; and that the launch flag
    `--append-system-prompt-file` does reach the system prompt, with why this adapter does
    not use it;
  - installing: a checkout, `uv`, running `config`, where to put the configuration (the
    user's own settings or a project's local settings) and where not to (a project's shared
    settings), and removing it; that the adapter writes no file, while `uv` keeps its own
    environment in the adapter's directory and its own cache; that a `UV_PROJECT_ENVIRONMENT`
    set in the user's environment would point the hooks at another environment;
  - the departures: the compatibility note's five, linked; a reminder repeated when it is not
    yet in the transcript; the count as an estimate; the placement above; and, with several
    value systems, that a preamble refused for its size leaves the wrappers placed without
    it, with the refusal on screen;
  - what Claude Code still does not do with the adapter in place;
  - the results of the live checks, with the Claude Code version, the mode and the date, and
    what was not tried.
  It is public: no issue numbers, account details or private remarks, and no quoted copy of a
  normative text (it links to `spec/prompts/`).
- [ ] The root README's row names `claude-code-adapter/` and says what it is in one line.
- [ ] The six live checks of spec section 12, run with temporary copies of packages, in a
      scratch working directory outside the repository, interactive sessions driven through
      `tmux`. The results go in the README and in the review. A check that cannot be run goes
      to the architect before the phase is committed.
- [ ] Two measurements, reported in the review: the time `hook` takes to read a 50-megabyte
      transcript built from the observed shapes, and the time a hook command takes end to end
      on an empty transcript, which is the delay a user feels at each prompt for each value
      system.

#### Acceptance Criteria

- [ ] The README covers each point above; no tracked file says the adapter makes Claude Code
      a conforming host (checked by searching the tree and the pull request text). [SC 16]
- [ ] The root README lists the directory. [SC 17]
- [ ] `git diff main --stat` shows nothing under `spec/`, `values/`, `reference/` or
      `browser/`. [SC 18]
- [ ] All six live checks are recorded with version, mode and date. [SC 19, SC 20]
- [ ] Every finding about the standard or the compatibility note has been sent to the
      architect. [SC 21]

#### Test Plan

The live checks are the test plan:

1. Interactive: `example-islam` loaded from a temporary copy with `--plugin-dir` (with a
   `.claude-plugin/plugin.json` added to the copy), the configuration from `config` given to
   the session with `--settings`; the model names the value system and its steward, and the notice is on
   screen.
2. From the requests Claude Code records in the transcript: where the wrapper and a reminder
   reach the model, interactive and print mode.
3. A temporary copy of `plain-speaking` with `every-tokens: 1000`: no reminder before 4,000
   characters, one after, and none again at the next prompt.
4. `resume`, `fork`, `clear` and `compact`: what the transcript and the request hold after
   each, and that the wrapper is in the conversation once.
5. Two packages: the order in which the preamble and the wrappers reach the model.
6. A temporary invalid copy: the refusal on screen, interactive.

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| The checker's private `fixtures._built` changes. | Low | Low | The tests fail at once, and the adapter's own code does not use it. |
| The transcript shapes differ in the interactive mode, or in a later version. | Medium | Medium | The live checks read real interactive transcripts before phase 4 is committed. The README records the version. |
| A hook through `uv run` is slow. | Low | Medium | Measured in phase 4. If it approaches the timeout, the architect hears before anything changes. |
| The root README, porch's checks or the workflow are changed by other projects at the same time. | High | Low | One line or step each; a conflict is resolved at merge. |
| A live check costs model calls on the owner's account, which showed 80% of its weekly limit used on 2026-12-16. | Certain | Low | The smallest model, short prompts, the one smoke check in phase 3 and the six checks in phase 4, and nothing else. |

## Documentation Updates

- `claude-code-adapter/README.md` (new, phase 4).
- Root `README.md`: one row (phase 4).
- `.github/workflows/checks.yml`: its comment (phase 1).
- In the review phase, with the `update-arch-docs` skill: `codev/resources/arch.md`
  (repository layout, checks porch runs now five commands, Verified-Wrong Assumptions on where
  hook text and an output style reach the model) and `arch-critical.md` (the tests fact);
  `lessons-learned.md` (check a "cannot" against the tool's own flags before it reaches the
  owner).
- Nothing under `spec/`. The architect is collecting the compatibility note's corrections.
