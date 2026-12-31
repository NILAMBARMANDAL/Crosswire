"""Offline play surface and printable one-page experiment note."""
import json
from pathlib import Path

ROOT = Path(__file__).parent


def publish(out, demo):
    def load(name):
        return json.loads((out/(name+'.json')).read_text(encoding='utf8'))
    results = load('comparison')
    log = load('improvement')
    puzzles = [load(f'final-{n}') for n in (1,2,3)]
    label = 'Development replay · short summaries' if demo else 'Full articles · Guardian Open Platform'
    payload = dict(puzzles=puzzles,log=log,results=results,label=label)
    for name in ['play','note']:
        template = (ROOT/(name+'.html')).read_text(encoding='utf8')
        html = template.replace('/*PAYLOAD*/',json.dumps(payload).replace('<',r'\u003c'))
        (out/(name+'.html')).write_text(html,encoding='utf8')
