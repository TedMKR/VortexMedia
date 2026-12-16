"""Sorted subtitle intervals with prefix maxima for overlapping lines."""
from bisect import bisect_right
from itertools import accumulate

import pysubs2

from .localization import tr
from .media import local


class CueIndex:
    def __init__(self, rows):
        self.rows = sorted(rows)
        self.starts = [a for a, _, _ in self.rows]
        self.ends = list(accumulate((b for _, b, _ in self.rows), max))

    def text(self, ms):
        first = bisect_right(self.ends, ms)
        last = bisect_right(self.starts, ms)
        return "\n".join(t for _, b, t in self.rows[first:last] if ms < b)

    @classmethod
    def read(cls, path):
        path = local(path)
        try:
            data = pysubs2.load(str(path), encoding="utf-8-sig")
        except UnicodeDecodeError:
            data = pysubs2.load(str(path), encoding="cp1251")
        cues = cls((e.start, e.end, e.plaintext) for e in data if not e.is_comment)
        if not cues.rows:
            raise ValueError(tr("Нет текста"))
        return path, cues
