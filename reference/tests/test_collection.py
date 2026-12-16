"""What the collection offers: the fixtures, the example packages, and declared models."""

from __future__ import annotations

import json
import shutil

import pytest
from conftest import COLLECTION, FIXTURES, STEWARD, built, fixture_entries, write_package
from values_checker import rules

from values_host import collection, pane
from values_host.collection import INVALID, UNSUPPORTED_VERSION, VALID
from values_host.settings import REPOSITORY, Settings

PACKAGE_FIXTURES = [entry for entry in fixture_entries() if entry["scope"] in ("file", "folder")]
COLLECTION_FIXTURES = [entry for entry in fixture_entries() if entry["scope"] == "collection"]


def _report(entry: dict, path) -> rules.Report:
    return rules.check_file(path) if entry["scope"] == "file" else rules.check_folder(path)


def _folder(entry: dict, path):
    return path.parent if entry["scope"] == "file" else path


@pytest.mark.parametrize("entry", PACKAGE_FIXTURES, ids=lambda entry: entry["path"])
def test_each_package_fixture_is_listed_as_the_standard_says(entry):
    settings = Settings()
    with built(entry) as path:
        listed = collection.listing(_folder(entry, path), _report(entry, path), settings)
        assert listed.outcome == entry["outcome"]
        if listed.outcome == INVALID:
            assert list(listed.rules) == entry["rules"]
            assert listed.package is None
        elif listed.outcome == UNSUPPORTED_VERSION:
            assert listed.rules == ()
            assert listed.package is None
        else:
            # A valid fixture renders, through the pane, to exactly its expected texts.
            expected = _folder(entry, FIXTURES / entry["path"]) / "expected"
            package_pane = pane.with_package(listed.package, settings)
            assert package_pane.system_prompt.encode("utf-8") == (expected / "wrapper.txt").read_bytes()
            assert listed.package.reminder.encode("utf-8") == (expected / "reminder.txt").read_bytes()
            assert package_pane.request()["messages"][0] == {"role": "system", "content": package_pane.system_prompt}


def test_the_fixtures_cover_every_outcome():
    outcomes = {entry["outcome"] for entry in PACKAGE_FIXTURES}
    assert outcomes == {VALID, INVALID, UNSUPPORTED_VERSION}


@pytest.mark.parametrize("entry", COLLECTION_FIXTURES, ids=lambda entry: entry["path"])
def test_each_collection_fixture_is_listed_as_the_standard_says(entry):
    with built(entry) as path:
        listed = {item.folder: item for item in collection.read(Settings(collection=path))}
    assert sorted(listed) == sorted(entry["packages"])
    for folder, expected in entry["packages"].items():
        assert listed[folder].outcome == expected["outcome"]
        assert list(listed[folder].rules) == expected.get("rules", [])


def test_the_example_packages_are_listed_and_valid():
    listed = {item.folder: item for item in collection.read(Settings())}
    for folder in ("plain-speaking", "example-islam", "example-roman-catholic", "example-principled-pluralism"):
        assert listed[folder].outcome == VALID
        assert listed[folder].package.name == folder


def test_a_folder_added_to_the_collection_appears_at_the_next_listing(tmp_path):
    copy = tmp_path / "values"
    shutil.copytree(COLLECTION, copy)
    settings = Settings(collection=copy)
    before = [item.folder for item in collection.read(settings)]
    write_package(copy, "added-later", STEWARD, "Be kind.\n")
    after = {item.folder: item for item in collection.read(settings)}
    assert "added-later" not in before
    assert after["added-later"].outcome == VALID
    assert set(before) < set(after)


def test_a_broken_folder_is_refused_while_the_rest_load(tmp_path):
    copy = tmp_path / "values"
    shutil.copytree(COLLECTION, copy)
    broken = copy / "broken-package"
    broken.mkdir()
    (broken / "VALUES.md").write_text("---\nname: broken-package\n---\nNo description or steward.\n", encoding="utf-8")
    listed = {item.folder: item for item in collection.read(Settings(collection=copy))}
    assert listed["broken-package"].outcome == INVALID
    assert listed["broken-package"].rules == ("V3",)
    assert all(listed[folder].outcome == VALID for folder in listed if folder != "broken-package")
    assert len(listed) == 5


ISLAM_ADDRESS = (
    "thinkingmachines/Inkling-2-Small;"
    "tinker://b1ced84d-f02a-5c16-8930-4f7f2e6636cd:train:0/sampler_weights/final"
)


def _islam(settings: Settings) -> collection.Package:
    return {item.folder: item for item in collection.read(settings)}["example-islam"].package


def test_a_model_declared_for_the_hosts_own_model_is_offered():
    declared = _islam(Settings()).offered_models
    assert [model.address for model in declared] == [ISLAM_ADDRESS]
    assert declared[0].prompt == "omit"
    assert declared[0].context_window == 65_536


def test_a_model_declared_for_another_base_is_not_offered_and_the_package_runs_in_mode_a():
    settings = Settings(model="someone/another-model")
    package = _islam(settings)
    assert package.offered_models == ()
    package_pane = pane.with_package(package, settings)
    package_pane.add_user_message("Hello")
    request = package_pane.request()
    assert request["model"] == "someone/another-model"
    assert request["messages"][0] == {"role": "system", "content": package.wrapper}


def test_no_declared_model_is_offered_when_the_operator_switches_them_off():
    assert _islam(Settings(declared_models=False)).offered_models == ()


def _declaring(tmp_path, prompt_line: str) -> collection.Package:
    frontmatter = STEWARD + (
        "models:\n"
        "  - provider: tinker\n"
        "    base: thinkingmachines/Inkling-2-Small\n"
        "    adapter: tinker://run/sampler_weights/final\n"
        f"{prompt_line}"
        "  - provider: another-provider\n"
        "    base: thinkingmachines/Inkling-2-Small\n"
        "    adapter: elsewhere://weights\n"
        "    prompt: omit\n"
    )
    write_package(tmp_path, "declares-a-model", frontmatter, "Be kind.\n")
    (item,) = collection.read(Settings(collection=tmp_path))
    assert item.outcome == VALID
    return item.package


@pytest.mark.parametrize("prompt_line", ["    prompt: required\n", ""], ids=["required", "absent"])
def test_a_model_that_needs_the_prompt_is_never_offered(tmp_path, prompt_line):
    assert _declaring(tmp_path, prompt_line).offered_models == ()


def test_every_declared_model_is_kept_as_declared_offered_or_not(tmp_path):
    first, second = _declaring(tmp_path, "").models
    assert (first.provider, first.prompt, first.adapter) == ("tinker", None, "tinker://run/sampler_weights/final")
    assert (second.provider, second.prompt, second.adapter) == ("another-provider", "omit", "elsewhere://weights")


def test_the_defaults_are_the_ones_the_schema_states():
    schema = json.loads((REPOSITORY / "spec" / "schema" / "values.schema.json").read_text(encoding="utf-8"))
    reinject = schema["properties"]["persistence"]["properties"]["reinject"]["properties"]
    model = schema["properties"]["models"]["items"]["properties"]
    assert reinject["every-tokens"]["description"] == f"Default {collection.DEFAULT_INTERVAL}."
    assert model["prompt"]["description"] == f'Default "{collection.DEFAULT_PROMPT}".'


@pytest.mark.parametrize("prompt", ["optional", "omit"])
def test_a_model_that_may_run_without_the_prompt_is_offered(tmp_path, prompt):
    (declared,) = _declaring(tmp_path, f"    prompt: {prompt}\n").offered_models
    assert declared.address == "thinkingmachines/Inkling-2-Small;tinker://run/sampler_weights/final"
    assert declared.context_window is None


def test_a_packages_texts_are_rendered_once(monkeypatch):
    calls = []
    monkeypatch.setattr(collection.render, "wrapper", lambda *parts: calls.append("wrapper") or "the wrapper")
    monkeypatch.setattr(collection.render, "reminder", lambda *parts: calls.append("reminder") or "the reminder")
    package = _islam(Settings())
    package_pane = pane.with_package(package, Settings())
    for _ in range(3):
        package_pane.add_user_message("Hello")
        package_pane.request()
        assert (package.wrapper, package.reminder) == ("the wrapper", "the reminder")
    assert calls == ["wrapper", "reminder"]
