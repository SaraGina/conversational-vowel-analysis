# Documentation

Details behind the [README](README.md): the settings, the output columns, the
flags, how the stages work, and what the pipeline does not do.

---

## Requirements in full

- **Python 3.9 or newer.** Praat itself arrives with the Install step: the
  `parselmouth` package carries Praat's own code, so the Praat application is
  not needed.
- **Mono or stereo `.wav` files**: normally two, one per speaker's own
  microphone. Both microphones will pick up both speakers; the pipeline
  handles that. Two tracks recorded apart, or a single recording, also work
  (see `separate_tracks` and *A single recording* below). If a file is stereo,
  only the first channel is read — the channels are never mixed.
- **Single-syllable target words.** Each word is assumed to carry one vowel of
  interest, and one interval per word is measured. Words with more than one
  syllable are found and timed, but only one of their vowels is measured, with
  no indication of which — so they are outside what this pipeline is built for
  at the moment.

## Languages

Set `language:` in the config, or pick it in the browser app: `en` (English),
`da` (Danish) or `ja` (Japanese). The speakers may have any first language —
that is what the pipeline was built to study — but the words being searched for
are in the language chosen here.

English and Danish ship with a pronunciation dictionary, which lets the search
also find the spellings a recogniser may invent for a target word. **Japanese
has no dictionary yet**, so Japanese words are searched exactly as written; the
measurements are unaffected. Japanese is also matched inside longer tokens, as
described under `PARTIAL` below.

To add a language, drop a dictionary in `Input/`, name it in `DICTIONARIES` in
`Scripts/pipeline/words.py`, and add that language's vowels to `VOWELS` in the
same file. A language with no dictionary still runs.

## Config settings

**`max_formant`** is the formant ceiling passed to Praat's formant tracker. It
tells the tracker how high in frequency to look for formants, and it has to
match the speaker's vocal tract: roughly 5000 Hz for lower voices and 5500 Hz
for higher ones. Set it too low and a formant is missed; too high and the
tracker may split one formant in two. It is the one setting worth checking per
speaker.

**A pair's own `max_formant`.** A pair whose vowels need a different analysis
band can declare its own ceiling, and its tokens are then measured with that
value instead of the speaker's:

```yaml
pairs:
  sheep_ship: [sheep, ship]
  pool_pull:
    words: [pool, pull]
    max_formant: 4000
```

Back vowels are often read better below 4500 Hz, because F1 and F2 sit low and
close together and a wide band invites the tracker to put F2 where F3 is. Praat
looks for the same five formants inside whatever band it is given, so lowering
the ceiling changes the model and not only the range.

The ceiling is declared **per pair, never per vowel.** Both members of a pair
share it, so the setting cannot favour one member of the contrast over the
other — which it would if the ceiling followed the vowel the token is thought
to be.

Because the ceiling may differ between pairs, F1 and F2 are not strictly
comparable *across* pairs measured with different values. The `MaxFormant`
column records the value used for every row, so this stays visible rather than
hidden in a settings file.

**`human_excel`** points at a manual annotation placed in `Output/`, to produce
the optional comparison file. `Input/manual_annotation_template.xlsx` shows the
columns expected, with a description of each on its second sheet; an existing
annotation sheet works as it is, as long as those columns are present. The
comparison takes the annotation rows marked `MP` and matches them to the
system's tokens by speaker, by time and by pair, so each annotated word has to
be found in the word list (`Input/master_vocab.csv`, which the browser app
fills from the pairs typed in). An `MP` row whose word is not in that list —
usually a word spelled one way in the annotation and another in the pairs,
*litre* and *liter* — cannot be matched to anything; it is left out, and the
run lists those words in a warning.

**`segment_gap`** groups repeated discussions of the *same* word pair. If a pair
is talked about, then not mentioned for longer than this many seconds, its next
token starts a new segment — so a first discussion of *sheep/ship* is separated
from a later return to it. It does not mark a change of word pair: each pair is
segmented on its own. The browser app uses a fixed value and does not expose it.

**`separate_tracks`** declares that the two files are tracks recorded apart —
a talker and a generated voice, or the two sides of a call exported
separately — so each file holds only its own talker and there is no shared
room sound. Each file's words then stay with that file's own speaker: no
levels are compared, no duplicate copies are removed, and the `DISAGREE` and
`ECHO?` flags cannot arise. In the browser app this is **Two separate tracks,
one voice each** under *How was the conversation recorded?*

**This setting assumes that each file holds only its own talker** — for
instance, a participant who heard a generated voice through headphones, so
that voice never reached their microphone. If one microphone also picked up
the other voice (through loudspeakers, or because both talkers were in the
same room), that voice's words are found in both files and counted twice, once
for each speaker. Leave the setting out for two microphones in the same room:
that is the default, and it is what the validation reported here used. If the
speaker stage finds that the two recordings' loudness rises and falls very
differently, its warning suggests this setting.

**A single recording** is run by leaving `speaker_B` out (in the browser app,
**One recording**). It is transcribed and searched as usual, and every word
found is measured as `speaker_A`'s, with `speaker_A`'s formant ceiling. The
recording is expected to hold one voice. If it holds more, their vowels are
pooled under that one label and measured with one ceiling, since nothing tells
the talkers apart: telling them apart needs two recordings.

**`spelling_variants: false`** searches the words exactly as written. By
default the search also looks for spelling variants: other spellings of the
same pronunciation, and words that differ from a target in one similar vowel
(see *Target words are expanded phonetically* below). That is what a study of
vowel contrasts wants. Where the two words of a pair differ in a consonant
instead (*petal* / *pedal*), most vowel neighbours are other words — *puddle*
and *paddle* for *pedal* — and switching the variants off keeps them out.
**The price is that the tokens the recogniser spelled differently are then
lost**: *peddle* for *pedal* is no longer found either. The alternative is to
leave the variants on and remove afterwards the `VARIANT` rows whose word is
not the one wanted. In the browser app this is the **Also search spelling
variants** box under *Options*.

**A single word, not a pair**, is entered by writing it in both places of a
pair — `boss_only: [boss, boss]`, or the same word as *Word 1* and *Word 2*
in the browser app. It is searched and measured like any other.

## Measuring words that are already located

A study that has already been annotated by hand does not need the first three
stages. Naming an annotation file in the config reads the word list from it and
starts at the measurement:

```yaml
annotations: my_annotation.xlsx   # in Input/ or Output/

speaker_A:
  audio: recording.wav
  label: Talker 1
  max_formant: 5000
```

`speaker_B` can be left out, so **a single recording is enough** — the two
microphones are only needed to work out who spoke, which the annotation
already says.

Four kinds of annotation are read:

| File | How it is read |
|---|---|
| `.TextGrid` | Every labelled interval of one tier: the tier called `word` if there is one, as in every TextGrid this pipeline writes, or else the first interval tier that has any labelled interval. `annotation_tier:` in the config names a different one. |
| `.xlsx` | The first sheet that names a word column and an onset column. |
| `.csv` `.tsv` `.txt` | The same, by column name, with the separator detected. |
| Audacity labels | `start`, `end`, `label` per line, with no header. Recognised by the first field being a number. |

For the table-shaped files, the word column may be called `Word`,
`Trial_word`, `Intended_word`, `Target`, `Token`, `Label` or `Text`, and the
onset column `Onset`, `Word_Start`, `Start`, `tStart`, `Begin` or `tmin`. Two
more are used where present: an end (`Offset`, `Word_End`, `End`, `tEnd`,
`tmax`) and a speaker (`Speaker`, `Participant`, `Participant/Confederate`,
`Talker`), whose values must match the labels in the config. Without a speaker
column every word is measured in the first recording, and the run says so.

A row whose end is missing is given a 0.6 s window from its onset, the vowel
is looked for inside that window, and the row is marked `FROM ONSET` in the
`Boundaries` column. A TextGrid tier name is treated as a
hint about the speaker: it is used when it matches a label in the config, and
simply ignored when it does not.

**`pairs` is optional on this route**, since the words come from the
annotation rather than from a search. `Pair`, `Vowel`, `Tensity` and `Env` are
read from `Input/master_vocab.csv` either way, so they do not depend on it.
What declaring the pairs still does here is number the trials, and apply a
pair's own formant ceiling to the words of that pair.

**The boundaries given are kept as they are.** Where an end is supplied, the
vowel is looked for inside exactly that interval and nothing is adjusted
behind the annotator's back.

The measurement is the same code on both routes, so a result obtained this way
and one obtained from the recordings are directly comparable.

The full route writes its own boundaries as Praat TextGrids on every run, in
`Output/TextGrids_SYSTEM/`, one per recording, with a word and a vowel tier.
That is the natural starting point for a manual check: open the TextGrid over
its recording, correct the boundaries that need it, and give the corrected
file back through `annotations:` — the same words are then re-measured with
the corrected boundaries.

**A human reference made from these TextGrids is not independent of the
system:** an annotator correcting a boundary that is already there tends to
leave it where it is, and a word the system missed is not in the TextGrid to
be seen. For a reference to validate the system against, every run also
writes `Output/TextGrids_TO_ANNOTATE/`, one per recording, with three tiers:

| Tier | What it holds |
|---|---|
| `vowel` | Nothing. The annotator marks each vowel, with no system boundary to lean on. |
| `word` | The target words the system found, with its word boundaries. A word the annotator adds here is read like the others. |
| `heard` | Every word the recogniser heard in that recording, so a target word the search missed is easy to spot and add to the `word` tier. |

A target word the recogniser did not hear at all is still in neither tier. To
know how many the system misses, part of each recording has to be annotated
from scratch, by listening.

What this route does **not** do is find anything. The token list is the
annotation's, so it reports on whether an existing annotation was measured
consistently, never on whether anything was missed. Finding words the
annotator did not mark needs the full route: the recordings, and the list of
words to search for.

## The output columns

Each row carries `Onset`, `Offset`, word and vowel duration, their ratio, F1
and F2 in both Hz and Bark, the speaker, the trial and segment index, and the
quality flags.

The linguistic columns (`Pair`, `Vowel`, `Tensity`, `Env`) come from
`Input/master_vocab.csv`, a small table describing each word: its vowel in IPA,
whether it is tense or lax, and its consonant environment (`ʃ_p` for *sheep*,
the `_` standing for the vowel). How a word gets into it depends on which route
is used.

**In the browser app** it is not normally edited by hand. A searched-for word
that is not listed yet is described from the bundled pronunciation dictionary;
the values appear in grey beside the word, ready to be checked before pressing
Run, and are written to the file at that point.

**From the command line** the file is only read, never written. A target word
that is not listed there gets empty `Pair`, `Vowel`, `Tensity` and `Env`
columns, and an unlabelled vowel tier in its TextGrid — the token is still found
and measured. Add a row for each new word before running. Extending the
automatic description to this route as well is planned.

### Opening `master_vocab.csv`

It is a plain text file: one word per line, with the fields separated by
**commas** and saved as **UTF-8**.

**Any plain text editor opens and edits it directly**, which is the simplest way
to change a row.

**In Excel**, be aware that opening the file may put every field into column A.
Nothing is broken: Excel expects semicolons rather than commas, depending on the
computer's regional settings. **Do not re-save it that way** — import it with
*Data → From Text/CSV*, choosing Comma and UTF-8.

Either way, the pipeline always reads the file correctly.

## Quality flags

The pipeline always signals when it has met something uncertain. Five flags in
the Excel mark the tokens a human should look at. Go to the recording at the
`Onset` given in that row and listen to what is happening, to resolve the
ambiguity that was flagged:

- `CHECK`: word or vowel very short, or formants missing
- `DISAGREE`: the two microphones transcribed different words
- `VARIANT`: found through a neighbouring spelling; confirm the identity
- `ECHO?`: the same word from both speakers within 1 second
- `PARTIAL`: the target was found inside a longer token, so the boundaries are
  that token's and need checking

### `PARTIAL` and the `HeardAs` column

In a language written without spaces between words, the recogniser has to
decide for itself where one word ends. A token it reports may hold the target
word and more besides: a search for ねこ can arrive as ねこが, the noun with its
particle attached.

Those hits are kept rather than discarded, because the word really was spoken
and the row sends the reviewer to the right moment in the recording. What
cannot be trusted is the extent: the onset and offset are the longer token's,
so the word duration is too long, and the vowel the measurement lands on need
not be the target's. The `HeardAs` column shows the token as the recogniser
wrote it, next to the target the row is filed under.

Such a row is therefore a pointer to a place in the audio, not a measurement
to be used as it stands. This applies to Japanese; English and Danish are
matched whole, and never produce it.

On a `DISAGREE` row the `Word` column keeps both spellings, and `Vowel`,
`Tensity` and `Env` are taken from whichever of them appears first in the
vocabulary file. That is one of the two candidates, not a decision about which
word was spoken. The acoustic measurements are unaffected, since they are read
from the audio and never from the spelling, and `Pair` is the same for both
members of a minimal pair. An analysis that groups tokens by `Vowel` or
`Tensity` should therefore resolve these rows by listening, or leave them out.

The output is intended to be a **superset** of what a human would annotate: it
might over-generate, and the reviewer might trim.

## How it works

Seven stages, in `Scripts/pipeline/`:

1. **Transcription** (`transcribe_fw.py`): faster-whisper, word-level
   timestamps, language forced, channel 1 only if the file is stereo; the
   whole recording is transcribed (no speech filter), each stretch decoded
   without the previous text as a prompt. When the recogniser still gets
   stuck in a loop, it writes the same phrase many times over at one and the
   same instant; on import (`importer.py`) a word that appears three or more
   times at one instant keeps only its first copy, and the log says how many
   were removed
2. **Token search** (`words.py`): expands each target word to
   phonetic-neighbour spellings the recogniser may produce, unless
   `spelling_variants: false`
3. **Speaker assignment** (`speaker.py`): from the two transcripts and the two
   microphones' local levels, calibration-free; merges the two microphones'
   copies of the same word. With separate tracks or a single recording, each
   file's words go to its own speaker
4. **Word end** (`measure.py`): the recogniser's start is kept; the end is
   moved to where the sound stops (Praat silence detection), at most 150 ms
   later and never earlier
5. **Vowel identification** (`measure.py`): from the loudest voiced moment of
   the word, widened while the sound stays voiced, within 9 dB of that peak
   (300–3500 Hz) and not fricative-like (no more energy at 4–8 kHz than at
   250–1500 Hz)
6. **Measurement** (`measure.py`): F1/F2 averaged over the central third of the
   vowel
7. **Annotation and output** (`analyze.py`): linguistic features, Bark
   conversion, Excel, TextGrids

### Three specific decisions made in the code

**Speaker assignment needs no calibration.** Each microphone hears its own
speaker loudly and the other one faintly, so faintly that its transcript often
misses the other speaker's words. A word that only one transcript contains is
therefore given to that microphone's speaker. A word that both transcripts
contain goes to the microphone in which it stands out more — each
microphone's level taken against its own average over the surrounding 30
seconds, which removes the difference in gain between the two microphones and
any slow drift. Nothing is set or learned beforehand.

The two files are also not required to start at the same moment. Because both
microphones hear the same room, cross-correlating their two loudness curves
shows how far apart they start; an offset above 0.2 s is corrected before
anything is compared, and the log says by how much. Every time in the output
stays in the clock of the file the word is measured in, so a TextGrid opens
correctly over its own recording. What is not corrected is drift — two
devices whose sample clocks run at slightly different speeds, so that an
offset grows over the recording. Recording both channels on one device avoids
drift entirely.

Because both microphones pick up both speakers, the same word reaches the two
transcripts twice, at different levels. Whenever the two copies overlap in time
they are merged into a single token and attributed to one speaker, so a word
said once is not counted twice.

**Target words are expanded phonetically.** A search for the literal target
words alone misses tokens twice over. Recognisers spell the same vowel
inconsistently, and speakers do not always produce the vowel the word calls for
— a non-native speaker aiming at *sheep* may realise it closer to *ship*, and
the recogniser writes down what it hears. Those are exactly the tokens a study
of pronunciation wants to keep, yet they are the ones a literal search throws
away.

Each target word is therefore expanded using the bundled pronunciation
dictionary: a candidate must share the consonant skeleton and differ in exactly
one vowel, and that vowel must lie within distance 1 in the height/backness
plane. So *pole* is kept as a candidate for *pool*/*pull*, while *peel* is
rejected. Tokens found this way carry a `VARIANT` flag, so the word each one
belongs to can be confirmed. The expansion is meant for pairs that differ in
their vowel; for pairs that differ in a consonant it can be switched off with
`spelling_variants: false`.

**The measurement engine is Praat, using Parselmouth.**

## Limitations

- **Overlapping speech.** Assignment assumes each talker is loudest in their own
  microphone. When the two levels are close the decision is fragile — hence the
  `ECHO?` flag.
- **One timeline, one clock rate.** A constant offset between the two files is
  measured on the shared room sound and corrected, but drift between two
  devices' sample clocks is not: over a long recording the timestamps of one
  file slide past the other's. Record both channels on one device, or
  re-export the tracks against one clock, before running.
- **Recogniser ceiling.** What the recogniser does not transcribe cannot be
  measured. Neighbour expansion reduces this but does not remove it.
- **Formant ceilings** are set by hand per speaker and affect F1/F2.
- **Vowel detection depends on the vowel being voiced.** A whispered vowel, or
  one buried in noise, has no voiced moment to start from; the token is then
  measured around its loudest non-fricative moment and marked `CHECK` rather
  than dropped.
- **Validation so far** covers L2 English (Japanese and Mandarin L1 speakers)
  over the /i–ɪ/, /u–ʊ/ and /ɑ–ʌ/ contrasts. Other contrasts and languages
  remain to be tested. Danish and Japanese are implemented but not yet
  validated against hand annotation.
- **Target words are chosen, not discovered automatically**: in the browser app
  they are typed into the **Minimal pairs** table, and on the command line
  listed under `pairs:` in the `.yaml` config.

## Versions

`v1.0.0` is the version used for the AVSP 2026 presentation, archived with its
own DOI. Later versions extend the pipeline beyond that study; use the release
that matches the work being cited.

`v1.3.0` is the version described and validated in a manuscript in
preparation. It transcribes the whole recording, without the speech filter,
and assigns each word to a speaker from the two transcripts and the
microphones' local levels. It finds the vowel from the word's loudest voiced
moment, and adds two recording setups (separate tracks, a single recording)
and the option to switch the spelling variants off.
