"""Read-only operational view for /b. Uses the same committed matches and clips as /."""
from datetime import datetime, timezone
import json

import runs
import view


def state_of(root, version, current, active, now):
    path = root / f's3_v{version}'
    state = json.loads((path / 'runner_state.json').read_bytes())
    cfg = json.loads((path / 'run_config.json').read_bytes())
    runs.require(cfg['config_hash'] == state['config_hash'])
    n = current.n if current else 0
    runs.require(n == state['valid_n'])
    at = state['finished_at'] or state['started_at']
    saved = datetime.fromisoformat(at.replace('Z', '+00:00')).astimezone(timezone.utc)
    age = int((now - saved).total_seconds())
    limit = int(3 * cfg['T_max'])
    target = int(cfg['matches_target'])
    if active == version:
        if age > limit:
            status = 'Stale'
            action = 'Ask the training engineer to check for a delayed reset or evaluation.'
        elif n:
            status = 'Running'
            action = 'Watch the next match or compare the opening results below.'
        else:
            status, action = 'Starting', 'Wait for the first completed match.'
    elif current and current.crashed:
        status, action = 'Crashed', 'Ask the training engineer to review the last failure before restarting.'
    elif (path / 's3_summary.json').is_file() or n >= target:
        status, action = 'Stopped', 'Review the final results and the last recording.'
    else:
        status, action = 'Unknown', 'Ask the training engineer to confirm whether the run ended.'
    if age < -5:
        status, action = 'Unknown', 'The recorded time is ahead of the clock. Ask the engineer to check it.'
    when = saved.strftime('%d %b %H:%M:%S UTC')
    label = 'Last result' if n else 'Started'
    warning = status in ('Stale', 'Crashed', 'Unknown')
    return f'''<section id="brief" class="{'alert' if warning else 'normal'}">
      <div class="state"><h1>v{version} <span>{status}</span></h1>
      <p>{label} &nbsp; <b>{when}</b></p></div>
      <div class="task"><b>{n:,} of {target:,} matches saved</b><p>{action}</p></div>
      <div class="check">Checked {now:%H:%M:%S} UTC<br> Stale after {limit // 60}m {limit % 60:02}s without a result</div></section>'''


def compare(row, earlier):
    if not row:
        return '<section id="comparison"><h2>No matches saved yet</h2></section>'
    recent = row.outcomes[-100:]
    marks = ''.join(f'<i class="{o}" title="{o}"></i>' for o in recent)
    labels = ''.join(f'<span class="{name}">{recent.count(name)} {text}</span>'
                     for name, text in [('win','won'), ('loss','lost'), ('timeout','timed out')])
    n = min(row.n, earlier.n if earlier else row.n, 100)
    def line(r):
        outcomes = r.outcomes[:n]
        rooms, moves, go, keys = map(sum, zip(*r.steps[:n]))
        return f'''<tr><th scope="row">v{r.version}</th><td>{outcomes.count('win')}</td>
        <td>{outcomes.count('loss')}</td><td>{outcomes.count('timeout')}</td><td>{rooms/n:.2f}</td>
        <td>{view.pct(moves, go)}</td><td>{view.pct(keys, go)}</td></tr>'''
    first = row.n - len(recent) + 1
    return f'''<section id="comparison"><div class="recent"><h2>Matches {first} to {row.n}</h2>
        <b>Last: {recent[-1]}</b></div><div class="strip" aria-hidden="true">{marks}</div>
        <div class="legend">{labels}</div><h2>First {n} match{'es' if n != 1 else ''} per run</h2>
        <p>One random start each. Opponents can differ.</p>
        <div class="table-scroll" role="region" tabindex="0" aria-label="Opening matches">
        <table><thead><tr><th>Run</th><th>Won</th><th>Lost</th><th>Timed<br>out</th><th>Rooms<br>/match</th>
        <th>Moved<br>forward</th><th>Chose<br>forward</th></tr></thead>
        <tbody>{line(row)}{line(earlier) if earlier else ''}</tbody></table></div>
        <p>The last two columns cover steps with the GO arrow. A forward command can leave the fighter in place.</p></section>'''


def page(root, rows, active, enabled, now=None):
    now = now or datetime.now(timezone.utc)
    versions = [v for v, d in runs.folders(root) if (d / 'runner_state.json').is_file()]
    latest = active or max(versions, default=None)
    current = next((r for r in rows if r.version == latest), None)
    earlier = next((r for r in rows if latest and r.version < latest), None)
    if latest:
        brief = state_of(root, latest, current, active, now)
    else:
        brief = '<section id="brief"><h1>Unknown</h1><p>No run records available.</p></section>'
    history = view.history(rows, active) if rows else ''
    player = view.player(rows, active, enabled, False).replace(
        'The table compares whole runs.', 'The opening comparison uses equal numbers of matches. Open All runs for totals.')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Nidhogg &middot; Current run</title><link rel="icon" href="data:,">
    <link rel="stylesheet" href="/view.css"><link rel="stylesheet" href="/b.css">
    <script defer src="/view.js"></script></head><body>
    <header><div><strong>Nidhogg</strong><span>Current run</span><a href="#archive">All runs</a></div></header>
    <p id="refresh" role="alert" hidden>Update failed. The results below may be out of date. Reload to check.</p>
    <main>{brief}{compare(current, earlier)}{player}
    <details id="archive"><summary>All runs and match counts</summary>{history}</details></main></body></html>'''
