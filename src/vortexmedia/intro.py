"""Offline comparison of Chromaprint algorithm 2 fingerprints."""
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

# Chromaprint advances 4096 / 3 samples per frame at 11025 Hz.
FRAME_MS = 1365 * 1000 / 11025
LIMIT = 600
MIN_FRAMES = round(10_000 / FRAME_MS)
WINDOW = 24


def offsets(first, second):
    """Vote on candidate alignments using rare 16-bit fingerprint halves."""
    votes = Counter()
    for shift in (0, 16):
        index = defaultdict(list)
        for j, word in enumerate(second):
            index[(word >> shift) & 65535].append(j)
        for i, word in enumerate(first):
            hits = index.get((word >> shift) & 65535, ())
            if len(hits) <= 10:
                for j in hits:
                    votes[i - j] += 1
    return [delta for delta, count in votes.most_common(8) if count >= 10]


def runs(distances):
    """Find sustained low Hamming distance. Ignore isolated bad frames."""
    start = None
    total = sum(distances[:WINDOW - 1])
    for end in range(WINDOW, len(distances) + 1):
        total += distances[end - 1]
        if total <= 6 * WINDOW:
            if start is None:
                start = end - WINDOW
        elif start is not None:
            yield start, end - 1
            start = None
        total -= distances[end - WINDOW]
    if start is not None:
        yield start, len(distances)


def segments(first, second):
    """Yield matching spans as frame indices in both episodes."""
    for delta in offsets(first, second):
        i, j = max(delta, 0), max(-delta, 0)
        distances = [(a ^ b).bit_count() for a, b in zip(first[i:], second[j:])]
        for start, end in runs(distances):
            length = end - start
            if length < round(5000 / FRAME_MS) or length * FRAME_MS > 150_000:
                continue
            if length >= .9 * min(len(first), len(second)):
                continue
            # The rolling window includes some unmatched audio at either edge.
            trim = WINDOW // 2
            if sum(distances[start+trim:end-trim]) > (length - 2*trim) * 4:
                continue
            if min(len(set(first[i+start:i+end])), len(set(second[j+start:j+end]))) < length // 3:
                continue
            yield i + start, i + end, j + start, j + end


def match(first, second):
    """Allow a single cut in one edition, with matching music on both sides."""
    spans = sorted(segments(first, second))
    best = None
    longest = MIN_FRAMES - 1
    for n, (a, b, c, d) in enumerate(spans):
        if b - a > longest:
            longest, best = b - a, (a, b, c, d)
        for x, y, z, w in spans[n+1:]:
            if (x - b) * FRAME_MS > 12_000:
                break
            short, gap = sorted((x - b, z - d))
            # Allow for fuzzy edges, but never bridge two unrelated scenes.
            if not -WINDOW <= short <= WINDOW or not 0 < gap * FRAME_MS <= 12_000:
                continue
            common = b - a + y - x + min(short, 0)
            if gap > .65 * common or max(y - a, w - c) * FRAME_MS > 150_000:
                continue
            if common > longest:
                longest, best = common, (a, y, c, w)
    if best:
        def interval(start, end):
            # Trim fuzzy edges to protect dialogue after the theme.
            ms = round(start * FRAME_MS)
            return (0 if ms < 1500 else ms + 2100, round(end * FRAME_MS) - 900)

        a, b, c, d = best
        return interval(a, b), interval(c, d)


@dataclass(frozen=True)
class Detection:
    interval: tuple[int, int]
    confirmed: bool


def executable():
    name = "fpcalc.exe" if sys.platform == "win32" else "fpcalc"
    if getattr(sys, "frozen", False):
        return str(Path(sys._MEIPASS) / name)
    bundled = Path(sys.executable).parent / name
    if bundled.is_file():
        return str(bundled)
    for directory in os.get_exec_path():
        if os.path.isabs(directory):
            tool = Path(directory) / name
            if tool.is_file() and os.access(tool, os.X_OK):
                return str(tool)
    return None


def fingerprint(tool, path, cancelled):
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    args = [tool, "-length", str(LIMIT), "-algorithm", "2", "-raw", "-json", str(path.absolute())]
    env = os.environ.copy()
    if getattr(sys, "frozen", False):
        env["LD_LIBRARY_PATH"] = env.get("LD_LIBRARY_PATH_ORIG", "")
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=flags, env=env) as process:
        deadline = time.monotonic() + 45
        while True:
            if cancelled.is_set() or time.monotonic() > deadline:
                process.kill()
                process.communicate()
                if not cancelled.is_set():
                    logging.warning("Intro: fpcalc timeout")
                return None
            try:
                output, _ = process.communicate(timeout=.2)
                break
            except subprocess.TimeoutExpired:
                continue
        if process.returncode != 0 or not output:
            logging.warning("Intro: fpcalc failed (exit %s)", process.returncode)
            return None
        return json.loads(output)["fingerprint"]


def identity(path):
    info = path.stat()
    return sha256(os.fsencode(path) + f":{info.st_size}:{info.st_mtime_ns}".encode()).hexdigest()


def detect(folder, current, neighbors, cancelled):
    """Cache both directions including negative results, never failed reads."""
    try:
        tool = executable()
        if not tool:
            logging.warning("Intro: fpcalc missing")
            return None
        if cancelled.is_set():
            return None
        with closing(sqlite3.connect(folder / "intros.sqlite3", timeout=.5)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS matches_v2 (
                episode TEXT, peer TEXT, start INTEGER, end INTEGER, strong INTEGER,
                PRIMARY KEY (episode, peer))""")
            key = identity(current)
            first = None
            candidates = []
            seen = {key}
            for other in neighbors:
                if cancelled.is_set():
                    break
                try:
                    peer = identity(other)
                    if peer in seen or current.samefile(other):
                        continue
                    seen.add(peer)
                    row = db.execute("SELECT start, end, strong FROM matches_v2 WHERE episode=? AND peer=?",
                                     (key, peer)).fetchone()
                    if row is None:
                        if first is None:
                            first = fingerprint(tool, current, cancelled)
                            if not first or len(first) < MIN_FRAMES:
                                if not cancelled.is_set():
                                    logging.warning("Intro: insufficient audio in current episode")
                                return None
                        second = fingerprint(tool, other, cancelled)
                        if not second or cancelled.is_set():
                            continue
                        result = match(first, second)
                        forward, reverse = result or ((0, 0), (0, 0))
                        strong = min(b - a for a, b in (forward, reverse)) >= 22_000
                        row = (*forward, strong)
                        with db:
                            db.executemany("INSERT OR REPLACE INTO matches_v2 VALUES (?, ?, ?, ?, ?)",
                                           [(key, peer, *row), (peer, key, *reverse, strong)])
                    start, end, strong = row
                    if not end:
                        continue
                    if strong:
                        return Detection((start, end), True)
                    # Require independent support at the same time for short clips.
                    for left, right in candidates:
                        if abs(left - start) <= 2000 and abs(right - end) <= 2000:
                            return Detection((max(left, start), min(right, end)), True)
                    candidates.append((start, end))
                except (OSError, ValueError) as exc:
                    logging.warning("Intro: cannot compare episode (%s)", type(exc).__name__)
            if cancelled.is_set():
                return None
            if candidates:
                logging.warning("Intro: short match without confirmation, manual skip only")
                return Detection(max(candidates, key=lambda pair: pair[1] - pair[0]), False)
            logging.warning("Intro: no matching opening among %d peers", len(seen) - 1)
    except (OSError, sqlite3.Error) as exc:
        logging.warning("Intro: cache or file unavailable (%s)", type(exc).__name__)
    return None
