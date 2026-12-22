"""Common in-process emulation contract; capabilities are explicit per backend."""

from dataclasses import dataclass
from typing import Callable, Protocol


@dataclass(frozen=True, slots=True)
class CoreCapabilities:
    video: bool = False
    audio: bool = False
    input: bool = False
    battery_save: bool = False
    states: bool = False
    memory_read: bool = False


@dataclass(frozen=True, slots=True)
class VideoFrame:
    pixels: bytes
    width: int
    height: int
    pitch: int
    pixel_format: str


class EmulatorCore(Protocol):
    capabilities: CoreCapabilities
    fps: float
    sample_rate: float

    def step(self, buttons: frozenset[str]) -> None: ...
    def save_state(self) -> bytes: ...
    def load_state(self, data: bytes) -> bool: ...
    def read_battery_ram(self) -> bytes: ...
    def load_battery_ram(self, data: bytes) -> None: ...
    def close(self) -> None: ...


VideoSink = Callable[[VideoFrame], None]
AudioSink = Callable[[bytes, float], None]
