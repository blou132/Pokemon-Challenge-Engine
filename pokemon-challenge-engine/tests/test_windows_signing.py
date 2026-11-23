"""Signing gates use synthetic build copies and mocked provider/Windows boundaries."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


SIGNER = "A" * 40
TIMESTAMP = "B" * 40


@pytest.fixture
def signing():
    # Keep collection working before the new production module exists.
    try:
        return importlib.import_module("tools.windows_signing")
    except ModuleNotFoundError:
        pytest.fail("The Windows signing safety gate is not implemented yet")


@pytest.fixture
def build(tmp_path):
    root = tmp_path / "fresh build with spaces"
    root.mkdir()
    (root / "PCE.exe").write_bytes(b"MZsynthetic application")
    (root / "runtime").mkdir()
    (root / "runtime" / "dependency.dll").write_bytes(b"MZsynthetic dependency")
    (root / "NOTICE.txt").write_text("Original notices", encoding="utf-8")
    return root


def config(**overrides):
    return {
        "schema_version": 1,
        "command": [str(Path(sys.executable).resolve()), "provider with spaces", "{file}"],
        "files": ["PCE.exe"],
        "signer_thumbprints": [SIGNER],
        **overrides,
    }


def signatures(paths, *, status="Valid", signer=SIGNER, timestamp=TIMESTAMP):
    return [
        {"path": str(path), "status": status, "signature_type": "Authenticode", "signer_thumbprint": signer,
         "timestamp_thumbprint": timestamp, "signer_subject": "CN=Fixture"}
        for path in paths
    ]


def mock_provider(signing, monkeypatch, action=None):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        assert kwargs.get("shell") is False
        target = Path(argv[-1])
        target.write_bytes(target.read_bytes() + b"signed")
        if action:
            action(target)
        return subprocess.CompletedProcess(argv, 0, stdout="private provider output", stderr="")

    monkeypatch.setattr(signing.subprocess, "run", run)
    monkeypatch.setattr(signing, "verify_authenticode", signatures)
    return calls


def test_load_config_accepts_external_file_and_defaults_timeout(signing, tmp_path):
    path = tmp_path / "private config.json"
    path.write_text(json.dumps(config()), encoding="utf-8")
    loaded = signing.load_config(path)
    assert loaded["timeout_seconds"] == 600
    assert loaded["command"][-1] == "{file}"


@pytest.mark.parametrize("overrides", [
    {"schema_version": 2}, {"schema_version": True}, {"command": []},
    {"command": ["provider.exe", "{file}"]},
    {"command": [str(Path(sys.executable).resolve()), "--file={file}"]},
    {"command": [str(Path(sys.executable).resolve()), "{file}", "{file}"]},
    {"command": [str(Path(sys.executable).resolve()), "{file}", "secret={file}"]},
    {"command": [str(Path(sys.executable).resolve()), 2, "{file}"]},
    {"files": []}, {"files": ["../PCE.exe"]}, {"files": ["C:/PCE.exe"]},
    {"files": ["/PCE.exe"]}, {"files": ["runtime/../PCE.exe"]},
    {"files": ["PCE.exe:secret"]}, {"files": ["PCE.exe."]},
    {"files": ["PCE.exe", "pce.exe"]}, {"files": "PCE.exe"},
    {"signer_thumbprints": []}, {"signer_thumbprints": ["A" * 39]},
    {"signer_thumbprints": ["G" * 40]}, {"timeout_seconds": 0},
    {"timeout_seconds": 3601}, {"timeout_seconds": True},
    {"private_key": "must not be accepted"},
])
def test_invalid_config_is_rejected_before_provider_runs(signing, tmp_path, overrides):
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(config(**overrides)), encoding="utf-8")
    with pytest.raises(ValueError):
        signing.load_config(path)


def test_embedded_configuration_is_rejected(signing, monkeypatch, tmp_path):
    monkeypatch.setattr(signing, "REPOSITORY_ROOT", tmp_path)
    path = tmp_path / "credentials.json"
    path.write_text(json.dumps(config()), encoding="utf-8")
    with pytest.raises(ValueError, match="outside|external"):
        signing.load_config(path)


def test_success_hashes_signed_bytes_and_verifies_all_pe(signing, build, monkeypatch, capsys):
    calls = mock_provider(signing, monkeypatch)
    inspected = []

    def inspect(paths):
        inspected.extend(path.relative_to(build).as_posix() for path in paths)
        result = signatures(paths)
        # Already signed dependencies can have a different trusted publisher.
        result[1]["signer_thumbprint"] = "C" * 40
        return result

    monkeypatch.setattr(signing, "verify_authenticode", inspect)
    report = signing.apply_signing(build, config())
    assert set(inspected) == {"PCE.exe", "runtime/dependency.dll"}
    assert report["status"] == "verified"
    assert report["signed_files"] == ["PCE.exe"]
    assert report["files"]["PCE.exe"] == hashlib.sha256(b"MZsynthetic applicationsigned").hexdigest()
    assert report["files"]["NOTICE.txt"] == hashlib.sha256(b"Original notices").hexdigest()
    assert len(calls) == 1
    assert calls[0][0][-1] == str(build / "PCE.exe")
    assert calls[0][1]["timeout"] == 600
    assert "private provider output" not in json.dumps(report) + capsys.readouterr().out
    assert set(path.name for path in build.iterdir()) == {"PCE.exe", "runtime", "NOTICE.txt"}


@pytest.mark.parametrize("mutation", ["add", "remove", "modify"])
def test_provider_cannot_change_any_unlisted_file(signing, build, monkeypatch, mutation):
    def corrupt(target):
        if mutation == "add":
            (target.parent / "injected.txt").write_text("injected")
        elif mutation == "remove":
            (target.parent / "NOTICE.txt").unlink()
        else:
            (target.parent / "NOTICE.txt").write_text("replaced")

    mock_provider(signing, monkeypatch, corrupt)
    with pytest.raises(ValueError, match="inventory|outside|unlisted"):
        signing.apply_signing(build, config())


@pytest.mark.parametrize("relative", ["NOTICE.txt", "missing.exe", "third-party/library.dll", "application-source/PCE.exe"])
def test_invalid_or_immutable_target_never_reaches_provider(signing, build, monkeypatch, relative):
    if "/" in relative:
        path = build / relative
        path.parent.mkdir()
        path.write_bytes(b"MZimmutable")
    calls = mock_provider(signing, monkeypatch)
    with pytest.raises(ValueError):
        signing.apply_signing(build, config(files=[relative]), immutable_prefixes=("third-party", "application-source"))
    assert calls == []


@pytest.mark.parametrize("directory", ["library", "runs", "roms sources", "saves"])
def test_personal_data_tree_is_refused_before_signing(signing, build, monkeypatch, directory):
    (build / directory).mkdir()
    calls = mock_provider(signing, monkeypatch)
    with pytest.raises(ValueError):
        signing.apply_signing(build, config())
    assert calls == []


def test_rom_file_is_refused_before_signing(signing, build, monkeypatch):
    (build / "master.nds").write_bytes(b"synthetic, not a real ROM")
    calls = mock_provider(signing, monkeypatch)
    with pytest.raises(ValueError):
        signing.apply_signing(build, config())
    assert calls == []


def test_hardlinked_build_file_is_refused_without_touching_original(signing, build, tmp_path, monkeypatch):
    original = tmp_path / "independent.exe"
    original.write_bytes(b"MZprotected original")
    os.link(original, build / "linked.exe")
    calls = mock_provider(signing, monkeypatch)
    with pytest.raises(ValueError, match="link|regular"):
        signing.apply_signing(build, config(files=["linked.exe"]))
    assert original.read_bytes() == b"MZprotected original"
    assert calls == []


@pytest.mark.parametrize("bad", ["unsigned-target", "unsigned-dependency", "wrong-publisher", "no-timestamp", "missing-result", "catalog-only", "catalog-target"])
def test_authenticode_gate_fails_closed(signing, build, monkeypatch, bad):
    mock_provider(signing, monkeypatch)

    def inspect(paths):
        result = signatures(paths)
        if bad == "unsigned-target":
            result[0]["status"] = "NotSigned"
        elif bad == "unsigned-dependency":
            result[1]["status"] = "NotSigned"
        elif bad == "wrong-publisher":
            result[0]["signer_thumbprint"] = "D" * 40
        elif bad == "no-timestamp":
            result[0]["timestamp_thumbprint"] = ""
        elif bad == "catalog-only":
            result[1]["signature_type"] = "Catalog"
        elif bad == "catalog-target":
            result[0]["signature_type"] = "Catalog"
            result[0]["embedded_signature_verified"] = True
        else:
            result.pop()
        return result

    monkeypatch.setattr(signing, "verify_authenticode", inspect)
    with pytest.raises(ValueError):
        signing.apply_signing(build, config())


def test_catalog_dependency_requires_separate_embedded_signature_proof(signing, build, monkeypatch):
    mock_provider(signing, monkeypatch)
    def inspect(paths):
        result = signatures(paths)
        result[1].update(signature_type="Catalog", embedded_signature_verified=True)
        return result
    monkeypatch.setattr(signing, "verify_authenticode", inspect)
    report = signing.apply_signing(build, config())
    assert report["signatures"][1]["accepted"] is True
    assert report["signatures"][1]["signature_type"] == "Catalog"


@pytest.mark.parametrize("returncode", [0, 1, 2])
def test_catalog_fallback_verifies_embedded_without_catalog_search(signing, build, monkeypatch, returncode):
    tool = Path(sys.executable).resolve()
    monkeypatch.setattr(signing, "_signtool_executable", lambda: tool)
    monkeypatch.setattr(signing, "_powershell_executable", lambda: Path("C:/Windows/powershell.exe"))
    target = build / "runtime/dependency.dll"
    calls = []
    def run(argv, **kwargs):
        calls.append(argv)
        if len(calls) == 1:
            records = signatures([target])
            records[0]["signature_type"] = "Catalog"
            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(records))
        assert argv == [str(tool), "verify", "/pa", "/all", "/q", str(target)]
        assert kwargs["shell"] is False
        return subprocess.CompletedProcess(argv, returncode)
    monkeypatch.setattr(signing.subprocess, "run", run)
    records = signing.verify_authenticode([target])
    assert records[0]["embedded_signature_verified"] is (returncode == 0)
    assert records[0]["signature_type"] == "Catalog"


def test_provider_failure_does_not_disclose_command_or_output(signing, build, monkeypatch, capsys):
    def failed(argv, **kwargs):
        raise subprocess.CalledProcessError(1, argv, output="SECRET OUTPUT", stderr="SECRET STDERR")

    monkeypatch.setattr(signing.subprocess, "run", failed)
    with pytest.raises(ValueError) as error:
        signing.apply_signing(build, config(command=[str(Path(sys.executable).resolve()), "SECRET ARG", "{file}"]))
    assert "SECRET" not in str(error.value) + capsys.readouterr().out


def test_windows_verification_transports_paths_only_as_json_stdin(signing, build, monkeypatch):
    awkward = build / "quote '$ (literal).exe"
    awkward.write_bytes(b"MZsynthetic")
    calls = []
    monkeypatch.setattr(signing, "_powershell_executable", lambda: Path("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"))

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        assert not kwargs["input"].encode(kwargs["encoding"]).startswith(b"\xef\xbb\xbf")
        assert json.loads(kwargs["input"]) == [str(awkward)]
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(signatures([awkward])), stderr="")

    monkeypatch.setattr(signing.subprocess, "run", run)
    report = signing.verify_authenticode([awkward])
    assert report[0]["status"] == "Valid"
    assert str(awkward) not in " ".join(calls[0][0])
    assert "bypass" not in " ".join(calls[0][0]).lower()
    assert calls[0][1]["shell"] is False


def test_audit_records_unsigned_files_and_never_overwrites_report(signing, build, tmp_path, monkeypatch):
    monkeypatch.setattr(signing, "verify_authenticode", lambda paths: signatures(paths, status="NotSigned", signer="", timestamp=""))
    report_path = tmp_path / "audit.json"
    before = {p.relative_to(build): p.read_bytes() for p in build.rglob("*") if p.is_file()}
    assert signing.main(["--audit-root", str(build), "--report", str(report_path)]) == 2
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["status"] == "blocked"
    assert len(report["signatures"]) == 2
    assert before == {p.relative_to(build): p.read_bytes() for p in build.rglob("*") if p.is_file()}
    contents = report_path.read_bytes()
    assert signing.main(["--audit-root", str(build), "--report", str(report_path)]) == 2
    assert report_path.read_bytes() == contents
