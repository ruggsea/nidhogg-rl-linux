"""Aligned return and timeout plots. No partial windows or interpolation between runs."""
import math
from itertools import accumulate

from runs import OPTIONS, EARLIER


def rolling(values, window, factor=1):
    sums = list(accumulate(values, initial=0))
    return [(b-a)*factor/window for a, b in zip(sums, sums[window:])]


def panel(rows, title, xmax, ymin, ymax, colors):
    labels = []
    paths = []
    for i, r in enumerate(rows):
        returns = rolling(r.returns, 50)
        timeouts = rolling([o == 'timeout' for o in r.outcomes], 100, 100)
        color = colors.get(r.version, 0)
        mark = ' dashed' if i % 2 else ''
        if returns:
            labels.append(f'<span class="series c{color}{mark}">{r.name} · {r.n} matches</span>')
        for series, width, top, height, low, high in ((returns,50,22,121,ymin,ymax),(timeouts,100,186,57,0,100)):
            if not series:
                continue
            points = [(43+363*match/xmax, top+height*(high-val)/(high-low))
                      for match, val in enumerate(series, width)]
            coords = ' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
            x, y = points[-1]
            paths.append(f'<g class="c{color}{mark}" data-window="{width}" data-series="{r.version}">'
                         f'<title>{r.name} · match {r.n}: {series[-1]:.2f}</title>'
                         f'<polyline points="{coords}"/><circle cx="{x:.2f}" cy="{y:.2f}" r="2.8"/></g>')
    grid = ''
    for y, value in [(22,ymax), (143,ymin), (186,100), (243,0)]:
        grid += f'<path d="M43 {y}H406"/><text x="36" y="{y+4}" text-anchor="end">{value:g}</text>'
    if ymin < 0 < ymax:
        y = 22+121*ymax/(ymax-ymin)
        grid += f'<path class="zero" d="M43 {y}H406"/><text x="36" y="{y+4}" text-anchor="end">0</text>'
    for n in [0, xmax//2, xmax]:
        x = 43+363*n/xmax
        grid += f'<path d="M{x} 22V143M{x} 186V243"/><text x="{x}" y="262" text-anchor="middle">{n}</text>'
    if not any(r.n >= 100 for r in rows):
        grid += '<text x="225" y="219" text-anchor="middle">Waiting for 100 matches</text>'
    if not any(r.n >= 50 for r in rows):
        grid += '<text x="225" y="89" text-anchor="middle">Waiting for 50 matches</text>'
    return f'''<figure><figcaption>{title}</figcaption>
      <svg viewBox="0 0 425 271" role="img" aria-label="{title}: mean return over 50 matches and timeouts in the last 100">
      <text x="43" y="13">Mean return · last 50</text><text x="43" y="175">Timeouts · last 100</text>
      {grid}{''.join(paths)}</svg><div class="axis">Matches played</div>
      <div class="labels">{''.join(labels)}</div></figure>'''


def group(panels):
    rows = [r for _, series in panels for r in series]
    if not rows:
        return ''
    points = [v for r in rows for v in rolling(r.returns,50)]
    if not points:
        counts = ' &middot; '.join(f'{r.name}: {r.n} matches' for r in rows)
        return f'<p>{counts}</p><p>Return starts at 50 matches. Timeouts start at 100.</p>'
    xmax = max(100, max(r.n for r in rows))
    lo = min(0, math.floor(min(points)*2)/2)
    hi = max(0, math.ceil(max(points)*2)/2)
    colors = {r.version:i%8 for i,r in enumerate(r for r in rows if r.n >= 50)}
    figures = ''.join(panel(series, title, xmax, lo, hi if hi > lo else lo+1, colors) for title,series in panels)
    return f'<div class="plots">{figures}</div>'


def plots(rows):
    baseline = [(name, [r for r in rows if r.baseline == key]) for key,name in OPTIONS.items()]
    old = [r for r in rows if not r.baseline]
    main = group(baseline) if any(s for _,s in baseline) else ''
    history = group([(EARLIER, old)]) if old else ''
    if main and history:
        history = f'<details><summary>{EARLIER}</summary>{history}</details>'
    missing = ', '.join(f'{r.label} (start {r.seed}, n={r.n})' for r in rows if r.n < 50)
    warning = f'<p class="hint">Fewer than 50 matches: {missing}.</p>' if missing and any(r.n>=50 for r in rows) else ''
    return f'''<section class="trends"><h2>Return per match</h2>{main}{history}{warning}
      <p class="hint">A higher return can come from more kills. Check whether fewer matches time out.</p></section>'''
