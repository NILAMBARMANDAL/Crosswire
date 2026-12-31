# Crosswire

**One daily news crossword, three readers, five rounds of adaptation.**

Can an editor keep a sports fan, an entertainment fan and a current affairs reader within five or six correct answers each? Crosswire learns from guesses and quits. The editor changes which board it picks. The players stay fixed.

[Playable replay](examples/play.html) · [One-page analysis](examples/Crosswire-note.pdf) · [Round log](examples/improvement.json) · [Paired evaluation](examples/comparison.json)

Download the HTML and open it locally to play. No server, GPU, LLM or network is needed for the replay.

## Quick start

From the project root in PowerShell with Python 3.11 or 3.12, run

```powershell
python -m crosswire
python -m unittest discover -s tests -v
python check_puzzle.py out/demo/final-1.json out/demo/final-2.json out/demo/final-3.json
Start-Process .\out\demo\play.html
```

The first command runs all five updates and three evaluation dates. Select an entry to type, click a crossing to change direction and use **Agent results** for the trace. A seed derived from each news date fixes the board sample within a Python version. The included run used Python 3.12.

## What changed in the replay

| June 2025 | Sports | Entertainment | Current affairs | Headline slots |
|---|---:|---:|---:|---:|
| 1 | 8 | 6 | 6 | 6 |
| 2 | 6 | 7 | 7 | 6 |
| 3 | 6 | 6 | 6 | 5 |
| 4 | 6 | 6 | 6 | 5 |
| 5 | 6 | 6 | 6 | 5 |

On June 6–8, the initial policy reached the target in **5 of 9** plays and the frozen policy in **9 of 9**. Mean distance outside the band fell from 0.444 to 0. These are development fixtures inspected during implementation. The policy received no evaluation updates. Scores describe this deterministic reader on short summaries. They do not establish human difficulty or predict the live score.

## Full articles

Get a [Guardian Open Platform key](https://open-platform.theguardian.com/access/) suitable for your use. Review the provider terms before redistributing material. Enter the key in your local shell. Keep it out of code, screenshots and commits.

```powershell
$env:GUARDIAN_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Guardian key' -AsSecureString)).Password
$day = '2027-01-03'
python -m crosswire --submit $day
if ($LASTEXITCODE -ne 0) { throw 'Run failed' }
python check_puzzle.py "out/$day/final-1.json" "out/$day/final-2.json" "out/$day/final-3.json"
Start-Process "out/$day/note.html"
```

Use your actual IST submission date. A January 3 run trains on December 26–30 and evaluates December 31, January 1 and January 2. Future submission dates are rejected. News publication dates use the UTC date prefix returned by the publisher. For a rehearsal choose an earlier non-overlapping window, e.g. 2025-07-10. Do not tune on final dates.

Seven single-section requests per uncached day, 56 for a fresh run. Headlines are available to everyone. Only the reader assigned that section gets the full returned body text. Private day snapshots in cache/ allow repeat runs. A missing topic, insufficient articles or lack of a legal layout stops the run. The network adapter was tested with mocked responses. Verify access and coverage before relying on it. No invented fallback news.

Print note.html to A4 or export a PDF directly with the optional dependency

```powershell
python -m pip install reportlab
python export_note.py "out/$day"
```

## Design walkthrough

1. **News** — crosswire/news.py groups sport and football, music and film, and business, technology and politics. Replay data in data/replay.json pairs dated Guardian titles and URLs with original short summaries. The supplied fictional sample is only a format reference.
2. **Creator** — crosswire/creator.py masks one eligible token from a source passage. It rejects self-disclosing clues and checks that no other clue contains a complete answer token. This format favours verifiable clues over cryptic wordplay.
3. **Grid** — crosswire/grid.py indexes matching letters. Randomised bounded depth-first search adds perpendicular words, rejects touching runs and duplicate answers, centres the board and numbers shared starts once. A legal grid may still be missed by bounded search.
4. **Reader** — crosswire/player.py supplies solve() with only clue IDs, cell paths, clues, permitted text and a boolean referee. The solver ranks candidate tokens by neighbouring word alignment, overlap and correct crossings. It attempts each slot once. A blank counts as a miss. Three, four or six consecutive misses stop play. No state transfers to another puzzle. The reader is isolated by its function inputs, not a security sandbox.
5. **Learning** — for each persona and headline/detail × home/away pair, estimate success as (hits + 1) / (attempts + 2). Skips after quitting contribute nothing. The sum of predicted probabilities estimates solves. The loss is the sum of squared deviations from 5.5 plus the largest squared deviation. Secondary preferences favour names, diverse topics and distinct sources. The prediction ignores dependence between crossings and early stops. The observed score includes both.
6. **Evaluation** — crosswire/__main__.py freezes the training state. A neutral policy and learned policy rank identical candidate sets on each new day. Only the learned puzzles are the final outputs. Both are played once. The generator never selects boards by looking at their actual play results. The supplied checker runs before writing each puzzle.

## Audit a run

- round-1.json through round-5.json contain training boards and moves.
- improvement.json records scores, headline counts and the before/after probability for every updated feature. policy.json stores raw hit and attempt counts.
- final-1.json through final-3.json are the learned boards. baseline-final-* files are for comparison only.
- comparison.json reports scores and mean distance, defined as max(5 − score, score − 6, 0), averaged across nine plays.
- play.html, note.html and the optional PDF are local reports. The HTML contains solutions for checking guesses. The Python agent never reads the report.

## Limitations

Visible passages make exact copying much easier than ordinary recall. All readers share a language and matching strategy. A headline-only reader may miss an obvious detail. Clues may be ambiguous, and direct extraction can select less interesting words. Source metadata and mechanical checks do not guarantee editorial quality. A next experiment would compare human and machine error patterns on paraphrased clues.
