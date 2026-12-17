# Architecture

This repository holds the values.md standard, the collection of value systems written to it,
the program that checks both, and the collection's own program, which applies the collection's
rules, builds its website and writes its Claude Code marketplace file. It holds no assistant,
no loader and no model client.

## Repository layout

- `spec/` is the standard: three documents (`specification.md` is normative; `rationale.md`
  and `compatibility.md` are not), two JSON Schemas in `schema/`, the three texts a host
  injects in `prompts/`, the fixtures in `fixtures/`, and the checker in `checker/`.
  `spec/README.md` is the index and the command reference.
- `values/` is the collection: one folder per value system, each with `VALUES.md` at its root.
- `browser/` is the collection's program: the collection rules, the one-folder rule, the
  website and the marketplace file. `browser/README.md` is its command reference.
- At the root, `POLICY.md` is the collection's acceptance policy and `CONTRIBUTING.md` its
  guide for submitters; `.github/pull_request_template.md` is the reviewer's checklist.
  `.claude-plugin/marketplace.json` is generated from `values/` and committed by `publish`.
- `codev/` holds the development records. `.codev/config.json` holds the porch checks.
  Consultation records and builder thread files are ignored by git and stay off the branch.
- A reference implementation is planned under `reference/` and is a separate project. Nothing
  in `spec/` or `values/` depends on it.

## Single sources of truth

Each normative thing lives in one place, and every other mention is a checked copy or a path.

- The wrapper, the reminder and the multiple-system preamble are the files in `spec/prompts/`.
  A document under `spec/` that quotes one in a fenced block must match the file byte for byte.
- The frontmatter is defined by `spec/schema/values.schema.json`. The field table in
  `specification.md` must agree with it in both directions, word for word.
- The shape of `.mcp.json` is defined in prose in the specification, and
  `spec/schema/mcp.schema.json` is its mechanical form.
- A package lives once, in `values/`. `spec/` refers to packages by path. The one copy is the
  smallest valid file at the top of `specification.md`, which is compared with
  `values/plain-speaking/VALUES.md`.
- The collection's settings (the examples list, the accepted licences, the size limit, the
  repository and marketplace names, the chatbot link) live once, in `browser/settings.toml`.
- Marketplace entries come only from the checker's mapping. `browser/` adds the file's name,
  owner and description from its settings and nothing else.

## The checker

`spec/checker/` is a Python package, `values_checker`, managed with `uv` and run as
`uv run --project spec/checker python -m values_checker <command>`. Commands: `check`,
`render`, `marketplace`, `fixtures`, `consistency`, `selftest`.

- `reading.py` implements the reading rules: line endings, frontmatter delimiters, YAML, ATX
  headings, fences, the core section. `rules.py` applies V1 to V10 at file, folder and
  collection scope in a fixed order of evaluation. `skills.py` is rule V8.
- The YAML library is used as a parser only. The checker walks its events, refuses anchors,
  aliases and explicit tags, and builds values with its own YAML 1.2 core-schema resolver.
- Markdown handling is written by hand from the standard's own rules. It is deliberately not
  a Markdown parser.
- Nothing is read through a symbolic link. V9 reports the link, and a rule that would need the
  link's content is not judged.
- Exit codes are the checker's and not the standard's: 0 valid, 1 invalid, 3 unsupported
  version, and 2 when no verdict could be reached (`could not judge`, for a `.mcp.json`
  nested too deep to parse, or parsed and too deep to check against its schema; which of the
  two depends on the interpreter). Any other unexpected exception surfaces as a traceback and a
  non-zero exit, on purpose.
- The checker runs from a checkout. It finds the schemas, prompt files and fixtures by path.

## Fixtures and audits

The fixtures are the test suite. There are no unit test files.

- `spec/fixtures/fixtures.json` lists every fixture with its scope, expected outcome, rule
  identifiers and a detail code for each failure. Each valid fixture has an `expected/`
  directory with the wrapper and reminder it must render to.
- `fixtures` fails unless three audits pass: every rule has an invalid fixture, every failure
  the checker can report is caused by some fixture, and every constraint in the two schemas
  is the recorded cause of some fixture's failure, with a valid fixture at every bound.
- `fixtures` blocks socket creation while it runs.
- Fixtures that need a symbolic link are built at run time in a temporary directory and are
  still listed in the manifest.
- `spec/fixtures/.gitattributes` turns off line-ending conversion. Several fixtures exist to
  test exact bytes.
- The expected renderings were made from the normative texts independently of `render`.

## Document consistency

`consistency` reads the Markdown files under `spec/`, outside `fixtures/` and `checker/`, and
checks them against the machine-readable parts through HTML-comment markers
(`values-md:field-table`, `values-md:rule-table`, `values-md:smallest-file`,
`values-md:rendering <path>`). `spec/README.md` documents the markers.

- A fenced block is compared with a file in `prompts/` only when the block opens with one of
  the injected prompt's tags.
- A schema keyword or pattern the field table has no words for is reported as a problem.
- Two copies are outside its reach and are maintained by hand: the worked `marketplace.json`
  in `compatibility.md` and the smallest file in the root `README.md`. The worked example can
  drift from the generated `.claude-plugin/marketplace.json` in the same repository.

`selftest` breaks temporary copies of the fixtures and the documents, one way at a time, and
requires `fixtures` and `consistency` to report each break.

## The collection in values/

A folder directly inside `values/` is a package, and its name equals the package's `name`.
The collection must be valid under the checker's `check values/` and accepted under the
browser's `check values/`, with no network. The checker's `marketplace` command produces
Claude Code marketplace entries from the collection by the mapping in the specification.

- The four packages there from the start are the standard's examples and are listed as such
  in `browser/settings.toml`: the collection's rules C2 and C5 do not apply to them.
- The three packages whose names begin `example-` are illustrations. Each says so in its
  description, body and README, and names the values.md project as steward.
- `plain-speaking` must stay identical to the smallest file shown in the specification, so it
  carries no optional fields.
- A bundled text states its own source and the basis of its public-domain or licence status.

## The collection's program in browser/

`browser/` is a Python package, `values_browser`, managed with `uv` and run as
`uv run --project browser python -m values_browser <command>`. Commands: `check`, `changes`,
`build`, `marketplace`, `tests`. `POLICY.md` states the rules it applies for submitters, and
`browser/README.md` for maintainers.

- It depends on the checker as an editable path source, because the checker finds its own
  files by path; the `checker_location` test fails if it is imported from anywhere else. A
  change to `spec/checker`'s version or dependencies needs `uv lock --project browser`, or
  the `--locked` sync fails.
- It reads a package only through the checker: frontmatter, body and core from the checker's
  `Report`, a skill's frontmatter through `skills._frontmatter`, and marketplace entries from
  `values_checker.marketplace.entries`.
- Rules C1 to C6 are in `collection.py`. C1 is the checker's verdict, with "could not judge"
  ending the run for the whole collection (exit 2). C2 to C6 are judged only once C1 passes.
  C6 is an allow-list of top-level entries compared by name, not a list of forbidden ones.
- `changes` is the one-folder rule over NUL-separated paths from `git diff -z --no-renames`.
- `build` and `marketplace` run the rules first and write nothing on any failure. `build`
  refuses an existing `--out` and renames a finished temporary directory into place.
  `marketplace --write` writes through a temporary file and `os.replace`.
- The site is `index.html`, `values/<name>/index.html` and `assets/`, so no package name can
  take a site page's address. Every template autoescapes, package text is shown as text and
  never rendered as Markdown, every page carries a content security policy, and links between
  pages are relative. The fixed wording for claims, examples, model prompts and Claude Code
  outcomes is in `page.py`.
- Tests are `tests.py`, run by the `tests` command, against hand-written expectations in
  `browser/fixtures/rules.json` and `site.json`. The hostile package and the deeply nested
  `.mcp.json` are written at test time and never committed. Each structural check has a
  deliberate break, in `deliberate_breaks` or in its own test.

## Checks and workflows

`.codev/config.json` points porch's build check at `uv sync --locked` for the checker and for
`browser/`. Its tests check runs eight commands in sequence: the checker's `fixtures`,
`selftest`, `consistency` and `check values/`, then the browser's `check values/`, a `build`
into a new temporary directory, `marketplace values/` and `tests`. The repository has no
`npm` scripts.

- `.github/workflows/checks.yml` runs on every pull request and every push to `main`, with a
  read-only token. Job `checker` runs the checker's four commands. Job `collection` runs, on a
  pull request, the one-folder rule over `git diff HEAD^1 HEAD` (the checkout is GitHub's
  merge commit, whose first parent is the base), then the browser's four commands.
- `.github/workflows/publish.yml` runs on a push to `main` that touches `values/`,
  `browser/`, `spec/`, the marketplace file or the workflow itself, and by hand, on `main`
  only. The marketplace file is a trigger so that a hand edit merged without anything under
  `values/` is overwritten. Job `build`
  (`contents: write`) builds the site, regenerates the marketplace file, commits and pushes it
  when it changed, and uploads the site. Job `deploy` (`pages: write`, `id-token: write`)
  publishes it to GitHub Pages. A failure before the commit publishes nothing.
- Neither workflow pins Python: uv uses the runner's own, which can be a newer release than a
  local one, with different recursion limits.
- No test compares the committed marketplace file with a fresh generation. A submission may
  not touch the file, so such a test would fail on every pull request the collection is for.

## Licences

`specification.md`, `rationale.md` and `compatibility.md` are CC BY 4.0. Each package in
`values/` is under the licence its own `VALUES.md` names, and the four examples are MIT. A
text bundled inside a package that is in the public domain, or under another licence, states
its own source and status. Everything else, `browser/` and the root documents included, is MIT
under the root `LICENSE`, which holds the MIT text and nothing else. `spec/LICENSE.md` says
which licence covers which file.

## Verified-Wrong Assumptions

- Claude Code does not read `VALUES.md`. A package with a `plugin.json` added loads its tools
  and skills there and not its prompt, and a package the checker calls invalid still passes
  `claude plugin validate`.
- Text a Claude Code hook adds is placed in the conversation inside a system reminder. It is
  not in the system prompt.
- A marketplace entry can stand in for a plugin manifest, so a package folder can be listed
  with no `plugin.json` inside it.
- Claude Code does not ignore files a package carries for one product. From a plugin folder
  with no `plugin.json` it loads the components of its standard layout, `hooks/hooks.json`
  among them, so a package the standard calls valid can install a command hook. Rule C6
  exists for this.
- A package with no skill and no server installs in Claude Code from a marketplace without
  error, and gives Claude Code nothing to use.
- The YAML library resolves aliases silently, turns date-like scalars into dates and applies
  merge keys. None of that is YAML 1.2 core schema, which is why the checker has its own
  resolver.
- The Agent Skills reference validator refuses any frontmatter field outside its fixed set,
  accepts skill names in any script, and refuses flow-style YAML that its specification does
  not forbid. Rule V8 copies the first two and not the third.
