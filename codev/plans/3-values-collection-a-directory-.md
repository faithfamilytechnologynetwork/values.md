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

Four phases, in the order a reviewer can check them:

1. **Collection rules and the submission check.** The program's skeleton, C1 to C5, the
   one-folder rule, the test command, and the pull request job. After this phase a
   submission is already judged by the collection's rules.
2. **The browser.** The list page and one page per package, with the claim wording, tools,
   models, install instructions and the "try it" link, built all-or-nothing.
3. **The marketplace file and publishing.** The marketplace file, the `publish` workflow, the
   Claude Code trial and the two sentences of the compatibility note that the trial settles.
4. **Policy, contributing guide and pull request template.** The documents for submitters
   and maintainers, the root README and the licence index.

### What was checked for this plan

Each fact below was read in the code on `main` at `eec6e7b`, or asked of GitHub, on
2026-12-16 (UTC).

- **The checker as a library.** `values_checker.rules.check_collection(directory)` returns a
  `Report` for every folder directly inside the collection, keyed by folder name and sorted.
  A `Report` has `outcome` (`valid`, `invalid`, `unsupported-version`), `failures` (each with
  a `code` such as `V3:...` and a `message`), `rules`, `frontmatter` (set whenever it could be
  read), and `body` and `core` (set when the outcome is valid). A `.mcp.json` nested too
  deeply raises `values_checker.rules.CouldNotJudge` from inside `check_collection`, so no
  package gets a verdict.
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
- **Action releases, latest on 2026-12-16:** `actions/checkout` v7.0.1, `astral-sh/setup-uv`
  v10.4.2, `actions/upload-pages-artifact` v5.0.0, `actions/deploy-pages` v5.0.1.
- **The example packages.** `example-roman-catholic` no longer bundles a catechism. Its skill
  tells the model to search the web and read the Catechism on `vatican.va`, whose address
  is written in the skill.

### Settled in this plan

These are points where the spec is silent or general and the code has to choose. Each takes
the simplest deterministic answer, is pinned by a test, and is stated in the policy or the
contributing guide where a submitter would meet it.

1. **"UTF-8 text" (C4)** means a file whose bytes decode as UTF-8 with no errors and contain
   no NUL byte.
2. **"10 MB" (C4)** means 10,000,000 bytes: the sum of the sizes of every file in the package
   folder, at any depth, hidden files included.
3. **The one-folder rule** looks at each changed path that begins `values/` and takes the
   next segment of the path, whether it names a folder or a file. More than one distinct
   segment fails. So does any changed path outside `values/` when at least one path inside
   it changed. A rename counts as both its old and its new path.
4. **Markup in the hostile test package.** The standard keeps `name`, `tags`, server names
   and language tags to characters that cannot form markup, and forbids `<`, `>` and `"` in
   `steward.name`. The hostile package puts markup in every field that allows it:
   `description`, the body, `tradition`, `authors`, a model's `base`, `adapter` and
   `description`, a server's `url`, a skill's `description`, and the names of bundled files.
5. **Grouping by tradition** compares the first item of `tradition` with the letters A to Z
   folded to lower case and nothing else, as the checker folds case for section names. The
   label shown for a group is the spelling used by the first package in it, in order of
   name. A package with no `tradition` is in no tradition group.
6. **An address a skill may point at.** The policy refuses a skill that tells the model to
   fetch from an address the package does not declare. An address written in the package
   itself counts as declared. So the merged `example-roman-catholic`, whose skill names
   `vatican.va`, meets the policy. What the policy keeps out is a skill that sends the user's
   words to an address the package does not name.
7. **How the core is shown.** The page shows the body in full, then the core under its own
   heading with the section's name. When the core is the whole body, the page says so and
   does not repeat it.
8. **Site addresses.** The list page is `index.html`. Each package page is
   `values/<name>/index.html`. Styles and the one script are under `assets/`. Nothing else is
   at the top level, so no package name can collide with a site page.
9. **Language filter** compares tags with A to Z folded, because BCP 47 tags are
   case-insensitive.

## Phases (Machine Readable)

```json
{
  "phases": [
    {"id": "phase_1", "title": "Collection rules and the submission check"},
    {"id": "phase_2", "title": "The browser"},
    {"id": "phase_3", "title": "The marketplace file and publishing"},
    {"id": "phase_4", "title": "Policy, contributing guide and pull request template"}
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
  `values-checker` from `../spec/checker` as an **editable** path source (see Executive
  Summary on how the checker finds its files), `typer`, `jinja2`. `jinja2` is used from
  Phase 2. It is declared here so that the lock file is made once.
- `browser/uv.lock`, committed.
- `browser/.gitignore`: `.venv/` and `__pycache__/`, as `spec/checker/.gitignore` has.
- `browser/settings.toml`: the collection's settings, read with the standard library's
  `tomllib`:
  - `examples`: the four example package names;
  - `licences`: `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-ND-4.0`, `MIT`, `Apache-2.0`;
  - `size_limit_bytes`: 10,000,000;
  - and keys used by later phases, added in those phases.
- `browser/values_browser/__init__.py`, `__main__.py`.
- `browser/values_browser/settings.py`: loads and checks `settings.toml`. An unknown or
  missing key, or a value of the wrong type, stops the program with a message naming it.
- `browser/values_browser/collection.py`: rules C1 to C5. It takes a collection path and the
  settings and returns, for each package folder, the checker's `Report` and the list of
  collection failures, each a code such as `C2:licence-not-accepted` and a sentence. C1
  carries the checker's rule identifiers into its sentence. A `CouldNotJudge` from the
  checker becomes one collection-wide C1 failure, `C1:could-not-judge`, with the checker's
  reason. C2 and C5 are not applied to a package named in `examples`. C3 reads `.mcp.json`
  with `json.loads` only after the checker has found the package valid, which guarantees its
  shape. A server with `command` is local, as the checker decides.
- `browser/values_browser/changes.py`: the one-folder rule, over a list of changed paths, as
  settled in point 3 above.
- `browser/values_browser/cli.py`: a Typer command line with:
  - `check <collection>`: prints `accepted` or `refused` with the rules for each package, as
    the checker prints its own results. Exit 0 when every package is accepted, 1 when any is
    refused, 2 when the collection could not be judged.
  - `changes`: reads changed paths from standard input, one per line. Exit 0 or 1, with a
    sentence saying which paths broke the rule.
  - `tests`: runs every test case (below) with the network blocked.
  
  `check` blocks the network too.
- `browser/values_browser/tests.py`: the test cases, as functions that a `tests` command runs
  in order, reporting every failure and exiting non-zero if there is any. This follows the
  repository's convention: the checker has no unit-test files and is tested by its own
  commands.
- `browser/fixtures/.gitattributes`: `* -text`, so the C4 fixture keeps its bytes.
- `browser/fixtures/rules/`: one collection per case, each holding one small package made for
  that case:
  - `accepted`
  - `c1-invalid` (a V3 failure)
  - `c1-later-version`
  - `c2-no-version`
  - `c2-no-license`
  - `c2-licence-not-accepted`
  - `c3-local-server`
  - `c4-not-utf8`
  - `c4-nul-byte`
  - `c5-example-prefix`
  - `exempt-example` (on a test examples list, with no `version` or `license`)
  - `exempt-example-local-server`
- `browser/fixtures/rules.json`: for each case, the outcome and the exact failure codes
  expected, written by hand. They are not the program's own output.
- `.github/workflows/checks.yml`: a second job, `collection`. It:
  1. checks out with `fetch-depth: 2`;
  2. sets up uv and runs `uv sync --project browser --locked`;
  3. on a pull request only, runs
     `git diff --name-only --no-renames HEAD^1 HEAD | uv run --project browser python -m values_browser changes`,
     and prints the changed paths first, so the log shows what was judged;
  4. runs `check values/` and `tests`.

  The top-level `permissions: contents: read` and the existing job are unchanged. The
  `actions/checkout` and `astral-sh/setup-uv` versions match the existing job.
- `.codev/config.json`: porch's `build` check adds `uv sync --project browser --locked`, and
  its `tests` check adds the browser's `tests` and `check values/`.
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
      checker cannot judge each fail C1.
- [ ] `check values/` accepts all four examples, although `plain-speaking` has neither
      `version` nor `license`. An example that declares a local server fails C3.
- [ ] The `changes` rule fails for two folders under `values/`, and for one folder there plus
      a file outside. It passes for one folder, and for changes with nothing under `values/`.
- [ ] `checks.yml` asks for no write permission and names no secret.
- [ ] `check` and `tests` run with the network blocked.
- [ ] The browser's environment imports `values_checker` from this checkout's `spec/checker`.
- [ ] The four checker commands still pass, and the pull request's own `collection` job
      passes on GitHub. Its log shows the changed paths it judged, which include nothing
      under `values/`.

#### Test Plan

All in `tests.py`, run by `uv run --project browser python -m values_browser tests`:

- `rule_fixtures`: every case in `rules.json` gives its expected outcome and codes.
- `could_not_judge`: copies the `accepted` fixture into a temporary directory and writes a
  `.mcp.json` nested 100,000 levels deep. `check` reports `C1:could-not-judge` and exits 2.
  The file is made at test time, not committed.
- `size_limit`: a temporary copy of `accepted` with a file that brings the folder to
  10,000,001 bytes fails C4. At exactly 10,000,000 bytes it passes.
- `examples_exemption`: `values/` is accepted with the real settings.
  `exempt-example-local-server` fails C3.
- `one_folder`: a table of path lists covering the cases in the acceptance criteria, a
  rename, and a file directly inside `values/`. Each row has its expected result.
- `workflow_permissions`: the text of `checks.yml` contains no `write` and no `secrets.`, and
  has `permissions:` with `contents: read`.
- `network_blocked`: the test run opens no socket (`block_network()` is applied first). A
  deliberate socket call inside the test must raise, which proves the block is in place.
- `checker_location`: `values_checker.__file__` lies under this repository's `spec/checker`.

Manual: on this project's pull request, read the `collection` job's log.

### Phase 2: The browser

**Dependencies**: Phase 1

#### Objective

`build <collection> --out <directory>` writes a static site: a list page and one page per
package showing everything in part 9 of the spec. It writes nothing at all when any package
fails a check.

#### Files to Create / Modify

- `browser/values_browser/site.py`: builds the site.
  - It first runs Phase 1's collection rules. On any failure it writes nothing and exits 1,
    or 2 when the collection could not be judged.
  - It renders every page into a new temporary directory beside `--out`. Only when every
    page is written does it move that directory into place, replacing an earlier build
    there.
  - It uses Jinja2 with autoescaping on for every template.
  - It blocks the network.
- `browser/values_browser/page.py`: turns one `Report` and its package folder into what a
  page shows. It takes the body and core from the `Report` and the skills from the checker's
  `skills._frontmatter` (point 4 under Risks). It lists `references/` files in order of path,
  and reads `.mcp.json` as in Phase 1. The words for each kind of claim, for the examples,
  for each `prompt` value, and for each Claude Code outcome are fixed strings here, taken from
  parts 3, 5 and 9 of the spec.
- `browser/values_browser/templates/list.html.jinja`, `package.html.jinja`,
  `base.html.jinja`. Templates end `.jinja`, so that the repository holds no `.html` file
  (see the test `no_built_pages`).
- `browser/values_browser/assets/site.css` and `list.js`. The script reads data attributes
  on each list item and hides or shows them. All matching and grouping keys are computed in
  Python.
- `browser/settings.toml` gains:
  - `repository_url` and `branch`, for links to folders, files, READMEs and history;
  - `repository` (`owner/name`), for the Claude Code commands;
  - `marketplace_name` (`values-md`);
  - `chatbot_link`, a pattern with `{name}`, empty for now;
  - `claude_code_single_file`, one of `nothing-to-use`, `refused` or `not-tried`. It starts
    as `not-tried` until Phase 3's trial.
- `browser/values_browser/cli.py`: the `build` command.
- `browser/fixtures/site/`: a collection for the site tests:
  - one package of each kind of claim, including an `individual` package with a `steward.url`;
  - packages declaring a remote server, and none;
  - models with `prompt` `required`, `optional` and `omit`, and one with the field absent;
  - a package with a skill, bundled texts and a README;
  - two packages whose first `tradition` differs only in case;
  - several languages;
  - packages named `index` and `search`;
  - a package with a core section and one whose body is its own core;
  - `hostile`, as in point 4 of "Settled in this plan".

  Its expected results are in `browser/fixtures/site.json`, written by hand: for each package,
  the claim wording key, the facts each page must state, and each filter's expected members.

Every page has:

- a `Content-Security-Policy` meta element: `default-src 'none'; style-src 'self';
  script-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'`;
- only relative links between built pages;
- the footer line that listing is not endorsement, and links to the policy, the standard and
  the contributing guide in the repository.

#### Deliverables

- [ ] The `build` command, templates, assets and settings.
- [ ] The site fixture collection and its expected results.
- [ ] Tests for this phase.
- [ ] A one-off measurement of the built size of `values/`, recorded in the review.

#### Acceptance Criteria

- [ ] Building `values/` gives `index.html` and `values/<name>/index.html` for each of the
      four packages, and nothing else needs to run to view them.
- [ ] Every criterion under "The browser" in the spec holds for the site fixture and for
      `values/`, each by a named test below.
- [ ] Building a collection with one refused package writes nothing, and the build exits
      non-zero.
- [ ] Search and each filter, tried by hand in a browser on a site served from a
      subdirectory, narrow the list as the expected results say. The date is recorded.

#### Test Plan

In `tests.py`. Pages are parsed with the standard library's `html.parser`, and every check is
made on parsed text and attributes, not on the program's own earlier output.

| Test | Spec criterion it decides |
|---|---|
| `site_pages_exist` | list page and one page per package |
| `list_fields_and_order` | the fields of part 9 for each package, in order of name |
| `filter_keys` | each filter's members equal `site.json`; the two case-variant traditions are one group; the search text of each item holds its name, description, steward, tradition and tags |
| `no_script_content` | every fact in `site.json` is present in the delivered HTML, with no script run |
| `prompt_is_body` | the text of the prompt block, unescaped, equals `Report.body` exactly, for every package |
| `core_shown` | the core block equals `Report.core`, or the page says the whole text is the core |
| `claim_wording` | each kind of claim has its fixed wording; the `individual` steward address is labelled as given by the package and not checked; the site's own templates and fixed strings contain no "verified", no "endorsed" outside the line that listing is not endorsement, and no badge, tick or icon element (package text is not searched, since a description may use any word) |
| `examples_wording` | each example page has the examples wording and no sentence saying a site was checked |
| `addresses` | the `index` and `search` packages have their own pages, and `index.html` is still the list |
| `readme_and_texts` | a README link where there is a README; the part 6 sentence above bundled texts |
| `tools` | each server's name and address and the part 5 sentence; "connects to nothing" where there is no server |
| `models` | each model's fields and the meaning of `required`, `optional`, `omit`, and of an absent value read as `required` |
| `claude_code` | the commands name the repository, the marketplace and the package; each of the three single-file outcomes gives its wording, with no commands when the outcome is `refused` |
| `hostile_text` | every hostile string appears as text; no element or attribute comes from package text; the only `script` and `link` elements are the site's own, with relative addresses |
| `csp_present` | every page has the policy meta element |
| `relative_links` | no internal link starts with `/`; every relative link resolves to a built file when the site's root is a subdirectory |
| `footer` | the endorsement line and the three links on every page |
| `chatbot_link` | absent when the setting is empty; with the setting set, each package page links to the pattern with its own name |
| `all_or_nothing` | building a collection with one refused package leaves `--out` as it was, whether it did not exist or held an earlier build |
| `no_built_pages` | `git ls-files '*.html'` is empty |
| `deliberate_breaks` | the checks behind `hostile_text`, `relative_links`, `claim_wording` and `csp_present` are each run once against a page broken on purpose, and must report it |

Manual: build `values/` and the site fixture into a directory served by
`python -m http.server` from its parent, so the site sits under a subdirectory. In a
browser, try the search box and each filter, and look at one package page with scripts
turned off. If no browser can be driven, record this as not verified. Measure the size of
the built site and of the list page.

### Phase 3: The marketplace file and publishing

**Dependencies**: Phase 2

#### Objective

The repository ships `.claude-plugin/marketplace.json`. After each change on `main`, a
workflow regenerates and commits it and publishes the site to GitHub Pages, with no person
involved and nothing published when any check fails. A real Claude Code trial settles what a
single-file package does there, and the site and the compatibility note say what was seen.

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
- `browser/settings.toml`:
  - `marketplace_owner` ("The values.md project") and `marketplace_description`;
  - `claude_code_single_file`, set from the trial below.
- `.claude-plugin/marketplace.json`: generated by the command and committed.
- `.github/workflows/publish.yml`:
  - **Trigger:** a push to `main` that touches `values/**`, `browser/**` or the workflow
    itself, and `workflow_dispatch`.
  - **Concurrency:** one run at a time, none cancelled.
  - **Job `build`**, with `contents: write`:
    1. check out and sync the environment;
    2. `build values/ --out _site`;
    3. `marketplace values/ --write .claude-plugin/marketplace.json`;
    4. if the file changed, commit it as `github-actions[bot]` with the message
       "Regenerate the marketplace file" and push;
    5. upload `_site` with `actions/upload-pages-artifact`.
  - **Job `deploy`**, which needs `build`, with `pages: write` and `id-token: write` and the
    `github-pages` environment: `actions/deploy-pages`.
  - **Failure:** a failure in step 2 or 3 stops the job before the commit and the upload.
- `spec/compatibility.md`: the sentence at line 361 becomes a statement that this repository
  ships the file at `.claude-plugin/marketplace.json`, generated from `values/`. The sentence
  at line 366 becomes what the trial showed, with its date and Claude Code's version, or that
  it could not be tried. Nothing else in the note changes.

#### Deliverables

- [ ] The `marketplace` command and the committed marketplace file.
- [ ] The `publish` workflow.
- [ ] The Claude Code trial, recorded in the review with date and version, and
      `claude_code_single_file` set from it.
- [ ] The two corrected sentences.
- [ ] Tests for this phase.

#### Acceptance Criteria

- [ ] The committed file's `plugins` list equals, value for value, what
      `python -m values_checker marketplace values/ --root .` prints.
- [ ] `claude plugin validate` passes on the file with no warning about a missing
      description, or it is recorded as not verified.
- [ ] A package folder added to a copy of `values/` appears in the marketplace document and
      in the built site after one run of each command, with no other change.
- [ ] With a refused package in the collection, `marketplace --write` leaves the file's bytes
      as they were.
- [ ] The standard's `consistency` check passes after the two sentences change.
- [ ] `publish.yml` gives write permission only to its two jobs, only for what each needs,
      and runs only on `main` or by hand.

#### Test Plan

In `tests.py`:

- `marketplace_matches_checker`: the generated `plugins` list equals the parsed output of the
  checker's `marketplace values/ --root .`, run as a subprocess.
- `marketplace_file_current`: the committed file equals the generated document byte for byte.
- `added_package`: a temporary copy of `values/` plus a fixture package. After `build` and
  `marketplace`, the new entry and the new page are both present.
- `marketplace_all_or_nothing`: with a refused package, `--write` leaves an existing file's
  bytes unchanged and creates no file where none was.
- `publish_permissions`: in the text of `publish.yml`, write permissions appear only inside
  the two jobs, and the triggers are `push` to `main` and `workflow_dispatch` only.

**The Claude Code trial**, run by hand. It uses a temporary copy of the repository outside the
worktree and a throwaway configuration directory in the scratchpad (`CLAUDE_CONFIG_DIR`), so
it touches nothing in the person's home directory:

1. `claude plugin validate` on the copy's marketplace file.
2. `claude plugin marketplace add <copy>`, then install `example-islam` (a folder package)
   and `plain-speaking` (a single file). Record what happens to each.

The result sets `claude_code_single_file`. If `claude` cannot be run, that setting stays
`not-tried` and the criterion is recorded as not verified.

### Phase 4: Policy, contributing guide and pull request template

**Dependencies**: Phases 1 to 3 (the guide names their commands and the site)

#### Objective

A submitter can learn what is accepted and how to submit, and a maintainer has the policy and
the checklist to review against.

#### Files to Create / Modify

- `POLICY.md`: parts 2, 3, 5, 6 and 7 of the spec as the owner approved them, in plain words.
  It also covers:
  - the owner as the only maintainer for now;
  - the list of removed names, empty;
  - the readings in points 1, 2 and 6 of "Settled in this plan", in a submitter's terms;
  - the line in the spec's part 5 on skills that carry programs or run commands.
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
    does and does not get.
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
- [ ] The licence index says each package is under its own declared licence.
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
- **By reading:** the policy, part by part, against the spec. The guide's seven points, in
  order.

## After merge (verify phase)

These criteria need the owner's administrative action or a merged `main`, so they are
verified after the pull request merges:

- **Pages.** The owner enables GitHub Pages with "GitHub Actions" as its source, ideally
  before the merge so that the first `publish` run deploys. If it is enabled later, the
  workflow is run again by hand. The review records the public address,
  `https://faithfamilytechnologynetwork.github.io/values.md/`, and the date it was opened.
- **A package added after merge.** With the owner's agreement, a test package is added
  through a pull request and later removed, to show it reaching the published site and the
  marketplace file on `main`. Otherwise this is recorded as not verified.
- **Marketplace from GitHub.** The marketplace is added in Claude Code from
  `faithfamilytechnologynetwork/values.md` and a folder package is installed.

## Risks and Mitigation

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| The checker, used as a library, breaks when installed other than editable. | Low | High | The path source is editable, and the `checker_location` test fails if the checker is imported from anywhere but the checkout. |
| `skills._frontmatter` is private and could be renamed in the checker. | Low | Low | It is in the same repository, and a test reads a skill through it on every run, so a rename fails the tests at once. Using it avoids a second reader of `SKILL.md`. Making it public would mean changing `spec/`, which is out of scope. |
| `HEAD^1` on a pull request is not the base branch, so the one-folder rule judges the wrong paths. | Low | Medium | The job prints the paths it judged. This project's own pull request is the first check: its paths must be exactly the PR's. |
| The automatic commit loses a race with another push to `main`. | Low | Low | The push fails, the job fails and nothing is deployed. The next run, or a run by hand, regenerates the file. |
| The marketplace commit succeeds and the Pages deploy then fails. | Low | Low | The file and the site are two steps. The next run brings the site up to date. The workflow can be run by hand. |
| Pages is not enabled when this pull request merges. | Medium | Low | The deploy job fails and nothing else is affected. The owner enables Pages and runs the workflow by hand. Raised with the architect at the plan gate. |
| A hostile package finds a way to put markup on the page. | Low | High | Autoescaping in every template, a content security policy, the hostile fixture, and a deliberate break proving the test can fail. |
| The search and filter script cannot be tested without a browser. | Medium | Low | All matching keys are computed in Python and tested there. The script only compares them, and it is tried by hand once. |
| Claude Code cannot be run for the trial. | Low | Medium | The setting stays `not-tried`, the page says so, and the criterion is recorded as not verified. |
| The cold reader writes a package that fails. | Medium | Low | That is the test working. The guide is fixed and the test run again. |
| Load on the shared machine. | Medium | Low | Heavy runs (test suites, consultations) start only while the five-minute load is under 30, one consultation at a time, as the owner asks. |

## Documentation Updates

- Public: `POLICY.md`, `CONTRIBUTING.md`, the pull request template, `browser/README.md`, the
  root README, `spec/LICENSE.md` and two sentences of `spec/compatibility.md`.
- Codev governance, in the review phase:
  - `codev/resources/arch.md`: the layout gains `browser/`; the checks section gains the
    browser's commands and the `collection` and `publish` workflows; a section on the
    collection's rules and the site.
  - `arch-critical.md` and `lessons-critical.md`, within their caps.
