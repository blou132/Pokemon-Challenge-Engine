"""Restore only bounded backups belonging to the locked 3DS adventure."""

from types import SimpleNamespace
import zipfile

import pytest


@pytest.fixture
def adventure(tmp_path):
    root = tmp_path / "play-azahar"
    user, backups = root / "emulator" / "user", root / "backups"
    backups.mkdir(parents=True)
    data = user / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32) / "title" / "00040000" / "00055d00" / "data"
    (data / "00000001").mkdir(parents=True)
    (data / "00000001" / "main").write_bytes(b"ancienne")
    (data / "00000001.metadata").write_bytes(b"metadonnees")
    return SimpleNamespace(root=root, user_data=user, backups=backups), SimpleNamespace(game_id="x"), data


def test_restore_backs_up_current_save_and_keeps_both_versions(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    actions = AzaharSaveActions(paths, entry, running_probe=lambda _: False)
    archive = actions.backup()
    (data / "00000001" / "main").write_bytes(b"actuelle")
    actions.restore(archive.name, confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"ancienne"
    assert (data / "00000001.metadata").read_bytes() == b"metadonnees"
    backups = list(paths.backups.glob("azahar-x-*.zip"))
    assert len(backups) == 2
    with zipfile.ZipFile(next(p for p in backups if p != archive)) as reader:
        assert reader.read("00000001/main") == b"actuelle"


def test_restore_includes_private_extdata_and_keeps_current_copy(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    extra = data.parents[3] / "extdata" / "00000000" / "00001234" / "payload"
    extra.parent.mkdir(parents=True)
    extra.write_bytes(b"ancienne extdata")
    actions = AzaharSaveActions(paths, entry, running_probe=lambda _: False)
    archive = actions.backup()
    extra.write_bytes(b"extdata actuelle")
    actions.restore(archive.name, confirmed=True)
    assert extra.read_bytes() == b"ancienne extdata"
    safety = next(p for p in paths.backups.glob("azahar-x-*.zip") if p != archive)
    with zipfile.ZipFile(safety) as reader:
        assert reader.read("extdata/00000000/00001234/payload") == b"extdata actuelle"


def test_old_backup_without_extdata_does_not_remove_current_extra(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    actions = AzaharSaveActions(paths, entry, running_probe=lambda _: False)
    archive = actions.backup()
    extra = data.parents[3] / "extdata" / "00000000" / "00001234" / "payload"
    extra.parent.mkdir(parents=True)
    extra.write_bytes(b"preserved")
    actions.restore(archive.name, confirmed=True)
    assert extra.read_bytes() == b"preserved"


def test_restore_rolls_back_save_and_extdata_if_extra_installation_fails(adventure, monkeypatch):
    from app.services import azahar_save_actions
    paths, entry, data = adventure
    extra = data.parents[3] / "extdata" / "payload"
    extra.parent.mkdir(parents=True)
    extra.write_bytes(b"ancienne extdata")
    actions = azahar_save_actions.AzaharSaveActions(paths, entry, running_probe=lambda _: False)
    archive = actions.backup()
    (data / "00000001" / "main").write_bytes(b"sauvegarde actuelle")
    extra.write_bytes(b"extdata actuelle")
    rename = azahar_save_actions.os.rename

    def fail_extra(source, target):
        if source.parent.name == "staged" and source.name == "extdata":
            raise OSError("synthetic failure")
        return rename(source, target)

    monkeypatch.setattr(azahar_save_actions.os, "rename", fail_extra)
    with pytest.raises(ValueError, match="rétablie"):
        actions.restore(archive.name, confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"sauvegarde actuelle"
    assert extra.read_bytes() == b"extdata actuelle"


def test_rejects_archive_path_traversal_without_changing_save(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    archive = paths.backups / ("azahar-x-20261222T123456123456Z-" + ("a" * 32) + ".zip")
    with zipfile.ZipFile(archive, "w") as writer:
        writer.writestr("00000001/../../outside", b"bad")
    with pytest.raises(ValueError):
        AzaharSaveActions(paths, entry, running_probe=lambda _: False).restore(archive.name, confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"ancienne"
    assert not (paths.root / "outside").exists()


def test_restore_refuses_running_session_and_requires_confirmation(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    actions = AzaharSaveActions(paths, entry, running_probe=lambda _: True)
    with pytest.raises(ValueError):
        actions.restore("invalid", confirmed=False)
    with pytest.raises(ValueError):
        actions.restore("invalid", confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"ancienne"


def test_backup_refuses_lock_owned_by_another_session(adventure):
    from app.services.adventure_lock import AdventureLock
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    with AdventureLock(paths.root):
        with pytest.raises(ValueError, match="session"):
            AzaharSaveActions(paths, entry, running_probe=lambda _: False).backup()
    assert (data / "00000001" / "main").read_bytes() == b"ancienne"
    assert not list(paths.backups.glob("*.zip"))


def test_restore_rejects_case_collisions_and_other_game(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    archive = paths.backups / ("azahar-x-20261222T123456123456Z-" + ("c" * 32) + ".zip")
    with zipfile.ZipFile(archive, "w") as writer:
        writer.writestr("00000001/main", b"one")
        writer.writestr("00000001/MAIN", b"two")
        writer.writestr("00000001.metadata", b"metadata")
    actions = AzaharSaveActions(paths, entry, running_probe=lambda _: False)
    with pytest.raises(ValueError):
        actions.restore(archive.name, confirmed=True)
    with pytest.raises(ValueError):
        actions.restore(archive.name.replace("azahar-x-", "azahar-y-"), confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"ancienne"


def test_restore_refuses_backup_missing_save_metadata(adventure):
    from app.services.azahar_save_actions import AzaharSaveActions
    paths, entry, data = adventure
    archive = paths.backups / ("azahar-x-20261222T123456123456Z-" + ("b" * 32) + ".zip")
    with zipfile.ZipFile(archive, "w") as writer:
        writer.writestr("00000001/main", b"ancien")
    with pytest.raises(ValueError, match="incomplet"):
        AzaharSaveActions(paths, entry, running_probe=lambda _: False).restore(archive.name, confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"ancienne"
    assert (data / "00000001.metadata").read_bytes() == b"metadonnees"


def test_restore_rolls_back_if_installation_fails(adventure, monkeypatch):
    from app.services import azahar_save_actions
    paths, entry, data = adventure
    actions = azahar_save_actions.AzaharSaveActions(paths, entry, running_probe=lambda _: False)
    archive = actions.backup()
    (data / "00000001" / "main").write_bytes(b"actuelle")
    rename = azahar_save_actions.os.rename

    def fail_install(source, target):
        if source.parent.name == "staged" and source.name == "00000001":
            raise OSError("synthetic failure")
        return rename(source, target)

    monkeypatch.setattr(azahar_save_actions.os, "rename", fail_install)
    with pytest.raises(ValueError, match="rétablie"):
        actions.restore(archive.name, confirmed=True)
    assert (data / "00000001" / "main").read_bytes() == b"actuelle"
    assert (data / "00000001.metadata").read_bytes() == b"metadonnees"


def test_adventure_page_restores_a_synthetic_azahar_save(tmp_path, catalog, monkeypatch):
    import hashlib
    from PySide6.QtWidgets import QApplication, QMessageBox
    from app.core.run_manager import RunManager
    from app.services import azahar_runtime
    from app.services.emulator_window_manager import EmulatorWindowManager
    from app.services.external_game_library import ExternalGameLibrary
    from app.services.run_creation_service import RunCreationService
    from app.ui.adventure_saves_page import AdventureSavesPage

    app = QApplication.instance() or QApplication([])
    source = tmp_path / "game.3ds"
    source.write_bytes(b"synthetic game")
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    library.import_file(source, "x")
    component = tmp_path / "component"
    component.mkdir()
    (component / "azahar.exe").write_bytes(b"synthetic exe")
    monkeypatch.setattr(azahar_runtime, "load_inventory", lambda: {"azahar.exe": hashlib.sha256(b"synthetic exe").hexdigest()})
    monkeypatch.setattr(EmulatorWindowManager, "running_executable", lambda *_: False)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    manager = RunManager(tmp_path / "runs")
    result = RunCreationService(catalog, manager, None, None, external_library=library,
                                azahar_component=component).create({"game_id": "x", "name": "test", "source": "classic"})
    assert not result["error"]
    run = manager.load(result["run_id"])
    user = azahar_runtime.azahar_user_data_path(run.launch_profile["user_data_directory"])
    data = user / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32) / "title" / "00040000" / "00055d00" / "data"
    (data / "00000001").mkdir(parents=True)
    save = data / "00000001" / "main"
    save.write_bytes(b"original")
    (data / "00000001.metadata").write_bytes(b"metadata")
    page = AdventureSavesPage(catalog, manager)
    assert page.bind_run(run.run_id)
    page.mgba_backup_button.click()
    assert page.backup_table.rowCount() == 1
    save.write_bytes(b"modified")
    page.backup_table.selectRow(0)
    page.mgba_restore_button.click()
    assert save.read_bytes() == b"original"
    assert page.backup_table.rowCount() == 2
    page.close()
    app.processEvents()
