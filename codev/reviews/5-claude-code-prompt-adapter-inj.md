# Review: Claude Code prompt adapter — a package's prompt and reminder through hooks

## Summary

`claude-code-adapter/` is a Python program that supplies a values package's wrapper, reminder
and preamble to Claude Code through its `SessionStart` and `UserPromptSubmit` hooks. It keeps no
state: each hook run reads the package through the checker and reads the session's transcript.
It refuses what the checker refuses and any text over Claude Code's cap, and prints a hook
configuration that the user installs. Four plan phases, one commit each. The adapter's 25 checks
run in porch and in the GitHub workflow. All six live checks of spec section 12 were run in real
sessions, and no code changed as a result. The live checks found four facts that bear on the
compatibility note (below).

## Spec Compliance

The criteria are the spec's Success Criteria, in the spec's order. "Run" means run again on the
final tree for this review: porch's build and five test commands passed, 25 of 25 adapter checks
in 35 seconds wall time for all five, on macOS. A check named in brackets is in
`claude-code-adapter/claude_code_adapter/checks.py`.

Offline, by the adapter's tests:

- [x] **SC 1: the wrapper on `startup`, `clear` and `compact` for every valid fixture, byte for
  byte, with `hookEventName` and the notice.** 55 of the 56 valid fixtures. The 56th,
  `valid/limits-in-code-points`, renders a wrapper of 15,800 UTF-16 code units, and section 5
  requires its refusal. The check expects exactly one such refusal, so a second one fails it.
  Section 5 governs here: SC 1 did not foresee a valid fixture over the cap.
  [`check_wrapper_on_every_valid_fixture`] (Phase 1)
- [x] **SC 2: `resume` and `fork` place the wrapper only when none is held after the latest
  compaction boundary.** Ten transcripts, including a wrapper held only before the boundary and
  a subagent's boundary after the wrapper. [`check_resume_and_fork`] (Phase 1)
- [x] **SC 3: an unknown source or event gives no text and a `systemMessage`. Bad hook input
  exits 1.** [`check_unknown_source_and_event`, `check_bad_hook_input`,
  `check_bad_prompt_input`] (Phases 1 to 3)
- [x] **SC 4: the reminder at four times the interval, by the rules of section 7.** Each valid
  fixture is tested one character under its threshold and at its threshold, against its
  `expected/reminder.txt`. The tests also cover the user message a reminder went with, the
  package's own reminder left out of the count, the count restarting, every counted and
  uncounted shape, and `every-tokens`.
  [`check_first_reminder_on_every_valid_fixture`, `check_own_reminder_not_counted`,
  `check_count_restarts`, `check_what_is_counted`, `check_interval`] (Phase 2)
- [x] **SC 5: hook output written after the current prompt's entry does not change the
  decision.** [`check_window`, `check_two_packages_at_one_boundary`] (Phase 2)
- [x] **SC 6: a wrapper's text outside a hook output entry is not a placement.** Tested inside a
  tool result (string and text block), typed by the user, and in a subagent's entry.
  [`check_resume_and_fork`, `check_no_placement`] (Phases 1 and 2)
- [x] **SC 7: with no placement, no reminder, and the warning only from the threshold.**
  [`check_no_placement`] (Phase 2)
- [x] **SC 8: a missing transcript is empty, an unfinished last line is ignored, anything else
  unreadable exits 1.** [`check_transcript_reading`, `check_reminder_reading_failures`,
  `check_reminder_without_prompt`] (Phases 1 and 2)
- [x] **SC 9: every invalid fixture is refused, naming each rule in its manifest; every
  unsupported-version fixture names its version; a missing path is refused; no text for any.**
  188 invalid and 4 unsupported-version package fixtures, plus a `.mcp.json` nested too deep to
  judge. [`check_refusals`] (Phase 1)
- [x] **SC 10: a wrapper within 10,000 code points and over 10,000 UTF-16 units is refused, a
  preamble over the cap is refused, and the longest message of each kind is under the cap.**
  The longest message of each of 14 kinds is measured under the cap. One kind is unbounded: an
  unsupported version is named in full, and the frontmatter allows a version string of
  thousands of digits. A message over the cap is a failure (`MessageOverCap`, exit 1). It is
  never emitted or cut short. That such a message fails is tested.
  [`check_size_cap`, `check_preamble_refusals`] (Phases 1 and 3)
- [x] **SC 11: `preamble` names two packages in order, on the wrapper's rule.**
  [`check_preamble`] (Phase 3)
- [x] **SC 12: `config` prints the configuration of section 10 for one package and for three,
  refuses what it must with nothing on standard output, and shows the details on standard
  error.** For an invalid package, standard error holds each of the checker's failures.
  [`check_config_shape`, `check_config_refusals`] (Phase 3)
- [x] **SC 13: each printed command passes every path as one argument through a POSIX shell.**
  Spaces, both quotes, `$`, backticks, semicolons, a leading hyphen, a backslash and non-ASCII
  letters, each round-tripped with `printf`. Each is also run end to end, once from a working
  directory set up as a user's project with `VIRTUAL_ENV` set elsewhere.
  [`check_quoting`, `check_config_commands_run`] (Phase 3)
- [x] **SC 14: a run of `hook` or `preamble` creates no file.** The printed command is run
  through `sh -c` for a startup, a resume, a user message and the preamble. The working,
  transcript and package directories are unchanged afterwards. `uv`'s own cache is outside the
  check, and the README says so. [`check_hook_writes_nothing`] (Phases 1 to 3)
- [x] **SC 15: the tests run in porch's tests check and in the GitHub workflow, beside the
  existing four, and pass with the network blocked.** Porch: run at every phase and for this
  review. GitHub: the workflow's first run on this branch, on pull request 8 at `5a17144`,
  passed on Ubuntu, and the adapter's step printed "all 25 checks passed". It passed again at
  `fa4b100`, the head the reviewers read. The network is blocked in the test process
  and in every subprocess the tests start with `run_module`. The checks that run the exact
  printed command cannot add the block. They rely on `--offline` and on the adapter having no
  network code. (Phase 1)

Documents:

- [x] **SC 16: the README covers every point of section 11, and nothing claims the adapter makes
  Claude Code a conforming host.** Searching the diff for "conform" finds only statements that
  it does not, and the pull request text was written to the same rule. (Phase 4)
- [x] **SC 17: the root README lists the directory.** One row in "Where things are". (Phase 4)
- [x] **SC 18: nothing under `spec/`, `values/`, `reference/` or `browser/` changed.** Run:
  `git diff --name-only origin/main...HEAD` lists no file under any of them. (All phases)

Live, in real Claude Code sessions:

- [x] **SC 19: each of the six checks of section 12 run and recorded with version, mode and
  date.** In the README's "Tried in real sessions" and in the next section. No check had to go
  to the architect as impossible. (Phase 4)
- [x] **SC 20: the model names `example-islam` and its steward, the notice is on screen, and a
  reminder is placed after the interval, not before and not twice.** (Phase 3 smoke check and
  phase 4)
- [x] **SC 21: every finding that bears on the standard or the compatibility note has gone to
  the architect.** The cap and `valid/limits-in-code-points` in phase 1, the cap probe in
  phase 1, the phase 4 results. The architect asked for them to be written up here as well,
  under "Findings for the compatibility note". (Phases 1 and 4)

### The live checks

Run on 2026-12-17 between 01:36Z and 01:50Z, with Claude Code 2.1.351 and Haiku 5.5 on macOS
27.3. Interactive sessions were driven through `tmux`, and print-mode sessions ran with
`claude -p`, in scratch directories outside the repository, on temporary copies of packages.
Where the texts reached the model was read from the requests Claude Code records in its
transcript.

| # | Check | Mode | Result |
|---|---|---|---|
| 1 | `example-islam` as a plugin (`--plugin-dir`), with the adapter (`--settings`) | Interactive | The notice was on screen. Asked, the model named `example-islam` and The values.md project. The plugin's tool was listed. |
| 2 | Where the wrapper and a reminder reach the model | Interactive and print | In system-role messages after the user message they go with, with Claude Code's labels. Never in the system prompt. After a compaction, the wrapper came in the system-role message after the summary and the next prompt. |
| 3 | Reminders at an interval of 1,000 tokens | Interactive | None at 3,692 characters, one at 4,297, none at the next message. |
| 3 | The same | Print | One at 4,288 characters, none at the next message. |
| 4 | Resume, before and after a compaction | Interactive | Nothing placed again. One wrapper. |
| 4 | `/compact`, and an automatic compaction (`trigger` `auto`) | Interactive | The wrapper placed again after the boundary. One wrapper. |
| 4 | `/clear` | Interactive | A new transcript, with the wrapper placed. One wrapper. |
| 4 | `/branch` | Interactive | Nothing placed again. One wrapper. |
| 4 | `--fork-session` | Interactive and print | No transcript file when the hooks ran, so the wrapper was placed again with the notice. Claude Code dropped the identical copy. One wrapper. |
| 4 | `--fork-session` after an edit to `VALUES.md` | Print | Two wrappers, the old and the new. |
| 5 | Two packages | Interactive | At startup: preamble, first, second. After `/clear`: second, first, preamble. |
| 6 | An invalid package | Interactive | The refusal on screen at the start and at each message, naming the rule. The message was answered. |

The phase 3 smoke check (2026-12-17 01:36Z, same version and model, interactive) gave the same
result as check 1, with the configuration from `config` given through `--settings`. The
`SessionStart` hook took 287 ms, and the working folder was left empty.

**Model use.** Phase 4's six checks used 29 short Haiku prompts and 2 compactions. Three of the
prompts were wasted: importing a script reran the print-mode check. The plan described the live
checks as short sessions, seven counting phase 3's smoke check, and this is more use than that
description suggested. Outside phase 4, phase 3's smoke check used one session. Phase 1 used one
print-mode session for the cap probe, which the architect allowed beforehand.

**Timings**, on an Apple M5 Pro at a load of about 3.5, with the command as `config` prints it:
`SessionStart` median 0.166 s, and `UserPromptSubmit` with an empty or missing transcript 0.157 s
(15 runs each). A 50,000,906-byte transcript of 19,286 lines took 0.328 s (median of 7), with a
peak child memory of 252 MB. In the live sessions Claude Code recorded `SessionStart` hook
durations of 160 to 210 ms. With five sessions starting at once they were about 760 to 810 ms.

### Findings for the compatibility note

Worded to be lifted into `spec/compatibility.md`. This project changes nothing under `spec/`.
Each was observed with Claude Code 2.1.350 or 2.1.351 on macOS, and the version is named.

1. **Where hook text reaches the model.** The text a hook returns as `additionalContext` reached
   the model in a system-role message placed after the user's first message. Claude Code
   prefixed it with `SessionStart hook additional context: ` (or
   `UserPromptSubmit hook additional context: `). No `<system-reminder>` tag was seen around
   it. Interactive and print mode were the same (2.1.351). The note says the text is wrapped in
   a system reminder at the start of the conversation.
2. **Order with several hooks.** With two packages, the texts reached the model in the order the
   hooks finished. One session start gave preamble, first, second. The next, after `/clear`,
   gave second, first, preamble (2.1.351, interactive). Part 10's order cannot be promised by a
   hook adapter.
3. **Which session starts keep the text.** A resumed or branched (`/branch`) conversation keeps
   the wrapper. A compacted one loses it, and `SessionStart` runs again with source `compact`.
   An automatic compaction behaves as `/compact` does (2.1.351, interactive).
4. **`--fork-session`.** The transcript file does not exist yet when the fork's `SessionStart`
   and first `UserPromptSubmit` hooks run, so a hook cannot see that the forked conversation
   already holds its text. Claude Code dropped a hook text identical to one already in the
   conversation and kept a different one beside the old (2.1.351, interactive and print).
5. **What the cap counts.** A hook text of 6,030 code points and 12,030 UTF-16 code units was
   replaced by a `<persisted-output>` notice, saved to a file, with a preview of about 2KB,
   and its end never reached the model. The size Claude Code reported, 11.7KB, matches the
   UTF-16 count and not the UTF-8 size, at least 24,030 bytes. So the cap counts UTF-16 code
   units (2.1.351, print).
   Consequence: `valid/limits-in-code-points`, a valid package, renders a 15,800-unit wrapper
   that no hook can place.
6. **A plugin's output style** does not reach the system prompt. A forced style
   (`keep-coding-instructions: true`) arrived in a system-role message after the first user
   message, under `# Output Style: <plugin>:<style>` (2.1.350, print). The note's table lists it
   as reaching the system prompt.
7. **`--append-system-prompt-file`** reaches the system prompt: the text is the last block,
   byte for byte, with no framing (2.1.350, interactive and print). A resume or fork without
   the flag keeps it. A `/compact` on such a resume drops it.
8. **`systemMessage`** shows on screen in an interactive session, as
   `SessionStart:startup says: <message>` and `UserPromptSubmit says: <message>` (2.1.350).

## Deviations from Plan

### Phase 1

- A refusal names a package by its name only when the package is valid, and by its path
  otherwise. Spec section 9 says the name "when it could be read". The adapter takes a name as
  read only from a valid package, so that a long name in a broken file can never reach a
  message.
- An unsupported version is named in full, so that message can exceed the cap (SC 10 above). It
  is a failure (`MessageOverCap`, exit 1), the simplest deterministic option.
- `valid/limits-in-code-points` is refused by the cap (SC 1 above). This went to the architect,
  who allowed one live probe of what the cap counts (finding 5).
- Commits from `6b63cee` on carry no `Co-Authored-By` line, by the owner's standing
  instructions. The earlier commits on the branch carry one.

### Phase 2

- A reminder with no user entry before it in the window is a failure (`Unreadable`, exit 1). The
  plan named the case after review, and this is the option chosen.
- Entries are read for their shape across the whole window and nowhere outside it. A malformed
  entry before the latest compaction boundary does not fail the hook.
- Subagent entries (`isSidechain` true) are dropped before the compaction boundary is found, so
  a subagent's boundary never moves the window.
- Claude Code also writes each hook's whole standard output into the transcript, as a
  `hook_success` attachment. Those entries are neither counted nor searched for placements.
- A reminder over the cap has no test: a reminder holds the core, at most 1,500 characters, and
  cannot reach the cap.

### Phase 3

- The printed command runs `python -B -P -m`, where the plan wrote `-B -m`. `-m` puts the
  working directory first on `sys.path`, so a user's project holding a `json.py` would have
  been imported by the hook. `-P` (Python 3.11 or later) stops that.
  `check_config_commands_run` tests it.
- The preamble has no name or path for spec section 9's `"{label}"`, so its refusals read
  `values.md: the preamble was not placed: <reason>.` When several of its packages are refused,
  the first in order is named. Each package's own hook says why it was refused.
- A preamble already placed is recognised by a hook output string beginning `<value-systems>`
  and a line feed, whatever names it holds.
- `config` makes each path absolute with `Path.absolute()`, which keeps symbolic links and `..`
  as given. It checks the line-break and length rules on the absolute path, because that is the
  path the messages carry. The first refusal ends the run, in the form
  `values.md: config refuses "<path>": <reason>.`, and the details are printed only on
  success. A missing version or model list shows as `none`, a model with no `prompt` field
  shows as `required` (the schema's default), and the JSON is printed ASCII-escaped.
- `transcript.py` needed no change, though the plan listed it.
- Not tested: a package path holding bytes that are not UTF-8.

### Phase 4

- `--fork-session` (finding 4): the adapter reads the missing file as an empty conversation, as
  spec section 7 says, and places the wrapper again with the notice. The architect agreed to
  leave the code as it is and to name it in the README as a departure. A reminder due at a
  fork's first message waits for the next one.
- An automatic compaction was reached (`--autocompact` with
  `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`), which the spec's assumptions had left open.

### Review

- The plan's risk table mentioned the owner's account and its usage. That row now says only that
  a live check costs model calls. The earlier wording remains in the branch's history.

### A route considered after the spec was approved

The plan records it. `--append-system-prompt-file` reaches the system prompt (finding 7). It was
rejected for this project because every session would have to be started with the flag. There
is also the gap after an unflagged resume and a compaction. The README describes it so that a
later project can take it up.

## Consultation Feedback

Gemini did not run in any round: its lane was skipped each time because its quota was reached.
No implementation phase had a consultation: this project started with reviews per plan phase
off (`opt_in_reviews: true`). The PR review below is the first consultation of the code.

### Specify Phase (Round 1)

#### Gemini (skipped: quota)
- Not run.

#### Codex (REQUEST_CHANGES)
- **Concern**: transcript shapes undefined; malformed recognised entries unspecified →
  **Addressed**: shapes probed and recorded in Current State; a counted entry of the wrong shape
  fails the run.
- **Concern**: `hookEventName` required; malformed hook input → **Addressed**: section 3.
- **Concern**: format drift or lag can repeat reminders → **Addressed**: accepted as a departure
  in section 7, the README and the Risks table, and covered by live check 3.
- **Concern**: the cap must apply to every string, `systemMessage` included → **Addressed**:
  messages are bounded by construction and measured.
- **Concern**: quoting tests beyond spaces → **Addressed**: section 10 and scenario 14. Line
  breaks are refused, not quoted.
- **Concern**: which live checks are mandatory → **Addressed**: six numbered checks, all
  gating.
- **Concern**: the 50 MB timing test → **Addressed**: a one-off measurement, reported above.

#### Claude (COMMENT)
- **Concern**: `uv run` can re-sync and reach the network → **Addressed**: `--no-sync --offline`.
- **Concern**: section 7 relied on unrecorded shapes → **Addressed**: as Codex 1.
- **Concern**: parallel hooks race against part 10 → **Addressed**: the window ends before the
  current prompt's entry.
- **Concern**: the prompt at a reminder boundary never counted → **Addressed**: the count starts
  at the user message the reminder went with.
- **Concern**: a compaction boundary that cannot be identified → **Addressed**: stated in
  Assumptions.
- **Concern**: the 50 MB scenario → **Addressed**: cut, measured once.
- Smaller points (a malformed line, the over-cap package, the refusal cap,
  `initialUserMessage`, dispatch on `hook_event_name`, wording, editable install) →
  **Addressed**. None rejected.

### Plan Phase (Round 1)

#### Gemini (skipped: quota)
- Not run.

#### Codex (REQUEST_CHANGES)
- **Concern**: `config` must print and test every failure description → **Addressed**.
- **Concern**: `block_network()` does not reach subprocesses → **Addressed**: the Layout states
  the reach. Subprocesses started by the tests call it themselves. The printed-command checks
  rely on `--offline`.
- **Concern**: cap test for every `systemMessage` kind → **Addressed**.
- **Concern**: the empty-transcript timing can be cut → **Rebutted**: kept, as the delay a
  user feels at each prompt.

#### Claude (COMMENT)
- **Concern**: `systemMessage` visibility and config acceptance checked too late →
  **Addressed**: probed before the plan gate, and a phase 3 smoke check added.
- **Concern**: the package's own reminder in the counted range → **Addressed**:
  `check_own_reminder_not_counted`.
- **Concern**: `bounds-maximum-lengths` builds about 8 MB per run → **Rebutted**: kept as the
  only end-to-end test of the largest interval. It added about 0.04 s.
- **Concern**: the 146-package constant → **Addressed**: the count is found by rendering, and
  both sides of the boundary are tested.
- **Concern**: "creates no file" scope → **Addressed**: scoped to the adapter, and the README
  names `uv`'s environment and cache.
- **Concern**: failure descriptions in `config` → **Addressed**: as Codex 1.
- **Concern**: a realistic working directory → **Addressed**: a user's project with
  `VIRTUAL_ENV` set elsewhere. `-P` was added in phase 3 as a result.
- **Concern**: a reminder with no user entry before it → **Addressed**: a failure, tested.
- **Concern**: a refused preamble leaves the wrappers → **Addressed**: a README departure.
- The owner's words quoted in the plan → **Addressed**: paraphrased.

### Review Phase (PR, Round 1)

The reviewers read the tree at `fa4b100`.

#### Gemini (skipped: quota)
- Not run.

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: `claude-code-adapter/uv.lock` records the checker's dependencies, so a change to
  them breaks `uv sync --locked` for the adapter, and nothing says so → **Addressed**: confirmed
  on a scratch copy, where changing the checker's `typer` bound alone made the lockfile stale.
  Recorded in `arch.md`.
- **Concern**: SC 15 cites the workflow passing at an earlier commit than the head →
  **Addressed**: SC 15 now names `fa4b100` too. Only this document and porch's status file
  changed between the two.
- **Concern**: `checks.py` uses the checker's private `fixtures._built` → **N/A** here, since
  nothing under `spec/` may change. Listed under Follow-up Items.
- **Concern**: a comment in `hooks.answer` called `place` the only caller that passes a text,
  and `preamble` passes one too → **Addressed**: the comment is corrected.
- **Concern**: `test` fails without `uv` on `PATH` → **N/A**: the reviewer noted it as
  deliberate. Skipping would leave the printed commands untried.

#### Not reviewed

The commit that answers this round came after it, so no reviewer saw it. It changes one comment
in `hooks.py`, one entry in `arch.md`, and this document. The adapter's 25 checks passed after it.

## Lessons Learned

### What Went Well

- **No state.** No live check needed a change to the code. That includes `/branch`, which
  the spec did not name, and `--fork-session`, whose missing transcript it did not foresee.
  Reading the transcript afresh at each hook left nothing to fall out of step.
- **Probing while specifying.** The first probe session gave the hook entries and their
  order before the spec was written. When both spec reviews asked for the remaining shapes, a
  second round of probes answered them the same day, and Current State recorded each as
  observed.
- **Breaking the code on purpose.** Each phase was checked with deliberate breaks: 10, 25 and 30
  of them in phases 1 to 3. Every one made `test` exit 1, and a no-op control was not caught.
  Breaks that first surfaced as crashes were turned into failures of a named check.
- **An independent oracle.** The wrappers and reminders are compared with the fixtures'
  `expected/` files, and the transcripts are sized by writing a known number of characters,
  never by asking the adapter.

### Challenges Encountered

- **An undocumented file format.** The transcript is Claude Code's own. The adapter reads only
  the shapes observed and fails loudly on any other. A silent misreading would have left value
  systems unreminded with nobody told.
- **Parallel hooks at one boundary.** Sibling hooks could see each other's reminders. Ending the
  window before the current prompt's entry removed the race by construction, which a test can
  pin and a timing argument could not.
- **A hold at the spec gate.** The spec said the adapter could not reach the system prompt. The
  owner asked about `--append-system-prompt-file`, which can. Probes of three routes settled it
  the same evening, and the owner approved the hook design. The claim should have been checked
  before it was written.
- **The cap's unit.** The reference does not say what it counts. The adapter counted the
  stricter way, and one probe confirmed it.

### What Would Be Done Differently

- Check each "cannot" in a spec against the tool's flags and settings before it reaches the
  owner.
- Give the live checks a budget in prompts, count them as they run, and keep session-starting
  scripts behind a main guard. The three wasted prompts came from an import.

### Methodology Improvements

- The builder role asks for the thread file to be committed with the pull request, and the verify
  phase asks for an entry in it on the PR branch. This repository ignores `codev/state/*.md`,
  and the architect's instruction is to leave the thread untracked. The project should say
  which rule holds for the verify entry.
- Porch's review phase runs an `e2e_tests` check written for `npm`. It reports a skip here,
  which is right, but a project whose tests are `uv` commands would read more clearly with that
  check configurable.
- The context refresh at each plan phase worked. The state file carried the receipts, decisions
  and standing orders across, and nothing had to be rediscovered.

## Architecture Updates

- Routed: cold — `arch.md` opening — the repository now also holds the Claude Code adapter.
  "No loader" removed, since the adapter places a package's prompt.
- Routed: cold — `arch.md` "Repository layout" — a bullet for `claude-code-adapter/`.
- Routed: cold — `arch.md`, new top-level section "The Claude Code adapter" — the checker as an
  editable path dependency, the adapter's lockfile going stale when the checker's dependencies
  change, no state, the undocumented transcript, refusals at exit 0, the
  `--no-sync --offline` and `-B -P` command, its tests.
- Routed: cold — `arch.md` "Checks porch runs" — the build check syncs the adapter, and the
  tests check and the workflow run five commands.
- Routed: cold — `arch.md` "Verified-Wrong Assumptions" — corrected: hook text is not seen
  inside a system reminder. It arrives in a system-role message after the first user message,
  behind Claude Code's label, and an output style lands there too. Added: the cap counts UTF-16
  units, parallel hooks arrive in the order they finish, and `--fork-session` has no transcript
  when its hooks run.
- Routed: hot — `arch-critical.md` — the tests fact now names five commands, the adapter's `test`
  included. It replaced the old fact in place, so the file still holds 10 facts.
- Routed: hot — `arch-critical.md` map — "The Claude Code adapter" added, so the map names all ten
  top-level sections of `arch.md`. The file is 30 lines, under its cap of 35.

## Lessons Learned Updates

- Routed: cold — Outside tools and sources — [From 5] Before a document says an outside tool
  cannot do something, check the tool's own flags and settings for the plain route.
  - Applies when: a design rests on a limit of an outside tool; does not apply when: the limit is
    documented.
  - Came from: something that went wrong (the hold at the spec gate).
- Routed: cold — Outside tools and sources — [From 5] Run an outside tool's edge paths live, not
  only its main one.
  - Applies when: code depends on undocumented behaviour of an outside tool; does not apply
    when: the behaviour is documented and versioned.
  - Came from: something that went right (fork and `/clear` showed findings 2 and 4).
- Routed: cold — Outside tools and sources — [From 5] When live checks start model sessions,
  state the budget in prompts, count them as they run, and keep any script that starts a session
  behind a main guard.
  - Applies when: a check starts a model session; does not apply when: checks are offline.
  - Came from: something that went wrong (29 prompts where short sessions were described, 3
    wasted).
- No change to `lessons-critical.md`: the existing hot lesson on re-reading a cited page and
  marking claims documented, observed or inferred already covers the cross-cutting part.

## Flaky Tests

No flaky tests encountered.

## Follow-up Items

- Attaching the adapter's hooks to the collection's marketplace entries (issue #3's
  marketplace file), so that installing a value system in Claude Code also installs its prompt.
  Out of scope per issue #5.
- The compatibility note's corrections (findings 1 to 8). The architect is collecting them.
- `valid/limits-in-code-points` cannot be placed by any Claude Code hook (finding 5). Whether
  the standard or the note should say so is the architect's question.
- A public name for the checker's `fixtures._built`, which the adapter's tests use.
- The tool-result boundary of part 5, which is optional. Claude Code's `PostToolUse` hook may be
  able to carry a reminder there. This was not checked.
- `--append-system-prompt-file` as a second route, for users willing to start sessions with a
  flag (finding 7).
- Not tried: Linux and Windows sessions, the desktop app and the editor extensions, other
  models, three or more value systems, a hook that times out, messages that do not come from
  the user, and whether reminders change what the model does in a long conversation. Not
  tested: a package path holding bytes that are not UTF-8.
