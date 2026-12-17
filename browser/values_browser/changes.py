"""The one-folder rule: a pull request that changes anything under `values/` changes one package
folder there and nothing else.

The paths are those `git diff -z --name-only --no-renames` writes, so a rename counts as both
its old and its new path. They are compared as git gave them, byte for byte.
"""

from __future__ import annotations

COLLECTION = "values"


def parse(data: bytes) -> list[str]:
    """The paths in NUL-separated output. Each byte that is not UTF-8 is kept as a surrogate,
    so two different paths never read as the same one."""
    return [path for path in data.decode("utf-8", "surrogateescape").split("\0") if path]


def shown(path: str) -> str:
    """A path as it can be printed: a byte that is not UTF-8 is written as an escape."""
    return path.encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")


def problems(paths: list[str]) -> list[str]:
    """What breaks the rule, one sentence each. An empty list means the rule holds."""
    inside = [path for path in paths if path.startswith(f"{COLLECTION}/")]
    if not inside:
        return []
    found = []
    loose = [path for path in inside if path.count("/") == 1]
    if loose:
        found.append(
            f"a file directly inside {COLLECTION}/ is not part of any package: {_listed(loose)}"
        )
    folders = sorted({path.split("/")[1] for path in inside if path.count("/") > 1})
    if len(folders) > 1:
        found.append(f"more than one package folder is changed: {_listed(f'{COLLECTION}/{folder}/' for folder in folders)}")
    outside = [path for path in paths if not path.startswith(f"{COLLECTION}/")]
    if outside:
        found.append(f"a change under {COLLECTION}/ cannot come with changes outside it: {_listed(outside)}")
    return found


def _listed(paths) -> str:
    return ", ".join(shown(path) for path in paths)
