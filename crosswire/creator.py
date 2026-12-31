"""Learn per-persona response rates from attempted slots, never unplayed ones."""
import re
from .grid import layouts, render
from .player import LIMITS

STOP = set("""the and but for its into from with this that their they will more after over his her she
has have had out are was were when how why who what may can would could should about before
back off says said new first other under two after against amid through than our all him
been now wants which there some still being take last year one years time not also did these 
them only his put you just next very down their then any set does some another more make
where both because get too never like such how much day while win had told warned bad sharply says come here keep will went gave want made good five even like best most those including taken thing things make way less join see major open reach seen honest much during down behind despite said knew many another could deal reported through explain still able""".upper().split())


def candidates(articles, date):
    pool = []
    for a in articles:
        source = dict(title=a['title'],url=a['url'],published_date=date)
        for tier,text in [('headline',a['title']),('detail',a['body'])]:
            added = 0
            for line in re.split(r'(?<=[.!?])\s+|\n',text):
                line = line.strip()
                if not 24 <= len(line) <= 119 or len(line.split()) < 5 or '_' in line:
                    continue
                if re.search(r'https?://|Photograph:|Sign up|Related:',line):
                    continue
                for m in re.finditer(r"(?<![\w’'-])[A-Za-z]{3,9}(?![\w-]|[’'](?:t|ve|re|ll|m|d)\b)",line):
                    answer = m[0].upper()
                    if m[0].islower() and (len(answer)<4 or answer.endswith(('LY','ED','ING'))):
                        continue
                    if answer in STOP or (tier=='detail' and answer in a['title'].upper()):
                        continue
                    clue = line[:m.start()]+'___'+line[m.end():]
                    if answer in re.sub('[^A-Z]', '', clue.upper()):
                        continue
                    pool.append(dict(answer=answer,clue=clue,topic=a['topic'],source=source,tier=tier, proper=m[0][0].isupper()))
                    added += 1
                if added >= 9:
                    break
    return pool


def feature(persona, item):
    return persona+'/'+item['tier']+('/home' if persona==item['topic']+'_fan' else '/away')


def probability(state, key):
    hits,total = state.get(key,(0,0))
    return (hits+1)/(total+2)


def update(state, words, plays):
    by_id = {w['id']:w for w in words}
    changes = {}
    for p in plays:
        for move in p['attempts']:
            w = by_id[move['word']]
            key = feature(p['persona'],w)
            changes.setdefault(key, [round(probability(state,key),3)])
            pair = state.setdefault(key,[0,0])
            pair[0] += int(move['guess']==w['answer'])
            pair[1] += 1
    return {k:[v[0],round(probability(state,k),3)] for k,v in changes.items()}


def create(articles, date, state):
    pool = candidates(articles,date)
    if len({i['answer'] for i in pool}) < 8:
        raise ValueError('Too few distinct candidates for '+date)
    def cost(layout):
        items = [pool[k] for *_,k in layout]
        errors = [abs(sum(probability(state,feature(p,w)) for w in items)-5.5) for p in LIMITS]
        variety = len({w['source']['url'] for w in items})
        topics = len({w['topic'] for w in items})
        repeated = len({w['clue'].replace('___',w['answer']).upper() for w in items})
        return (sum(e**2 for e in errors)+max(errors)**2 - .18*sum(w["proper"] for w in items) + .22*(8-variety)
                + .5*(3-topics)+ 4*(8-repeated) - .015*sum(len(w['answer']) for w in items))
    # Exclude clues that give away another answer in plain text.
    def valid(layout):
        items = [pool[k] for *_,k in layout]
        visible = set(re.findall('[A-Z]+',' '.join(w['clue'] for w in items).upper()))
        return all(w['answer'] not in visible for w in items)
    best = min((l for l in layouts(pool,date,100) if valid(l)),key=cost,default=None)
    if not best:
        raise ValueError('No eligible grid for '+date+'; supply more articles')
    grid, words = render(pool,best)
    for w in words:
        del w['proper']
    return grid, words
