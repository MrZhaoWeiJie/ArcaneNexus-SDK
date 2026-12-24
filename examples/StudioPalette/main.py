"""Install this folder as a Python plugin. No tools or views are required."""
from dataclasses import replace
from arcane import Event, Frame, Plugin

plugin = Plugin()


class Grading:
    """Independent RGB gains."""
    def __init__(self):
        self.red = self.green = self.blue = 1.0


class Palette:
    """Inspect a pixel or apply RGB gains without changing the source frame."""
    def __init__(self):
        self.gains = Grading()
        self.changed = Event()
        self._name = "Neutral"

    @property
    def name(self) -> str:
        """Name of the current preset."""
        return self._name

    @name.setter
    def name(self, value: str):
        self._name = value
        self.changed.emit(value)

    def sample(self, frame: Frame, x: int, y: int) -> list[int]:
        """Return an RGBA sample in the frame's own coordinates."""
        if not (frame.format == "RGBA8" and 0 <= x < frame.width and 0 <= y < frame.height):
            raise ValueError("Expected RGBA8 and an in-frame coordinate")
        start = frame.stride * y + x * 4
        return list(frame.pixels[start:start + 4])

    def apply(self, frame: Frame) -> Frame:
        """Apply independent gains, keeping alpha and row padding intact."""
        if frame.format != "RGBA8":
            raise ValueError("Expected RGBA8")
        out = bytearray(frame.pixels)
        for channel, gain in enumerate((self.gains.red, self.gains.green, self.gains.blue)):
            table = bytes(max(0, min(255, round(x * gain))) for x in range(256))
            for y in range(frame.height):
                start = y * frame.stride
                pixels = slice(start + channel, start + frame.width * 4, 4)
                out[pixels] = out[pixels].translate(table)
        return replace(frame, pixels=bytes(out))


plugin.publish("palette", Palette())
