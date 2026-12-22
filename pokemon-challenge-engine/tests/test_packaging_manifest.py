"""A third-party manifest cannot smuggle files outside its reviewed component."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


@pytest.fixture
def builder():
    path = Path(__file__).resolve().parents[1] / "packaging/windows/build_windows.py"
    spec = importlib.util.spec_from_file_location("pce_windows_builder", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def component(tmp_path):
    root = tmp_path / "component"
    root.mkdir()
    (root / "COPYING").write_text("Synthetic license fixture")
    (root / "tool.exe").write_bytes(b"Synthetic component fixture, never executed")
    data = {"name": "fixture", "version": "1", "source_url": "https://example.org/source",
            "license_file": "COPYING", "files": {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in root.iterdir()}}
    (root / "component-manifest.json").write_text(json.dumps(data))
    return root, data


def save(root, data):
    (root / "component-manifest.json").write_text(json.dumps(data))


def test_exact_component_file_inventory_is_selected(builder, component):
    root, data = component
    (root / "unlisted.txt").write_text("not part of the component")
    manifest, files = builder.component_files(root)
    assert {path.name for path in files} == {"COPYING", "tool.exe"}
    assert manifest == data


def test_component_tamper_is_rejected(builder, component):
    root, data = component
    (root / "tool.exe").write_bytes(b"changed")
    with pytest.raises(ValueError, match="failed verification"):
        builder.component_files(root)


@pytest.mark.parametrize("name", ["../outside.txt", "C:/outside.txt", "sub\\tool.exe", "tool.exe:stream"])
def test_component_path_escape_is_rejected(builder, component, name):
    root, data = component
    data["files"][name] = "0" * 64
    save(root, data)
    with pytest.raises(ValueError, match="Unsafe component path"):
        builder.component_files(root)


@pytest.mark.parametrize("name", ["game.nds", "GAME.NDS", "save.dsv", "firmware.bin", "state.dst",
                                 "state.ml1", "game.sav.bak", "backup.NDS.old", "state.ds0",
                                 "config.json", "run.json", "melonDS.toml", "library.json",
                                 "library/private-inventory.json", "roms sources/source.zip"])
def test_component_rom_save_and_firmware_are_rejected(builder, component, name):
    root, data = component
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(b"synthetic restricted file")
    data["files"][name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    save(root, data)
    with pytest.raises(ValueError, match="cannot be distributed"):
        builder.component_files(root)


def test_component_without_license_is_rejected(builder, component):
    root, data = component
    del data["files"]["COPYING"]
    save(root, data)
    with pytest.raises(ValueError, match="license"):
        builder.component_files(root)


@pytest.fixture
def source_project(builder, tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setattr(builder, "PROJECT", project)
    for name in ("README.md", "app/main.py", "docs/superpowers/plans/refactor.md"):
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Synthetic source: " + name, encoding="utf-8")
    return project


def test_corresponding_source_includes_nested_docs_and_matches_snapshot(builder, source_project, tmp_path):
    inputs = builder.source_snapshot()
    bundle = tmp_path / "bundle"
    builder.copy_application_sources(bundle, inputs)
    actual = {path.relative_to(bundle / "application-source").as_posix(): builder.digest(path)
              for path in (bundle / "application-source").rglob("*") if path.is_file()}
    assert actual == inputs
    assert "docs/superpowers/plans/refactor.md" in actual


def test_corresponding_source_includes_emulator_patches(builder, source_project, tmp_path):
    patch = source_project / "packaging/windows/emulator.patch"
    patch.parent.mkdir(parents=True)
    patch.write_text("synthetic patch", encoding="utf-8")
    inputs = builder.source_snapshot()
    assert inputs["packaging/windows/emulator.patch"] == builder.digest(patch)
    bundle = tmp_path / "bundle"
    builder.copy_application_sources(bundle, inputs)
    assert (bundle / "application-source/packaging/windows/emulator.patch").read_text() == "synthetic patch"


def test_changed_source_cannot_be_shipped_under_an_older_snapshot(builder, source_project, tmp_path):
    inputs = builder.source_snapshot()
    (source_project / "app/main.py").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        builder.copy_application_sources(tmp_path / "bundle", inputs)


def test_personal_json_in_source_tree_is_rejected_before_copy(builder, source_project, tmp_path):
    (source_project / "docs/library.json").write_text("{}", encoding="utf-8")
    bundle = tmp_path / "bundle"
    with pytest.raises(ValueError, match="Personal game data"):
        builder.copy_application_sources(bundle, builder.source_snapshot())
    assert not bundle.exists()
