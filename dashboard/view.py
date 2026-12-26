"""Results view and shared controls. Only allow-listed run names reach HTML."""
from datetime import datetime, timezone
from statistics import fmean
import charts
from runs import EARLIER


def pct(num, den):
    return f'{100*num/den:.1f}%' if den else '&mdash;'


def select(rows, selected, route, hosted=False):
    chosen = next((r.name for r in rows if str(r.version) == selected), 'All')
    groups = ''
    for baseline, name in [(True, 'Baseline'), (False, EARLIER)]:
        prefix = '/runs/' if hosted else route + '?run='
        links = ''.join(f'<a href="{prefix}{r.version}">{r.name}</a>' for r in rows if bool(r.baseline) == baseline)
        if baseline:
            groups += '<b>Baseline</b>' + links
        else:
            groups += f'<details><summary>{name}</summary>{links}</details>'
    return f'''<details class="filter"><summary>Run &nbsp; <b>{chosen}</b></summary>
      <nav aria-label="Choose a run"><a href="{route}">All</a>{groups}</nav></details>'''


def match_line(r, selected, status=''):
    marks = ''.join(f'<i class="{outcome}" title="Match {i}: {outcome}"></i>'
                    for i,outcome in enumerate(r.outcomes,1))
    chosen = ' chosen' if str(r.version) == selected else ''
    return f'''<div class="match-line{chosen}" data-strip="{r.version}">
      <div class="line-label"><b>{r.name}</b>
      <span>{r.n} matches · {r.wins} W / {r.losses} L / {r.timeouts} T</span></div>{status}
      <div class="strip" aria-hidden="true">{marks}</div></div>'''


def key():
    return '''<div class="legend"><span class="win">Win</span><span class="loss">Loss</span>
      <span class="timeout">Timeout</span><small>100 matches per row</small></div>'''


def lead(rows, selected=''):
    paired = [r for r in rows if r.baseline]
    chosen = next((r for r in rows if str(r.version)==selected), None)
    if chosen and not chosen.baseline:
        paired.append(chosen)
    if not paired:
        paired = [r for r in rows if r.n>=20][:1]
    if not paired:
        return '<div class="intro"><h1>Waiting for more matches.</h1></div>'
    sample = [chosen] if chosen else paired
    total = sum(r.n for r in sample)
    title = 'Most matches time out.' if sum(r.timeouts for r in sample)*2 > total else 'How often does the agent win?'
    if total < 20:
        title = 'Opening matches'
    strips = ''.join(match_line(r, selected) for r in paired)
    return f'''<div class="intro"><h1>{title}</h1><p>These are separate training runs, not a test against a fixed opponent.</p></div>
      <div class="sequence">{strips}{key()}</div>'''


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
    earlier = ''
    if old:
        opened = ' open' if selected and not new else ''
        earlier = f'<details class="earlier"{opened}><summary>{EARLIER}</summary>{results(old,active,selected)}</details>'
    return f'''<section class="history"><h2>Training runs</h2>
      {f'<h3>Baseline</h3>{base}' if new or not selected else ''}{earlier}
      <p class="source">Match records · {max((r.date for r in rows), default='No results')} UTC</p></section>'''


def player(rows, active, enabled, hosted, control='', keep_rows=False):
    controls = ''
    if not hosted:
        for r in rows:
            running = enabled and r.running
            if not r.games or not (running or keep_rows):
                continue
            disabled = '' if running else ' disabled'
            status = '' if running else '<small>not running</small>'
            first, second = r.games
            controls += f'''<div class="camera" data-name="{r.name}" data-clip-run="{r.version}">
              <span>{r.name}{status}</span><select{disabled} aria-label="Game for {r.name}"><option value="{first}">Game {first}</option>
              <option value="{second}">Game {second}</option></select>
              <button class="watch"{disabled} aria-label="Watch live: {r.name}">Watch live</button></div>'''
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
            caption = f'{r.name} · {prefix}Match {match} · recorded · {result}'
            sel = 'false' if media else 'true'
            if not media:
                media = f'''<video controls playsinline preload="none" width="320" height="200" aria-label="Game recording"
                  poster="/poster/{key}{image_ext}" src="/clip/{key}{video_ext}"></video><p id="caption">{caption}</p>'''
            buttons += f'''<button aria-pressed="{sel}" data-clip="{key}" aria-label="{caption}">
              <img alt="" loading="lazy" src="/poster/{key}{image_ext}" width="320" height="200">
              <span>Match {match}</span><small>{prefix}{result}</small></button>'''
        groups += f'<h3>{r.name}</h3><div class="playlist">{buttons}</div>'
    availability = '<p class="hint">Live viewing is available on artemis.</p>' if hosted else ''
    return f'''<section class="player"><div class="livebox">
      <h2 id="mode">{'Live &amp; recorded' if controls or (keep_rows and not hosted) else 'Recordings'}</h2>
      <div id="saved">{media or '<p>No recordings for this selection yet.</p>'}</div>{live}
      <p id="notice" role="status" hidden></p><div class="cameras">{controls}</div>{availability}</div>{control}
      <div class="groups" role="region" aria-label="Recorded matches" tabindex="0">{groups}</div></section>'''


def training_status(rows):
    paired = [r for r in rows if r.baseline]
    if not paired:
        return 'Training stopped'
    running = sum(r.running for r in paired)
    last = max((r.saved for r in paired if r.n), default=None)
    if not last:
        return 'Waiting for the first match'
    age = max(0, int((datetime.now(timezone.utc)-last).total_seconds()))
    stalled = sum(bool(r.n and not r.running) for r in paired)
    message = f'{running} run{"s" if running != 1 else ""} training'
    if stalled:
        message += f' · {stalled} stalled'
    elapsed = f'{age//3600} h' if age >= 3600 else (f'{age//60} min' if age >= 60 else f'{age} s')
    return f'{message} · last match {elapsed} ago'


def guide(rows, strip=True):
    rewards = ''
    seen = set()
    for r in rows:
        if not r.reward or (r.baseline or r.label, r.reward) in seen:
            continue
        seen.add((r.baseline or r.label, r.reward))
        win, loss, timeout, kill, death = r.reward
        rewards += (f'<tr class="reward"><th scope="row">{r.label}</th><td>{win:+g}</td>'
                    f'<td>{loss:+g}</td><td>{timeout:+g}</td><td>{kill:+g}</td><td>{death:g}</td></tr>')
    if rewards:
        rewards = f'''<div class="table-scroll" tabindex="0"><table class="rewards">
          <thead><tr><th>Scoring rule</th><th>Win</th><th>Loss</th><th>Timeout</th><th>Kill</th><th>Death</th></tr></thead>
          <tbody>{rewards}</tbody></table></div>'''
    return f'''<section class="guide"><h2>What you are watching</h2>
      <p>The agent fights a scripted bot or an earlier model. With GO it can enter the next room. To win, it has to get past the other fighter and reach the far end of the arena.</p>
      <p>Each mark stands for one match, oldest first. Return is the total reward for that match. Moving toward the goal also earns a small reward.</p>
      {rewards or '<p>Reward settings unavailable for these records.</p>'}</section>'''


def shell(body, status, b=False):
    extra = '<link rel="stylesheet" href="/b.css">' if b else ''
    title = 'Current runs' if b else 'Self-play'
    theme = 'version-b' if b else 'version-a'
    return f'''<!doctype html><html lang="en" class="{theme}"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Nidhogg &middot; Training results</title><link rel="icon" href="data:,">
      <link rel="stylesheet" href="/view.css">{extra}<script defer src="/view.js"></script></head>
      <body><header><div><strong>Nidhogg</strong><span>{title}</span><b>{status}</b></div></header>
      <p id="refresh" role="alert" hidden>Update failed. Check the last result before using these figures.</p>
      <main>{body}</main></body></html>'''


def waiting(rows, b=False):
    stamp = datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M:%S UTC')
    old = [r for r in rows if not r.baseline]
    archive = ''
    if old:
        archive = f'<details class="earlier"><summary>{EARLIER}</summary>{results(old, None, "")}</details>'
    return shell(f'''<section class="restart"><h1>Baseline restarting after a counting fix</h1>
        <p>Checked <time>{stamp}</time></p>{archive}</section>''', 'Waiting for verification', b)


def page(rows, active, enabled, hosted=False, selected='', catalog=None):
    if not selected and not any(r.baseline for r in (catalog or rows)):
        return waiting(catalog or rows)
    control = select(catalog or rows, selected, '/', hosted)
    status = training_status(rows)
    if hosted:
        status = status.split(' · last match ')[0] + datetime.now(timezone.utc).strftime(' · checked %H:%M UTC')
    left = lead(catalog or rows, selected) + charts.plots(catalog or rows, selected) + history(catalog or rows, active, selected)
    right = player(rows, active, enabled, hosted, control, keep_rows=True)
    return shell(f'<div class="results">{left}</div><div class="film">{right}{guide(rows)}</div>', status)
