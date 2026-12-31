import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check_puzzle import check
from crosswire.__main__ import run, distance
from crosswire.creator import candidates, update, probability
from crosswire.player import solve, read
from crosswire.news import fetch

DATA = json.loads(Path('data/replay.json').read_text(encoding='utf8'))


class EngineTests(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run(sorted(DATA), DATA.__getitem__, out)
            def load(name):
                return json.loads((out/name).read_text(encoding='utf8'))
            self.assertEqual(len(load('improvement.json')), 5)
            self.assertEqual(len(load('comparison.json')['days']), 6)
            state = {}
            for f in sorted(out.glob('*.json')):
                puzzle = load(f.name)
                if 'grid' not in puzzle:
                    continue
                self.assertEqual(check(puzzle), [])
                for w in puzzle['words']:
                    article = next(a for a in DATA[puzzle['news_date']] if a['url']==w['source']['url'])
                    original = w['clue'].replace('___', w['answer']).upper()
                    self.assertIn(original, article['title'].upper()+' '+article['body'].upper())
                    w['tier'] = 'headline' if original in article['title'].upper() else 'detail'
                if f.name.startswith('round'):
                    update(state,puzzle['words'],puzzle['plays'])
            self.assertEqual(state,load('policy.json'))

    def test_refuse_overlap(self):
        with self.assertRaises(ValueError):
            run(['2025-06-01']*8, None, None)

    def test_reader_boundary(self):
        docs = [dict(topic='sports', title='Final today', body='Hidden wicket')]
        self.assertIn(['HIDDEN','WICKET'],read(docs,'sports_fan'))
        self.assertEqual(read(docs,'entertainment_fan'),[['FINAL','TODAY']])

    def test_stop_exactly(self):
        for limit in [3,4,6]:
            result = solve([(i,'Who plays ___',range(3)) for i in range(8)],[],limit,None)
            self.assertEqual(len(result['attempts']),limit)
            self.assertTrue(result['gave_up'])

    def test_crossing_eliminates_wrong_fill(self):
        slots = [('a','___ ran very fast today',[1,2,3]),('b','___ ate food',[1,4,5])]
        passages = [['CAT','RAN','VERY','FAST','TODAY'],['DOG','ATE','FOOD'],['COW','ATE','FOOD']]
        result = solve(slots, passages,3,lambda k,g:g in ('CAT','COW'))
        self.assertEqual(result['words_solved'],2)

    def test_unattempted_excluded(self):
        state = {}
        words = [dict(id='1D',answer='FOX',tier='headline',topic='sports'),
                 dict(id='2D',answer='CAT',tier='detail',topic='sports')]
        update(state,words,[dict(persona='sports_fan',attempts=[dict(word='1D',guess='')])])
        self.assertEqual(state,{'sports_fan/headline/home':[0,1]})
        self.assertEqual(probability(state,'sports_fan/detail/home'),.5)

    def test_contractions(self):
        a = dict(url='https://example.org',title='Why the news doesn’t surprise London readers',
                 body='',topic='sports')
        self.assertNotIn('DOESN',[w['answer'] for w in candidates([a],'2025-06-01')])

    def test_target(self):
        self.assertEqual(list(map(distance,range(9))),[5,4,3,2,1,0,0,1,2])

    def test_fetch_filters_and_caches(self):
        def response(day, section, key):
            return [dict(webUrl=f'https://example.org/{section}/{n}',webTitle='Headline',
                         fields={'bodyText':'Long article. '*30},webPublicationDate=day if n else '1999-01-01')
                    for n in range(3)]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,GUARDIAN_API_KEY='test'), \
                patch('crosswire.news.Path',return_value=Path(tmp)), \
                patch('crosswire.news.request_day',side_effect=response) as api:
            self.assertEqual(len(fetch('2025-06-01')),14)
            fetch('2025-06-01')
            self.assertEqual(api.call_count,7)
