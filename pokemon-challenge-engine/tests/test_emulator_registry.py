"""Console selection is explicit and never claims untested integrations."""
import pytest

from app.services.emulator_registry import emulator_for_platform, list_emulators


@pytest.mark.parametrize("platform,expected", [
    ("Game Boy", "mgba"), ("Game Boy Color", "mgba"),
    ("Game Boy Advance", "mgba"), ("Nintendo 64", "project64"),
    ("Nintendo DS", "melonds"), ("Nintendo GameCube", "dolphin"),
    ("Wii", "dolphin"), ("Nintendo 3DS", "azahar"),
    ("Wii U", "cemu"), ("Nintendo Switch", "eden"),
    ("Nintendo Switch 2", "eden_nx2"),
])
def test_console_maps_to_requested_emulator(platform, expected):
    assert emulator_for_platform(platform).id == expected


def test_only_existing_melonds_integration_is_advertised_available():
    providers = {provider.id: provider for provider in list_emulators()}
    assert len(providers) == 8
    assert providers["melonds"].integration == "existing"
    assert all(provider.integration == "planned" for key, provider in providers.items() if key != "melonds")
    assert providers["eden_nx2"].experimental is True


@pytest.mark.parametrize("platform", ["", "Nintendo Switch 3", "../Nintendo DS", None, 123])
def test_unknown_console_is_never_silently_dispatched(platform):
    with pytest.raises(ValueError):
        emulator_for_platform(platform)
