"""Operational comparison. A selected run never borrows results from another run."""
from datetime import datetime, timezone
from statistics import fmean
import runs

import charts
import view


def state_of(root, version, current, active, now):
    if current is None:
        return 'Unknown', 'No results yet.'
    if current.baseline:
        if not current.n or not current.games:
            return 'Waiting', 'No match time yet.'
        status = runs.freshness(current.saved, now)
        if status == 'Stalled':
            return status, 'Check for a delayed reset or evaluation.'
        return status, ''
    if current.crashed:
        return 'Crashed', 'Ask the training engineer to check the last failure.'
    if (current.target and current.n >= current.target) or (current.folder / 's3_summary.json').is_file():
        return 'Stopped', 'Review the final result.'
    exit_record = current.folder.with_name(current.folder.name + '.exit.log')
    if exit_record.is_file() and 'run_exit rc=' in exit_record.read_text()[-500:]:
        return 'Stopped', 'Review the recorded matches.' if current.n else 'The run ended before the first match finished.'
    return 'Unknown', 'The training engineer can confirm whether this run ended.'


def activity(rows, active, now, selected):
    lines = ''
    for r in rows:
        status, advice = state_of(r.folder.parent, r.version, r, active, now)
        last = r.outcomes[-1] if r.n else 'none yet'
        warning = status in ('Unknown', 'Crashed', 'Stalled')
        stamp = 'Last result' if r.n else 'Started'
        detail = f'''<div class="run-state {'alert' if warning else 'quiet'}">
          <b>{status}</b> · {stamp}: {r.saved:%H:%M:%S} UTC · Last: {last} {advice}</div>'''
        lines += view.match_line(r, selected, detail)
    return f'''<section class="activity">{lines or '<p>Waiting for results.</p>'}{view.key()}
      <p class="hint">Checked {now:%H:%M:%S} UTC. A run stalls after five minutes without a new match result.</p></section>'''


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
    if not selected and not any(r.baseline for r in (catalog or rows)):
        return view.waiting(catalog or rows, b=True)
    now = now or datetime.now(timezone.utc)
    baseline = [r for r in rows if r.baseline]
    current = baseline or rows[:1]
    strips = [r for r in (catalog or rows) if r.baseline]
    if selected and not baseline:
        strips.extend(current)
    title = 'Does charging 0.05 per death help the agent win?'
    if not baseline:
        title = 'Earlier results' if selected else 'Waiting for baseline results'
    body = f'''<div class="mast"><h1>{title}</h1>{view.select(catalog or rows, selected, '/b')}</div>
      {activity(strips or current, active, now, selected)}{charts.plots(rows, selected, paired=True)}{compare(current)}
      <details class="archive"><summary>All match counts</summary>{view.history(catalog or rows,active,selected)}</details>
      <div class="evidence">{view.player(rows,active,enabled,False)}{view.guide(rows,False)}</div>'''
    return view.shell(body, view.training_status(rows), True)
