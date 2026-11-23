"""Signatures must precede inventories, and failed gates must never publish a ZIP."""

import importlib.util
import json
from pathlib import Path
import zipfile

import pytest

from tools import package_melonds, windows_signing


@pytest.fixture
def builder(monkeypatch):
    path = Path(__file__).resolve().parents[1] / "packaging/windows/build_windows.py"
    spec = importlib.util.spec_from_file_location("signing_builder_tests", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "source_snapshot", lambda: {})
    return module


def stage(tmp_path, name):
    root = tmp_path / name
    root.mkdir()
    (root / "melonDS.exe").write_bytes(b"MZunsigned fixture")
    (root / "LICENSE-melonDS.txt").write_text("synthetic license")
    return root


def test_component_hashes_signed_bytes_and_records_gate(tmp_path, monkeypatch):
    root = stage(tmp_path, "new component")
    def sign(path, config, **kwargs):
        assert path == root and not (path / "pce-bridge.json").exists()
        (path / "melonDS.exe").write_bytes(b"MZsigned fixture")
        return {"status": "verified", "signed_files": ["melonDS.exe"]}
    monkeypatch.setattr(windows_signing, "apply_signing", sign)
    result = package_melonds.finish_component(root, signing={"fixture": True})
    bridge = json.loads((root / "pce-bridge.json").read_text())
    assert bridge["files"]["melonDS.exe"] == package_melonds.sha256(root / "melonDS.exe")
    assert result["files"]["pce-bridge.json"] == package_melonds.sha256(root / "pce-bridge.json")
    assert "signature-verification.json" in bridge["files"]


def test_component_gate_failure_publishes_no_manifests(tmp_path, monkeypatch):
    root = stage(tmp_path, "new component")
    def fail(*args, **kwargs):
        raise ValueError("unsigned dependency")
    monkeypatch.setattr(windows_signing, "apply_signing", fail)
    with pytest.raises(ValueError, match="unsigned"):
        package_melonds.finish_component(root, signing={"fixture": True})
    assert not (root / "pce-bridge.json").exists()
    assert not (root / "component-manifest.json").exists()


def test_native_required_signing_fails_before_reading_source(tmp_path):
    with pytest.raises(ValueError, match="configuration"):
        package_melonds.package(tmp_path / "missing", tmp_path / "missing tools", tmp_path / "unused", require_signing=True)
    assert not (tmp_path / "unused").exists()


def test_windows_required_signing_fails_before_building(builder, tmp_path):
    with pytest.raises(ValueError, match="configuration"):
        builder.build(tmp_path / "unused", [], tmp_path / "missing", require_signing=True)
    assert not (tmp_path / "unused").exists()


def test_windows_signing_preserves_components_and_hashes_final_exe(builder, tmp_path, monkeypatch):
    output = tmp_path / "output"
    bundle = output / "dist" / builder.NAME
    bundle.mkdir(parents=True)
    executable = bundle / (builder.NAME + ".exe")
    executable.write_bytes(b"MZunsigned")
    component = bundle / "third-party/melonDS/melonDS.exe"
    component.parent.mkdir(parents=True)
    component.write_bytes(b"MZalready signed component")
    def sign(path, config, *, immutable_prefixes):
        assert set(immutable_prefixes) == {"third-party", "application-source"}
        assert not (bundle / "distribution-manifest.json").exists()
        executable.write_bytes(b"MZsigned PCE")
        return {"status": "verified"}
    monkeypatch.setattr(windows_signing, "apply_signing", sign)
    result = builder.finish_bundle(bundle, output, {"name": builder.NAME, "version": "0.5.0", "components": []}, {}, signing={"fixture": True})
    assert component.read_bytes() == b"MZalready signed component"
    manifest = json.loads((bundle / "distribution-manifest.json").read_text())
    assert manifest["files"][executable.name] == builder.digest(executable)
    assert "signature-verification.json" in manifest["files"]
    with zipfile.ZipFile(result["zip"]) as archive:
        assert archive.read(builder.NAME + "/" + executable.name) == b"MZsigned PCE"
    assert result["sha256"] == builder.digest(result["zip"])


def test_windows_failed_signature_publishes_no_zip(builder, tmp_path, monkeypatch):
    bundle = stage(tmp_path, "bundle")
    def fail(*args, **kwargs):
        raise ValueError("invalid Authenticode")
    monkeypatch.setattr(windows_signing, "apply_signing", fail)
    with pytest.raises(ValueError, match="Authenticode"):
        builder.finish_bundle(bundle, tmp_path, {"version": "0.5.0"}, {}, signing={"fixture": True})
    assert not (bundle / "distribution-manifest.json").exists()
    assert not list(tmp_path.glob("*.zip"))


def test_existing_component_is_never_resigned(tmp_path, monkeypatch):
    root = stage(tmp_path, "existing component")
    (root / "pce-bridge.json").write_text("preserve")
    monkeypatch.setattr(windows_signing, "apply_signing", lambda *a, **k: pytest.fail("must not sign existing component"))
    with pytest.raises(FileExistsError):
        package_melonds.finish_component(root, signing={"fixture": True})
    assert (root / "pce-bridge.json").read_text() == "preserve"
