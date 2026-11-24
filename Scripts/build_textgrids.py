#!/usr/bin/env python3
"""Generate Praat TextGrids (one per recording) from the system's Excel
output, in the usual manual-annotation format, UTF-16.

SYSTEM TextGrids, in OUT_DIR: the boundaries the measurements used.
  vowel tier: interval [VowelStart, VowelEnd] labeled with the vowel symbol
  word  tier: interval [Onset, Offset]        labeled with the word

TO_ANNOTATE TextGrids, in the --annotate-dir folder: a starting point for a
human reference that does not lean on the system's vowel boundaries.
  vowel tier:   empty, for the annotator to mark each vowel
  word  tier:   the target words the system found, [Onset, Offset]
  heard tier:   every word the recogniser heard in that recording, so a
                target word the search missed is easy to spot and add

Usage: python3 build_textgrids.py ALL_sets.xlsx OUT_DIR
           [--annotate-dir DIR [--heard AUDIO TRANSCRIPT [AUDIO TRANSCRIPT ...]]]
"""
import argparse, sys, os, wave, contextlib, io
import openpyxl

def _wav_duration(path):
    try:
        with contextlib.closing(wave.open(path, 'rb')) as w:
            return w.getnframes() / w.getframerate()
    except Exception:
        return None

def _build_tier(name, spans, xmax):
    """Builds one labelled layer of a TextGrid.

    Takes a list of (start, end, label) and fills the time between them with
    empty intervals, which is what Praat expects.
    """
    spans = sorted((s, e, t) for s, e, t in spans if s is not None and e is not None and e > s)
    ivs, cur = [], 0.0
    for s, e, t in spans:
        # avoid overlaps
        s = max(s, cur)
        if e <= s:
            continue
        if s > cur:
            ivs.append((cur, s, ""))
        ivs.append((s, e, t))
        cur = e
    if cur < xmax:
        ivs.append((cur, xmax, ""))
    out = [f'\t\tclass = "IntervalTier" ', f'\t\tname = "{name}" ',
           f'\t\txmin = 0 ', f'\t\txmax = {xmax} ',
           f'\t\tintervals: size = {len(ivs)} ']
    for i, (s, e, t) in enumerate(ivs, 1):
        out += [f'\t\tintervals [{i}]:', f'\t\t\txmin = {s} ',
                f'\t\t\txmax = {e} ', f'\t\t\ttext = "{t}" ']
    return out, len(ivs)

def _write_textgrid(path, xmax, vowel_spans, word_spans, heard_spans=None):
    tiers = [("vowel", vowel_spans), ("word", word_spans)]
    if heard_spans is not None:
        tiers.append(("heard", heard_spans))
    lines = ['File type = "ooTextFile"', 'Object class = "TextGrid"', '',
             'xmin = 0 ', f'xmax = {xmax} ', 'tiers? <exists> ',
             f'size = {len(tiers)} ', 'item []: ']
    for i, (name, spans) in enumerate(tiers, 1):
        tier, _ = _build_tier(name, spans, xmax)
        lines += [f'\titem [{i}]:'] + tier
    with open(path, 'w', encoding='utf-16') as f:
        f.write('\n'.join(lines) + '\n')

def _heard_words(transcript):
    """Every word in one transcript, as (start, end, word)."""
    from pipeline.importer import import_transcript
    with contextlib.redirect_stdout(io.StringIO()):
        toks = import_transcript(transcript, "")
    return [(t["tStart"], t["tEnd"], t["word"]) for t in toks]

def main():
    ap = argparse.ArgumentParser(
        description="Praat TextGrids from the system's analysis Excel.")
    ap.add_argument("xlsx")
    ap.add_argument("outdir")
    ap.add_argument("--annotate-dir",
                    help="also write TO_ANNOTATE TextGrids into this folder")
    ap.add_argument("--heard", nargs="+", default=[],
                    metavar="AUDIO TRANSCRIPT",
                    help="pairs of recording and its transcript, for the "
                         "heard tier of the TO_ANNOTATE TextGrids")
    args = ap.parse_args()
    xlsx, outdir = args.xlsx, args.outdir
    if len(args.heard) % 2:
        sys.exit("--heard takes pairs: AUDIO TRANSCRIPT [AUDIO TRANSCRIPT ...]")
    heard_by_audio = {os.path.basename(a): t
                      for a, t in zip(args.heard[::2], args.heard[1::2])}
    if not os.path.isfile(xlsx):
        sys.exit(f"ERROR: '{xlsx}' not found.")
    os.makedirs(outdir, exist_ok=True)
    if args.annotate_dir:
        os.makedirs(args.annotate_dir, exist_ok=True)
    ws = openpyxl.load_workbook(xlsx, data_only=True).active
    hdr = [c.value for c in ws[1]]
    ix = {n: i for i, n in enumerate(hdr)}
    need = ["Speaker", "AudioFile", "Onset", "Offset", "VowelStart", "VowelEnd", "Vowel", "Word"]
    for n in need:
        if n not in ix:
            sys.exit(f"Column {n} missing in {xlsx}")

    # audiofile -> (speaker, [rows])
    by_audio = {}
    for r in range(2, ws.max_row + 1):
        row = [ws.cell(r, c + 1).value for c in range(len(hdr))]
        if row[ix["Onset"]] is None:
            continue
        af = row[ix["AudioFile"]]
        by_audio.setdefault(af, (row[ix["Speaker"]], []))[1].append(row)

    for af, (spk, rows) in by_audio.items():
        dur = _wav_duration(af) or (max(float(r[ix["Offset"]] or r[ix["Onset"]]) for r in rows) + 1)
        base = os.path.splitext(os.path.basename(af))[0]
        out = os.path.join(outdir, f"{base}_SYSTEM.TextGrid")
        vowel = [(r[ix["VowelStart"]], r[ix["VowelEnd"]], str(r[ix["Vowel"]] or "")) for r in rows]
        word  = [(r[ix["Onset"]],       r[ix["Offset"]],   str(r[ix["Word"]]  or "")) for r in rows]
        _write_textgrid(out, dur, vowel, word)
        print(f"{spk:12} {len(rows):4d} tokens -> {out}  (xmax={dur:.1f}s)")
        if args.annotate_dir:
            _write_to_annotate(args.annotate_dir, af, dur, word,
                               heard_by_audio.get(os.path.basename(af)))

    # a recording in which no target word was found still gets a TextGrid to
    # annotate: the annotator may find the words the system missed
    if args.annotate_dir:
        done = {os.path.basename(af) for af in by_audio}
        for audio, ts in zip(args.heard[::2], args.heard[1::2]):
            if os.path.basename(audio) not in done:
                _write_to_annotate(args.annotate_dir, audio,
                                   _wav_duration(audio), [], ts)

def _write_to_annotate(folder, audio, dur, word, transcript):
    heard = (_heard_words(transcript)
             if transcript and os.path.isfile(transcript) else [])
    if dur is None:
        ends = [e for _, e, _ in word + heard if e is not None]
        dur = (max(ends) if ends else 0) + 1
    base = os.path.splitext(os.path.basename(audio))[0]
    out = os.path.join(folder, f"{base}_TO_ANNOTATE.TextGrid")
    _write_textgrid(out, dur, [], word, heard)
    print(f"{'':12} {len(word):4d} found, {len(heard)} heard -> {out}")

if __name__ == "__main__":
    main()
