import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from check_puzzle import check
from .creator import create, update
from .news import fetch
from .report import publish
from .player import play


def save(path, obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')


def distance(n):
    return max(5-n,n-6,0)


def run(days, loader, out):
    if len(days)!=8 or len(set(days))!=8:
        raise ValueError('Need five training and three distinct unseen dates')
    out.mkdir(parents=True,exist_ok=True)
    state, log, evaluation = {}, [], []
    for i,day in enumerate(days):
        articles = loader(day)
        train = i<5
        name = f'round-{i+1}' if train else f'final-{i-4}'
        for mode in (['train'] if train else ['baseline','final']):
            grid, words = create(articles,day,{} if mode=='baseline' else state)
            plays = play(words,articles)
            puzzle = dict(puzzle_id=name,news_date=day,grid=grid,plays=plays,
                          words=[{k:v for k,v in w.items() if k!='tier'} for w in words])
            errors = check(puzzle)
            if errors:
                raise ValueError(errors)
            prefix = 'baseline-' if mode=='baseline' else ''
            save(out/(prefix+name+'.json'),puzzle)
            scores = {p['persona']:p['words_solved'] for p in plays}
            row = dict(day=day,mode=mode,scores=scores,
                       headlines=sum(w['tier']=='headline' for w in words),
                       in_band=sum(5<=s<=6 for s in scores.values()),
                       loss=sum(map(distance,scores.values())))
            print(day, mode, *scores.values(), 'headlines',row['headlines'])
            if train:
                row['round'] = i+1
                row['rate_before_after'] = update(state,words,plays)
                log.append(row)
                save(out/'improvement.json',log)
                save(out/'policy.json',state)
            else:
                evaluation.append(row)
    metrics = {}
    for mode in ('baseline','final'):
        rows = [r for r in evaluation if r['mode']==mode]
        metrics[mode] = dict(in_band=sum(r['in_band'] for r in rows),
                             mean_distance=round(mean(r['loss'] for r in rows)/3,3))
    save(out/'comparison.json',dict(metrics=metrics,days=evaluation))
    print(metrics)
    publish(out, out.name=="demo")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--submit',type=date.fromisoformat,help='Use live articles for a submission date in IST')
    args = parser.parse_args()
    if args.submit:
        today = datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
        if args.submit>today:
            parser.error('Run on submission day when yesterday is complete')
        days = [(args.submit-timedelta(days=n)).isoformat() for n in range(8,0,-1)]
        run(days,fetch,Path('out')/str(args.submit))
    else:
        fixture = json.loads(Path('data/replay.json').read_text(encoding='utf8'))
        run(sorted(fixture),fixture.__getitem__,Path('out/demo'))


if __name__=='__main__':
    main()
