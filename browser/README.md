# The collection's program

This directory holds the program that looks after the collection in [`values/`](../values/).
It applies the collection rules to every package, checks that a pull request changes one
package folder at most, and has its own tests. It reads packages only through the standard's
checker in [`spec/checker`](../spec/checker/), so it never reads a `VALUES.md` differently
from the standard.

It runs from a checkout of this repository, with [uv](https://docs.astral.sh/uv/). It makes no
network call: each command below blocks the network while it runs.

## Commands

Run each from the root of the repository.

```sh
uv sync --project browser --locked
uv run --project browser python -m values_browser check values/
git diff -z --name-only --no-renames main HEAD | uv run --project browser python -m values_browser changes
uv run --project browser python -m values_browser tests
```

- `check <collection>` applies the standard's checks and then the collection rules to every
  package folder in the collection, and prints `accepted` or `refused` for each, with the
  rules a refused package breaks. It exits 0 when every package is accepted, 1 when any is
  refused, and 2 when the standard's checker could not judge the collection at all, or when
  the path given is not a directory holding package folders. The message says which.
- `changes` reads the paths a pull request changes, separated by NUL as `git diff -z` writes
  them, prints them, and applies the one-folder rule. It exits 0 when the rule holds and 1
  when it does not.
- `tests` runs this program's tests. The cases and their expected results are in
  [`fixtures/`](fixtures/), written by hand.

The same commands run on every pull request, in the `collection` job of
[`.github/workflows/checks.yml`](../.github/workflows/checks.yml).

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

How they are read:

- C2 to C5 are judged only for a package that passes C1. A package the checker refuses is
  reported for C1 alone, with the checker's own failures beneath it.
- C2 and C5 are not applied to the standard's own examples, which `settings.toml` names. C1,
  C3 and C4 are.
- Licences are compared exactly, case included, against the SPDX spellings in
  `settings.toml`. `mit` is refused, and the message names `MIT`.
- "UTF-8 text" means a file whose bytes decode as UTF-8 with no errors and hold no NUL byte.
- "10 MB" means 10,000,000 bytes: the sizes of every file in the package folder added up, at
  any depth, hidden files included.

## The one-folder rule

A pull request that changes anything under `values/` changes one package folder there and
nothing else. It fails when it:

- changes a file directly inside `values/`, which belongs to no package;
- changes more than one folder under `values/`;
- changes anything outside `values/` as well.

A rename counts as both its old and its new path, so moving a file between two package
folders changes both. A pull request that changes nothing under `values/` is not affected by
the rule.

## Settings

[`settings.toml`](settings.toml) holds the list of examples, the accepted licences and the
size limit. A key that is missing or not known there stops the program with an error naming
it.

## When the checker changes

This program uses the checker from this checkout, installed editable, because the checker
finds the standard's schemas and prompt files by its own path. If the checker's version or
dependencies change, `uv sync --project browser --locked` fails and says that the lock file
needs updating. Run `uv lock --project browser` and commit `browser/uv.lock`.
