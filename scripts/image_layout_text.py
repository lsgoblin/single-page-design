"""Measure and place editable CJK and Latin typography."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import accumulate
from math import ceil
import re
import unicodedata

from PIL import ImageFont
from fontTools.ttLib import TTFont

from image_layout_photo import contains
from svg_to_pptx.drawingml.utils import split_project_text_clusters


NO_START = "，。！？、：；）】》」』〕〉”’％…,.!?;:%)]}»"
NO_END = "（【《「『〔〈“‘([{«"


class Overflow(ValueError):
    pass


@dataclass(frozen=True)
class PaintedRun:
    text: str
    font: ImageFont.FreeTypeFont
    family: str
    weight: int
    italic: bool
    x: float
    y: float
    advance: float

    @property
    def bounds(self):
        l, t, r, b = self.font.getbbox(self.text, anchor="ls")
        return self.x + l, self.y + t, r - l, b - t


@lru_cache(maxsize=192)
def _font(path, index, size, weight):
    font = ImageFont.truetype(path, size, index=index)
    if weight is not None:
        with TTFont(path, fontNumber=index, lazy=True) as source:
            axes = source["fvar"].axes
            values = [weight if axis.axisTag == "wght" else axis.defaultValue for axis in axes]
        font.set_variation_by_axes(values)
    return font


def _clusters(text):
    start = 0
    for cluster in split_project_text_clusters(text):
        end = start + len(cluster)
        yield start, end
        start = end


def _wide(char):
    return unicodedata.east_asian_width(char) in "WF"


def _break_after(text, index):
    if index == len(text):
        return True
    left, right = text[index - 1], text[index]
    return (left not in NO_END and right not in NO_START
            and (left.isspace() or left == "-" or _wide(left) or _wide(right)))


class TextField:
    def __init__(self, text, level, faces, max_lines, align, field):
        self.text = text
        self.level = level
        self.faces = list(zip(accumulate(len(face["text"]) for face in faces), faces))
        if not self.faces or "".join(face["text"] for face in faces) != text:
            raise ValueError(f"{field}: font resolver did not cover the supplied text.")
        self.max_lines = max_lines
        self.align = align
        self.field = field

    def line(self, start, end, size):
        runs = []
        x = 0
        left = right = top = bottom = 0
        for stop, face in self.faces:
            if stop <= start:
                continue
            offset = stop - len(face["text"])
            if offset >= end:
                break
            if face["status"] == "control":
                continue
            fragment = self.text[max(start, offset):min(end, stop)]
            font = _font(str(face["path"]), face["index"], size, face["weight"] if face["weight_range"] else None)
            advance = font.getlength(fragment)
            run = PaintedRun(fragment, font, face["family"], face["weight"], face["italic"], x, 0, advance)
            a, b, w, h = run.bounds
            left, right = min(left, a), max(right, a + w, x + advance)
            top, bottom = min(top, b), max(bottom, b + h)
            runs.append(run)
            x += advance
        return runs, (left, top, right, bottom)

    def _wrap(self, width, size):
        lines = []
        for paragraph in re.finditer(r"[^\n]*(?:\n|$)", self.text):
            p = paragraph.group().removesuffix("\n")
            if not p and not paragraph.group():
                break
            offset = paragraph.start()
            if not p.strip():
                lines.append(([], (0, 0, 0, 0)))
                continue
            breaks = [end for _, end in _clusters(p) if _break_after(p, end)]
            cursor = 0
            while cursor < len(p):
                while cursor < len(p) and p[cursor].isspace():
                    cursor += 1
                if cursor == len(p):
                    break
                best = None
                for end in breaks:
                    if end <= cursor:
                        continue
                    last = len(p[:end].rstrip())
                    line = self.line(offset + cursor, offset + last, size)
                    l, _, r, _ = line[1]
                    if r - l > width:
                        break
                    best = end, line
                if best is None:
                    raise Overflow(f"{self.field}: an unbreakable line exceeds {width}px at {size}px.")
                cursor, line = best
                lines.append(line)
                if len(lines) > self.max_lines:
                    raise Overflow(f"{self.field}: exceeds {self.max_lines} lines at {size}px.")
        if len(lines) > self.max_lines:
            raise Overflow(f"{self.field}: exceeds {self.max_lines} lines at {size}px.")
        return lines

    def place(self, size, box, line_height, vertical=False):
        x, y, w, h = box
        if vertical:
            return self._vertical(size, box, line_height)
        lines = self._wrap(w, size)
        top = min(bounds[1] for _, bounds in lines)
        bottom = max(bounds[3] for _, bounds in lines)
        step = max(ceil(size * line_height), bottom - top)
        height = step * len(lines)
        if height > h:
            raise Overflow(f"{self.field}: needs {height}px of height, {h}px available at {size}px.")
        positioned = []
        for row, (runs, (left, _, right, _)) in enumerate(lines):
            margin = w - (right - left)
            margin *= {"left": 0, "center": 0.5, "right": 1}[self.align]
            baseline = y + step * row - top + (step - (bottom - top)) // 2
            positioned.extend(self._position(runs, x + margin - left, baseline, box))
        return positioned, height

    def _vertical(self, size, box, line_height):
        x, y, w, h = box
        step = ceil(size * line_height)
        per_column = h // step
        columns = []
        for match in re.finditer(r"[^\n]+", self.text):
            paragraph = match.group()
            clusters = list(_clusters(paragraph))
            while clusters:
                count = min(len(clusters), per_column)
                if len(clusters) - count == 1 and count > 2:
                    count = (len(clusters) + 1) // 2
                while count and not _break_after(paragraph, clusters[count - 1][1]):
                    count -= 1
                if not count or len(columns) == self.max_lines:
                    raise Overflow(f"{self.field}: exceeds its vertical columns at {size}px.")
                columns.append([self.line(match.start() + a, match.start() + b, size)
                                for a, b in clusters[:count]])
                clusters = clusters[count:]
        width = len(columns) * step
        if width > w:
            raise Overflow(f"{self.field}: needs {width}px of width, {w}px available at {size}px.")
        positioned = []
        for col, lines in enumerate(columns):
            for row, (runs, (l, t, r, b)) in enumerate(lines):
                start = x + w - (col + 0.5) * step - (l + r) / 2
                baseline = y + (row + 0.5) * step - (t + b) / 2
                positioned.extend(self._position(runs, start, baseline, box))
        return positioned, width

    def _position(self, runs, x, y, box):
        positioned = [
            PaintedRun(run.text, run.font, run.family, run.weight, run.italic, run.x + x, y, run.advance)
            for run in runs
        ]
        if any(not contains(box, run.bounds) for run in positioned):
            raise Overflow(f"{self.field}: measured glyphs exceed the text safety region.")
        return positioned
