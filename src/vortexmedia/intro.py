"""Offline comparison of Chromaprint algorithm 2 fingerprints."""
from collections import Counter, defaultdict
from contextlib import closing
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
MIN_FRAMES = round(22_000 / FRAME_MS)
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


def match(first, second):
    """Return the matching interval in each episode in milliseconds."""
    best = None
    longest = 0
    for delta in offsets(first, second):
        i, j = max(delta, 0), max(-delta, 0)
        distances = [(a ^ b).bit_count() for a, b in zip(first[i:], second[j:])]
        for start, end in runs(distances):
            length = end - start
            if length < MIN_FRAMES or length <= longest:
                continue
            # Duplicated episodes, silence, test tones and very long scenes.
            if length * FRAME_MS > 150_000 or length >= .9 * min(len(first), len(second)):
                continue
            if len(set(first[i + start:i + end])) < length // 3:
                continue
            if sum(distances[start:end]) > length * 4:
                continue
            # The fingerprint includes ~2.6 s of context. Trim fuzzy edges
            # and leave the last second audible to protect following dialogue.
            def interval(base):
                a = round((base + start) * FRAME_MS)
                b = round((base + end) * FRAME_MS)
                return (0 if a < 1500 else a + 1300, b + 300)

            longest = length
            best = interval(i), interval(j)
    return best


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
                return None
            try:
                output, _ = process.communicate(timeout=.2)
                break
            except subprocess.TimeoutExpired:
                continue
        if process.returncode != 0 or not output:
            return None
        return json.loads(output)["fingerprint"]


def identity(path):
    info = path.stat()
    return sha256(os.fsencode(path) + f":{info.st_size}:{info.st_mtime_ns}".encode()).hexdigest()


def detect(folder, current, neighbors, cancelled):
    """Cache both directions including negative results, never failed reads."""
    try:
        tool = executable()
        if not tool or cancelled.is_set():
            return None
        with closing(sqlite3.connect(folder / "intros.sqlite3", timeout=.5)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS matches_v1 (
                episode TEXT, peer TEXT, start INTEGER, end INTEGER,
                PRIMARY KEY (episode, peer))""")
            key = identity(current)
            first = None
            for other in neighbors:
                if cancelled.is_set():
                    break
                try:
                    peer = identity(other)
                    if key == peer or current.samefile(other):
                        continue
                    row = db.execute("SELECT start, end FROM matches_v1 WHERE episode=? AND peer=?",
                                     (key, peer)).fetchone()
                    if row:
                        if row[1]:
                            return row
                        continue
                    if first is None:
                        first = fingerprint(tool, current, cancelled)
                        if not first or len(first) < MIN_FRAMES:
                            return None
                    second = fingerprint(tool, other, cancelled)
                    if not second or cancelled.is_set():
                        continue
                    result = match(first, second)
                    a, b = result or ((0, 0), (0, 0))
                    with db:
                        db.executemany("INSERT OR REPLACE INTO matches_v1 VALUES (?, ?, ?, ?)",
                                       [(key, peer, *a), (peer, key, *b)])
                    if result:
                        return a
                except (OSError, ValueError):
                    logging.debug("Cannot compare episode", exc_info=True)
    except (OSError, sqlite3.Error):
        logging.debug("Cannot open intro cache", exc_info=True)
    return None
