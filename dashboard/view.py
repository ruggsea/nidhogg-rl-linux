"""Results view and shared controls. Only allow-listed run names reach HTML."""
from statistics import fmean
import charts
from runs import OPTIONS, EARLIER


def pct(num, den):
    return f'{100*num/den:.1f}%' if den else '&mdash;'


def select(rows, selected, route):
    chosen = next((r.name for r in rows if str(r.version) == selected), 'All')
    groups = ''
    for baseline, name in [(True, 'Baseline'), (False, EARLIER)]:
        links = ''.join(f'<a href="{route}?run={r.version}">{r.name}</a>' for r in rows if bool(r.baseline) == baseline)
        if baseline:
            pending = ''.join(f'<small>{label} · waiting for results</small>' for key,label in OPTIONS.items()
                              if not any(r.baseline == key for r in rows))
            groups += '<b>Baseline</b>' + links + pending
        else:
            groups += f'<details><summary>{name}</summary>{links}</details>'
    return f'''<details class="filter"><summary>Run &nbsp; <b>{chosen}</b></summary>
      <nav aria-label="Choose a run"><a href="{route}">All</a>{groups}</nav></details>'''


def lead(rows, selected=False):
    r = next((row for row in rows if row.n >= 20), None)
    if not r and selected and rows and rows[0].n:
        r = rows[0]
    if not r:
        return '<div class="intro"><h1>Waiting for more matches.</h1></div>'
    recent = r.outcomes[-100:]
    wins, losses, timeouts = (recent.count(k) for k in ('win', 'loss', 'timeout'))
    title = 'Most matches time out.' if timeouts * 2 > len(recent) else 'How often does the agent win?'
    if r.n < 20:
        title = 'Opening matches'
    strip = ''.join(f'<i class="{o}" title="{o}"></i>' for o in recent)
    label = 'Last ' if r.n > len(recent) else ''
    return f'''<div class="intro"><h1>{title}</h1><p>These are separate training runs, not a test against a fixed opponent.</p>
      <div class="meta"><b>{r.label}</b> {label}{len(recent)} matches &middot; start {r.seed}</div>
      <div class="strip" aria-hidden="true">{strip}</div>
      <div class="legend"><span class="win">{wins} win{'s' if wins != 1 else ''}</span>
      <span class="loss">{losses} loss{'es' if losses != 1 else ''}</span><span class="timeout">{timeouts} timeout{'s' if timeouts != 1 else ''}</span></div></div>'''


def results(rows, active, selected):
    highlight = selected or next((str(r.version) for r in rows if r.n >= 20), None)
    body = details = ''
    for r in rows:
        if not r.n:
            state = 'Waiting for the first match' if active == r.version else 'No completed matches'
            body += f'<tr class="empty"><th>{r.name}</th><td colspan="10">{state}</td></tr>'
            continue
        rates = ''.join(f'<td>{100*n/r.n:.1f}</td>' for n in (r.wins, r.losses, r.timeouts))
        go_columns = ''.join(
            f'<td>{pct(value, r.go)}<progress aria-hidden="true" value="{value}" max="{r.go}"></progress></td>'
            if r.go else '<td>&mdash;</td>' for value in (r.moves, r.keys))
        current = ' class="featured"' if str(r.version) == highlight else ''
        room_rate = f'{r.rooms/r.n:.2f}' if r.rooms is not None else '—'
        body += f'''<tr{current}><th scope="row">{r.name}</th><td>{r.n}</td><td>{fmean(r.returns):+.2f}</td>{rates}
          <td>{r.kills/r.n:.2f}</td><td>{r.deaths/r.n:.2f}</td><td>{room_rate}</td>{go_columns}</tr>'''
        if not r.baseline and r.version != active and (r.n < 20 or r.crashed):
            reason = ' (crash)' if r.crashed else ''
            unit = 'match' if r.n == 1 else 'matches'
            body += f'<tr class="reason"><td colspan="11">{r.label} stopped after {r.n} {unit}{reason}</td></tr>'
        details += f'''<tr><th>{r.name}</th><td>{r.date}</td><td>{r.aborted}</td><td>{r.wins}</td><td>{r.losses}</td>
          <td>{r.timeouts}</td><td>{r.kills}</td><td>{r.deaths}</td><td>{r.rooms if r.rooms is not None else '—'}</td>{''.join(f'<td>{x:,}</td>' if r.steps else '<td>—</td>' for x in (r.go, r.moves, r.keys))}</tr>'''
    return f'''<div class="table-scroll" role="region" aria-label="Training results" tabindex="0">
      <table><thead><tr><th colspan="3">Whole run</th><th colspan="3">Per 100 matches</th>
      <th colspan="3">Per match</th><th colspan="2">With GO</th></tr>
      <tr><th>Run</th><th>Matches</th><th>Mean<br>return</th><th>Won</th><th>Lost</th><th>Timed<br>out</th>
      <th>Kills</th><th>Deaths</th><th>Rooms</th><th>Moved<br>forward</th><th>Chose<br>forward</th></tr>
      </thead><tbody>{body}</tbody></table></div>
      <details class="counts"><summary>Counts and definitions</summary>
      <p>A fighter can press forward and stay in place. The GO columns show how often the fighter moved and how often it pressed forward. They leave out the last step and the steps when the room changed. Rooms count crossings in either direction.</p>
      <div class="table-scroll" tabindex="0"><table><thead><tr><th>Run</th><th>Date</th><th>Aborted</th><th>Won</th>
      <th>Lost</th><th>Timed out</th><th>Kills</th><th>Deaths</th><th>Crossings</th><th>GO steps</th><th>Moved forward</th>
      <th>Chose forward</th></tr></thead><tbody>{details}</tbody></table></div></details>'''


def history(rows, active, selected):
    new = [r for r in rows if r.baseline]
    old = [r for r in rows if not r.baseline]
    base = results(new, active, selected) if new else ''
    if not selected:
        base += ''.join(f'<p class="pending">{label} · waiting for results</p>' for k,label in OPTIONS.items()
                        if not any(r.baseline == k for r in new))
    earlier = ''
    if old:
        opened = ' open' if selected else ''
        earlier = f'<details class="earlier"{opened}><summary>{EARLIER}</summary>{results(old,active,selected)}</details>'
    return f'''<section class="history"><h2>Training runs</h2>
      {f'<h3>Baseline</h3>{base}' if new or not selected else ''}{earlier}
      <p class="source">Match records · {max((r.date for r in rows), default='No results')} UTC</p></section>'''


def player(rows, active, enabled, hosted, control=''):
    watch = '<button id="watch">Watch live</button>' if enabled and active and not hosted else ''
    status = 'No game is running here.' if not active and not any(r.running for r in rows) else 'Training in progress.'
    if hosted:
        status += ' Recordings only.'
    live = '' if hosted else '<img id="live" alt="Live game" hidden width="320" height="200">'
    video_ext, image_ext = ('.mp4', '.png') if hosted else ('', '')
    media, groups = '', ''
    for r in rows:
        if not r.clips:
            continue
        buttons = ''
        for clip, result in sorted(r.clips.items(), key=lambda item:int(str(item[0]).split('-')[-1]), reverse=True):
            key = f'{r.version}/{clip}'
            game, _, match = str(clip).rpartition('-')
            prefix = f'Game {game} · ' if game else ''
            caption = f'{r.name} · {prefix}Match {match} · {result}'
            sel = 'false' if media else 'true'
            if not media:
                media = f'''<video controls playsinline preload="none" width="320" height="200" aria-label="Game recording"
                  poster="/poster/{key}{image_ext}" src="/clip/{key}{video_ext}"></video><p id="caption">{caption}</p>'''
            buttons += f'''<button aria-pressed="{sel}" data-clip="{key}" aria-label="{caption}">
              <img alt="" loading="lazy" src="/poster/{key}{image_ext}" width="320" height="200">
              <span>Match {match}</span><small>{prefix}{result}</small></button>'''
        groups += f'<h3>{r.name}</h3><div class="playlist">{buttons}</div>'
    return f'''<section class="player"><div class="heading"><h2 id="mode">Recordings</h2>{watch}</div>{control}
      <div id="saved">{media or '<p>No recordings for this selection yet.</p>'}</div>{live}
      <p id="notice" role="status">{status}</p><div class="groups">{groups}</div></section>'''


def guide(rows, strip=True):
    rewards = ''
    for r in rows:
        if not r.reward:
            continue
        win, loss, timeout, kill, death = r.reward
        rewards += (f'<p class="reward"><b>{r.name}</b><br>{win:+g} for a win, {loss:+g} for a loss and {timeout:+g} for a timeout. '
                    f'Each kill adds {kill:g}; each death {death:g}.</p>')
    return f'''<section class="guide"><h2>What you are watching</h2>
      <p>The agent faces a scripted bot or an earlier model. To win, it has to fight its way to the far end of the arena and finish the match.</p>
      <p>{'Each mark is one match, oldest first. ' if strip else ''}A fighter with GO can enter the next room. Return is the sum of rewards in a match. The agent earns some of that reward by moving toward the goal.</p>
      {rewards or '<p>Reward settings unavailable for these records.</p>'}</section>'''


def shell(body, status, b=False):
    extra = '<link rel="stylesheet" href="/b.css">' if b else ''
    title = 'Current runs' if b else 'Self-play'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Nidhogg &middot; Training results</title><link rel="icon" href="data:,">
      <link rel="stylesheet" href="/view.css">{extra}<script defer src="/view.js"></script></head>
      <body><header><div><strong>Nidhogg</strong><span>{title}</span><b>{status}</b></div></header>
      <p id="refresh" role="alert" hidden>Update failed. Check the last result before using these figures.</p>
      <main>{body}</main></body></html>'''


def page(rows, active, enabled, hosted=False, selected='', catalog=None):
    control = select(catalog or rows, selected, '/')
    status = 'Training stopped' if not active else f'Training v{active}'
    if any(r.running for r in rows):
        status = 'Training in progress'
    left = lead(rows, bool(selected)) + charts.plots(rows) + history(rows, active, selected)
    right = player(rows, active, enabled, hosted, control)
    return shell(f'<div class="results">{left}</div><div class="film">{right}{guide(rows)}</div>', status)
