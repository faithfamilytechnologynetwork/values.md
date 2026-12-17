# Plan: The values collection — a browser and a submission flow for `values/`

**Specification**: [codev/specs/3-values-collection-a-directory-.md](../specs/3-values-collection-a-directory-.md)

## Executive Summary

The spec's Approach 1: a small Python program in a new root directory, `browser/`, that reads
`values/` through the standard's checker, applies the collection's five rules (C1 to C5),
writes a static site of plain HTML pages, and writes `.claude-plugin/marketplace.json`. Two
GitHub workflows run it: the existing `checks` workflow gains a job that judges every pull
request, and a new `publish` workflow rebuilds the site and the marketplace file after each
change on `main`. Around the code sit three documents for people: the policy, the contributing
guide and the pull request template.

Five phases, in the order a reviewer can check them:

1. **Collection rules and the submission check.** The program's skeleton, C1 to C5, the
   one-folder rule, the test command, and the pull request job. After this phase a
   submission is already judged by the collection's rules.
2. **The site's pages.** The list page and one page per package showing the nine items of
   part 9, built all-or-nothing, with the trial build added to the pull request job.
3. **Search, filters and hostile text.** The list page's search and filters, the content
   security policy, the hostile package and the tests that prove a stranger's text stays
   text.
4. **The marketplace file and publishing.** The marketplace file, the `publish` workflow, the
   Claude Code trial and the two sentences of the compatibility note that the trial settles.
5. **Policy, contributing guide and pull request template.** The documents for submitters
   and maintainers, the root README and the licence index.

### What was checked for this plan

Each fact below was read in the code on `main` at `eec6e7b`, or asked of GitHub, on
2026-12-16 (UTC).

- **The checker as a library.** `values_checker.rules.check_collection(directory)` returns a
  `Report` for every folder directly inside the collection, keyed by folder name and sorted.
  A `Report` has `outcome` (`valid`, `invalid`, `unsupported-version`), `failures` (each with
  a `code` such as `V3:...` and a `message`), `rules`, `frontmatter` (set whenever it could be
  read), and `body` and `core` (set when the outcome is valid). For an unsupported version
  the report carries no frontmatter at all (`rules.py`, the version gate in `check_file`),
  despite the field's comment. A `.mcp.json` nested too deeply raises
  `values_checker.rules.CouldNotJudge` from inside `check_collection`, so no package gets a
  verdict. Anything directly inside the collection that is not a folder is ignored.
- **The marketplace mapping.** `values_checker.marketplace.entries(reports, collection, root)`
  gives the entries for an all-valid collection, in order of folder name. The checker's
  `marketplace` command is that function behind a check that every package is valid.
- **Skills.** `values_checker.skills._frontmatter(path)` reads a `SKILL.md`'s frontmatter the
  way rule V8 does. It is the only reader of a skill's name and description in the checker,
  and its name starts with an underscore.
- **Finding its own files.** The checker locates the schemas and prompt files from its own
  `__file__` (`rules.SPEC_DIR`, `render.PROMPTS_DIR`). So it works as a dependency only when
  installed editable from the checkout, never copied into another environment.
- **Blocking the network.** `values_checker.fixtures.block_network()` replaces
  `socket.socket` so any attempt to open a socket raises.
- **The pull request workflow.** `.github/workflows/checks.yml` has top-level
  `permissions: contents: read`, one job running the four checker commands, and uses
  `actions/checkout@v7` and `astral-sh/setup-uv@v10.4.0`.
- **Porch.** `.codev/config.json` sets porch's `build` check to `uv sync --project
  spec/checker --locked` and its `tests` check to the four checker commands.
- **Fixture bytes.** `spec/fixtures/.gitattributes` holds `* -text`, so git never rewrites
  fixture line endings.
- **The two sentences.** `spec/compatibility.md` line 361, "This repository does not ship the
  file.", and line 366, "Installing those two was not tried."
- **The licence index.** `spec/LICENSE.md` line 19 puts "the packages in `../values/`" under
  MIT.
- **`main` has no branch protection and no rulesets.** The publish workflow can push its
  commit with the workflow's own token.
- **The repository's default workflow token is read-only** (`default_workflow_permissions:
  read`). GitHub documents that a `permissions` block in a workflow or job sets the token's
  permissions for it, within what the organisation allows. This is re-read at the source in
  Phase 4 and observed on the first `publish` run.
- **The standard's fixtures** hold 56 valid packages: 44 single files and 12 folders.
- **Action releases, latest on 2026-12-16:** `actions/checkout` v7.0.1, `astral-sh/setup-uv`
  v10.4.2, `actions/upload-pages-artifact` v5.0.0, `actions/deploy-pages` v5.0.1.
- **The example packages.** `example-roman-catholic` no longer bundles a catechism. Its skill
  tells the model to search the web and read the Catechism on `vatican.va`, whose address
  is written in the skill.

### Settled in this plan

These are points where the spec is silent or general and the code has to choose. Each takes
the simplest deterministic answer and is pinned by a test. Each is stated where its reader
would meet it: in the policy or the contributing guide for a submitter, and in
`browser/README.md` for a maintainer. Point 6 is the exception: it reads a line the owner
approved, so it is put to the owner.

1. **"UTF-8 text" (C4)** means a file whose bytes decode as UTF-8 with no errors and contain
   no NUL byte.
2. **"10 MB" (C4)** means 10,000,000 bytes: the sum of the sizes of every file in the package
   folder, at any depth, hidden files included.
3. **The one-folder rule** looks at each changed path that begins `values/`. A path with
   only two segments, a file directly inside `values/`, fails, because the checker ignores
   such a file and nothing else would judge it. Otherwise it takes the second segment, the
   package folder. More than one distinct folder fails. So does any changed path outside
   `values/` when at least one path inside it changed. A rename counts as both its old and
   its new path. Paths are read NUL-separated (`git diff -z`), so no file name is quoted or
   split.
4. **Markup in the hostile test package.** The standard keeps `name`, `tags`, server names
   and language tags to characters that cannot form markup, and forbids `<`, `>` and `"` in
   `steward.name`. The hostile package puts markup in every field that allows it:
   `description`, the body, `license`, `tradition`, `authors`, `persistence.reinject.section`,
   a model's `base`, `adapter` and `description`, a server's `url`, a skill's `description`,
   and the names of bundled files; and `&` and `'` in `steward.name`. Its markup licence
   would fail C2, so the test settings list it as an example. It is written at test time in
   a temporary directory and never committed, because `<`, `>` and `"` cannot appear in a
   file name on Windows and a committed one would stop the repository being cloned there.
5. **Grouping by tradition** compares the first item of `tradition` with the letters A to Z
   folded to lower case and nothing else, as the checker folds case for section names. The
   label shown for a group is the spelling used by the first package in it, in order of
   name. A package with no `tradition` is in no tradition group.
6. **An address a skill may point at.** This is a reading of a line the owner approved, so
   it goes to the architect at the plan gate and is not the builder's to settle. Part 5
   refuses a skill that tells the model to fetch from an address the package does not
   declare. Read as "declared in `.mcp.json`", it would refuse the merged
   `example-roman-catholic`, whose skill tells the model to search the web and read
   `vatican.va`. The plan's reading is that an address written in the package itself counts
   as declared, so the example meets the policy, and what the policy keeps out is a skill
   that sends the user's words to an address the package does not name. `POLICY.md` is
   written on that reading unless the owner says otherwise.
7. **How the core is shown.** The page shows the body in full, then the core under its own
   heading with the section's name. When the core is the whole body, the page says so and
   does not repeat it.
8. **Site addresses.** The list page is `index.html`. Each package page is
   `values/<name>/index.html`. Styles and the one script are under `assets/`. Nothing else is
   at the top level, so no package name can collide with a site page.
9. **Language filter** compares tags with A to Z folded, because BCP 47 tags are
   case-insensitive.
10. **Accepted licences (C2)** are compared exactly, case included, against the SPDX
    spellings in the settings. `mit` is refused, with a sentence naming `MIT`.
11. **The collection rules after C1.** C2 to C5 are judged only for a package the checker
    finds valid. A package that fails C1 is reported for C1 alone, and a submitter sees the
    other rules once C1 passes. This also means C4 never reads through a symbolic link,
    because a valid package has none (V9).
12. **"Nothing Claude Code reads"** means a package with no declared server and no skill,
    whatever other files it has. Today that is `plain-speaking` and
    `example-principled-pluralism`, which also has a README.
13. **The site's output directory.** `build` refuses an `--out` that already exists. It
    renders into a new temporary directory beside it and renames that directory to `--out`
    only when every page is written, so a failed build leaves nothing behind.

## Phases (Machine Readable)

```json
{
  "phases": [
    {"id": "phase_1", "title": "Collection rules and the submission check"},
    {"id": "phase_2", "title": "The site's pages"},
    {"id": "phase_3", "title": "Search, filters and hostile text"},
    {"id": "phase_4", "title": "The marketplace file and publishing"},
    {"id": "phase_5", "title": "Policy, contributing guide and pull request template"}
  ]
}
```

## Phase Breakdown

### Phase 1: Collection rules and the submission check

**Dependencies**: None

#### Objective

Every pull request is judged by the standard's checks, the one-folder rule and the
collection rules, with each failure named by its identifier. The program that does this is
the skeleton the later phases build on.

#### Files to Create / Modify

- `browser/pyproject.toml`: package `values-browser`, Python 3.11 or later. Dependencies:
  - `values-checker` from `../spec/checker` as an **editable** path source, because the
    checker finds its own files by path (see Executive Summary);
  - `typer`;
  - `jinja2`, used from Phase 2 and declared here so the lock file is made once;
  - `ruamel.yaml`, which the checker already depends on. The browser uses it only in its
    tests, to read the workflow files, and never on a package.
- `browser/uv.lock`, committed.
- `browser/.gitignore`: `.venv/` and `__pycache__/`, as `spec/checker/.gitignore` has.
- `browser/settings.toml`: the collection's settings:
  - `examples`: the four example package names;
  - `licences`: `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-ND-4.0`, `MIT`, `Apache-2.0`;
  - `size_limit_bytes`: 10,000,000;
  - and keys used by later phases, added in those phases.
- `browser/values_browser/__init__.py`, `__main__.py`.
- `browser/values_browser/settings.py`: reads `settings.toml` with the standard library's
  `tomllib` into a frozen dataclass. A missing or unknown key stops the program with
  Python's own error naming it. Tests build their own settings from the same dataclass.
- `browser/values_browser/collection.py`: rules C1 to C5. It takes a collection path and the
  settings and returns, for each package folder, the checker's `Report` and the list of
  collection failures, each a code such as `C2:licence-not-accepted` and a sentence.
  - C1 carries the checker's rule identifiers into its sentence.
  - A `CouldNotJudge` from the checker becomes one collection-wide failure,
    `C1:could-not-judge`, with the checker's reason.
  - C2 to C5 are judged only for a package the checker finds valid (settled point 11).
  - C2 and C5 are not applied to a package named in `examples`.
  - C3 reads `.mcp.json` with `json.loads`. The checker has already found the package valid,
    which guarantees its shape. A server with `command` is local, as the checker decides.
- `browser/values_browser/changes.py`: the one-folder rule over a list of changed paths, as
  settled in point 3.
- `browser/values_browser/cli.py`: a Typer command line with:
  - `check <collection>`: prints `accepted`, or `refused` with the rules, for each package,
    in the manner of the checker's own results. Exit 0 when every package is accepted, 1 when
    any is refused, 2 when the collection could not be judged. The network is blocked while
    it runs.
  - `changes`: reads NUL-separated changed paths from standard input, as `git diff -z
    --name-only` writes them. It prints them one per line, then exits 0, or 1 with a
    sentence naming the paths that broke the rule.
  - `tests`: runs every test case (below) with the network blocked.
- `browser/values_browser/tests.py`: the test cases, as functions that the `tests` command
  runs in order. It reports every failure and exits non-zero if there is any. This follows
  the repository's convention: the checker has no unit-test files and is tested by its own
  commands. Every subprocess and `git` call runs with the repository root as its working
  directory, so `tests` works from anywhere.
- `browser/fixtures/.gitattributes`: `* -text`, so the C4 fixtures keep their bytes.
- `browser/fixtures/rules/`: one collection per case, each holding one small package made
  for that case:
  - `accepted`
  - `c1-invalid` (a V3 failure, and also a licence not on the list, which must *not* be
    reported, by settled point 11)
  - `c1-later-version`
  - `c2-no-version`, `c2-no-license`, `c2-licence-not-accepted`, `c2-licence-case` (`mit`)
  - `c3-local-server`
  - `c4-not-utf8`, `c4-nul-byte`
  - `c5-example-prefix`
  - `exempt-example` (on a test examples list, with no `version` or `license`)
  - `exempt-example-local-server`
- `browser/fixtures/rules.json`: for each case, the outcome and the exact failure codes
  expected, written by hand. They are not the program's own output.
- `.github/workflows/checks.yml`: a second job, `collection`. It:
  1. checks out with `fetch-depth: 2`;
  2. sets up uv and runs `uv sync --project browser --locked`;
  3. on a pull request only, runs
     `git diff -z --name-only --no-renames HEAD^1 HEAD | uv run --project browser python -m values_browser changes`.
     On a `pull_request` event the checkout is the merge commit, so `HEAD^1` is the base;
  4. runs `check values/` and `tests`.

  Phases 2 and 4 add the trial build and the trial marketplace. The top-level
  `permissions: contents: read` and the existing job are unchanged. The `actions/checkout`
  and `astral-sh/setup-uv` versions match the existing job. The workflow keeps the
  `pull_request` trigger and never uses `pull_request_target`.
- `.codev/config.json`: porch's `build` check adds `uv sync --project browser --locked`. Its
  `tests` check adds the browser's `tests` and `check values/`.
- `browser/README.md`: what the program is, its commands, and that it runs from a checkout.
  It is public-facing, so it carries no issue numbers.

#### Deliverables

- [ ] `browser/` program with `check`, `changes` and `tests`.
- [ ] Rule fixtures and their expected results.
- [ ] The `collection` job in `checks.yml`, and porch's checks updated.
- [ ] Tests for this phase, in `tests.py`.

#### Acceptance Criteria

- [ ] For each of C1 to C5 there is a fixture that breaks that rule alone, and `check`
      reports exactly the codes in `rules.json`. The `accepted` fixture passes.
- [ ] An invalid package, a later-version package and a package whose `.mcp.json` the
      checker cannot judge each fail C1, and C1 alone.
- [ ] `check values/` accepts all four examples, although `plain-speaking` has neither
      `version` nor `license`. An example that declares a local server fails C3.
- [ ] The `changes` rule fails for two folders under `values/`, for one folder there plus a
      file outside, and for a file directly inside `values/`. It passes for one folder, and
      for changes with nothing under `values/`.
- [ ] Parsed as YAML, `checks.yml` gives write permission to nothing, names no secret, and is
      triggered by `pull_request` and `push`, not `pull_request_target`.
- [ ] `check` and `tests` run with the network blocked.
- [ ] The browser's environment imports `values_checker` from this checkout's `spec/checker`.
- [ ] The four checker commands still pass, and this project's own pull request passes the
      `collection` job on GitHub. Its log lists the changed paths it judged, and they match
      the pull request's own file list.

#### Test Plan

All in `tests.py`, run by `uv run --project browser python -m values_browser tests`:

- `rule_fixtures`: every case in `rules.json` gives its expected outcome and codes.
- `could_not_judge`: copies the `accepted` fixture into a temporary directory and writes a
  `.mcp.json` nested 100,000 levels deep. `check` reports `C1:could-not-judge` and exits 2.
  The file is made at test time and not committed.
- `size_limit`: a temporary copy of `accepted` with a file that brings the folder to
  10,000,001 bytes fails C4. At exactly 10,000,000 bytes it passes.
- `examples_exemption`: `values/` is accepted with the real settings.
  `exempt-example-local-server` fails C3.
- `one_folder`: a table of NUL-separated path lists, each with its expected result. It
  covers the cases in the acceptance criteria, a rename, and a file name holding a space, a
  quote and a non-ASCII letter.
- `workflow_permissions`: `checks.yml`, parsed with `ruamel.yaml`, has a top-level
  `permissions` of exactly `contents: read` and no job-level `permissions` that grants
  `write` or is `write-all`. Its triggers are `pull_request` and `push` to `main`. Its text
  holds no `secrets.`.
- `network_blocked`: a deliberate socket call inside the test run must raise, which proves
  the block is in place.
- `checker_location`: `values_checker.__file__` lies under this repository's `spec/checker`.

**A pull request from a fork.** Spec test scenario 23 needs a fork to be run live, and none
is planned. The argument that a fork cannot publish or write rests on three things, which the
review states:

- the structural tests above and in Phase 4;
- `publish.yml` being triggered only by a push to `main` or by hand;
- GitHub's documentation that a workflow run for a fork's pull request gets a read-only token
  and no secrets. This is re-read at the source in this phase and quoted, with its date, in
  the review.

If a pull request from a fork arrives before the verify phase ends, its run is checked too.

### Phase 2: The site's pages

**Dependencies**: Phase 1

#### Objective

`build <collection> --out <directory>` writes a static site: a list page and one page per
package, showing everything in part 9 of the spec, with each kind of claim in its own words.
It writes nothing when any package fails a check. Every pull request now builds the site as a
trial.

#### Files to Create / Modify

- `browser/values_browser/site.py`: builds the site.
  - It first runs Phase 1's collection rules. On any failure it writes nothing and exits 1,
    or 2 when the collection could not be judged.
  - It refuses an `--out` that already exists. It renders every page into a new temporary
    directory beside `--out` and renames it to `--out` when every page is written (settled
    point 13).
  - It uses Jinja2 with autoescaping on for every template.
  - It blocks the network.
- `browser/values_browser/page.py`: turns one `Report` and its package folder into what a
  page shows.
  - The body and core come from the `Report`. The skills come from the checker's
    `skills._frontmatter` (see Risks).
  - `README.md` is found by an exact name in `os.listdir`, as the checker finds `SKILL.md`,
    so a case-insensitive disk behaves as Linux does.
  - `references/` files are listed in order of path, and `.mcp.json` is read as in Phase 1.
  - Links into the repository URL-encode each path segment, keeping `/`. The visible text is
    the plain file name.
  - The words for each kind of claim, for the examples, for each `prompt` value, for the two
    model sentences of part 5, and for each Claude Code outcome are fixed strings in this
    module, taken from parts 3, 5 and 9 of the spec.
  - The single-file Claude Code wording applies to a package with no declared server and no
    skill (settled point 12).
- `browser/values_browser/templates/base.html.jinja`, `list.html.jinja`,
  `package.html.jinja`. Templates end `.jinja`, so the repository holds no `.html` file (see
  `no_built_pages`). The prompt is rendered as `<pre>{{ body }}</pre>` with nothing between
  the tags and the value. A browser drops one newline straight after `<pre>`, so a template
  newline there would make the shown prompt differ from the body.
- `browser/values_browser/assets/site.css`.
- `browser/settings.toml` gains:
  - `repository_url` and `branch`, for links to folders, files, READMEs and history;
  - `repository` (`owner/name`), for the Claude Code commands;
  - `marketplace_name` (`values-md`);
  - `chatbot_link`, a pattern with `{name}`, empty for now;
  - `claude_code_single_file`, one of `nothing-to-use`, `refused` or `not-tried`. It starts
    as `not-tried` until Phase 4's trial.
- `browser/values_browser/cli.py`: the `build` command.
- `browser/fixtures/site/`: a collection for the page tests:
  - one package of each kind of claim, including an `individual` package with a
    `steward.url`;
  - packages declaring a remote server, and none;
  - models with `prompt` of `required`, `optional` and `omit`, and one with the field
    absent; one model without `context-window` or `description`;
  - a package with a skill, bundled texts and a README;
  - packages named `index` and `search`;
  - a package with a core section, and one whose body is its own core;
  - a package with no server and no skill but with a README.

  Its expected results are in `browser/fixtures/site.json`, written by hand. For each
  package they give the claim wording key and the facts its page must state, including the
  links to the folder, to `VALUES.md`, to the history and to the README.
- `.github/workflows/checks.yml`: the `collection` job adds
  `build values/ --out ${{ runner.temp }}/site`, after `check`.
- `.codev/config.json`: the `tests` check adds the same build into a new temporary
  directory.

Every page has:

- only relative links between built pages;
- the footer line that listing is not endorsement, and links to the policy, the standard and
  the contributing guide in the repository.

#### Deliverables

- [ ] The `build` command, templates, stylesheet and settings.
- [ ] The page fixture collection and its expected results.
- [ ] The trial build on every pull request.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] Building `values/` gives `index.html` and `values/<name>/index.html` for each of the
      four packages, and nothing else needs to run to view them.
- [ ] Each criterion under "The browser" in the spec that this phase names in its test table
      holds for the page fixture and for `values/`.
- [ ] Every valid package among the standard's fixtures builds, and its page shows its body
      exactly.
- [ ] Building a collection with one refused package writes nothing and exits non-zero, and
      `build` refuses an existing `--out`.
- [ ] The `collection` job runs the trial build on this project's pull request.

#### Test Plan

In `tests.py`. Pages are parsed with the standard library's `html.parser`. Every check is
made on parsed text and attributes against the hand-written expectations, never against the
program's own earlier output.

| Test | What it decides |
|---|---|
| `site_pages_exist` | a list page and one page per package |
| `list_fields_and_order` | the list's fields from part 9 for each package, in order of name |
| `no_script_content` | every fact in `site.json` is in the delivered HTML, with no script run |
| `prompt_is_body` | the prompt block's text equals `Report.body` exactly, for every package |
| `core_shown` | the core block equals `Report.core`, or the page says the whole text is the core |
| `standard_valid_fixtures` | each of the 56 valid packages in `spec/fixtures/` builds as a one-package collection, and `prompt_is_body` and `core_shown` hold for it (see below) |
| `claim_wording` | each kind of claim has its fixed wording; an `individual` steward address is labelled as given by the package and not checked; the site's own templates and fixed strings contain no "verified", no "endorsed" outside the line that listing is not endorsement, and no badge, tick or icon element (package text is not searched, since a description may use any word) |
| `examples_wording` | each example page has the examples wording and no sentence saying a site was checked |
| `addresses` | the `index` and `search` packages have their own pages, and `index.html` is still the list |
| `links` | the folder, `VALUES.md`, history and README links of `site.json`, each URL-encoded, and the part 6 sentence above bundled texts |
| `tools` | each server's name and address as text, and the part 5 sentence; "connects to nothing" where there is no server |
| `models` | each model's fields, the two part 5 sentences, and the meaning of `required`, `optional`, `omit`, and of an absent value read as `required`; a model without `context-window` or `description` shows neither label |
| `claude_code` | the commands name the repository, the marketplace and the package; the single-file wording keys on "no server and no skill"; each of the three outcomes gives its wording, and `refused` shows no commands |
| `relative_links` | no internal link starts with `/`; every relative link resolves to a built file when the site's root is a subdirectory |
| `footer` | the endorsement line and the three links on every page |
| `chatbot_link` | absent when the setting is empty; with the setting set, each package page links to the pattern with its own name |
| `all_or_nothing` | a collection with one refused package leaves no `--out`; an existing `--out` is refused and left as it was |
| `no_built_pages` | `git ls-files '*.html'` is empty |

`standard_valid_fixtures` takes each valid fixture of file or folder scope from
`spec/fixtures/fixtures.json`. It copies the fixture into a temporary collection, in a folder
named by its `name`. The fixtures were not written to the collection's rules, so instead of
rewriting their YAML to add `version` and `license`, the test settings list each name as an
example, which leaves C2 and C5 unapplied. A fixture that C3 or C4 refuses is skipped, and the
test prints the skipped names, so the skips can be read in its output.

Measured once, for the review: the size of the built site for `values/`, and of its list page.

### Phase 3: Search, filters and hostile text

**Dependencies**: Phase 2

#### Objective

The list page can be searched and filtered. Text from a package can never act as markup on
the site, and each check guarding that is shown to fail when it should.

#### Files to Create / Modify

- `browser/values_browser/assets/list.js`: reads data attributes on each list item and hides
  or shows it. The script compares only. Every matching and grouping key is computed in
  Python. The filter controls are in the page with the `hidden` attribute, and the script
  removes it, so a visitor without scripts sees the whole list and no controls that do
  nothing.
- `browser/values_browser/page.py` and `list.html.jinja`: the search text and the filter keys
  (settled points 5 and 9).
- `base.html.jinja`: a `Content-Security-Policy` meta element on every page:
  `default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; base-uri 'none';
  form-action 'none'`.
- `browser/fixtures/site/` gains:
  - two packages whose first `tradition` differs only in case;
  - packages in several languages;
  - packages with each kind of claim, if not already there.

  `site.json` gains each filter's expected members.
- `browser/values_browser/tests.py`: the tests below, and the hostile package, written into
  a temporary directory at test time (settled point 4).

#### Deliverables

- [ ] Search, the three filters, and the content security policy.
- [ ] The hostile package and its tests.
- [ ] The deliberate breaks.
- [ ] A check by hand in a browser, recorded in the review with its date.

#### Acceptance Criteria

- [ ] Each filter's members equal `site.json`, the two case-variant traditions are one group,
      and the search text of each item holds its name, description, steward, tradition and
      tags.
- [ ] Every hostile string appears on its page as text, and the pages hold no element or
      attribute made from package text.
- [ ] Each deliberate break is reported.
- [ ] Search and each filter, tried by hand in a browser on a site served from a
      subdirectory, narrow the list as `site.json` says. The date is recorded. If no browser
      can be driven, this is recorded as not verified.

#### Test Plan

| Test | What it decides |
|---|---|
| `filter_keys` | each filter's members equal `site.json`; the two case-variant traditions are one group; each item's search text holds its name, description, steward, tradition and tags |
| `controls_hidden_without_script` | the filter controls carry `hidden` in the delivered HTML |
| `hostile_text` | every hostile string, including the section name shown as a heading, appears as text. Package text never becomes markup. The only attributes that carry a value from a package are `href` on the steward's address, which the schema holds to an `https` address without spaces, and on repository links, whose paths the site URL-encodes. A server's `url` is held only to begin `https://`, so it is shown as text and never made a link. No `script`, `link`, `img`, `iframe`, `frame`, `object`, `embed`, `source`, `video` or `audio` element appears except the site's own stylesheet and script, by relative address. |
| `csp_present` | every page has the policy meta element |
| `deliberate_breaks` | the checks behind `hostile_text`, `relative_links`, `claim_wording` and `csp_present` are each run once against a page broken on purpose (built with autoescaping off, with an absolute link, with a "verified" badge, without the meta element), and each must report it |

By hand: build `values/` and the page fixture into a directory served by
`python -m http.server` from its parent, so that the site sits under a subdirectory. In a
browser, try the search box and each filter, and look at one package page with scripts
turned off.

### Phase 4: The marketplace file and publishing

**Dependencies**: Phase 3

#### Objective

The repository ships `.claude-plugin/marketplace.json`. After each change on `main`, a
workflow regenerates and commits it and publishes the site to GitHub Pages, with no person
involved, and publishes nothing when any check fails. A real Claude Code trial settles what a
package with nothing Claude Code reads does there, and the site and the compatibility note
say what was seen.

#### Files to Create / Modify

- `browser/values_browser/marketplace.py`: the marketplace document:
  - `name`, `owner.name` and `description` from settings;
  - `plugins` from `values_checker.marketplace.entries(reports, collection, root)`, with
    `root` the repository root;
  - written as JSON with two-space indent, non-ASCII kept as it is, and a final line feed.

  It runs the collection rules first and writes nothing on failure. It writes through a
  temporary file and `os.replace`, so the file is either the old one or the new one.
- `browser/values_browser/cli.py`: `marketplace <collection>` prints the document;
  `--write <path>` writes it.
- `browser/settings.toml`: `marketplace_owner` ("The values.md project") and
  `marketplace_description`; `claude_code_single_file` set from the trial below.
- `.claude-plugin/marketplace.json`: generated by the command and committed. No test
  compares it with a fresh generation, because a submission cannot touch it and would always
  find it out of date. The `publish` workflow keeps it current on `main`.
- `.github/workflows/checks.yml`: the `collection` job adds `marketplace values/`, printed and
  discarded, after the trial build.
- `.codev/config.json`: the `tests` check adds the same.
- `.github/workflows/publish.yml`:
  - **Trigger:** a push to `main` that touches `values/**`, `browser/**` or the workflow
    itself, and `workflow_dispatch`.
  - **Top-level permissions:** `contents: read`.
  - **Concurrency:** one group, with `cancel-in-progress: false`. GitHub then runs one job at
    a time and keeps only the newest waiting run, which builds from the newest `main`.
  - **Job `build`**, with `contents: write`:
    1. check out and sync the environment;
    2. `build values/ --out _site`;
    3. `marketplace values/ --write .claude-plugin/marketplace.json`;
    4. if the file changed, commit it as `github-actions[bot]` with the message
       "Regenerate the marketplace file", and `git push origin HEAD:main`;
    5. upload `_site` with `actions/upload-pages-artifact`.
  - **Job `deploy`**, which needs `build`, with `pages: write` and `id-token: write` and the
    `github-pages` environment: `actions/deploy-pages`.
  - **Failure:** a failure in step 2 or 3 stops the job before the commit and the upload.
  - A push made with the workflow's own token starts no further workflow run, so the commit
    does not start `publish` again.
- `spec/compatibility.md`: the sentence at line 361 becomes a statement that this repository
  ships the file at `.claude-plugin/marketplace.json`, generated from `values/`. The sentence
  at line 366 becomes what the trial showed, with its date and Claude Code's version, or that
  it could not be tried. Nothing else in the note changes.

#### Deliverables

- [ ] The `marketplace` command and the committed marketplace file.
- [ ] The trial marketplace on every pull request.
- [ ] The `publish` workflow.
- [ ] The Claude Code trial, recorded in the review with date and version, and
      `claude_code_single_file` set from it.
- [ ] The two corrected sentences.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] The generated `plugins` list equals, value for value, what
      `python -m values_checker marketplace values/ --root .` prints, and the committed
      file is that document.
- [ ] `claude plugin validate` passes on the file with no warning about a missing
      description, or it is recorded as not verified.
- [ ] A package folder added to a copy of `values/` appears in the marketplace document and
      in the built site after one run of each command, with no other change.
- [ ] With a refused package in the collection, `marketplace --write` leaves the file's bytes
      as they were.
- [ ] The standard's `consistency` check passes after the two sentences change.
- [ ] Parsed as YAML, `publish.yml` gives `contents: write` only to `build`, `pages: write`
      and `id-token: write` only to `deploy`, and runs only on a push to `main` or by hand.

#### Test Plan

In `tests.py`:

- `marketplace_matches_checker`: the generated `plugins` list equals the parsed output of the
  checker's `marketplace values/ --root .`, run as a subprocess from the repository root.
- `added_package`: a temporary copy of `values/` plus a fixture package. After `build` and
  `marketplace`, the new entry and the new page are both present.
- `marketplace_all_or_nothing`: with a refused package, `--write` leaves an existing file's
  bytes unchanged and creates no file where none was.
- `publish_permissions`: the structural checks in the acceptance criteria, on `publish.yml`
  parsed with `ruamel.yaml`, and no `secrets.` in its text.

Done once, when the file is first committed: the committed file is compared with the
command's output. The comparison is recorded in the review.

**The Claude Code trial**, by hand. It uses a temporary copy of the repository outside the
worktree and a throwaway configuration directory in the scratchpad (`CLAUDE_CONFIG_DIR`), so
nothing in the person's home directory is touched:

1. `claude plugin validate` on the copy's marketplace file.
2. `claude plugin marketplace add <copy>`, then install `example-islam` (a folder with a
   server), `plain-speaking` (a single file) and `example-principled-pluralism` (a file and a
   README). Record what happens to each.

The result sets `claude_code_single_file`. If `claude` cannot be run, the setting stays
`not-tried` and the criterion is recorded as not verified.

### Phase 5: Policy, contributing guide and pull request template

**Dependencies**: Phases 1 to 4 (the guide names their commands and the site)

#### Objective

A submitter can learn what is accepted and how to submit, and a maintainer has the policy and
the checklist to review against.

#### Files to Create / Modify

- `POLICY.md`: parts 2, 3, 5, 6 and 7 of the spec as the owner approved them, in plain words.
  It also covers:
  - the owner as the only maintainer for now;
  - the list of removed names, empty;
  - in a submitter's terms, the readings in settled points 1, 2, 3, 6 and 10;
  - the line in part 5 on skills that carry programs or run commands.
- `CONTRIBUTING.md`: the seven points of part 8 of the spec, in that order. It shows how to
  run `check` before submitting, with the commands exactly as `browser/README.md` gives them.
- `.github/pull_request_template.md`: the checklist of part 8:
  - the name;
  - the kind of claim and where the steward's statement is;
  - the licence, and the statement of rights;
  - who runs any declared server, and the package README that says so;
  - the source of any bundled text.

  A line at the top says that a pull request changing nothing under `values/` may delete the
  checklist.
- `README.md` (root):
  - rows in "Where things are" for the browser's public address, `POLICY.md`,
    `CONTRIBUTING.md` and `browser/`;
  - a short section on installing from the marketplace in Claude Code, with what Claude Code
    does and does not get;
  - the "Licences" paragraph, so that it agrees with `spec/LICENSE.md` once a package may
    carry a licence other than MIT.
- `spec/LICENSE.md`: each package in `values/` is under the licence its own `VALUES.md`
  names, apart from a bundled text that states its own status; the four examples are MIT.

All are public-facing: no issue numbers, no account details, no private remarks.

#### Deliverables

- [ ] The three documents for submitters and maintainers.
- [ ] The root README and the licence index updated.
- [ ] The cold-reader test, recorded in the review.

#### Acceptance Criteria

- [ ] The policy states parts 2, 3, 5, 6 and 7 as approved, and is linked from the root
      README, the contributing guide and every page of the site.
- [ ] The contributing guide covers the seven points of part 8 in order.
- [ ] GitHub shows the template on a new pull request. Checked on this project's own pull
      request.
- [ ] The licence index and the root README say each package is under its own declared
      licence.
- [ ] A fresh agent, given only `CONTRIBUTING.md`, `POLICY.md` and `spec/` and told to write
      a package for a value system of its choosing, produces a folder that passes `check`
      and `changes` when placed in a copy of `values/`.
- [ ] The standard's four commands and the browser's tests still pass.

#### Test Plan

- `policy_linked`, in `tests.py`: every built page links to `POLICY.md` and
  `CONTRIBUTING.md`, and both files exist.
- **Cold reader.** An agent with no other context gets the three sources and the task. Its
  package is checked on a copy of `values/`. Its work and the result go in the review. If it
  fails, the guide is fixed and the test run again.
- **By reading:** the policy, part by part, against the spec, and the guide's seven points in
  order.

## After merge (verify phase)

These criteria need the owner's administrative action or a merged `main`, so they are
verified after the pull request merges:

- **Pages.** The owner enables GitHub Pages with "GitHub Actions" as its source, ideally
  before the merge so that the first `publish` run deploys. The first run also shows
  whether the job's `contents: write` lets it push past the repository's read-only default. If it is enabled later, the
  workflow is run again by hand. The review records the public address,
  `https://faithfamilytechnologynetwork.github.io/values.md/`, and the date it was opened.
- **A package added after merge.** With the owner's agreement, a test package is added
  through a pull request and later removed, to show it reaching the published site and the
  marketplace file on `main`. Otherwise this is recorded as not verified.
- **Marketplace from GitHub.** The marketplace is added in Claude Code from
  `faithfamilytechnologynetwork/values.md` and a folder package is installed.
- **A fork's pull request**, if one has arrived: its run is read for the token's permissions
  (see Phase 1 on spec test scenario 23).

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| The checker, used as a library, breaks when installed other than editable. | Low | High | The path source is editable, and the `checker_location` test fails if the checker is imported from anywhere but the checkout. |
| `spec/checker`'s version or dependencies change and `browser/uv.lock` goes stale, so `uv sync --project browser --locked` fails. | Medium | Low | The failure is immediate and names the cause, in porch's `build` check and in the `collection` job. The fix is `uv lock --project browser`. `browser/README.md` says so. |
| `skills._frontmatter` is private and could be renamed in the checker. | Low | Low | It is in the same repository, and a test reads a skill through it on every run, so a rename fails the tests at once. Using it avoids a second reader of `SKILL.md`. Making it public would mean changing `spec/`, which is out of scope. |
| `HEAD^1` on a pull request is not the base branch, so the one-folder rule judges the wrong paths. | Low | Medium | The job prints the paths it judged. This project's own pull request is the first check: its paths must be exactly the PR's. |
| The workflow's token cannot push to `main`: the repository's default is read-only, and an organisation setting could cap what a job may ask for. | Low | Low | The job fails at the push, and nothing is deployed. The first `publish` run shows it. If it fails, the owner changes the setting, or a maintainer runs `marketplace --write` and commits the file. |
| The automatic commit loses a race with another push to `main`. | Low | Low | The push fails, the job fails and nothing is deployed. The next run, or a run by hand, regenerates the file. |
| The marketplace commit succeeds and the Pages deploy then fails. | Low | Low | The file and the site are two steps. The next run brings the site up to date. The workflow can be run by hand. |
| Pages is not enabled when this pull request merges. | Medium | Low | The deploy job fails and nothing else is affected. The owner enables Pages and runs the workflow by hand. Raised with the architect at the plan gate. |
| A hostile package finds a way to put markup on the page. | Low | High | Autoescaping in every template, a content security policy, the hostile fixture, URL-encoded repository paths, a server address shown only as text, and deliberate breaks proving the tests can fail. |
| The worked `marketplace.json` in `spec/compatibility.md` drifts from the generated file now in the same repository. | Medium | Low | Out of this project's scope: only two sentences of the note change. Reported to the architect in the review. |
| The reading of "declared" in settled point 6 is not what the owner meant. | Low | Medium | Put to the architect at the plan gate. If the owner reads it as `.mcp.json` only, `POLICY.md` says so, and `example-roman-catholic`'s standing is the owner's call. |
| The search and filter script cannot be tested without a browser. | Medium | Low | All matching keys are computed in Python and tested there. The script only compares them, and it is tried by hand once. |
| Claude Code cannot be run for the trial. | Low | Medium | The setting stays `not-tried`, the page says so, and the criterion is recorded as not verified. |
| The cold reader writes a package that fails. | Medium | Low | That is the test working. The guide is fixed and the test run again. |
| Load on the shared machine. | Medium | Low | Heavy runs (test suites, consultations) start only while the five-minute load is under 30, one consultation at a time, as the owner asks. |

## Documentation Updates

- Public: `POLICY.md`, `CONTRIBUTING.md`, the pull request template, `browser/README.md`, the
  root README (its table, a Claude Code section and its licence paragraph), `spec/LICENSE.md`
  and two sentences of `spec/compatibility.md`.
- Codev governance, in the review phase:
  - `codev/resources/arch.md`: the layout gains `browser/`; the checks section gains the
    browser's commands and the `collection` and `publish` workflows; a section on the
    collection's rules and the site.
  - `arch-critical.md` and `lessons-critical.md`, within their caps.
- In the review document: the outside-tool records (the Claude Code trial, the manual browser
  check, GitHub's fork documentation as quoted), the site's measured size, and the drift risk
  of the worked marketplace example in the compatibility note.
