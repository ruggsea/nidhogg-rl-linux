"""Run identities shared by the learner, game actors and dashboard feed."""

OPTIONS = {
    'base-death-cost': ('Baseline: death costs 0.05', -0.05, 0),
    'base-death-free': ('Baseline: death free', 0., 4),
}


def settings(option, start):
    if option not in OPTIONS or type(start) is not int or start not in (0, 1):
        raise ValueError('unknown option or random start')
    name, death, first = OPTIONS[option]
    first += 2 * start
    return dict(run_name=name, option=option, seed=start, random_start=start,
                instances=[first, first + 1], r_kill=0.05, r_death=death,
                terminal={'win': 1., 'loss': -1., 'timeout': -1.})


def folder(option, start):
    cfg = settings(option, start)
    return f"{cfg['option']}-s{cfg['random_start']}"


def match_row(cfg, iid, rec):
    if iid not in cfg['instances']:
        raise ValueError('game does not belong to this run')
    return {**rec, 'run_name': cfg['run_name'], 'option': cfg['option'],
            'random_start': cfg['random_start'], 'game_instance': iid,
            'match_number': rec['episode_id'], 'kills': rec['kills_ours'],
            'deaths': rec['kills_theirs'], 'return': rec['return_total']}
