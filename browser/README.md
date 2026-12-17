# The collection's program

This directory holds the program that looks after the collection in [`values/`](../values/).
It applies the collection rules to every package, checks that a pull request changes one
package folder at most, builds the browser, a static website for looking through the
collection, writes the collection's Claude Code marketplace file, and has its own tests. It reads packages only through the standard's
checker in [`spec/checker`](../spec/checker/), so it never reads a `VALUES.md` differently
from the standard.

It runs from a checkout of this repository, with [uv](https://docs.astral.sh/uv/). It makes no
network call: each command below blocks the network while it runs.

## Commands

Run each from the root of the repository.

```sh
uv sync --project browser --locked
uv run --project browser python -m values_browser check values/
uv run --project browser python -m values_browser build values/ --out "$(mktemp -d)/site"
uv run --project browser python -m values_browser marketplace values/
uv run --project browser python -m values_browser marketplace values/ --write .claude-plugin/marketplace.json
git diff -z --name-only --no-renames main...HEAD | uv run --project browser python -m values_browser changes
uv run --project browser python -m values_browser tests
```

- `check <collection>` applies the standard's checks and then the collection rules to every
  package folder in the collection, and prints `accepted` or `refused` for each, with the
  rules a refused package breaks. It exits 0 when every package is accepted, 1 when any is
  refused, and 2 when the standard's checker could not judge the collection at all, or when
  the path given is not a directory holding package folders. The message says which.
- `build <collection> --out <directory>` builds the browser for the collection into a
  directory that must not exist yet. It applies the collection rules first and writes
  nothing unless every package is accepted. It exits 0 when the site is built, 1 when any
  package is refused, and 2 when the collection could not be judged, when the output
  already exists or has no directory to go in, or when the collection holds no package.
- `marketplace <collection>` prints the collection's Claude Code marketplace document, and
  `--write <file>` writes it to the file in place of printing it. It applies the collection
  rules first and prints or writes nothing unless every package is accepted. It exits 0
  when the document is made, 1 when any package is refused, and 2 when the collection could
  not be judged, when the collection holds no package, or when the file has no directory to
  go in or is a directory.
- `changes` reads the paths a pull request changes, separated by NUL as `git diff -z` writes
  them, prints them, and applies the one-folder rule. It exits 0 when the rule holds and 1
  when it does not. Above, `main...HEAD` gives the paths the branch changed since it left
  `main`, as the pull request job judges them.
- `tests` runs this program's tests. The cases and their expected results are in
  [`fixtures/`](fixtures/), written by hand.

The same commands run on every pull request, in the `collection` job of
[`.github/workflows/checks.yml`](../.github/workflows/checks.yml). There `build` and
`marketplace` are trials: the site and the document they make are thrown away.

## The collection rules

The standard decides whether a package is valid. These rules are the collection's own, and
not part of the standard. A package is accepted only if:

| Rule | A package is accepted only if |
|---|---|
| C1 | It is a folder that the standard's checker finds valid. A package that is invalid, or targets a version of the standard the checker does not implement, is refused. A `.mcp.json` nested too deeply for the checker to read stops the whole run with no verdict for any package. |
| C2 | Its `VALUES.md` has a `version`, and a `license` that is on the collection's list. |
| C3 | Its `.mcp.json`, if it has one, declares no local server: no server with a `command`. |
| C4 | Every file in it is UTF-8 text, and its files come to no more than 10 MB together. |
| C5 | Its name does not begin `example-`. |
| C6 | At its top level it holds nothing but `VALUES.md`, `README.md`, `LICENSE`, `NOTICE`, `.mcp.json`, `skills/` and `references/`. |

How they are read:

- C2 to C6 are judged only for a package that passes C1. A package the checker refuses is
  reported for C1 alone, with the checker's own failures beneath it.
- C2 and C5 are not applied to the standard's own examples, which `settings.toml` names. C1,
  C3, C4 and C6 are.
- Licences are compared exactly, case included, against the SPDX spellings in
  `settings.toml`. `mit` is refused, and the message names `MIT`.
- "UTF-8 text" means a file whose bytes decode as UTF-8 with no errors and hold no NUL byte.
- "10 MB" means 10,000,000 bytes: the sizes of every file in the package folder added up, at
  any depth, hidden files included.
- C6 compares the names of the entries directly inside the package folder, exactly, case
  included, and looks at nothing else: `readme.md` and `LICENSE.md` are refused, and so is any
  hidden file but `.mcp.json`. Each entry it refuses is reported on its own line. `LICENSE`
  and `NOTICE` are allowed for a licence's text and notices, which a licence such as
  Apache-2.0 asks a redistributor to pass on; C4 applies to them as to any file. It is the
  collection's own rule: the standard lets a package folder carry files for one product. The
  reason is Claude Code. Its plugin reference says that without a manifest "Claude Code loads
  the components it finds in the standard layout", which includes `hooks/hooks.json`,
  `commands/`, `agents/`, `output-styles/` and `bin/`, and its hooks reference says a command
  hook will "run a shell command" (documented, read on 2026-12-17). A package with a
  `hooks/hooks.json`, added to a copy of this collection and installed from the marketplace in
  Claude Code 2.1.351, was listed with its hook (observed on 2026-12-17). Whether the hook
  then runs in a session was not tried.

## The one-folder rule

A pull request that changes anything under `values/` changes one package folder there and
nothing else. It fails when it:

- changes a file directly inside `values/`, which belongs to no package;
- changes more than one folder under `values/`;
- changes anything outside `values/` as well.

A rename counts as both its old and its new path, so moving a file between two package
folders changes both. A pull request that changes nothing under `values/` is not affected by
the rule.

## The site

`build` writes plain HTML pages, one stylesheet and one script, for the list page's search
and filters. Nothing else needs to run to view them, and they hold every link as a relative
address, so the site works from any directory a server puts it in.

- `index.html` is the list of every package, in order of name. Each package's page is
  `values/<name>/index.html`, and the stylesheet and the script are under `assets/`. Nothing
  else is at the site's root, so no package name can take the address of the list page.
- The site is all of the collection or none of it. The pages are written into a new
  directory beside the output and moved into place only when every page is written, so a
  build that fails leaves nothing behind.
- Everything from a package is shown as text. Every template is rendered with escaping on,
  a package's Markdown is not rendered, and the prompt is shown exactly as the standard's
  checker reads the body. A server's address is shown as text and never made a link.
- Links into the repository point at `values/<name>` on the branch named in the settings,
  whatever directory the site was built from, because the site describes the collection in
  `values/`. Each segment of a path is URL-encoded.
- Every page carries a content security policy in a `meta` element, before anything it
  loads: `default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self';
  base-uri 'none'; form-action 'none'`. A page loads only the site's own stylesheet, and the
  list page the site's own script.
- Package text reaches an attribute in only two ways. A link's `href` holds the steward's
  address, which the standard holds to an `https` address with no space or quote, or a
  link into the repository, whose path is URL-encoded. A list item's `data-search` and
  `data-tradition`, and the value of a choice in the tradition filter, hold the keys
  below; the script only reads them as strings to compare. Every attribute is escaped.

The list page's search and filters:

- Every key is made when the site is built. The script compares them and hides or shows
  each list item, and does nothing else. The search box and the filters are delivered
  hidden and the script shows them, so without scripts the whole list is there and no
  control does nothing.
- Keys are folded: the letters A to Z go to lower case and nothing else changes, as the
  standard's checker compares section names.
- The search text of a package is its name, description, steward, tradition and tags,
  folded, one to a line. A search keeps a package when its search text holds what the
  visitor typed, folded the same way and with space around it dropped. A search box drops a
  newline from what is typed, so one search never runs from one part into the next.
- Packages are grouped by the first item of `tradition`, folded. A package with no
  tradition is in no group. Languages are compared as whole tags, folded, so `en` and
  `en-GB` are two choices and `en-GB` and `EN-gb` are one.
- A tradition or a language is labelled as the first package that has it, in order of name,
  spells it. The choices are in order of their folded spelling, and the kinds of claim are
  those some package makes, in the standard's order.

How a page reads a package:

- The steward's address is a link only for an `organization` or an `official` package that
  is not one of the standard's examples, because only there did the collection check a
  statement at that address. For any other package it is shown as text, labelled as an
  address the package gives that the collection has not checked.
- The version, the licence, the authors, the tradition, the languages and the tags are
  shown when the package gives them.
- The prompt is shown in full, then the core under its own heading with its section's name.
  When the whole body is the core, the page says so and does not repeat it.
- A model whose `prompt` is not given is shown as `required`, the standard's default.
- A package has nothing Claude Code reads when it declares no server and has no skill,
  whatever other files it has. A README does not count, and neither does a `.mcp.json`
  whose `mcpServers` is empty. Such a page says what was seen when one was installed in
  Claude Code, by the setting below.
- Bundled texts are the files under `references/`, at any depth, in order of path.

## The marketplace file

[`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json) lists every package in
`values/`, so that each one installs in Claude Code from this repository. Nobody edits it by
hand, and a submission does not change it: the `publish` workflow below writes it after each
change on `main`.

- Its `plugins` are the entries the standard's checker makes, by the mapping in the
  standard. This program writes no mapping of its own, and its entries are, value for
  value, what the checker's own `marketplace values/ --root .` prints.
- The entries' paths are written from the collection's parent, as the checker's command
  writes them by default. So the file belongs in `.claude-plugin/` in that directory, which
  for `values/` is the root of the repository.
- Its `name`, `owner` and `description` are settings.
- It is JSON indented two spaces, with non-ASCII letters kept as they are, and a final line
  feed.
- It is all of the collection or none of it. When any package is refused, the file is left
  as it was. It is written to a temporary file beside it, which then replaces it in one
  step, so it is always either the old file or the new one.

## Publishing

[`.github/workflows/publish.yml`](../.github/workflows/publish.yml) runs after each push to
`main` that changes `values/`, this directory, the standard in `spec/`, the marketplace file
or the workflow itself, and can be run by hand. The standard is there because its checker
reads every package and makes the marketplace entries. The marketplace file is there because
the one-folder rule does not stop a pull request that changes it and nothing under `values/`:
if such a change is merged, the run that follows writes the file again from `values/`.
It needs GitHub Pages turned on for the repository, with GitHub Actions as its source. Its
`build` job:

1. fails at once on any branch but `main`, which a run by hand could otherwise be started on;
2. builds the site with `build values/ --out _site`;
3. writes the marketplace file with `marketplace values/ --write .claude-plugin/marketplace.json`;
4. when the file changed, commits it as `github-actions[bot]` and pushes the commit to
   `main`;
5. uploads the site, which its `deploy` job then publishes to GitHub Pages.

When a package is refused, or the site or the file cannot be made for any other reason, the
job stops before the commit and the upload: nothing is committed or published, and the site
and the file stay as they were. A step that fails later stops what follows it, so a commit
can reach `main` with no new site; the next run brings the site up to date. A push made
with the workflow's own token starts no further workflow run, so its commit does not start
the workflow again. One run goes at a time. A run that arrives meanwhile waits, and a newer
one takes the place of any run already waiting. If `main` moves while a run is going and
the file has changed, the run's push is refused and it fails before the upload. The next
run, or a run by hand, brings the site and the file up to date.

Only `build` may write to the repository, and only `deploy` may publish to Pages. The
workflow uses no secret and does not run on pull requests.

## Settings

[`settings.toml`](settings.toml) holds:

- `examples`, `licences` and `size_limit_bytes`, for the collection rules;
- `repository_url` and `branch`, which the site's links into the repository are made from;
- `repository` and `marketplace_name`, which make the two Claude Code commands on each page;
  `marketplace_name` is also the marketplace file's name;
- `marketplace_owner` and `marketplace_description`, the marketplace file's owner and its
  one-line description;
- `chatbot_link`, the link to the reference chatbot with `{name}` where a package's name
  goes. While it is empty, no page shows a "try it" link;
- `claude_code_single_file`: what Claude Code was seen to do when asked to install a package
  it has nothing to read in. `nothing-to-use` means it installs and has nothing to use,
  `refused` means it cannot be installed there and the page shows no commands, and
  `not-tried` means it has not been tried.

A key that is missing or not known stops the program with an error naming it, and so does a
value it cannot use: an outcome that is not one of the three, a chatbot link with no
`{name}`, or an empty name, owner or description for the marketplace file.

## When the checker changes

This program uses the checker from this checkout, installed editable, because the checker
finds the standard's schemas and prompt files by its own path. If the checker's version or
dependencies change, `uv sync --project browser --locked` fails and says that the lock file
needs updating. Run `uv lock --project browser` and commit `browser/uv.lock`.
