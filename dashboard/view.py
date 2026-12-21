"""Only numbers and enumerated outcomes cross from the results into HTML."""


def pct(num, den):
    return f'{100*num/den:.1f}%' if den else '&mdash;'


def count(r):
    return f"{r.n} match{'es' if r.n != 1 else ''} &middot; {r.starts} random start"


def lead(rows):
    r = rows[0]
    title = 'Most matches time out.' if r.timeouts * 2 > r.n else 'How often does the agent win?'
    note = 'These are separate training runs, not a test against a fixed opponent.'
    if len(rows) > 1:
        prev = rows[1]
        if r.rooms * prev.n > prev.rooms * r.n and r.wins * prev.n <= prev.wins * r.n:
            note = f'The agent crossed more rooms per match than in v{prev.version}, but its win rate didn’t rise.'
    strip = ''.join(f'<i class="{o}" title="{o}"></i>' for o in r.outcomes)
    return f'''<div class="intro"><h1>{title}</h1><p>{note}</p>
      <div class="meta"><b>S3 &nbsp;/&nbsp; v{r.version}</b> {count(r)}</div>
      <div class="strip" aria-hidden="true">{strip}</div>
      <div class="legend"><span class="win">{r.wins} win{'s' if r.wins != 1 else ''}</span>
      <span class="loss">{r.losses} loss{'es' if r.losses != 1 else ''}</span><span class="timeout">{r.timeouts} timeout{'s' if r.timeouts != 1 else ''}</span></div></div>'''


def history(rows):
    scale = max(r.rooms/r.n for r in rows) or 1
    body = details = ''
    for r in rows:
        rates = ''.join(f'<td>{100*n/r.n:.1f}</td>' for n in (r.wins, r.losses, r.timeouts))
        room = r.rooms/r.n
        go_columns = ''.join(
            f'<td>{pct(value, r.go)}<progress aria-hidden="true" value="{value}" max="{r.go}"></progress></td>'
            if r.go else '<td>&mdash;</td>' for value in (r.moves, r.keys))
        body += f'''<tr><th scope="row">v{r.version}</th><td>{r.n}</td><td>{r.starts}</td>{rates}
          <td>{room:.2f}<progress aria-hidden="true" value="{room}" max="{scale}"></progress></td>
          {go_columns}</tr>'''
        details += f'''<li><b>v{r.version}</b> &middot; {r.date} &middot; {count(r)} &middot; {r.aborted} aborted<br>
          {r.wins} won, {r.losses} lost, {r.timeouts} timed out. {r.rooms} crossings.<br>
          Moved forward on {r.moves:,} of {r.go:,} GO steps. Chose a forward action on {r.keys:,} ({pct(r.keys, r.go)}).</li>'''
    return f'''<section class="history"><h2>Training runs</h2>
      <div class="table-scroll" role="region" aria-label="Training results" tabindex="0">
      <table aria-label="S3 training runs, newest first"><thead>
      <tr><th colspan="3" scope="colgroup">Sample</th><th colspan="3" scope="colgroup">Per 100 matches</th>
      <th rowspan="2" scope="col">Rooms<br>/match</th><th colspan="2" scope="colgroup">With GO</th></tr>
      <tr><th>Run</th><th>Matches</th><th><abbr title="Random starts">Starts</abbr></th>
      <th>Won</th><th>Lost</th><th>Timed<br>out</th><th>Moved<br>forward</th><th>Chose<br>forward</th></tr>
      </thead><tbody>{body}</tbody></table></div>
      <p class="go-note"><b>Moved forward</b> tracks changes in position. <b>Chose forward</b> tracks the commands the agent gave during training.</p>
      <p class="source">S3 match records and movement logs &middot; {rows[0].date} UTC</p>
      <details><summary>Counts and definitions</summary>
      <p>Each run starts fresh. Settings and opponents can change. Training results alone can’t establish improvement.</p>
      <p>Outcomes use completed matches. Rooms count crossings in either direction. Both GO columns use the same steps from the full run. We exclude room changes and final steps. The logs can misidentify who has GO.</p>
      <p>Forward actions include advancing while jumping or attacking. These are recorded choices, not predictions from replaying a sample with the final model.</p><ul>{details}</ul></details></section>'''


def player(rows, active, enabled):
    clips = [(r.version, gm, r.clips[gm]) for r in rows for gm in sorted(r.clips, reverse=True)]
    watch = '<button id="watch">Watch live</button>' if enabled and active else ''
    status = 'No training run in progress.' if not active else f'Training v{active}.'
    if not enabled:
        status += ' Live viewing is off.'
    media, buttons = '<p>No recordings yet.</p>', ''
    if clips:
        v, gm, outcome = clips[0]
        media = f'''<video controls playsinline preload="none" width="320" height="200"
          aria-label="Game recording" poster="/poster/{v}/{gm}" src="/clip/{v}/{gm}"></video>
          <p id="caption">v{v} &nbsp;/&nbsp; Match {gm} &middot; {outcome}</p>'''
        for version, match, result in clips:
            sel = 'true' if (version, match) == (v, gm) else 'false'
            buttons += f'''<button aria-pressed="{sel}" data-clip="{version}/{match}">
              <img alt="" loading="lazy" src="/poster/{version}/{match}" width="320" height="200">
              <span>Match {match}</span><small>v{version} &middot; {result}</small></button>'''
    return f'''<section class="player"><div class="heading"><h2 id="mode">Recordings</h2>{watch}</div>
      <div id="saved">{media}</div><img id="live" alt="Live game" hidden width="320" height="200">
      <p id="notice" role="status">{status}</p><div class="playlist">{buttons}</div></section>'''


def page(rows, active, enabled):
    finding = lead(rows) if rows else '<h1>Waiting for the first match.</h1>'
    table = history(rows) if rows else ''
    status = f'Training v{active}' if active else 'Training stopped'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Nidhogg &middot; Training results</title><link rel="icon" href="data:,">
      <link rel="stylesheet" href="/view.css"><script defer src="/view.js"></script></head>
      <body><header><div><strong>Nidhogg</strong><span>Self-play</span><b>{status}</b></div></header>
      <main>{finding}{player(rows, active, enabled)}{table}</main>
      <p id="refresh" role="status" hidden>Update failed. Showing the last results.</p></body></html>'''
