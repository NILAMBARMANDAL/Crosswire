"""Fixed extractive reader. The referee alone has the answer key."""
import re
from collections import Counter
from .grid import cells

LIMITS = {'sports_fan':3, 'entertainment_fan':4, 'current_affairs_fan':6}


def tokens(text):
    return re.findall(r"[A-Z]+|___", text.upper())


def read(articles, persona):
    passages = []
    for a in articles:
        passages.append(tokens(a['title']))
        if a['topic']+'_fan' == persona:
            passages.extend(tokens(t) for t in re.split(r'(?<=[.!?])\s+|\n', a['body']) if t)
    return passages


def proposals(clue, length, passages):
    """Rank spans using local phrase alignment and contextual token overlap."""
    q = tokens(clue)
    gap = q.index('___')
    context = set(q)-{'___'}
    votes = Counter()
    for line in passages:
        overlap = len(context.intersection(line))
        if overlap < 2:
            continue
        for j, word in enumerate(line):
            if len(word) != length or word in context:
                continue
            matches = sum(1/abs(i-gap) for i,t in enumerate(q) if i != gap
                          and 0 <= j+i-gap < len(line) and line[j+i-gap] == t)
            if matches:
                votes[word] = max(votes[word], matches + overlap/len(context))
    return votes


def solve(slots, passages, limit, referee):
    remaining = {key:(path, proposals(clue,len(path),passages)) for key,clue,path in slots}
    ink, moves, streak, solved = {}, [], 0, 0
    while remaining and streak < limit:
        options = []
        for key,(path,votes) in remaining.items():
            for word,score in votes.items():
                if all(ink.get(p,ch)==ch for p,ch in zip(path,word)):
                    options.append((score+sum(p in ink for p in path), key, word))
        _, key, guess = max(options, default=(0,next(iter(remaining)),''))
        path,_ = remaining.pop(key)
        moves.append(dict(word=key, guess=guess))
        if guess and referee(key,guess):
            ink.update(zip(path,guess))
            solved += 1
            streak = 0
        else:
            streak += 1
    return dict(attempts=moves, gave_up=streak>=limit, words_solved=solved)


def play(words, articles):
    answers = {w['id']:w['answer'] for w in words}
    slots = [(w['id'],w['clue'],cells(w['row'],w['col'],int(w['direction']=='down'),
                                     len(w['answer']))) for w in words]
    return [dict(persona=p, **solve(slots, read(articles,p), n,
                                    lambda key,g: answers[key]==g)) for p,n in LIMITS.items()]
