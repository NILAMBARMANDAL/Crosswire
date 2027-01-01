"""Editorial filters and risk-aware selection. No access to the solver or its guesses."""

import re
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

from .creator import STOP, feature
from .grid import layouts, render
from .player import LIMITS
from .utils.exceptions import GridGenerationError, NewsValidationError

# Common institutional boilerplate and words with many interchangeable fills.
SKIP = STOP | set(
    """THESE THOSE WILL VERY WELL UNDER HERE SUCH OVER DOWN ALSO THIS THEIR THEM THERE
ABOUT INTO ONLY UNION SHRI SMT HAS WAS ONE ARE EVE THROUGH WITH AFTER FROM OUT WHICH YOUR WHAT
THAT THEY WHICH MOST WORLD BEING BETTER SOME MANY HIM HER OUR EVERY THOSE HAVE YEAR YEARS NEW
MAKES MAKE DAY SAYS GOVERNMENT MINISTER PRIME MINISTRY OTHER FIRST TAKES TOOK MORE PEOPLE
SHARED EVENT TODAY NEXT HELD INDIA INDIAN ITS FORMER SAID SAW THEIR BRINGS WILL HONOURABLE
INDIAS BEEN SPECIAL IMPORTANT MAJOR STRONG KEY NATIONAL LAST SIR PIB SURE HIS ALL MADE ROLE AWAY ACROSS KNOWN VIEWS FOLLOWS ORGANISES""".split()
)
TOKEN = re.compile(r"(?<![\w'’-])[A-Za-z]{3,9}(?![\w-]|['’](?:t|ve|re|ll|m|d)\b)")
NOISE = re.compile(
    r"https?:|www\.|@|#|_|\*|\b(?:click here|read more|posted on|release id|follow us|photo credit|condoles|loss of lives|deaths?|passed away|expresses grief)\b"
    r"|^(?:he|she|they|this|these|their|it|his|its|her|we|our|and|also|the event|the meeting|in his)\b"
    r"|^\w+,\s+(?:had|has|said|was)|\b(?:shri|smt|mr|dr|mrs|ms|prof|no|rs|[A-Z])\.$",
    re.I,
)


def pool_for(articles, day):
    """Retain a bounded, auditable set of single-answer excerpts per passage type."""
    pool = []
    for article in articles:
        if article["published_date"] != day:
            raise NewsValidationError(f"Source date mismatch on {day}")
        source = {k: article[k] for k in ("title", "url", "published_date")}
        for tier, text in (("headline", article["title"]), ("detail", article["body"])):
            entries = {}
            for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
                line = sentence.strip()
                if not 24 <= len(line) <= 148 or not 5 <= len(line.split()) <= 25:
                    continue
                if (
                    line.count("“") != line.count("”")
                    or NOISE.search(line)
                    or not line[0].isupper()
                    or line.count(",") > 3
                ):
                    continue
                if tier == "detail" and (len(line.split()) < 7 or line[-1] not in ".!?"):
                    continue
                if line.isupper():
                    line = line.title().replace("’S ", "’s ").replace("'S ", "'s ")
                for match in TOKEN.finditer(line):
                    raw = match[0]
                    word = raw.upper()
                    if word in SKIP or (tier == "detail" and word in source["title"].upper()):
                        continue
                    proper = raw[0].isupper() and (match.start() > 0 or raw.isupper())
                    if len(word) == 3 and not proper:
                        continue
                    if not proper and word.endswith(("ED", "LY", "ING")):
                        continue
                    clue = line[: match.start()] + "___" + line[match.end() :]
                    if word in re.sub("[^A-Z]", "", clue.upper()):
                        continue
                    entries.setdefault(
                        word,
                        dict(
                            answer=word,
                            clue=clue,
                            source=source,
                            topic=article["topic"],
                            tier=tier,
                            proper=proper,
                        ),
                    )
                if len(entries) >= 14:
                    break
            pool.extend(
                sorted(entries.values(), key=lambda w: (not w["proper"], len(w["clue"])))[:14]
            )
    return pool


def chance(state, key, prior):
    hits, attempts = state.get(key, (0, 0))
    return (hits + prior.alpha) / (attempts + prior.alpha + prior.beta)


@lru_cache(maxsize=4096)
def forecast(rates, limit):
    """Propagate probability mass through (solves, consecutive misses), absorbing quits."""
    states = {(0, 0): 1.0}
    for p in rates:
        nxt = defaultdict(float)
        for (score, streak), mass in states.items():
            if streak == limit:
                nxt[score, streak] += mass
            else:
                nxt[score + 1, 0] += mass * p
                nxt[score, streak + 1] += mass * (1 - p)
        states = nxt
    band = sum(v for (n, _), v in states.items() if 5 <= n <= 6)
    expected = sum(v * n for (n, _), v in states.items())
    loss = sum(v * max(5 - n, n - 6, 0) for (n, _), v in states.items())
    return expected, band, loss


@dataclass
class Board:
    layout: list
    headlines: int
    quality: float
    risk: float
    predictions: dict


def rank(layout, pool, state, params):
    words = [pool[k] for *_, k in layout]
    seen = set(re.findall("[A-Z]+", " ".join(w["clue"] for w in words).upper()))
    if any(w["answer"] in seen for w in words):
        return None
    if len({w["clue"].replace("___", w["answer"]).upper() for w in words}) != 8:
        return None
    weights = params.learning.scoring
    distinct = len({w["source"]["url"] for w in words})
    topics = len({w["topic"] for w in words})
    quality = (
        weights.source_diversity_weight * (8 - distinct)
        + weights.topic_diversity_weight * (4 - topics)
        - weights.proper_noun_weight * sum(w["proper"] for w in words)
        + sum(max(0, len(w["clue"]) - 90) for w in words) / 300
    )
    predictions = {}
    risks = []
    for persona, limit in LIMITS.items():
        rates = [chance(state, feature(persona, w), params.learning.bayesian) for w in words]
        # Predict confident-first ordering without probing the actual player.
        expected, band, loss = forecast(tuple(sorted(rates, reverse=True)), limit)
        risks.append(loss + (1 - band) + 0.15 * abs(expected - params.learning.target_mean))
        predictions[persona] = {"solves": round(expected, 3), "band": round(band, 3)}
    risk = sum(risks) + weights.worst_persona_weight * max(risks)
    return Board(layout, sum(w["tier"] == "headline" for w in words), quality, risk, predictions)


def select(articles, day, state, params):
    pool = pool_for(articles, day)
    if len({w["answer"] for w in pool}) < 8:
        raise GridGenerationError(f"Insufficient eligible words on {day}")
    boards = []
    for layout in layouts(pool, day, params.crossword.candidate_grids):
        board = rank(layout, pool, state, params)
        if board:
            boards.append(board)
    if not boards:
        raise GridGenerationError(f"No valid grid for {day}. Check article coverage.")
    # All selectors use identical feasible boards. At cold start, risk is constant.
    picks = {
        "neutral": min(boards, key=lambda b: b.quality),
        "fixed": min(boards, key=lambda b: (abs(b.headlines - 5), b.quality)),
        "learned": min(boards, key=lambda b: b.risk + 0.30 * b.quality),
    }
    audit = {"eligible": len(boards), "candidates": len(pool), "choices": {}}
    games = {}
    for name, b in picks.items():
        grid, words = render(pool, b.layout)
        games[name] = (grid, words)
        audit["choices"][name] = dict(
            headlines=b.headlines,
            forecast=b.predictions,
            risk=round(b.risk, 4),
            editorial_cost=round(b.quality, 4),
            board_id=boards.index(b) + 1,
        )
    return games, audit
