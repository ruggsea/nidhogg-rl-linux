"""Aligned return and timeout plots. A point needs ten completed matches."""
import math
from itertools import accumulate

from runs import OPTIONS, EARLIER


def rolling(values, window, factor=1):
    sums = list(accumulate(values, initial=0))
    return [(sums[n]-sums[max(n-window,0)])*factor/min(window,n) for n in range(10,len(sums))]


def direct_labels(ends, top, height):
    labels = ''
    gap = min(32, height / max(1, len(ends)-1))
    prev = top - gap
    # Keep close finishes readable without changing any plotted position.
    for i, (y,x,label,css) in enumerate(sorted(ends)):
        last = top + height - gap * (len(ends)-1-i)
        at = min(last, max(prev + gap, y))
        labels += (f'<g class="{css}"><path d="M{x:.2f} {y:.2f} L428 {at:.2f} H436"/>'
                   f'<text x="442" y="{at+5:.2f}">{label}</text></g>')
        prev = at
    return labels


def panel(rows, title, xmax, ymin, ymax, selected):
    labels, lines, ends = [], [], [[], []]
    for i,r in enumerate(rows):
        returns = rolling(r.returns, 50)
        timeouts = rolling([o == 'timeout' for o in r.outcomes], 100, 100)
        if not returns:
            continue
        color = list(OPTIONS).index(r.baseline) if r.baseline else i%8
        css = f'c{color}' + (' dashed' if r.seed == 1 else '')
        if selected and str(r.version) != selected:
            css += ' muted'
        short = ('Death free' if r.baseline == 'base-death-free' else 'Cost 0.05') + f' · {r.seed}'
        if not r.baseline:
            short = f'Run v{r.version}'
        if r.baseline:
            labels.append(f'<span>{short} · n={r.n}</span>')
        else:
            labels.append(f'<span>{r.name} · n={r.n}</span>')
        for j,(series,width,top,height,low,high) in enumerate(((returns,50,24,242,ymin,ymax),(timeouts,100,309,108,0,100))):
            points = [(43+363*match/xmax, top+height*(high-val)/(high-low))
                      for match,val in enumerate(series,10)]
            coords = ' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
            x,y = points[-1]
            lines.append(f'<g class="{css}" data-window="{width}" data-series="{r.version}">'
                         f'<title>{r.name} · match {r.n}: {series[-1]:.2f}</title>'
                         f'<polyline points="{coords}"/><circle cx="{x:.2f}" cy="{y:.2f}" r="3"/></g>')
            if r.baseline or not j:
                ends[j].append((y,x,short,css))
    grid = ''
    for y, value in [(24,ymax), (266,ymin), (309,100), (417,0)]:
        grid += f'<path d="M43 {y}H406"/><text x="36" y="{y+4}" text-anchor="end">{value:g}</text>'
    if ymin < 0 < ymax:
        y = 24+242*ymax/(ymax-ymin)
        grid += f'<path class="zero" d="M43 {y}H406"/><text x="36" y="{y+4}" text-anchor="end">0</text>'
    for n in [0, xmax//2, xmax]:
        x = 43+363*n/xmax
        grid += f'<path d="M{x} 24V266M{x} 309V417"/><text x="{x}" y="438" text-anchor="middle">{n}</text>'
    names = direct_labels(ends[0],24,242) + direct_labels(ends[1],309,108)
    lines.sort(key=lambda s: ' muted' not in s)
    return f'''<figure><figcaption>{title}</figcaption>
      <svg viewBox="0 0 568 445" role="img" aria-label="{title}: mean return and timeouts per 100 matches">
      <text x="43" y="15">Mean return</text><text x="43" y="299">Timeouts per 100</text>
      {grid}{''.join(lines)}{names}</svg><div class="axis">Matches played</div>
      <div class="labels">{''.join(labels)}</div></figure>'''


def group(panels,selected):
    rows = [r for _,series in panels for r in series]
    if not rows:
        return ''
    points = [v for r in rows for v in rolling(r.returns,50)]
    if not points:
        return '<p>Waiting for ten matches.</p>'
    xmax = max(r.n for r in rows)
    lo = min(0, math.floor(min(points)*2)/2)
    hi = max(0, math.ceil(max(points)*2)/2)
    figures = ''.join(panel(series,title,xmax,lo,hi if hi>lo else lo+1,selected)
                      for title,series in panels if any(r.n>=10 for r in series))
    return f'<div class="plots">{figures}</div>'


def plots(rows, selected='', paired=False):
    baseline = [r for r in rows if r.baseline]
    panels = [(name, [r for r in rows if r.baseline == key]) for key,name in OPTIONS.items()]
    old = [r for r in rows if not r.baseline]
    main = group(panels if paired else [('Baseline',baseline)],selected)
    history = group([(EARLIER,old)],selected)
    if main and history:
        opened = ' open' if any(str(r.version)==selected for r in old) else ''
        history = f'<details{opened}><summary>{EARLIER}</summary>{history}</details>'
    costs = {r.reward[-1] for r in baseline if r.baseline == 'base-death-cost' and r.reward}
    free = {r.reward[-1] for r in baseline if r.baseline == 'base-death-free' and r.reward}
    note = ''
    if len(costs) == 1 and free == {0} and min(costs) < 0:
        note = f'<p class="hint"><b>For identical play, death free scores {-min(costs):g} more per death.</b></p>'
    return f'''<section class="trends"><h2>Return per match</h2>{main}{note}
      <p class="hint">Solid: start 0. Dashed: start 1. Lines begin at match 10. Each point uses up to 50 matches for return and 100 for timeouts.</p>{history}</section>'''
