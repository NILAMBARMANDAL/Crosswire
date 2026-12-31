"""Read dated full articles from Guardian Open Platform. Cache locally only."""
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

SECTIONS = {'sports': ('sport', 'football'),
            'entertainment': ('music', 'film'),
            'current_affairs': ('business', 'technology', 'politics')}


def request_day(day, section, key):
    params = {'api-key': key, 'section': section, 'from-date': day, 'to-date': day,
              'show-fields': 'bodyText', 'page-size': 20, 'order-by': 'newest',
              'type': 'article'}
    try:
        with urlopen('https://content.guardianapis.com/search?' + urlencode(params),
                     timeout=35) as response:
            return json.load(response)['response']['results']
    except HTTPError as error:
        raise RuntimeError(f'Guardian HTTP {error.code} for {day}/{section}. '
                           'Check the key and quota, then retry.') from None
    except (URLError, TimeoutError):
        raise RuntimeError(f'Network failure for {day}/{section}. Retry with the same dates.') from None


def fetch(day):
    path = Path('cache') / (day + '.json')
    if path.exists():
        return json.loads(path.read_text(encoding='utf8'))
    key = os.getenv('GUARDIAN_API_KEY')
    if not key:
        raise SystemExit('Set GUARDIAN_API_KEY for full articles. Run python -m crosswire for replay.')
    articles = []
    seen = set()
    for topic, sections in SECTIONS.items():
        batch = []
        for section in sections:
            accepted = 0
            for r in request_day(day, section, key):
                body = r.get('fields', {}).get('bodyText', '')
                if (r['webPublicationDate'][:10] != day or len(body) <= 250
                        or r['webUrl'] in seen):
                    continue
                seen.add(r['webUrl'])
                batch.append(dict(title=r['webTitle'], url=r['webUrl'], body=body, topic=topic))
                accepted += 1
                if accepted == 5:
                    break
        if not batch:
            raise ValueError('No full articles on ' + day + ' for ' + topic)
        articles.extend(batch)
    if len(articles) < 8:
        raise ValueError('Fewer than eight full articles on ' + day)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(articles), encoding='utf8')
    return articles
