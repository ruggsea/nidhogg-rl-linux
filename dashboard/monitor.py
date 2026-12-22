"""Operational comparison. A selected run never borrows results from another run."""
from datetime import datetime, timezone
from statistics import fmean
import json

import charts
import view


def state_of(root, version, current, active, now):
    if current is None:
        return 'Unknown', 'No results yet.'
    if (current.running or active == version) and current.limit:
        delay = (now - current.saved).total_seconds()
        if delay < -5:
            return 'Unknown', 'Check the clock on the training computer.'
        if delay > 3 * current.limit:
            return 'Stale', 'Ask the training engineer to check the reset or evaluation.'
        return ('Running' if current.n else 'Starting'), 'Next: check the latest match.'
    if current.crashed:
        return 'Crashed', 'Ask the training engineer to check the last failure.'
    if (current.target and current.n >= current.target) or (current.folder / 's3_summary.json').is_file():
        return 'Stopped', 'Review the final result.'
    exit_record = current.folder.with_name(current.folder.name + '.exit.log')
    if exit_record.is_file() and 'run_exit rc=' in exit_record.read_text()[-500:]:
        return 'Stopped', 'Review the recorded matches.' if current.n else 'The run ended before the first match finished.'
    if current.folder.name.endswith('_try1'):
        return 'Stopped', 'Archived attempt.'
    return 'Unknown', 'The training engineer can confirm whether this run ended.'


def activity(rows, active, now):
    lines = ''
    for r in rows:
        status, advice = state_of(r.folder.parent, r.version, r, active, now)
        last = r.outcomes[-1] if r.n else 'none yet'
        warning = status in ('Unknown', 'Crashed', 'Stale')
        goal = f' of {r.target:,}' if r.target else ''
        stamp = 'Last result' if r.n else 'Started'
        lines += f'''<article class="{'alert' if warning else 'quiet'}">
        <div><h2>{r.name}</h2><strong>{status}</strong></div>
        <div><b>{r.n:,}{goal} matches</b><br>{stamp}: {r.saved:%d %b %H:%M:%S} UTC</div>
        <div><b>Last: {last}</b><br>{advice}</div></article>'''
    return f'''<section class="activity">{lines or '<p>Waiting for results.</p>'}
      <p class="hint">Checked {now:%H:%M:%S} UTC. If a match takes three times the usual time limit, check for a delayed reset.</p></section>'''


def compare(rows):
    lines = ''
    for r in rows:
        if not r.n:
            continue
        rates = ''.join(f'<td>{x*100/r.n:.1f}</td>' for x in (r.wins, r.losses, r.timeouts))
        lines += f'''<tr><th scope="row">{r.name}</th><td>{r.n}</td><td>{fmean(r.returns):+.2f}</td>
            <td>{r.kills/r.n:.2f}</td><td>{r.deaths/r.n:.2f}</td>{rates}</tr>'''
    if not lines:
        return ''
    return f'''<section class="ledger"><h2>Whole runs</h2><div class="table-scroll" tabindex="0">
      <table><thead><tr><th colspan="2">Sample</th><th colspan="3">Per match</th><th colspan="3">Per 100</th></tr>
      <tr><th>Run</th><th>Matches</th><th>Return</th><th>Kills</th><th>Deaths</th><th>Won</th><th>Lost</th><th>Timed out</th></tr>
      </thead><tbody>{lines}</tbody></table></div></section>'''


def page(root, rows, active, enabled, now=None, selected='', catalog=None):
    now = now or datetime.now(timezone.utc)
    baseline = [r for r in rows if r.baseline]
    current = baseline or rows[:1]
    title = 'Do higher rewards lead to fewer timeouts?'
    if not baseline:
        title = 'Earlier results' if selected else 'Waiting for baseline results'
    body = f'''<div class="mast"><h1>{title}</h1>{view.select(catalog or rows, selected, '/b')}</div>
      {activity(current, active, now)}{charts.plots(rows)}{compare(current)}
      <details class="archive"><summary>All match counts</summary>{view.history(rows,active,selected)}</details>
      <div class="evidence">{view.player(rows,active,enabled,False)}{view.guide(rows,False)}</div>'''
    return view.shell(body, 'Training in progress' if active or any(r.running for r in rows) else 'No active trainer detected', True)
