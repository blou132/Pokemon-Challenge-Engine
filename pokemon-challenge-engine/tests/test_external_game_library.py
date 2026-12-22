"""Import synthetic local files without touching the DS or mGBA libraries."""

import pytest
from pathlib import Path

from app.services.external_game_library import ExternalGameLibrary


def test_import_persists_private_master_and_deduplicates(tmp_path, catalog):
    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    entry, added = library.import_file(source, "x")
    assert added and entry.confidence == "user_selected"
    assert library.verified_master(entry).read_bytes() == source.read_bytes()
    assert library.import_file(source, "x") == (entry, False)
    assert library.list_entries() == (entry,)
    assert source.read_bytes() == b"synthetic content"


@pytest.mark.parametrize("game_id,suffix", [("x", ".3ds"), ("stadium", ".z64"),
                                            ("colosseum", ".gcm"), ("sword", ".xci"),
                                            ("legends_za_switch2", ".nsp")])
def test_import_formats_have_user_selected_identity(tmp_path, catalog, game_id, suffix):
    source = tmp_path / ("game" + suffix)
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    entry, added = library.import_file(source, game_id)
    assert added and entry.confidence == "user_selected"
    assert library.verified_master(entry).read_bytes() == source.read_bytes()


def test_refuses_wrong_platform_and_changed_master(tmp_path, catalog):
    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    with pytest.raises(ValueError):
        library.import_file(source, "white")
    entry, _ = library.import_file(source, "x")
    master = library.verified_master(entry)
    master.write_bytes(b"changed")
    with pytest.raises(ValueError):
        library.verified_master(entry)
    assert source.read_bytes() == b"synthetic content"


def test_rejects_private_keys_and_unknown_game(tmp_path, catalog):
    source = tmp_path / "prod.keys"
    source.write_bytes(b"synthetic")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    for game_id in ("x", "unknown"):
        with pytest.raises(ValueError):
            library.import_file(source, game_id)
    assert not library.root.exists()


def test_corrupt_metadata_and_orphan_master_are_never_overwritten(tmp_path, catalog):
    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    entry, _ = library.import_file(source, "x")
    master = library.verified_master(entry)
    record = library._record(entry)
    record.write_text('{"owner":"corrupt"}', encoding="utf-8")
    with pytest.raises(ValueError):
        library.import_file(source, "x")
    assert master.read_bytes() == source.read_bytes()
    assert record.read_text(encoding="utf-8") == '{"owner":"corrupt"}'


def test_import_panel_reports_manual_identity_and_preserves_source(tmp_path, catalog):
    import time
    from PySide6.QtWidgets import QApplication
    from app.ui.external_library_panel import ExternalLibraryPanel

    app = QApplication.instance() or QApplication([])
    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    panel = ExternalLibraryPanel(library)
    assert panel.import_file(source, "x")
    deadline = time.monotonic() + 10
    while panel.is_busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert not panel.is_busy
    assert library.list_entries()[0].confidence == "user_selected"
    assert "identité" in panel.status_label.text().lower()
    assert source.read_bytes() == b"synthetic content"
    panel.close()


def test_two_adventures_receive_independent_game_copies(tmp_path, catalog):
    from app.core.run_manager import RunManager
    from app.services.external_game_run import prepare_external_run

    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    entry, _ = library.import_file(source, "x")
    manager = RunManager(tmp_path / "runs")
    one = manager.create("First", "x", generation=6, rom_fingerprint=entry.sha256)
    two = manager.create("Second", "x", generation=6, rom_fingerprint=entry.sha256)
    first = prepare_external_run(manager, one.run_id, library, entry)
    second = prepare_external_run(manager, two.run_id, library, entry)
    assert first.game.read_bytes() == second.game.read_bytes() == source.read_bytes()
    first.game.write_bytes(b"changed private game")
    assert second.game.read_bytes() == source.read_bytes()
    assert library.verified_master(entry).read_bytes() == source.read_bytes()
    assert first.user_data != second.user_data and first.user_data.is_dir()
    with pytest.raises(ValueError):
        prepare_external_run(manager, one.run_id, library, entry)


def test_azahar_runtime_installs_only_verified_files_and_preserves_user_data(tmp_path, catalog):
    import hashlib
    from app.core.run_manager import RunManager
    from app.services.azahar_runtime import prepare_azahar_runtime
    from app.services.external_game_run import prepare_external_run

    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    entry, _ = library.import_file(source, "x")
    manager = RunManager(tmp_path / "runs")
    run = manager.create("First", "x", generation=6, rom_fingerprint=entry.sha256)
    paths = prepare_external_run(manager, run.run_id, library, entry)
    component = tmp_path / "component"
    component.mkdir()
    executable = component / "azahar.exe"
    executable.write_bytes(b"synthetic executable")
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    inventory = {"azahar.exe": digest}
    launch = prepare_azahar_runtime(paths, entry, component, inventory=inventory)
    assert launch.executable.read_bytes() == executable.read_bytes()
    assert launch.arguments == ("-w", str(paths.game))
    marker = paths.user_data / "save.dat"
    marker.write_bytes(b"synthetic save")
    assert prepare_azahar_runtime(paths, entry, component, inventory=inventory) == launch
    assert marker.read_bytes() == b"synthetic save"
    (paths.root / "emulator" / "rogue.dll").write_bytes(b"unsafe")
    with pytest.raises(ValueError):
        prepare_azahar_runtime(paths, entry, component, inventory=inventory)


def test_azahar_creation_is_classic_and_records_private_paths(tmp_path, catalog, monkeypatch):
    import hashlib
    from app.core.run_manager import RunManager
    from app.services import azahar_runtime
    from app.services.run_creation_service import RunCreationService

    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic content")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    library.import_file(source, "x")
    component = tmp_path / "component"
    component.mkdir()
    (component / "azahar.exe").write_bytes(b"synthetic exe")
    monkeypatch.setattr(azahar_runtime, "load_inventory", lambda: {"azahar.exe": hashlib.sha256(b"synthetic exe").hexdigest()})
    manager = RunManager(tmp_path / "runs")
    service = RunCreationService(catalog, manager, None, None, external_library=library, azahar_component=component)
    result = service.create({"game_id": "x", "name": "Synthetic", "source": "classic"})
    assert not result["error"]
    run = manager.load(result["run_id"])
    assert run.launch_profile["emulator_kind"] == "azahar"
    assert run.launch_profile["identity_confidence"] == "user_selected"
    assert Path(run.launch_profile["rom_path"]).read_bytes() == source.read_bytes()
    from app.services.external_game_context import context_for_azahar
    paths, entry = context_for_azahar(manager, catalog, run)
    assert paths.game.read_bytes() == source.read_bytes() and entry.game_id == "x"
    run.launch_profile["user_data_directory"] = str(tmp_path / "other")
    with pytest.raises(ValueError):
        context_for_azahar(manager, catalog, run)
    with pytest.raises(ValueError):
        service.create({"game_id": "x", "name": "No challenge", "source": "profile", "profile_id": "bad"})
