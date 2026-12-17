# Review: The values collection — a browser and a submission flow for `values/`

## Summary

The collection around `values/` was built in five phases: the collection rules and the
submission check; the website's pages; search, filters and the defences against hostile text;
the Claude Code marketplace file and the `publish` workflow; and the policy, the contributing
guide and the pull request template. A new program in `browser/` reads `values/` only through
the standard's checker. On the final tree porch's build check and its eight test commands
pass, including the browser's 39 tests, and so do both jobs on GitHub. The pull request's
first run on GitHub found the standard's checker crashing on a deeply nested `.mcp.json`
under the runner's Python. This project fixed that in the checker, outside its planned scope,
on the architect's decision. Every success criterion is accounted for below. The four that need the owner's administrative action or a merged
`main` are reported as not verified. One rule, C6, was added after the plan was approved, on
the architect's decision, and waits for the owner's ruling.

## Spec Compliance

The criteria are the spec's Success Criteria, in its order. "Run" means run again on the final
tree for this review: head `0a3814c`, last code commit `027a53c`, on 2026-12-17 (UTC). The
browser's tests are named as in `browser/values_browser/tests.py`.

Documents

- [x] **The policy is one document, states parts 2, 3, 5, 6 and 7 as approved, and is linked
  from the root README, the contributing guide and every page.** `POLICY.md`. The root README
  has a row for it, `CONTRIBUTING.md` links it in its first paragraph, and `policy_linked` and
  `footer` check the link on every built page. The reading of "declared" in part 5 (plan,
  settled point 6) went to the owner with the plan and was approved with it. The policy also
  carries rule C6, which the owner has not yet ruled on (Deviations). (Phase 5)
- [x] **The contributing guide covers the seven points of part 8 in order, and a reader with
  only the guide, the policy and the standard can write a package that passes.**
  `CONTRIBUTING.md`, sections 1 to 7 in part 8's order. The cold-reader test ran twice, the
  second time on the final text and rules (Records, below). (Phase 5)
- [ ] **A new pull request opens with the template.** Not verified. The template is
  `.github/pull_request_template.md`. GitHub documents that "Templates are available to
  collaborators when they are merged into the repository's default branch", so it can be seen
  only after the merge, on the first pull request opened in the web interface. This project's
  own pull request was opened with its body given on the command line. (Phase 5; after merge)
- [x] **The licence index says each package is under the licence its own `VALUES.md`
  names.** `spec/LICENSE.md`, with the four examples under MIT. The root README's licence
  paragraph agrees. (Phase 5)

The submission check

- [x] **On a pull request the check runs the standard's four commands, the one-folder rule,
  the collection rules and a trial build, and fails when any fails.** `checks.yml`: job
  `checker` runs the four commands; job `collection` runs `changes` (pull requests only),
  `check values/`, `build`, `marketplace` and `tests`, each a step, so the first failure fails
  the job. The runs on this project's own pull request did all of this: the first failed at
  `tests`, and the run after the checker's fix passed (Records). (Phases 1, 2 and 4)
- [x] **Two folders, or one folder and a file outside `values/`, fail; one folder passes, and
  so does a change with nothing under `values/`.** `one_folder`, 13 cases, including a file
  directly inside `values/`, a rename between folders and within one, and names with a space,
  quotes, a non-ASCII letter and a byte that is not UTF-8. (Phase 1)
- [x] **For each of C1 to C5 a test package breaks that rule alone and is reported by its
  identifier; a package meeting all five passes.** `rule_fixtures` over
  `browser/fixtures/rules.json`, whose expected codes were written by hand. `accepted` passes.
  C6 has its own fixtures (Deviations). (Phases 1 and 5)
- [x] **An invalid package, a later-version package and one whose `.mcp.json` the checker
  cannot judge each fail C1.** `c1-invalid` (which also names an unlisted licence that must
  not be reported), `c1-later-version`, and `could_not_judge`, which writes a `.mcp.json`
  nested 100,000 levels deep at test time and requires `C1:could-not-judge` and exit 2. On
  GitHub's runner the third first failed, because the standard's checker crashed on that file;
  it passes there since the checker's fix in this phase (Records, "This project's pull
  request"). (Phase 1 and review)
- [x] **The four examples pass although `plain-speaking` has neither `version` nor `license`;
  an example declaring a local server fails C3.** Run: `check values/` accepts all four.
  `examples_exemption` asserts `plain-speaking` still lacks both fields and that
  `exempt-example-local-server` fails C3. (Phase 1)
- [x] **The pull request workflow has no write permission and uses no secret.**
  `workflow_permissions` parses `checks.yml` and fails on any write grant, `write-all`,
  `pull_request_target`, a push trigger beyond `main` or a `secrets.` reference, each shown by
  a deliberate break. A fork's pull request is argued under Records. (Phase 1)
- [x] **The collection rules and the build run with the network blocked.** `check`, `build`
  and `marketplace` call the checker's `block_network()` before they read anything.
  `network_blocked` makes a socket call inside the test run and requires it to fail.
  (Phases 1, 2 and 4)

The browser

- [x] **Building from `values/` gives a list page and one page per package, with nothing else
  running.** Run: `index.html`, four `values/<name>/index.html` and two files in `assets/`.
  `site_pages_exist`. (Phase 2)
- [x] **The list shows part 9's fields; search covers name, description, steward, tradition
  and tags; filters cover tradition, language and claim; traditions differing only in case are
  one group.** `list_fields_and_order`, `filter_keys` (`Islam` and `islam` are one choice),
  and the check by hand in a browser (Records). (Phases 2 and 3)
- [x] **With scripts off, the list shows every package and every page shows part 9.**
  `no_script_content` finds every fact of `site.json` in the delivered HTML.
  `controls_hidden_without_script` checks the filter controls are delivered hidden. Turning
  scripts off in the driven browser was not verified; see Records. (Phases 2 and 3)
- [x] **Each package page shows the nine items, and the prompt equals the body the checker
  reads, character for character.** `prompt_is_body` and `core_shown` compare with the
  checker's `Report` for the page fixtures, `values/` and 51 of the standard's valid fixtures
  (`standard_valid_fixtures`). (Phase 2)
- [x] **Each kind of claim has part 3's wording; an `individual` steward address is labelled
  as given and not checked; no mark presents a claim as verified.** `claim_wording`, whose
  search of the site's own templates and strings is itself shown to catch a "verified" badge.
  (Phase 2)
- [x] **The examples' pages carry the examples wording and say no site was checked.**
  `examples_wording`. (Phase 2)
- [x] **The list is in order of name; a package named `index` has its own page and the list
  page stays the list.** `list_fields_and_order`, `addresses` (packages `index` and
  `search`). (Phase 2)
- [x] **A README is linked; bundled texts carry part 6's sentence.** `links`. (Phase 2)
- [x] **A declared server shows its name, address and part 5's sentence; none says it
  connects to nothing.** `tools`. (Phase 2)
- [x] **A declared model shows part 5's fields and the meaning of `required`, `optional` and
  `omit`.** `models`, with an absent value read as `required`, and a model without
  `context-window` or `description`. (Phase 2)
- [x] **The Claude Code instructions name this repository and the package and say what Claude
  Code gets; a single-file package carries the wording for what was seen, and the review
  records it with its date.** `claude_code` checks all three outcomes. Seen on 2026-12-16 with
  Claude Code 2.1.351: such a package installs and gives Claude Code nothing to use (Records),
  so `claude_code_single_file` is `nothing-to-use`. (Phases 2 and 4)
- [x] **A package with markup in every free-text field builds into pages where it is all
  text, and no page loads anything from a package's address.** `hostile_text`, on a package
  written at test time, `csp_present`, and `deliberate_breaks`, which builds with autoescaping
  off and requires the check to catch it. (Phase 3)
- [x] **Every link between pages works when the site is served from a subdirectory.**
  `relative_links`. (Phase 2)
- [x] **Every page has the endorsement line and the three links.** `footer`. (Phase 2)
- [x] **No "try it" link while the chatbot setting is empty; with it set, each page links to
  its own name.** `chatbot_link`. The setting is empty. (Phase 2)
- [x] **No built page is in the repository.** Run: `git ls-files '*.html'` is empty.
  `no_built_pages`. (Phase 2)

The marketplace file

- [x] **`.claude-plugin/marketplace.json` exists, and its `plugins` equal the standard's
  `marketplace` output for `values/`.** `marketplace_matches_checker`. Run: the browser's
  `marketplace values/` output and the committed file are identical (`cmp`). (Phase 4)
- [x] **`claude plugin validate` passes with no warning about a missing description.** Run on
  2026-12-17 at 00:40 UTC, Claude Code 2.1.351, on a copy of the committed file and `values/`:
  "✔ Validation passed", exit 0, with `--strict` as well, and no warning. (Phase 4 and review)
- [x] **A package folder added to a copy of `values/` appears in the file and the site after
  one run.** `added_package`. (Phase 4)

Publishing

- [ ] **A change to `values/` on `main` rebuilds the site and commits the regenerated file,
  with no person involved.** Built, not yet observed. `publish.yml` does it, and
  `publish_permissions` checks its triggers, permissions and the order of its steps. The first
  run after the merge is the observation. Not verified.
- [x] **When a package fails a check, nothing is published and the file is left as it was.**
  `all_or_nothing` and `marketplace_all_or_nothing` show that both commands write nothing on a
  refusal. `publish_permissions` requires both commands before the commit and the upload, with
  no step condition and no `continue-on-error`. Not yet seen in a live run. (Phases 2 and 4)
- [ ] **(owner) GitHub Pages is enabled and the browser is reachable at its address, with the
  date recorded.** Not verified. The address the documents give is
  `https://faithfamilytechnologynetwork.github.io/values.md/`.
- [ ] **(owner) A package added by a merge appears on the published site and in the file on
  `main`.** Not verified. Needs the merge, Pages and the owner's agreement to a test package.

Scope

- [x] **Outside `browser/` the project changes only the listed files.** Run:
  `git diff --name-only main...HEAD` lists `POLICY.md`, `CONTRIBUTING.md`,
  `.github/pull_request_template.md`, the two workflows, `.claude-plugin/marketplace.json`,
  `README.md`, `spec/LICENSE.md`, `spec/compatibility.md`, `.codev/config.json` (porch's
  checks) and Codev records. No package in `values/` changes. One more file under `spec/`
  changes, outside the planned scope: the checker's `rules.py`, in one function, on the
  architect's decision (Deviations).
- [x] **The compatibility note says the repository ships a marketplace file and what
  installing a single-file package does; `consistency` passes.** The two sentences only. Run:
  `consistency` passes.
- [x] **`browser/` holds no reader of `VALUES.md` and no marketplace mapping.** The frontmatter,
  body and core come from the checker's `Report`, a skill's frontmatter from the checker's
  `skills._frontmatter`, and `plugins` from `values_checker.marketplace.entries`.
- [x] **The generator's tests pass with the network blocked.** Run: `tests`, all 39 pass,
  with the network blocked.

### Records

These are the records of outside tools and checks by hand. They are copied here because
reviewers read only tracked files.

**This project's pull request.** Pull request #7, first run on 2026-12-17 at 00:45 UTC
(event `pull_request`, head `a6bdafe`), on GitHub's Ubuntu runner, where uv used the
runner's CPython 3.14.4. This was the branch's first run on GitHub: `checks.yml` runs on a
push only to `main`. Job `checker` passed. Job `collection`: the one-folder rule judged 86
changed paths, exactly the pull request's 86 files, and held; the browser's `check values/`
accepted the four packages; the trial build and the trial marketplace succeeded; `tests`
failed, in `could_not_judge`.

The failure is in the standard's checker, not in `browser/`. `rules._mcp_failures` turns a
`RecursionError` into "could not judge" only while it parses `.mcp.json`. On the runner the
100,000-level document parsed. The schema check that follows (`rules.py` line 327, then
`schema_failures`) reached jsonschema's `type` keyword, which builds its message with the
instance's `repr`, and that raised "RecursionError: Stack overflow (used 16344 kB) while
getting the repr of an object". So on that interpreter the checker crashes with a traceback
and exit 1, where `spec/README.md` promises "could not judge" and exit 2. It still fails
closed: a pull request carrying such a file fails, and `publish` would publish nothing.
Locally, on CPython 3.14.0 on macOS, parsing gives up between 20,000 and 30,000 levels, so
the guard fires and every test passes.

The architect decided on 2026-12-17 at 00:48 UTC that this pull request fixes it, in
`_mcp_failures` alone, with no pinned Python, no change to any fixture's depth and nothing
wider than `RecursionError` caught. Commit `9e73832` puts the schema check under the same
`RecursionError` guard as the parse, while a `ValueError` is still read as "not JSON" only
while parsing. Checked once by hand with stand-ins for the schema check: a `RecursionError`
there now gives "could not judge", a `ValueError` there still propagates, and an ordinary
`.mcp.json` gives the same result as before. The second run, at 00:51 UTC on head `9e73832`
with CPython 3.14.4, passed both jobs: the one-folder rule judged 87 paths, the pull
request's files, and `tests` passed all 39.

Which path gives "could not judge" for the 100,000-level file: on macOS with CPython 3.14.0,
the parse (observed: before the fix the local run already reported "could not judge", which
only the parse guard could give, and parsing gives up between 20,000 and 30,000 levels); on
the runner's CPython 3.14.4, the schema check (observed: the first run's traceback passes
through `schema_failures`, so the file had parsed). The standard has no fixture of its own for
a deeply nested `.mcp.json`. Its one deep fixture, `valid/metadata-deeply-nested`, is
frontmatter, which the checker reads without recursion. `selftest` has no deliberate break
for this guard. So the browser's `could_not_judge` is the only test of it.

**The Claude Code trial** (phase 4). 2026-12-16 at 23:24 UTC, Claude Code 2.1.351, a fresh
configuration directory, and a copy of `values/` and `.claude-plugin/` added as a local
marketplace. `claude plugin validate` and `validate --strict` on the file: "✔ Validation
passed". `claude plugin install <name>@values-md` for `example-islam`, `plain-speaking` and
`example-principled-pluralism`: each printed "Successfully installed plugin" and exited 0.
`claude plugin details`: `example-islam` lists one MCP server, `ansari`. The other two list
no skills, agents, hooks, MCP servers or LSP servers. Not tried: adding the marketplace from
GitHub, which needs the merged `main`.

**The hook trial behind C6** (phase 5). 2026-12-17 at 00:01 UTC, Claude Code 2.1.351, a fresh
configuration directory. A copy of `plain-speaking` with `version`, `license` and a
`hooks/hooks.json` holding one `SessionStart` command hook was accepted by the browser's
`marketplace` command before C6 existed. Claude Code validated the marketplace, installed the
package, and `plugin details` listed "Hooks (1) SessionStart". Not tried: whether the hook
runs in a session. Documented, read the same day in Claude Code's plugins reference: "The
manifest is optional. Without it, Claude Code loads the components it finds in the standard
layout." The standard layout includes `hooks/hooks.json`, `commands/`, `agents/`,
`output-styles/`, `bin/` and others. In the hooks reference: "Command hooks (`type:
"command"`): run a shell command."

**The check by hand in a browser** (phase 3). 2026-12-16 at about 23:10 UTC, in Chrome: the
search box, each filter, combinations of search and filters, and the "no value system
matches" line all behaved as `site.json` says. No console or content-security-policy messages.
The site built from the hostile package showed its markup as text. Not verified: the pages
with scripts turned off in that browser. As a stand-in, a copy of the site without `list.js`
showed all items and no controls. Whether the site was served under a subdirectory is not
recorded; `relative_links` checks that case.

**The cold-reader test** (phase 5). Run 1, 2026-12-16 at about 23:58 UTC, a fresh agent on
the default model, given `CONTRIBUTING.md`, `POLICY.md` and `spec/` before five clarifications
and before C6, and no programs. It wrote `epictetan-stoic-practice` (`individual`,
`CC-BY-4.0`, a skill, bundled texts and a README; body 4,601 characters, core 1,001). In a copy
of `values/` the browser's `check` accepted it, the standard's checker found it valid, the
build succeeded, and `changes` on a real git branch held (a control that also touched
`README.md` failed, exit 1). Its 18 notes led to five clarifications in `CONTRIBUTING.md`: the
`individual` steward line matched to the policy, a naming example, a lower-case language tag,
a README required only with a server, and that `check` runs the standard's checker first.
Not taken, as beyond the spec: authorship and AI drafting, `spec-version`, how to write a
body, citations, attribution and a further content rule. Run 2, 2026-12-17 at about 00:32 UTC,
a fresh agent on Sonnet, given the same three sources from the committed tree at `027a53c`,
C6 included. It wrote `garden-keeper-ethic` (`individual`, `CC-BY-4.0`, `VALUES.md` and a
README; body 879 characters). The browser's `check` accepted it, `changes` over `main...HEAD`
held, the build succeeded and the standard's checker found it valid. Its notes needed no
change to the guide.

**The server review of `example-islam`** (phase 2). 2026-12-16 at 22:40 UTC, the policy's
review of a declared server, tried on an example. `initialize` answered: server `ansari-mcp`
0.17.3. `tools/list` gave one tool, `answer_islamic_question`, with `readOnlyHint: true` and
the description "Answers questions about Islam including theology, jurisprudence (fiqh),
history, Quranic interpretation (tafsir), Hadith sciences, Islamic law, worship practices,
ethics, spirituality, and contemporary issues. Provides comprehensive answers with citations
from Quran, authentic Hadith, and classical Islamic scholarship. Can handle questions about
specific verses, hadiths, scholarly opinions, historical events, prophets, companions, and
modern applications of Islamic principles." Its one parameter, `question`, is described as
"The question about Islam to be answered. Include as much context and detail as possible. You
can ask about specific Quranic verses, hadiths, Islamic rulings, historical events,
theological concepts, or practical applications. The more context provided, the more
comprehensive and relevant the answer will be." The architect judged that the tool list
passes the review's third step and asked for that parameter's description to be quoted here.
The package's README needs a wording correction, which the architect makes in a separate
pull request of one file, because this project changes no package. The model `example-islam`
declares has not been loaded by a maintainer; the architect carries that item. The owner's
merge of this pull request is how the four examples come under the policy.

**A fork's pull request** (spec test scenario 23). None was run. The argument rests on three
things. First, `workflow_permissions` and `publish_permissions`. Second, `publish` runs only
on a push to `main` or by hand on `main`. Third, GitHub's documentation, read on 2026-12-17 at
00:38 UTC from its source files in the `github/docs` repository: "With the exception of
`GITHUB_TOKEN`, secrets are not passed to the runner when a workflow is triggered from a
forked repository." and "The `GITHUB_TOKEN` has read-only permissions in pull requests from
forked repositories." (included under "Workflows in forked repositories" on the page "Events
that trigger workflows"). The same source also says: "When a first-time contributor submits a
pull request to a public repository, a maintainer with write access may need to approve
running workflows on the pull request." (see Follow-up Items).

**Other GitHub behaviour the workflows rely on.** All of it documented and read on 2026-12-17.
From the `github/docs` sources: "If you specify the access for any of these permissions, all
of those that are not specified are set to `none`." and "When you use the repository's
`GITHUB_TOKEN` to perform tasks, events triggered by the `GITHUB_TOKEN` will not create a new
workflow run", whose exceptions are `workflow_dispatch`, `repository_dispatch` and some
`pull_request` events, so `publish`'s own push starts no run. From docs.github.com, on
concurrency: "`single` (default): At most one job or workflow run can be `pending` in the
concurrency group." and "When a new job or workflow run is queued, any existing `pending` job
or workflow run in the same group is canceled and replaced." On Pages: "The job must have a
minimum of `pages: write` and `id-token: write` permissions."

**Measured.** At head `0a3814c`, the site built from `values/` is 41,026 bytes in 7 files, and
its list page is 6,379 bytes.

## Deviations from Plan

- **Review phase: a fix to the standard's checker, outside this project's planned scope.**
  The spec says this project changes nothing under `spec/` beyond the licence index and two
  sentences of the compatibility note. On the architect's decision of 2026-12-17 (00:48 UTC),
  which lifts that for this one function, commit `9e73832` changes `_mcp_failures` in
  `spec/checker/values_checker/rules.py`: the schema check now sits under the same
  `RecursionError` guard as the parse. The evidence is the first run of this pull request on
  GitHub, whose traceback ends "RecursionError: Stack overflow (used 16344 kB) while getting
  the repr of an object", reached through `schema_failures` (Records).
- **Phase 5: rule C6 was added after the plan was approved.** A package folder may hold at
  its top level only `VALUES.md`, `README.md`, `LICENSE`, `NOTICE`, `.mcp.json`, `skills/` and
  `references/`, compared by name exactly, and the rule applies to the examples. The reason is
  the hook trial under Records: a package the standard calls valid, and that C1 to C5 accept,
  can install a command hook in Claude Code from this repository's marketplace, which is what
  C3 keeps out for servers. The builder found it, held the phase, and the architect decided on
  2026-12-17 at 00:00 UTC, adding `LICENSE` and `NOTICE` at 00:15 UTC after a reviewer pointed
  out that Apache-2.0 asks for them. The architect has put C6 to the owner (item main-9: keep
  or remove, with keep recommended), with the trade-off between an allow-list and a list of
  forbidden entries, and the fact that the standard's own fixture
  `valid/other-entries-ignored` is refused by it. Until the owner answers, the spec and plan
  still say "C1 to C5". On "keep", a dated amendment goes into four places: part 4's table and
  the "C1 to C5" criterion in the spec, and the phase 1 rule list and the
  `standard_valid_fixtures` skip row in the plan. On "remove", C6 is reverted everywhere it
  reaches: `_c6` and its entry lists in `collection.py`, the help text of `check` in
  `cli.py`, the rule list and the skip set of `standard_valid_fixtures` in `tests.py`, the
  C6 cases in `browser/fixtures/rules.json` and their fixture folders (`c6-entry-not-allowed`,
  `c6-licence-files`, `c6-readme-case`, `exempt-example-hooks`), the table row and reading in
  `POLICY.md`, the bullet in step 1 of `CONTRIBUTING.md`, and the table row and paragraph in
  `browser/README.md`; and `POLICY.md` gains one sentence for the maintainer. The standard
  itself is not changed: its part 1 lets a folder carry files for one product, and C6 is the
  collection's own rule.
- **Phase 2, tied to C6: `standard_valid_fixtures`** copies each of the standard's folder
  fixtures without its top-level `expected/` folder, which is the standard's test record and
  not part of the package. It builds 44 file and 7 folder fixtures, and skips four that C3
  refuses and `valid/other-entries-ignored`, which C6 refuses. The plan named skips for C3 and
  C4 only.
- **Phase 4: `publish.yml`** also runs when `spec/` changes, because the checker there reads
  every package and makes the marketplace entries (architect-approved). Its first step refuses
  a run by hand on any branch but `main`, which the plan did not have.
- **Review phase: `publish.yml` also runs when the marketplace file changes.** A pull request
  that changes `.claude-plugin/marketplace.json` and nothing under `values/` passes the
  one-folder rule, and before this change a hand edit merged that way stayed on `main` until
  the next change to `values/`. Now the run after such a merge writes the file again from
  `values/`. `publish_permissions` requires the path, with a deliberate break. Taken from the
  PR review's first round (Codex).
- **Phase 4: the compatibility note's first sentence** says that the shipped file has a
  `description`, so that it cannot be read as having the worked example's warning.
- **Phase 5: `POLICY.md`** also carries part 4's rules table with how each rule is read, a
  section on what a submission may change (plan, settled point 3), an example of the
  `A`-to-`Z`-only case folding with `Ислам` and `ислам`, and the fact that Claude Code fetches
  an installed package again only when its `version` changes.
- **Phase 5: `CONTRIBUTING.md` and `browser/README.md`** judge a branch with
  `git diff -z --name-only --no-renames main...HEAD`. In a scratch repository the two-dot form
  failed the one-folder rule on a path the branch never touched once `main` had moved on.
- **Phase 5: the pull request template** uses absolute links, which a pull request body needs,
  and has a "For the maintainer" block for the dates the policy says the pull request records.
- **Phase 5: `spec/LICENSE.md`.** The section "Public-domain texts bundled inside a package"
  became "Texts bundled inside a package", covering a text under another licence as well, as
  part 6 of the spec allows.
- **Tests not in the plan:** `settings_keys`, `settings_values` and `page_guards`. Exit code 2
  of `check` also means a path that is not a collection, which `browser/README.md` states.

Commits made after their last review round, so unreviewed until the PR round:

- `3f358c9` (the compatibility note's first sentence) and `ad56370` (`publish` on `spec/**`),
  after the phase 4 round.
- `027a53c` (`rules.json` checks both of C6's refusals in the two-entry fixture), after the
  second phase 5 round.

The review phase's own commits (the checker's fix, the review document, and the
marketplace-file trigger after the PR review's first round) are read by the PR review's later
rounds.

## Consultation Feedback

The Gemini lane ran only for the plan. In every other round it was skipped: in the spec round
its command exited with code 3, and from phase 1 on its quota was exhausted. Those rounds are
two-way reviews.

### Specify Phase (Round 1)

#### Gemini
- Skipped (exit code 3). No review.

#### Codex (COMMENT)
- **Concern**: C4 bounds bytes but not the number of files or the depth → **Rebutted**: a
  maintainer reads every pull request, which shows the file count first, and the owner's
  direction is to add no check that is not needed.
- **Concern**: a bundled text under a different licence from the package's → **Addressed**:
  part 6 says the package's licence covers what does not say otherwise, and the browser says
  so above the list of bundled texts.

#### Claude (REQUEST_CHANGES)
- **Concern**: the `organization` examples would show "the organization's own site said so"
  → **Addressed**: a fourth wording for the examples, with a criterion and a scenario.
- **Concern**: the checker's "could not judge" was unhandled → **Addressed**: C1 refuses
  every result but valid, and the build publishes all or nothing.
- **Concern**: "does nothing yet" in Claude Code was untried → **Addressed**: tried in
  phase 4, with wording for each outcome.
- **Concern**: package addresses could collide with site pages → **Addressed**: all package
  pages under `values/`.
- **Concern**: the README requirement was orphaned → **Addressed**: required with a server,
  named in the guide, linked from the page.
- **Concern**: the one-folder rule had no enforcer → **Addressed**: `changes`, with a
  criterion and a scenario.
- Smaller points (narrower exemption, the `individual` address, list order, removal, model
  entries, binary files, `spec/LICENSE.md`, dates) → **Addressed**, apart from the dates,
  which are UTC and were kept.

### Plan Phase (Round 1)

All three asked for changes. Every point is answered in the plan's revision at `b176d98`.

#### Gemini (REQUEST_CHANGES)
- **Concern**: `marketplace_file_current` would fail every submission → **Addressed**:
  removed; the file is compared once, by hand, and kept current by `publish`.
- **Concern**: a file directly inside `values/` passed `changes`; `git diff` quotes non-ASCII
  paths → **Addressed**: such a path fails; paths are read with `-z`.
- **Concern**: no frontmatter on an unsupported version; C4 and symbolic links →
  **Addressed**: C2 onwards are judged only after C1 passes (settled point 11).
- **Concern**: the single-file wording must key on "no server and no skill"; scenario 2
  missing → **Addressed**: settled point 12; `standard_valid_fixtures`.
- **Concern**: URL encoding, `<pre>`, model sentences, README lookup, `cwd`, push target,
  concurrency, README licences → **Addressed**.
- **Concern**: cut the content security policy → **Rebutted**: a few lines, with a
  deliberate break. Cut settings validation → **Addressed** in part: Python's own error names
  a wrong key.

#### Codex (REQUEST_CHANGES)
- **Concern**: no trial build or marketplace on pull requests → **Addressed** (phases 2 and
  4).
- **Concern**: permission tests searched text → **Addressed**: the workflows are parsed.
- **Concern**: replacing a non-empty output directory → **Addressed**: `build` refuses an
  existing `--out` (settled point 13).

#### Claude (REQUEST_CHANGES)
- **Concern**: `marketplace_file_current`; no trial build → **Addressed**, as above.
- **Concern**: hostile file names would break a clone on Windows → **Addressed**: written at
  test time.
- **Concern**: `license` and the core section missing from the hostile package; the steward
  link; images and frames → **Addressed**.
- **Concern**: scenarios 2 and 23 → **Addressed**: a test, and the argument under Records.
- **Concern**: licence case; lock-file risk; settled point 6 as the owner's; split the browser
  phase; link tests; drift of the worked example; the token setting → **Addressed**.

### Implement Phase 1 (Round 1)

#### Gemini
- Skipped (quota).

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: C4 reads each file whole before counting its size → **Rebutted**: GitHub
  refuses a file over 100 MB, so the worst case is bounded, and one pass that decodes each
  file once is simpler.
- **Concern**: exit code 2 is also a usage error → **Addressed**: documented (`1c2c569`).
- **Concern**: C4 never tested on an example → **Addressed**: `size_limit` judges the package
  as an example too (`1c2c569`).
- Observations on per-rule guarantees and on what only a live run shows → **N/A**: recorded
  here.

### Implement Phase 2 (Round 1)

#### Gemini
- Skipped (quota).

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: `SKILL_FILES` repeats the checker's order without a pointer; a bare
  `StopIteration` for a skill folder with no file → **Addressed** (`f7cf19f`, with
  `page_guards`).
- **Concern**: the site's path is tied to the collection directory's name; a hard-coded
  asset list; commands shown while `not-tried` → **N/A**: deliberate and documented, updated
  in phase 3, and settled by the phase 4 trial.
- **Concern**: record the site's size and the trial build → **Addressed** here.

### Implement Phase 3 (Round 1)

#### Gemini
- Skipped (quota).

#### Codex (APPROVE)
- No concerns raised.

#### Claude (APPROVE)
- **Concern**: record the check by hand, including a search with a filter → **Addressed**
  (Records).
- **Concern**: case folding is `A` to `Z` only → **Addressed**: `POLICY.md` says so, with an
  example.
- **Concern**: no hostile case of a checked steward address with `&` and `'`; narrow the
  allowed `option value`; `aria-live` on the no-match line → **Rebutted**: optional, and
  the existing checks cover the cases; not taken.

### Implement Phase 4 (Round 1)

#### Gemini
- Skipped (quota).

#### Codex (COMMENT)
- **Concern**: a run by hand on another branch would publish it and push it to `main` →
  **Addressed** (`60bd187`).
- **Concern**: the compatibility note's introduction dates every observation 2026-11-21 →
  **N/A**: outside the two sentences in scope. The new sentence carries its own date and
  version, and the introduction is for the architect's separate corrections to `spec/`.

#### Claude (APPROVE)
- **Concern**: the note's first sentence could read as the shipped file having the warning
  → **Addressed** (`3f358c9`, unreviewed).
- **Concern**: record `validate` on the shipped file → **Addressed**: re-run for this review.
- **Concern**: no check reads the committed file → **Rebutted**: `publish` rewrites it on
  `main`, and `marketplace_matches_checker` pins what the generator writes.
- **Concern**: `publish` ignores `spec/` → **Addressed** (`ad56370`, architect-approved,
  unreviewed).
- **Concern**: a shallow-clone push; no `configure-pages` step → **N/A**: watched on the
  first live run (Follow-up Items).
- **Concern**: `write()` outside the error handler; `_site` not ignored → **Rebutted**: the
  first needs a directory to vanish within a moment, and `_site` exists only in CI. Not taken.

### Implement Phase 5 (Round 1)

#### Gemini
- Skipped (quota).

#### Codex (REQUEST_CHANGES)
- **Concern**: C6 is an unapproved rule → **Rebutted**: the architect decided it, and the
  owner is asked (Deviations). The spec and plan are amended on the owner's word.
- **Concern**: `standard_valid_fixtures` skips a fixture for C6 → **Rebutted**: it follows
  C6, and the test names the fixture it skips.

#### Claude (APPROVE)
- **Concern**: the spec and plan still say C1 to C5 → **N/A**: waits for the owner.
- **Concern**: C6 refuses `LICENSE` and `NOTICE` → **Addressed** (`124804e`).
- **Concern**: name the skipped fixture and the `expected/` stripping → **Addressed**
  (Deviations).
- **Concern**: the two-dot diff in the guide → **Addressed** (`643e5ed`).
- **Concern**: the template prompts for no dates → **Addressed** (`643e5ed`).
- **Concern**: the Pages address is stated before Pages is on → **Rebutted**: the plan asks
  for the address; it stays on the list of things not verified.

### Implement Phase 5 (Round 2)

#### Gemini
- Skipped (quota).

#### Codex (APPROVE)
- No concerns raised.

#### Claude (COMMENT)
- **Concern**: the amendment must reach all four places → **N/A**: noted for the owner's
  answer (Deviations).
- **Concern**: the owner should see the allow-list trade-off → **Addressed**: the architect's
  item states it.
- **Concern**: the cold reader ran before C6 → **Addressed**: run again on `027a53c`
  (Records).
- **Concern**: `rules.json` pinned only one of C6's two messages → **Addressed** (`027a53c`,
  unreviewed).
- **Concern**: C6 compares names, not types → **N/A**: deliberate and documented, so that the
  standard's `valid/skills-is-a-file` is not refused.

### Review Phase (Round 1)

Read head `0437d57`. Answers in full: `3-review-iter1-rebuttals.md` (not tracked).

#### Gemini
- Skipped (quota).

#### Codex (REQUEST_CHANGES)
- **Concern**: a pull request changing only the marketplace file passes the one-folder rule,
  and `publish` does not run for it, so a hand edit can stay on `main` → **Addressed**:
  `publish` now runs when the file changes and writes it again from `values/` (Deviations).
  Refusing such pull requests outright is a new submission rule the spec does not have, and
  a pull request outside `values/` is read by a maintainer before it is merged, as a change
  to a workflow or to `browser/` is.
- **Concern**: C6 is outside the approved spec and plan → **Rebutted**: decided by the
  architect and put to the owner; the spec and plan follow the owner's answer (Deviations).
- **Concern**: the pull request's state was `UNSTABLE` on `0437d57` → **Addressed**: both jobs
  passed on `0437d57` (run started 00:53 UTC) and the pull request is `CLEAN`; the review was
  read while that run was going.

#### Claude (APPROVE)
- **Concern**: a push refused by `main` would also stop the site's deploy → **Rebutted**:
  the plan chose this, so the site and the marketplace file are published together or not at
  all, and its risk table names the first run as the check. `main` has no branch protection
  and no rulesets, as when the plan was written (GitHub's API, 2026-12-17 at 01:03 UTC).
- **Concern**: three documents give the Pages address before Pages is on → **Addressed**:
  Follow-up Items now asks for Pages before the merge.
- **Concern**: the C6 "remove" path reaches more than `POLICY.md` → **Addressed**: listed in
  full under Deviations.
- **Concern**: the one-folder step assumes GitHub made a merge commit → **Addressed**:
  recorded in Follow-up Items.
- **Concern**: `data-search` holds literal newlines → **Rebutted**: correct HTML, checked by
  the tests; not taken.

## Lessons Learned

### What Went Well

- Reading packages only through the checker kept the website and the standard from
  disagreeing. Not one page test needed a second reading of a file.
- Hand-written expectations (`rules.json`, `site.json`) and deliberate breaks for every
  structural check found two weak checks before review: the policy link check, and the
  single message pinned for C6.
- The plan review caught a test that would have refused every submission, before it was
  written.
- Trying the product before finishing the policy found the hook hole that C6 closes.

### Challenges Encountered

- **Hooks in a package folder.** Found in phase 5, after the plan was approved. The builder
  held the phase and asked the architect, who decided, and the owner is asked. Because the
  decision was in messages and not in a tracked file, one reviewer refused it as unapproved.
- **What can only be seen after the merge.** Pages, the first `publish` run, the template on a
  new pull request and the marketplace added from GitHub all need a merged `main`. They are
  listed as not verified, not ticked.
- **A reviewer lane that did not run.** Gemini was out of quota for all five implementation
  phases.
- **The first run on GitHub came last.** `checks.yml` runs on pull requests and on pushes to
  `main`, so the branch was never checked on GitHub until its pull request opened in this
  phase. That run found the checker crashing under the runner's newer Python, where every
  local run had passed. The architect lifted the scope for one function of the checker, and
  the fix was made and seen to pass on the runner in the same phase.

### What Would Be Done Differently

- Try what Claude Code loads from a package folder while writing the spec, not in the last
  phase. Part 5's review of tools was written for servers alone.
- Record a decision taken after a gate in a tracked file as it lands.
- Run the cold reader last, after the final rule change, rather than first and again.
- Get the workflow run on GitHub in phase 1, when the `collection` job was written, and not
  first in the review phase.

### Methodology Improvements

- Porch could record an amendment after a gate as a tracked note, with the decider and the
  date, so that a reviewer sees it with the code.
- A reviewer lane that is out of quota for a whole project could fall back to another model,
  so that a round is not silently two-way.
- A plan criterion that can be checked only after the merge, like the template, could be
  marked so in the plan, as the owner criteria are in the spec.
- A builder's branch gets no CI run before its pull request. A protocol step that runs the
  project's workflows on the branch at the first implementation phase (a draft pull request,
  or a manual trigger) would find environment differences while they are cheap to fix.

## Architecture Updates

- Routed: hot — `browser/` adds rules C1 to C6 and reads packages only through the checker,
  with no second reader or mapping — new fact in `arch-critical.md`.
- Routed: hot — a pull request that touches `values/` changes one folder and nothing else; the
  marketplace file is regenerated by `publish` — new fact.
- Routed: hot — the tests are now eight commands; the public-facing list gains `browser/` and
  the root documents; packages carry their own licences; the network rule covers `browser/` —
  four facts corrected in place.
- Hot demotion to respect the cap of ten: "the checker reads nothing through a symbolic link,
  and a crash is a bug to surface" leaves the hot file. `arch.md`'s section "The checker"
  already states both. The two fixture facts became one line.
- Hot map: "The collection's program in browser/" added, and "Checks porch runs" renamed
  "Checks and workflows" to match `arch.md`. The map names all ten of `arch.md`'s sections.
- Routed: cold — `arch.md`: the layout gains `browser/`, the policy, the guide, the template
  and the marketplace file; single sources gain `browser/settings.toml` and the marketplace
  entries; a new section, "The collection's program in browser/"; "Checks porch runs" becomes
  "Checks and workflows", with the `collection` job and `publish`; the licences paragraph
  follows `spec/LICENSE.md`; the worked marketplace example's drift is noted under document
  consistency.
- Routed: cold — `arch.md` "The checker": exit code 2 covers a `.mcp.json` too deep to parse
  or to check, depending on the interpreter. "Checks and workflows": neither workflow pins
  Python.
- Routed: cold — `arch.md` Verified-Wrong Assumptions: Claude Code loads a package's hooks and
  other standard-layout components, so "other hosts ignore them" does not hold there; a
  package with no skill and no server installs in Claude Code and gives it nothing to use.

## Lessons Learned Updates

- Routed: hot — Working with reviewers — [From 3] Reviewers see only tracked files; put the
  evidence, and any decision taken after a gate, where they can read it. This widens an
  existing line in place, so the hot file keeps nine lessons.
  - Applies when: a rule or scope changes after spec or plan approval; does not apply when:
    the change is inside what the plan already says.
  - Came from: something that went wrong (a reviewer refused C6 as unapproved).
- Routed: cold — Working with reviewers — [From 3] A decision taken after a gate is
  invisible to reviewers until a tracked file records it.
  - Applies when: any rule or scope is added after approval; does not apply when: nothing
    changes after the gate.
  - Came from: something that went wrong.
- Routed: cold — Tests that can fail — [From 3] Break a check the way it is most likely to be
  wrong, not only the way it was written to catch.
  - Applies when: a check matches loosely (exists, contains); does not apply when: it
    compares exact values.
  - Came from: something that went wrong, caught by a deliberate break.
- Routed: cold — Tests that can fail — [From 3] A test comparing a committed generated file
  with a fresh generation fails every pull request that may not touch the file.
  - Applies when: submitters may not edit a generated file; does not apply when: each change
    regenerates it in the same pull request.
  - Came from: something that went right (caught at plan review).
- Routed: cold — Outside tools and sources — [From 3] Install a package in a product before
  relying on a standard's "other hosts ignore these files".
  - Applies when: a collection lists packages a product installs; does not apply when: no
    host reads the files.
  - Came from: something that went right (the hook trial).
- Routed: cold — Outside tools and sources — [From 3] Judge a branch's changes against
  `main...HEAD`.
  - Applies when: a check runs over a branch's changed paths; does not apply when: the
    checkout is GitHub's merge commit, where `HEAD^1 HEAD` already starts at the base.
  - Came from: something that went wrong, caught in review.
- Routed: cold — Tests that can fail — [From 3] Get the workflows run on GitHub early, and know
  which interpreter they use: a test at a recursion limit passed on every local run and
  failed on the runner's newer Python.
  - Applies when: a test sits near a platform limit (recursion, stack depth, file names) or
    the CI interpreter is not pinned; does not apply when: CI and local runs share one pinned
    environment.
  - Came from: something that went wrong (found only when the pull request opened).
- Routed: cold — Writing a standard — [From 3] A cold reader tests only the version it was
  given; run it again after the text or rules change. Folded into the existing entry on
  second implementers.
  - Applies when: the text changes after a cold-reader run; does not apply when: it does not.
  - Came from: a review comment (the first run predated C6).

## Flaky Tests

No flaky tests encountered. Before the checker's fix, `could_not_judge` failed on GitHub's
runner every time and passed locally every time: a difference of interpreter, not a flaky
test (Records).

## Follow-up Items

For the owner:

- Rule C6: keep or remove (item main-9). The spec and the plan are amended, or C6 reverted,
  on the answer.
- Enable GitHub Pages with "GitHub Actions" as its source before the merge. `POLICY.md`, the
  root `README.md` and `CONTRIBUTING.md` all give the site's address, which serves nothing
  until Pages is on, and the first `publish` run deploys only if it is.

After the merge, to observe and record:

- The first `publish` run: whether the `build` job's `contents: write` lets it push to `main`
  past the repository's read-only default, whether a push from the default shallow checkout is
  accepted, and whether the deploy succeeds without a `configure-pages` step.
- The site at `https://faithfamilytechnologynetwork.github.io/values.md/`, and the date it was
  first opened.
- The marketplace added in Claude Code from `faithfamilytechnologynetwork/values.md`, and a
  folder package installed from it.
- The template on the first pull request opened in the web interface.
- With the owner's agreement, a test package added by pull request and later removed.
- A fork's pull request, when one arrives: its run read for the token's permissions.
- The one-folder step reads `git diff HEAD^1 HEAD`, which is the pull request's change only
  when the checkout is GitHub's merge commit. A pull request for which GitHub makes no merge
  commit cannot be merged as it stands, but the assumption is noted here.

For the architect:

- After the checker's fix, wording that describes the limit as reading only, left unedited:
  `spec/README.md`, "Limits of the checker": "A `.mcp.json` nested many thousands of levels
  deep is more than the checker can read." The checker's own message, unchanged by the fix,
  still says the file "is nested too deeply for this checker to read". Outside `spec/`,
  `POLICY.md` says such a file is "nested too deeply for the standard's checker to read".
- The guard has no fixture or deliberate break in the standard's own tests; the browser's
  `could_not_judge` is its only test.
- The wording correction to `values/example-islam/README.md`, in a separate pull request of
  one file.
- Loading the model `example-islam` declares, as the policy asks of a maintainer.
- In the separate corrections to `spec/`: the compatibility note's introduction, which dates
  every observation 2026-11-21 with Claude Code 2.1.330 while one sentence now carries a later
  date; the worked `marketplace.json` in the note, which can drift from the generated file;
  and the standard's sentence that other hosts ignore files a package carries for one product,
  which Claude Code does not (its fixture `valid/other-entries-ignored` is refused by C6).
- GitHub may hold a first-time contributor's checks for a maintainer's approval, so the
  guide's "a check tells you within minutes" holds once the run is approved. One sentence in
  `CONTRIBUTING.md` would say so.
- The chatbot link setting, once the reference chatbot has a public address.

Not taken, small: a hostile fixture whose checked steward address holds `&` and `'`; narrowing
the allowed `option value` to the tradition filter; `aria-live` on the no-match line; a shape
check on the committed marketplace file; the `write()` call outside the error handler; `_site`
in `.gitignore`.
