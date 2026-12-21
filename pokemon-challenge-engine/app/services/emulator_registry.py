"""Console-to-emulator registry. A mapping alone does not enable execution."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Emulator:
    id: str
    name: str
    platforms: tuple[str, ...]
    source_url: str
    integration: str
    experimental: bool = False


_EMULATORS = (
    Emulator("mgba", "mGBA", ("Game Boy", "Game Boy Color", "Game Boy Advance"),
             "https://mgba.io/downloads.html", "planned"),
    Emulator("project64", "Project64", ("Nintendo 64",),
             "https://bug.pj64-emu.com/windows-downloads", "planned"),
    Emulator("melonds", "melonDS", ("Nintendo DS",),
             "https://melonds.kuribo64.net/", "existing"),
    Emulator("dolphin", "Dolphin", ("Nintendo GameCube", "Wii"),
             "https://dolphin-emu.org/download/", "planned"),
    Emulator("azahar", "Azahar", ("Nintendo 3DS",),
             "https://www.azahar-emu.org/pages/download/", "planned"),
    Emulator("cemu", "Cemu", ("Wii U",),
             "https://cemu.info/", "planned"),
    Emulator("eden", "Eden", ("Nintendo Switch",),
             "https://git.eden-emu.dev/eden-emu/eden/releases", "planned"),
    Emulator("eden_nx2", "Eden NX2", ("Nintendo Switch 2",),
             "https://git.eden-emu.dev/Takoroka/eden-nx2/releases/", "planned", experimental=True),
)


def list_emulators() -> tuple[Emulator, ...]:
    return _EMULATORS


def emulator_for_platform(platform: str) -> Emulator:
    for emulator in _EMULATORS:
        if platform in emulator.platforms:
            return emulator
    raise ValueError(f"Console non prise en charge : {platform!r}")
