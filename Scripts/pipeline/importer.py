"""Reads a transcript file and turns it into a list of words with their
times.

The file is the one transcribe_fw.py writes: a flat list of
{"text": word, "timestamp": "HH:MM:SS,mmm-HH:MM:SS,mmm"}.

Gives back one entry per word: {speaker, word, tStart, tEnd}.
"""
import json
from collections import Counter, defaultdict

from .words import clean

# how many copies of one word at one instant make a recogniser loop
LOOP_REPEATS = 3


def _timestamp_to_seconds(v):
    """Turns a written time into a number of seconds.

    Accepts the usual ways of writing one: '11,580', '00:11,580',
    '00:01:23,450' or '1:23.45'.
    """
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", ".")
    parts = [float(p) for p in s.split(":")]
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def _append(out, item, default_speaker):
    word = str(item.get("word", item.get("text", ""))).strip()
    if "start" in item and "end" in item:
        t1, t2 = float(item["start"]), float(item["end"])
    elif "timestamp" in item:
        parts = str(item["timestamp"]).split("-")
        if len(parts) != 2:
            return
        t1, t2 = _timestamp_to_seconds(parts[0]), _timestamp_to_seconds(parts[1])
    else:
        return
    spk = str(item.get("speaker") or default_speaker)
    out.append({"speaker": spk, "word": word, "tStart": t1, "tEnd": t2})


def _drop_loops(words):
    """Removes the repeated copies a recogniser loop leaves behind.

    A recogniser that gets stuck writes the same phrase over and over, every
    copy stamped with one and the same instant ("say bat again" thirty times
    at 3444.14 s). Several different words sharing an instant are normal - the
    recogniser often gives a short phrase a single time - and so is a word
    said twice in quick succession. Only a word that appears LOOP_REPEATS
    times or more at one instant is taken as a loop, and its first copy is
    kept.

    Gives back the words kept and a description of what was removed.
    """
    at = defaultdict(list)
    for i, t in enumerate(words):
        at[round(t["tStart"], 3)].append(i)
    drop, removed = set(), Counter()
    for idx in at.values():
        if len(idx) < LOOP_REPEATS:
            continue
        n = Counter(clean(words[i]["word"]) for i in idx)
        seen = set()
        for i in idx:
            w = clean(words[i]["word"])
            if n[w] < LOOP_REPEATS:
                continue
            if w in seen:
                drop.add(i)
                removed[w] += 1
            seen.add(w)
    kept = [t for i, t in enumerate(words) if i not in drop]
    return kept, removed


def import_transcript(path, default_speaker):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(
            f"{path} is not a transcript this pipeline can read: it should be "
            "a list of words, as written by transcribe_fw.py.")

    out = []
    for item in data:
        _append(out, item, default_speaker)

    out = [t for t in out if t["word"]]
    out.sort(key=lambda t: t["tStart"])
    out, removed = _drop_loops(out)
    print(f"Imported {len(out)} words from {path} (speaker: {default_speaker})")
    if removed:
        top = ", ".join(f"'{w}' x{c}" for w, c in removed.most_common(4))
        print(f"  Removed {sum(removed.values())} repeated copies left by "
              f"recogniser loops (the same word {LOOP_REPEATS}+ times at one "
              f"instant; the first copy is kept): {top}.")
    return out
