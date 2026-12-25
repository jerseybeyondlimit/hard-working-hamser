"""Allow-listed, per-user preferences. No input labels or activity are persisted."""

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from .core import CHARACTERS

DEFAULT_WIDTH = 296
MIN_WIDTH = 164
MAX_WIDTH = 860
RATIO = 456 / 280
STYLES = {"crayon": "蜡笔绘本", "classic": "软糖插画"}
DEFAULT_STYLE = "crayon"


@dataclass
class Preferences:
    character: str = "mouse"
    pinned: bool = True
    width: int = DEFAULT_WIDTH
    x: int | None = None
    y: int | None = None
    sync: bool = True
    style: str = DEFAULT_STYLE

    @classmethod
    def read(cls, path: Path):
        result = cls()
        try:
            if path.stat().st_size > 16384:
                return result
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return result
        if not isinstance(data, dict):
            return result
        if data.get("character") in CHARACTERS:
            result.character = data["character"]
        if isinstance(data.get("style"), str) and data["style"] in STYLES:
            result.style = data["style"]
        for attr in ("pinned", "sync"):
            if type(data.get(attr)) is bool:
                setattr(result, attr, data[attr])
        if type(data.get("width")) is int:
            result.width = max(MIN_WIDTH, min(MAX_WIDTH, data["width"]))
        if all(type(data.get(k)) is int and abs(data[k]) < 100000 for k in ("x", "y")):
            result.x, result.y = data["x"], data["y"]
        return result

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temp = tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=path.parent)
        try:
            with temp:
                json.dump(asdict(self), temp, ensure_ascii=False, indent=2)
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)
