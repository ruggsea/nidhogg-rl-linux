"""Run identities shared by the learner, game actors and dashboard feed."""

OPTIONS = {
    'base-death-cost': ('Baseline: death costs 0.05', -0.05, 0),
    'base-death-free': ('Baseline: death free', 0., 4),
}


STARTS = 16  # random starts per option; 2 options x 16 starts x 2 games = games 0-63
EXTRA_FIRST = {'base-death-cost': 8, 'base-death-free': 36}
# Runs with more than two games: `width` consecutive games out of 26 per option (10-35 and 38-63).
WIDE_FIRST, WIDE_GAMES = {'base-death-cost': 10, 'base-death-free': 38}, 26


def settings(option, start, width=2):
    if type(width) is not int or width < 2 or width % 2:
        raise ValueError('games per run must be an even number of at least 2')
    if option not in OPTIONS or type(start) is not int or start not in range(STARTS):
        raise ValueError('unknown option or random start')
    name, death, first = OPTIONS[option]
    if width > 2:
        if width * (start + 1) > WIDE_GAMES:
            raise ValueError('not enough games for this width and random start')
        first = WIDE_FIRST[option] + width * start
        return dict(run_name=f'{name}, {width} games', option=option, seed=start, random_start=start,
                    instances=list(range(first, first + width)), games_per_run=width, r_kill=0.05, r_death=death,
                    terminal={'win': 1., 'loss': -1., 'timeout': -1.})
    # Starts 0 and 1 keep games 0-7 of the first comparison; later starts use games 8-63.
    first = first + 2 * start if start < 2 else EXTRA_FIRST[option] + 2 * (start - 2)
    return dict(run_name=name, option=option, seed=start, random_start=start,
                instances=[first, first + 1], r_kill=0.05, r_death=death,
                terminal={'win': 1., 'loss': -1., 'timeout': -1.})


def folder(option, start, width=2):
    cfg = settings(option, start, width)
    wide = f'-w{width}' if width > 2 else ''
    return f"{cfg['option']}{wide}-s{cfg['random_start']}"


def match_row(cfg, iid, rec):
    if iid not in cfg['instances']:
        raise ValueError('game does not belong to this run')
    return {**rec, 'run_name': cfg['run_name'], 'option': cfg['option'],
            'random_start': cfg['random_start'], 'game_instance': iid,
            'match_number': rec['episode_id'], 'kills': rec['kills_ours'],
            'deaths': rec['kills_theirs'], 'return': rec['return_total']}
