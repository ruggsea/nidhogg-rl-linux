"""Freja CPU-only T1. Isolated game prefixes and synchronous, measured rounds."""
import argparse
import contextlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import signal
from multiprocessing import resource_tracker
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from league import metrics
from tools import paired_launch as launch, v11_watch

WIDTHS = (2, 4, 8, 16, 32, 64)
CPUS = 7  # five software-rendering CPUs, one display, one actor


class Stop(RuntimeError):
    pass


def budget(width):
    return 2 + width * CPUS


def allocate(cpus, width):
    if width not in WIDTHS or len(set(cpus)) < budget(width):
        raise Stop('insufficient disjoint CPUs')
    return [cpus[:2]] + [cpus[i:i+CPUS] for i in range(2, budget(width), CPUS)]


def last_pass(rows):
    passed = None
    for i, row in enumerate(rows):
        if row['width'] != WIDTHS[i]:
            raise ValueError('skipped level')
        if not row['ok']:
            break
        passed = row['width']
    return passed


def check(s, width, reference=None, starting=True):
    if s['load'] > .75 * s['cores']:
        raise Stop('load above 75% of logical CPUs')
    if s['free'] < 100_000_000_000:
        raise Stop('free memory below 100 GB')
    # Half of the free CPU is judged before a level starts. During the level our own games are in the
    # load, so repeating it there stopped 16 games at load 158/384 (Freja, 2026-12-22 20:32 UTC).
    if starting and 2*budget(width) > min(s['idle'], s['cores']-s['load']):
        raise Stop('would exceed half of free CPU')
    if reference is not None:
        # Compare the summed CPU of other users' jobs that were running before the test.
        # Per-process rates fluctuate; a drop larger than one core or 10% means we slow them down.
        common = [k for k in s['jobs'] if k in reference]
        before = sum(reference[k] for k in common)
        now = sum(s['jobs'][k] for k in common)
        if now < before - max(1., .10*before):
            raise Stop(f'other user CPU slowdown: {before:.2f} -> {now:.2f} cores')


def guard(root, deadline):
    if (root/'STOP').exists(): raise Stop('operator stop')
    if time.monotonic() >= deadline: raise Stop('stage deadline exceeded')


def counters():
    cpu = {}
    for line in Path('/proc/stat').read_text().splitlines():
        fields = line.split()
        if fields[0].startswith('cpu') and fields[0][3:].isdigit():
            values = list(map(int,fields[1:9]))
            cpu[int(fields[0][3:])] = (sum(values),values[3])
    jobs = {}
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid in (0, os.getuid()):
                continue
            stat = (proc/'stat').read_text().rsplit(')',1)[1].split()
            jobs[proc.name+':'+stat[19]] = int(stat[11])+int(stat[12])
        except (OSError,IndexError):
            continue
    return time.monotonic(), cpu, jobs


def snapshot(prev, current):
    t, cpu, jobs = current
    dt=(t-prev[0])*os.sysconf('SC_CLK_TCK')
    rates={k:(v-prev[2][k])/dt for k,v in jobs.items() if k in prev[2]}
    idle={i:(v[1]-prev[1][i][1])/max(1,v[0]-prev[1][i][0]) for i,v in cpu.items() if i in prev[1]}
    mem={l.split(':')[0]:int(l.split()[1])*1024 for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith(('MemFree:', 'MemAvailable:'))}
    return dict(utc=metrics.now_iso(), load=os.getloadavg()[0],cores=len(cpu),free=mem['MemFree'],
                available=mem['MemAvailable'],idle=sum(idle.values()),jobs=rates),idle


def configure(plan):
    launch.GAMES = [set(group[:5]) for group in plan[1:]]
    launch.DISPLAYS = [{group[5]} for group in plan[1:]]
    launch.ACTORS = [{group[6]} for group in plan[1:]]
    launch.pin(set(plan[0]))


def worker_init(plan, iid, identity, cancel):
    configure(plan)
    launch.init_actor(iid, identity, cancel)


def play_level(out, plan, commit, cancel):
    from tools.t1_run import run_level
    configure(plan)
    with contextlib.ExitStack() as stack:
        pools = {}
        ids = list(range(len(plan)-1))
        for i in ids:
            pool = ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context('spawn'),
                                       initializer=worker_init, initargs=(plan,i,launch.verified(i),cancel))
            pools[i] = stack.enter_context(pool)
        stack.callback(cancel.set)
        result = run_level(out,ids,pools,commit,cancel)
        metrics.atomic_json(out.parent/(out.name+'.result.json'),result)


def setup(out, plan, first):
    configure(plan)
    commands=[]
    for i in range(first,len(plan)-1):
        art=launch.n.FARM/'art'/str(i)
        art.mkdir(exist_ok=True)
        env=dict(os.environ,NIDART=str(art))
        with (out/f'boot-{i}.log').open('x') as log:
            commands.append(subprocess.Popen([sys.executable,'-B','-u','-m','tools.t1_host','--boot',str(i),
                                              '--plan',str(out/'plan.json')],env=env,stdout=log,stderr=log))
    deadline=time.monotonic()+360
    while commands:
        if time.monotonic() > deadline:
            raise Stop('boot timeout')
        for p in list(commands):
            if p.poll() is not None:
                if p.returncode:
                    raise Stop('game boot or entry failed: '+str(p.args[-3]))
                commands.remove(p)
        time.sleep(.25)


def boot(i, plan):
    configure(plan)
    if i not in range(len(plan)-1) or launch.n._display_of(i) != f':{88+i}':
        raise Stop('unexpected game ID')
    with v11_watch.exclusive(launch.n.FARM/'results'/f'.boot-{i}.lock'):
        launch.boot(i)
        display=f':{88+i}'
        pids=[p for p,d in launch.n._scan_games() if d==display]
        if len(pids)!=1:
            raise Stop('ambiguous game')
        pid=pids[0];proc=Path('/proc')/str(pid)
        if (proc.stat().st_uid!=os.getuid() or (proc/'cwd').resolve()!=Path.cwd() or
                f'WINEPREFIX={launch.n.FARM}/inst/{i}/pfx/' not in launch.n._env_of(pid).split(chr(0))):
            raise Stop('invalid game identity')
        subprocess.run(['taskset','-apc',','.join(map(str,sorted(launch.GAMES[i]))),str(pid)],check=True,stdout=subprocess.DEVNULL)
        launch.enter(i)


def release(marker):
    # Only this invocation's tagged descendants, never a lookup by process name.
    found = 0
    fields = marker.split('-')
    start_tick = int(fields[1]) if len(fields)==3 and fields[0]=='t1' and fields[1].isdigit() else 0
    for p in Path('/proc').iterdir():
        if not p.name.isdigit(): continue
        fd=None
        try:
            if p.stat().st_uid!=os.getuid() or int(p.name)==os.getpid():
                continue
            fd=os.pidfd_open(int(p.name))
            # Login services can have unreadable environments. Only skip proven pre-run PIDs.
            born=launch.n._proc_starttime(int(p.name))
            if born is not None and 0 < born < start_tick:
                continue
            if os.fsencode('NID_T1_RUN='+marker) not in (p/'environ').read_bytes().split(bytes([0])):
                continue
            found += 1
            cmd=(p/'cmdline').read_bytes().split(bytes([0]))
            cwd=(p/'cwd').resolve(strict=True)
            if not cmd[0] or not (cwd==Path.cwd() or launch.n.FARM.parent in cwd.parents):
                print('manual cleanup needed',p,cwd,cmd[0],flush=True)
                continue
            print('releasing',p,cwd,cmd[0],flush=True)
            signal.pidfd_send_signal(fd,signal.SIGTERM)
        except ProcessLookupError:
            continue
        except (OSError,ValueError) as exc:
            # Disappearance is expected; any other inspection failure is unresolved.
            if isinstance(exc,FileNotFoundError):
                try: p.stat()
                except FileNotFoundError: continue
                except OSError: pass
            print('unverified process',p,exc,flush=True)
            found += 1
        finally:
            if fd is not None: os.close(fd)
    return found


def cleanup(marker):
    for _ in range(12):
        if not release(marker):return
        time.sleep(.5)
    if release(marker):raise Stop('tagged survivor: operator cleanup required')


def supervise(root, out, width, fn, args, reference, cancel):
    deadline=time.monotonic()+(380 if fn is setup else 240*((20+width-1)//width)+90)
    guard(root,deadline)
    proc=mp.get_context('spawn').Process(target=fn,args=args)
    before=counters()
    proc.start()
    try:
        while proc.is_alive():
            proc.join(2)
            guard(root,deadline)
            now=counters()
            if now[0]-before[0]<1:continue
            snap,_=snapshot(before,now);before=now
            metrics.append_fsync(out/'host.jsonl',snap)
            check(snap,width,reference,starting=False)
            if fn is play_level and cancel.is_set() and proc.is_alive():
                proc.join(3)
                if proc.is_alive():raise Stop('worker cancelled or stalled')
        if proc.exitcode:
            raise Stop(f'{fn.__name__} exited {proc.exitcode}')
    finally:
        cancel.set()
        if proc.is_alive():
            cleanup(os.environ['NID_T1_RUN'])
            proc.join(5)


@contextlib.contextmanager
def run_tag():
    if 'NID_T1_RUN' in os.environ: raise Stop('inherited T1 tag')
    # The parent's shared resource tracker ignores SIGTERM until the parent exits.
    resource_tracker.ensure_running()
    boot_clock=getattr(time,'CLOCK_BOOTTIME',time.CLOCK_MONOTONIC)
    start_tick=int(time.clock_gettime(boot_clock)*os.sysconf('SC_CLK_TCK'))
    token=f't1-{start_tick}-{time.time_ns()}'
    os.environ['NID_T1_RUN']=token
    try:
        yield token
    finally:
        os.environ.pop('NID_T1_RUN',None)


def ramp(root,commit,locks,token):
    from tools.t1_run import run_level
    from league import train
    if not callable(run_level) or not train.load_baseline(train.LOCKED_BASELINE):raise Stop('invalid test installation')
    if metrics.file_sha256(train.V10_PATH) != train.V10_SHA:raise Stop('unverified v10')
    root.mkdir(exist_ok=False)
    rows=[];first=0;ctx=mp.get_context('spawn')
    try:
        before=counters();time.sleep(4);now=counters();initial,idle=snapshot(before,now)
        cpus=sorted(os.sched_getaffinity(0),key=lambda c:idle[c],reverse=True)
        metrics.atomic_json(root/'before.json',initial)
        for width in WIDTHS:
            guard(root,float('inf'))
            level=root/f'g{width:02d}';level.mkdir()
            row=dict(width=width,ok=False,start=metrics.now_iso());rows.append(row)
            try:
                before=counters();time.sleep(3);s,_=snapshot(before,counters())
                check(s,width,initial['jobs'])
                plan=allocate(cpus,width);metrics.atomic_json(level/'plan.json',plan)
                print('T1 START',row,flush=True)
                for iid in range(first,width):
                    locks.enter_context(v11_watch.exclusive(launch.n.FARM/'results'/f'.game-{iid}.lock'))
                supervise(root,level,width,setup,(level,plan,first),initial['jobs'],ctx.Event())
                cancel=ctx.Event()
                supervise(root,level,width,play_level,(level/'learner',plan,commit,cancel),initial['jobs'],cancel)
                row['measurements']=json.loads((level/'learner.result.json').read_text())
                row['ok']=True;first=width
            except Exception as exc:
                row['reason']=str(exc)
            row['end']=metrics.now_iso()
            metrics.atomic_json(root/'status.json',dict(levels=rows,last_pass=last_pass(rows)))
            print('T1 END',width,row['ok'],row.get('reason'),flush=True)
            if not row['ok']:break
    finally:
        cleanup(token)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--boot',type=int);parser.add_argument('--plan',type=Path);parser.add_argument('--commit')
    args=parser.parse_args();launch.cpu_only()
    launch.check_t1_host()
    if args.boot is not None:
        if not os.environ.get('NID_T1_RUN'):raise Stop('missing T1 tag')
        boot(args.boot,json.loads(args.plan.read_text()));return
    root=launch.n.FARM/'results'
    with v11_watch.exclusive(root/'.t1.lock'),contextlib.ExitStack() as locks:
        if not args.commit or launch.n._scan_games() or list(root.glob('base-death-*-s?')):
            raise Stop('not an isolated test farm')
        with run_tag() as token:
            ramp(root/f't1-{args.commit}',args.commit,locks,token)


if __name__=='__main__':main()
