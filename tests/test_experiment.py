import json
from datetime import date
from types import SimpleNamespace

import pytest

from crosswire import edition
from crosswire.editor import chance, forecast, pool_for
from crosswire.experiment import digest, evaluate, score, train
from crosswire.utils.exceptions import NewsValidationError


def test_quit_absorbs_all_later_wins():
    assert forecast((0, 0, 0, 1, 1, 1, 1, 1), 3) == (0, 0, 5)
    assert forecast((0, 0, 0, 1, 1, 1, 1, 1), 4) == (5, 1, 0)


def test_success_resets_streak():
    assert forecast((0, 0, 1, 0, 0, 1, 1, 1), 3) == (4, 0, 1)


def test_probability_mass():
    expected, band, distance = forecast((0.5,) * 8, 9)
    assert expected == 4
    assert band == (56 + 28) / 256
    assert distance > 0


def test_update_excludes_unseen_and_uses_configured_prior():
    state = {}
    prior = SimpleNamespace(alpha=2, beta=3)
    words = [
        dict(id=1, topic="sports", tier="detail", answer="GOAL"),
        dict(id=2, topic="other", tier="headline", answer="REEL"),
    ]
    plays = [dict(persona="sports_fan", attempts=[dict(word=1, guess="GOAL")])]
    key = "sports_fan/detail/home"
    assert chance(state, key, prior) == 0.4
    changes = train(state, words, plays, prior)
    assert changes["rate_before_after"] == {key: [0.4, 0.5]}
    assert state == {key: [1, 1]}


def test_bad_dates(tmp_path):
    with pytest.raises(ValueError):
        evaluate({}, None, tmp_path)
    with pytest.raises(NewsValidationError):
        pool_for([{"published_date": "2026-11-21"}], "2026-11-20")


def test_headline_grounding():
    title = "Delhi athletes secure medals at London championships"
    article = dict(
        title=title,
        body="Read more at www.example.com for further news.",
        topic="sports",
        url="https://example.com",
        published_date="2026-11-20",
    )
    pool = pool_for([article], article["published_date"])
    assert pool
    for w in pool:
        assert w["tier"] == "headline"
        assert w["clue"].replace("___", w["answer"]).upper() == title.upper()


def test_distance_penalises_too_easy():
    r = score([dict(persona=str(i), words_solved=i, gave_up=False) for i in [4, 6, 8]])
    assert (r["distance"], r["in_band"]) == (3, 1)


def test_snapshot_replay_and_tamper_detection(tmp_path):
    day = date(2026, 11, 20)
    dataset = {day.isoformat(): [{"title": "Original"}]}
    path = tmp_path / "inputs-12.json"
    original = digest(dataset)
    path.write_text(json.dumps(dict(dataset=dataset, sha256=original)))
    assert edition.collect_news([day], tmp_path) == dataset
    path.write_text(path.read_text().replace("Original", "Edited"))
    with pytest.raises(NewsValidationError):
        edition.collect_news([day], tmp_path)
