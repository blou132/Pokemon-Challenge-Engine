"""Back up only the selected adventure's synthetic 3DS save tree."""

from types import SimpleNamespace
import zipfile

import pytest


def test_backup_contains_only_matching_save_and_keeps_source(tmp_path):
    from app.services.azahar_save_backup import backup_azahar_save
    user, backups = tmp_path / "user", tmp_path / "backups"
    backups.mkdir()
    data = user / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32) / "title" / "00040000" / "00055d00" / "data"
    (data / "00000001").mkdir(parents=True)
    save = data / "00000001" / "main"
    save.write_bytes(b"my save")
    (data / "00000001.metadata").write_bytes(b"metadata")
    (user / "secrets.bin").write_bytes(b"not a save")
    paths = SimpleNamespace(user_data=user, backups=backups)
    result = backup_azahar_save(paths, SimpleNamespace(game_id="x"))
    with zipfile.ZipFile(result) as archive:
        assert sorted(archive.namelist()) == ["00000001.metadata", "00000001/main"]
        assert archive.read("00000001/main") == b"my save"
    assert save.read_bytes() == b"my save"
    assert backup_azahar_save(paths, SimpleNamespace(game_id="x")) != result


def test_missing_save_is_not_reported_as_backup(tmp_path):
    from app.services.azahar_save_backup import backup_azahar_save
    user, backups = tmp_path / "user", tmp_path / "backups"
    user.mkdir(); backups.mkdir()
    assert backup_azahar_save(SimpleNamespace(user_data=user, backups=backups), SimpleNamespace(game_id="x")) is None
    assert not list(backups.iterdir())


def test_unknown_game_is_never_guessed(tmp_path):
    from app.services.azahar_save_backup import backup_azahar_save
    user, backups = tmp_path / "user", tmp_path / "backups"
    user.mkdir(); backups.mkdir()
    with pytest.raises(ValueError, match="[Ii]dentit"):
        backup_azahar_save(SimpleNamespace(user_data=user, backups=backups), SimpleNamespace(game_id="unknown"))


def test_changed_source_never_publishes_a_backup(tmp_path, monkeypatch):
    from app.services import azahar_save_backup
    user, backups = tmp_path / "user", tmp_path / "backups"
    backups.mkdir()
    data = user / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32) / "title" / "00040000" / "00055d00" / "data"
    (data / "00000001").mkdir(parents=True)
    save = data / "00000001" / "main"
    save.write_bytes(b"my save")
    original_hash = azahar_save_backup.file_hash
    def changed(path):
        value = original_hash(path)
        path.write_bytes(b"external change")
        return value
    monkeypatch.setattr(azahar_save_backup, "file_hash", changed)
    with pytest.raises(ValueError, match="chang"):
        azahar_save_backup.backup_azahar_save(SimpleNamespace(user_data=user, backups=backups),
                                               SimpleNamespace(game_id="x"))
    assert save.read_bytes() == b"external change"
    assert not list(backups.glob("*.zip"))
