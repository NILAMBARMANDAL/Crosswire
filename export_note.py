"""Optional PDF export. Usage: python export_note.py out/demo"""
import json
import sys
from pathlib import Path
from statistics import mean
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas


def export(folder):
    def read(name):
        return json.loads((folder / (name + '.json')).read_text(encoding='utf8'))
    log, result, policy = map(read, ('improvement','comparison','policy'))
    baseline, final = (result['metrics'][k] for k in ('baseline','final'))
    c = Canvas(str(folder / 'Crosswire-note.pdf'), pagesize=A4)
    c.setTitle('Crosswire | Nilambar Mandal')
    ink, accent = '#162F32', '#006957'
    y = 793

    def line(text, font='Helvetica', size=12, gap=17, color=ink):
        nonlocal y
        c.setFillColor(color)
        c.setFont(font,size)
        for s in simpleSplit(text,font,size,505):
            c.drawString(45,y,s)
            y -= gap

    def heading(s):
        nonlocal y
        y -= 14
        line(s,'Helvetica-Bold',14,22,accent)

    c.setFont('Helvetica-Bold',10)
    c.setFillColor(accent)
    c.drawRightString(550,y,'NILAMBAR MANDAL')
    line('CROSSWIRE     /     ENGINEERING NOTE',
         'Helvetica-Bold',10,17,accent)
    c.line(45,y+6,550,y+6)
    y -= 23
    line('Can one puzzle suit three readers?', 'Times-Bold',29,23)
    mode = 'Development replay with short summaries' if folder.name=='demo' else 'Guardian full articles'
    line(f"{mode}   /   Training from {log[0]['day']} to {log[-1]['day']}",size=10)
    heading('01    Building a puzzle with a source for every answer')
    line('The creator removes a word from a headline or sentence. This keeps the clue traceable and avoids invented facts, at the cost of less wordplay. Backtracking adds one crossing at a time and rejects illegal neighbours. Sampling up to 100 boards per date keeps the search bounded.')
    heading('02    Learning from attempts')
    line('For each reader, I track four combinations of headline or detail and familiar or unfamiliar topic. Each starts with a Beta(1,1) prior. Hits and misses update the counts. A clue left unseen after quitting contributes nothing. Boards are ranked by squared distance from 5.5 expected solves per fan, counting the worst error twice. A single group average could hide an 8 and a 3. The score also rewards names, topic coverage and source variety.')
    def rate(suffix):
        rates = [(h+1)/(n+2) for k,(h,n) in policy.items() if k.endswith(suffix)]
        return f'{mean(rates):.0%}' if rates else 'unobserved'
    y -= 5
    line('Outside their specialty, readers ended with mean estimated solve rates of '+rate('headline/away')+
         ' for headlines and '+rate('detail/away')+' for details. The five boards used '+
         ', '.join(str(r['headlines']) for r in log)+' headline slots respectively.')
    heading('03    Testing against the starting policy')
    line('I froze the estimates after round five. On each remaining date both policies rank the same board sample. The baseline uses neutral estimates. Scores are in sports, entertainment and current affairs order. Distance is zero for 5 or 6 solves and counts words outside that interval.')
    y -= 4
    for i in range(4):
        if i==0:
            values = ['News date','Baseline','Learned','In range (of 3)']
        else:
            a,z = result['days'][2*i-2:2*i]
            values = [a['day'],*[' / '.join(map(str,r['scores'].values())) for r in (a,z)],
                      f"{a['in_band']} to {z['in_band']}"]
        c.setFillColor(accent if i==0 else '#EFF5F1')
        c.rect(45,y-5,505,18,fill=1,stroke=0)
        c.setFillColor('white' if i==0 else ink)
        c.setFont('Helvetica-Bold' if not i else 'Helvetica',10)
        for x,v in zip([54,179,300,414],values):
            c.drawString(x,y,v)
        y -= 19
    y -= 4
    change = final['mean_distance']-baseline['mean_distance']
    verdict = 'improved' if change<0 else 'worsened' if change>0 else 'held steady'
    line(f"Mean distance {verdict} ({baseline['mean_distance']} to {final['mean_distance']}). In-range plays changed from {baseline['in_band']}/9 to {final['in_band']}/9.",'Helvetica-Bold',11)
    heading('04    What this experiment cannot show')
    line('The fixed reader aligns nearby words with permitted articles, tries confident guesses first and keeps confirmed letters. It gets instant feedback, tries each slot only once and has no outside knowledge. Exact phrase matching favours copying. Quitting can bias the estimates. Three dates are too few to establish generalisation. I would next compare against human solvers using paraphrased clues.')
    if y<32:
        raise ValueError('Note overflow')
    c.save()


if __name__=='__main__':
    export(Path(sys.argv[1]))
