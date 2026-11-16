"""Upgrade an owned runtime while retaining all previous files and configuration."""
import json
import os
from pathlib import Path
from uuid import uuid4

from app.services.discovery_safety import file_hash, local_path
from app.services.melonds_runtime import verify_installation
from app.services.run_isolation_service import RunIsolationService, _copy, _regular


def _write_new(path, data):
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def update_component(service, run, executable):
    """Return whether changed; never overwrite game, save, state or backup data."""
    service.validate(run)
    root = service.directory(run)
    current_exe = local_path(run.launch_profile["emulator_path"])
    executable = _regular(Path(executable))
    package = verify_installation(executable)
    source_marker = executable.parent / "pce-bridge.json"
    digest = file_hash(source_marker)
    if digest == file_hash(current_exe.parent / "pce-bridge.json"):
        return False
    if package["executable"] != current_exe.name:
        raise ValueError("Le nouveau composant utilise un nom incompatible ; mise à jour refusée.")
    if service.running_probe(current_exe) is not False:
        raise ValueError("Fermez cette partie avant de mettre à jour son composant melonDS.")
    identifier = uuid4().hex
    staging = local_path(root / (".component-" + identifier))
    staging.mkdir()
    marker = _regular(root / "isolation.json")
    original = marker.read_bytes()
    history = local_path(root / "component-history" / identifier)
    temporary = local_path(root / (".isolation-" + identifier + ".json"))
    promoted = False
    try:
        for name, expected in package["files"].items():
            destination = staging / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if _copy(executable.parent / name, destination) != expected:
                raise ValueError("Le composant a changé pendant la copie.")
        if _copy(source_marker, staging / "pce-bridge.json") != digest:
            raise ValueError("Le manifeste a changé pendant la copie.")
        # Config and any additional portable user files survive in both copies.
        portable = current_exe.parent / "portable"
        for path in portable.rglob("*"):
            destination = staging / "portable" / path.relative_to(portable)
            if path.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                _copy(path, destination)
        verify_installation(staging / current_exe.name)
        with service.manager._writing():
            latest = service.manager.load(run.run_id)
            if latest._storage_revision != run._storage_revision or marker.read_bytes() != original:
                raise ValueError("La partie a changé pendant la mise à jour ; recommencez.")
            if service.running_probe(current_exe) is not False:
                raise ValueError("Fermez cette partie avant la mise à jour.")
            history.mkdir(parents=True)
            _copy(marker, history / "isolation.json")
            new_manifest = json.loads(original)
            new_manifest["package_manifest_sha256"] = digest
            _write_new(temporary, (json.dumps(new_manifest, indent=2) + "\n").encode("utf-8"))
            old_directory = current_exe.parent
            old_directory.rename(history / "emulator")
            try:
                staging.rename(old_directory)
                promoted = True
                temporary.replace(marker)
                service.validate(latest)
            except BaseException:
                if promoted:
                    old_directory.rename(staging)
                    promoted = False
                (history / "emulator").rename(old_directory)
                if temporary.exists():
                    temporary.unlink()
                _write_new(temporary, original)
                temporary.replace(marker)
                raise
        return True
    finally:
        if temporary.exists():
            _regular(temporary).unlink()
        if staging.exists() and not promoted:
            RunIsolationService._remove_staging(staging)
