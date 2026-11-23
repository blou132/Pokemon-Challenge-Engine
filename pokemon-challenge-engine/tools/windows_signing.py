"""Explicit signing of build copies, plus read-only Windows Authenticode audits.

No certificate is created or trusted here. A valid Windows signature is a
prerequisite, not a promise of acceptance by Smart App Control.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
PE_SUFFIXES = {".exe", ".dll", ".pyd", ".ocx", ".sys", ".cpl", ".scr"}
PERSONAL_DIRS = {"library", "runs", "saves", "savestates", "roms sources", "user-data", "backups", "profiles"}
PERSONAL_FILES = {"library.json", "run.json", "progress.json", "config.json", "setup.local.json"}


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate configuration key")
        result[key] = value
    return result


def _relative(name):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("Unsafe relative signing path")
    parts = name.split("/")
    reserved = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{i}" for prefix in ("COM", "LPT") for i in range(1, 10)}
    if (PurePosixPath(name).is_absolute() or any(
            part in {"", ".", ".."} or part.endswith((".", " "))
            or part.split(".")[0].upper() in reserved
            or any(ord(char) < 32 or char in '<>"|?*' for char in part)
            for part in parts)):
        raise ValueError("Unsafe relative signing path")
    return name


def _regular(path, *, directory=False):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        if part.is_symlink() or part.is_junction():
            raise ValueError("Signing paths must not traverse a link or junction")
    info = path.stat()
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Expected a regular staging directory")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Signing requires regular independent files without hardlinks")
    return path


def _validate_config(data):
    allowed = {"schema_version", "command", "files", "signer_thumbprints", "timeout_seconds"}
    if (not isinstance(data, dict) or set(data) - allowed
            or type(data.get("schema_version")) is not int or data["schema_version"] != 1):
        raise ValueError("Invalid signing configuration schema")
    command = data.get("command")
    if (not isinstance(command, list) or not command
            or any(not isinstance(arg, str) or not arg or "\0" in arg for arg in command)
            or command.count("{file}") != 1
            or any("{file}" in arg and arg != "{file}" for arg in command)):
        raise ValueError("Signing command needs one complete {file} argument")
    if not Path(command[0]).is_absolute() or not Path(command[0]).is_file():
        raise ValueError("Signing tool must be an existing absolute executable path")
    if Path(command[0]).suffix.lower() != ".exe" and sys.platform == "win32":
        raise ValueError("Use an executable tool, not an implicit batch shell")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("Explicit signing targets are required")
    files = [_relative(name) for name in files]
    if len({name.casefold() for name in files}) != len(files):
        raise ValueError("Duplicate signing target")
    fingerprints = data.get("signer_thumbprints")
    if (not isinstance(fingerprints, list) or not fingerprints
            or any(not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", value) for value in fingerprints)):
        raise ValueError("Expected signer certificate thumbprints are required")
    timeout = data.get("timeout_seconds", 600)
    if type(timeout) is not int or not 1 <= timeout <= 3600:
        raise ValueError("Signing timeout must be between 1 and 3600 seconds")
    return dict(data, files=files, signer_thumbprints=[value.upper() for value in fingerprints], timeout_seconds=timeout)


def load_config(path: Path) -> dict:
    path = _regular(path)
    if path.resolve().is_relative_to(REPOSITORY_ROOT.resolve()):
        raise ValueError("Keep signing configuration external, outside the repository")
    if path.stat().st_size > 65536:
        raise ValueError("Signing configuration is too large")
    return _validate_config(json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_pairs))


def _inventory(root):
    root = _regular(root, directory=True)
    if any(part.casefold() in PERSONAL_DIRS for part in root.parts):
        raise ValueError("Personal data directories cannot be signed or audited")
    records = {}
    binaries = []
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        _relative(name)
        if (any(part.casefold() in PERSONAL_DIRS for part in path.relative_to(root).parts)
                or path.name.casefold() in PERSONAL_FILES
                or re.search(r"\.(nds|gba|gbc?|sav|dsv|dst|rom|srm|duc|ml[0-9]|ds[0-9]|state[0-9]*)(\.|$)", path.name, re.I)):
            raise ValueError("Personal game data are outside signing scope")
        if path.is_dir():
            _regular(path, directory=True)
            records[name + "/"] = None
            continue
        _regular(path)
        before = path.stat()
        with path.open("rb") as stream:
            magic = stream.read(2)
            stream.seek(0)
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        after = path.stat()
        identity = (after.st_size, after.st_mtime_ns, after.st_ino)
        if identity != (before.st_size, before.st_mtime_ns, before.st_ino):
            raise ValueError("Build file changed during signing inspection")
        records[name] = (digest, *identity)
        if path.suffix.lower() in PE_SUFFIXES or magic == b"MZ":
            if magic != b"MZ":
                raise ValueError("Malformed executable in staging")
            binaries.append(path)
    return root, records, binaries


def _powershell_executable():
    if sys.platform != "win32":
        raise ValueError("Authenticode verification requires Windows")
    path = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    if not path.is_file():
        raise ValueError("Windows PowerShell is unavailable")
    return path


def _signtool_executable():
    """Use an installed Windows SDK, never an executable found on PATH."""
    base = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Windows Kits/10/bin"
    candidates = [path for path in base.glob("*/x64/signtool.exe")
                  if re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", path.parent.parent.name)]
    if not candidates:
        raise ValueError("Windows SDK SignTool is required to verify embedded signatures masked by a catalog")
    return _regular(max(candidates, key=lambda path: tuple(map(int, path.parent.parent.name.split(".")))))


_VERIFY_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$paths = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
$results = @(foreach ($path in $paths) {
    $signature = Get-AuthenticodeSignature -LiteralPath $path
    [pscustomobject]@{
        path = $path
        status = $signature.Status.ToString()
        signature_type = $signature.SignatureType.ToString()
        signer_thumbprint = $signature.SignerCertificate.Thumbprint
        signer_subject = $signature.SignerCertificate.Subject
        timestamp_thumbprint = $signature.TimeStamperCertificate.Thumbprint
    }
})
ConvertTo-Json -InputObject $results -Depth 4 -Compress
"""


def verify_authenticode(paths: list[Path]) -> list[dict]:
    if not paths:
        return []
    try:
        result = subprocess.run(
            [str(_powershell_executable()), "-NoProfile", "-NonInteractive", "-Command", _VERIFY_SCRIPT],
            input=json.dumps([str(path) for path in paths]), encoding="utf-8",
            capture_output=True, shell=False, timeout=300, check=True,
        )
        records = json.loads(result.stdout)
        if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
            raise ValueError("Authenticode verifier returned an invalid result")
        if {item.get("path") for item in records} != {str(path) for path in paths} or len(records) != len(paths):
            raise ValueError("Incomplete Authenticode verification results")
        # PowerShell prefers a local catalog even when an embedded signature also
        # exists. Verify the latter explicitly; never attribute its publisher to
        # the certificate reported for the catalog.
        for item in records:
            if item.get("signature_type") == "Catalog":
                proof = subprocess.run(
                    [str(_signtool_executable()), "verify", "/pa", "/all", "/q", item["path"]],
                    capture_output=True, shell=False, timeout=60, check=False,
                )
                item["embedded_signature_verified"] = proof.returncode == 0
                item["embedded_verifier"] = "Windows SDK signtool verify /pa /all /q"
        return records
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        raise ValueError("Windows Authenticode verification failed; no artifact was approved") from None


def _signature_report(root, binaries, signatures, config=None):
    expected = {str(path): path.relative_to(root).as_posix() for path in binaries}
    if len(signatures) != len(expected) or {item.get("path") for item in signatures} != set(expected):
        raise ValueError("Incomplete Authenticode verification results")
    results = []
    for item in signatures:
        result = dict(item, path=expected[item["path"]])
        valid = result.get("status") == "Valid" and bool(result.get("signer_thumbprint"))
        # An embedded signature travels with the file; a local catalog does not.
        embedded = result.get("signature_type") == "Authenticode"
        valid = valid and (embedded or (
            result.get("signature_type") == "Catalog" and result.get("embedded_signature_verified") is True))
        if config and result["path"] in config["files"]:
            # The catalog publisher/timestamp cannot attest our provider's work.
            valid = valid and embedded
            valid = valid and str(result.get("signer_thumbprint", "")).upper() in config["signer_thumbprints"]
            valid = valid and bool(result.get("timestamp_thumbprint"))
        result["accepted"] = bool(valid)
        results.append(result)
    return results


def apply_signing(root: Path, config: dict, *, immutable_prefixes: tuple[str, ...] = ()) -> dict:
    config = _validate_config(config)
    root, before, binaries = _inventory(root)
    available = {path.relative_to(root).as_posix() for path in binaries}
    for name in config["files"]:
        if name not in available or any(
                name.casefold() == prefix.casefold() or name.casefold().startswith(prefix.casefold().rstrip("/") + "/")
                for prefix in immutable_prefixes):
            raise ValueError("Signing target is missing, non-executable or immutable")
    for name in config["files"]:
        target = _regular(root / name)
        command = [str(target) if arg == "{file}" else arg for arg in config["command"]]
        try:
            subprocess.run(command, cwd=root, shell=False, capture_output=True,
                           timeout=config["timeout_seconds"], check=True)
        except (subprocess.SubprocessError, OSError):
            # Provider output/arguments can contain credentials. Never persist them.
            raise ValueError("Signing provider failed; staging retained, no artifact approved") from None
    _, after, new_binaries = _inventory(root)
    if set(before) != set(after) or set(binaries) != set(new_binaries):
        raise ValueError("Signing provider changed the staging inventory")
    if any(before[name] != after[name] for name in before if name not in config["files"]):
        raise ValueError("Signing provider modified an unlisted file outside its targets")
    signatures = _signature_report(root, binaries, verify_authenticode(binaries), config)
    if not signatures or not all(item["accepted"] for item in signatures):
        raise ValueError("Authenticode gate rejected a signature, publisher or timestamp")
    # Verification must not race a background signer or mutate the staged files.
    if _inventory(root)[1] != after:
        raise ValueError("Staging changed during Authenticode verification")
    return {"schema_version": 1, "status": "verified", "signed_files": config["files"],
            "files": {name: record[0] for name, record in after.items() if record is not None},
            "signatures": signatures, "smart_app_control_execution_verified": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-root", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path, help="New report outside the audited tree")
    args = parser.parse_args(argv)
    try:
        if args.report.exists() or args.report.resolve().is_relative_to(args.audit_root.resolve()):
            raise ValueError("Use a new report path outside the audited tree")
        root, before, binaries = _inventory(args.audit_root)
        signatures = _signature_report(root, binaries, verify_authenticode(binaries))
        if _inventory(root)[1] != before:
            raise ValueError("Files changed during read-only audit")
        verified = bool(signatures) and all(item["accepted"] for item in signatures)
        report = {"schema_version": 1, "status": "verified" if verified else "blocked",
                  "root": str(root), "signatures": signatures,
                  "files": {name: record[0] for name, record in before.items() if record is not None},
                  "read_only": True, "smart_app_control_execution_verified": False}
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        print(json.dumps({"status": report["status"], "pe_files": len(signatures), "report": str(args.report)}))
        return 0 if verified else 2
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
