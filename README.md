# Crosswire · The Daily Eight

**Can a crossword creator learn when to stop making a puzzle easier?**

Eight clues fit one connected 9 × 9 grid. Three simulated readers try the same puzzle. The creator aims for five or six correct answers **per reader**. Eight correct can be as far from the target as three.

## Run a rehearsal

Use Python 3.11 and uv from the repository root. The first run needs internet access to India's Press Information Bureau (PIB). No API key is required.

```powershell
uv sync --locked
uv run python -m pytest
uv run python -m crosswire.edition --rehearse
Start-Process .\out\rehearsal\play.html
```

If uv is installed under another Python on Windows, run `py -3.14 -m uv sync --locked --python 3.11` and use `.\.venv\Scripts\python.exe` in place of `uv run python`.

1. **Play** a puzzle. Select a clue, type into the grid and check your answers. Switching dates keeps progress until you reload.
2. **Learning lab** shows how each training round changed the creator's estimates. Compare the three selection rules on the same news days.
3. **Player replay** shows where each reader succeeded, guessed incorrectly or stopped. Expand the answers to inspect the original sources.

The dashboard runs offline after generation. It contains the answers. The simulator receives only the permitted passages, clues, lengths, coordinates and correctness feedback.

## What changes after a game?

The creator distinguishes headline and body clues, each inside or outside a reader's specialty. Each of these twelve groups starts with a Beta(1, 1) prior. One correct guess in a new group raises its predicted success rate from 1/2 to 2/3. A subsequent miss brings it to 2/4. A clue never attempted leaves the estimate unchanged.

For every proposed board, the creator propagates probabilities over **correct answers and consecutive misses**. A correct answer clears the streak. A reader who quits stays stopped. Two boards with similar expected scores can have different chances of landing in range.

| Reader | Reads in full | Stops after consecutive misses |
| --- | --- | ---: |
| Sports | Sports | 3 |
| Entertainment | Entertainment | 4 |
| Current affairs | Current affairs | 6 |

Everyone reads every headline. The fixed solver ranks possible fills by phrase alignment and confirmed crossing letters. Only the referee checks the answer. The forecast approximates the order of guesses by descending probability and treats outcomes as independent. Real crossings can invalidate both assumptions.

## A controlled comparison

Each day uses one date-seeded sample of up to 100 connected layouts. The editor rejects repeated passages and visible answer words. All three policies choose before any simulated play.

| Policy | What determines the board |
| --- | --- |
| Neutral | Source and topic diversity, proper names and clue length |
| Fixed five | Closest to five headline clues, then editorial quality |
| Learned | Predicted distance outside 5–6, probability of missing the band and a small penalty for drifting from 5.5. The worst reader gets extra weight, plus a shared editorial penalty. |

Five dates (20–24 November 2026) train the creator. The policy is frozen and fingerprinted before evaluation. The rehearsal reuses 25 November, 26 November and 31 December for development.

| Development run | In range | Mean words outside target | Quits |
| --- | ---: | ---: | ---: |
| Neutral | 3/9 | 0.889 | 1 |
| Fixed five | 6/9 | 0.333 | 2 |
| Learned | 7/9 | 0.222 | 2 |

One additional in-range play over the fixed rule is modest evidence. The learned policy also had more quits than neutral. Three readers share each board, so these nine observations come from just three news days. Film festival coverage is heavy and sports coverage sparse. Matching a missing word from an exact excerpt is easier for this solver than understanding a paraphrase. Human difficulty remains unmeasured.

## Produce a dated edition

For a 2 January 2027 submission, run this on 2 January in India. The evaluation dates are 27 November, 29 December and the calendar day before submission. Keep the final dates out of tuning.

```powershell
uv run python -m crosswire.edition --submit 2027-01-02
Start-Process .\out\edition-2027-01-02\play.html
```

The command runs the supplied checker on all three final puzzles. After successful validation and PDF creation, the **send** subfolder contains three puzzle JSON files, improvement.json and Crosswire-note.pdf. Nothing is emailed automatically.

| Inspect | Evidence |
| --- | --- |
| news_summary.json | Publication dates, URLs, article counts and topics |
| improvement.json | Attempts, skipped slots, before/after estimates and board choices by round |
| policy.json | Successful and total attempts after training |
| comparison.json | Board IDs, forecasts, settings, per-reader scores, quits and policy/input fingerprints |
| neutral-final-*.json and fixed-final-*.json | Baseline puzzles with full traces |

Each output directory keeps a local inputs snapshot per article cap. Repeating the same command checks the fingerprint and uses that snapshot offline. Keep out/, cache/ and credentials private. A fresh collection can differ as archives change. If coverage is insufficient the run fails rather than borrowing another day's stories.

## Code map

- [News provider](crosswire/services/pib_provider.py) and [cleaner](crosswire/services/news_cleaner.py) collect dated English releases.
- [Editor](crosswire/editor.py) scores candidate boards from the [grid search](crosswire/grid.py).
- [Fixed player](crosswire/player.py) attempts the puzzle. [Experiment](crosswire/experiment.py) controls the training boundary and runs the checker.
- [Publication](crosswire/publication.py) builds the interactive edition and one-page note.

The earlier `python -m crosswire` command and examples/ are a separate historical replay. Use `crosswire.edition` for PIB results and the matching note.
