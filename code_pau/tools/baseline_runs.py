"""Run identities shared by the learner, game actors and dashboard feed."""

OPTIONS = {
    'base-death-cost': ('Baseline: death costs 0.05', -0.05, 0),
    'base-death-free': ('Baseline: death free', 0., 4),
}


STARTS = 16  # random starts per option; 2 options x 16 starts x 2 games = games 0-63
EXTRA_FIRST = {'base-death-cost': 8, 'base-death-free': 36}
# Runs with more than two games: `width` consecutive games out of 26 per option (10-35 and 38-63).
WIDE_FIRST, WIDE_GAMES = {'base-death-cost': 10, 'base-death-free': 38}, 26

RUN_C_ROOT = '/home/ruggsea/nf-p/pau86/results/selfplay-recent-progress-w80-s0'
RUN_C_CKPT = f'{RUN_C_ROOT}/checkpoints/s001000.npz'
RUN_C_CKPT_SHA = '01378a712adcebf750d3f671cb7a0fa27d4aa479e95cb231fa7f197b7e4836ae'
RUN_C_POOL = f'{RUN_C_ROOT}/pool_s001000.json'
RUN_C_POOL_SHA = 'be49117ee077da4ac65ecfb2686933c82b5c46beaf4be5df35bbc6c337f45929'

# Runs without rounds (stream_train.py) use their own games, 64-191, so they can run beside the runs above.
# Each option: name, block of games, changes to the reward. r_forward pays for every room of progress towards the goal,
# step by step, and takes it back when the fighter is pushed back; it comes on top of the smaller 0.15 of all runs.
# hold: how many steps (1/15 s) the agent keeps a move before it chooses again; n_step then counts choices, not steps.
STREAM = {
    'selfplay': ('Self-play', 0, {}),
    'fixed': ('Fixed opponents', 1, {}),
    'forward': ('Forward reward and kills', 0, dict(r_forward=1.)),
    'progress': ('Only progress', 2, dict(r_forward=1., r_kill=0., terminal={'win': 1., 'loss': -1., 'timeout': 0.})),
    'forward-notime': ('Forward reward and kills, timeout free', 3,
                       dict(r_forward=1., terminal={'win': 1., 'loss': -1., 'timeout': 0.})),
    'hold4': ('Forward reward, holds a move 4 steps', 4, dict(r_forward=1., hold=4, n_step=4)),
    'hold8': ('Forward reward, holds a move 8 steps', 5, dict(r_forward=1., hold=8, n_step=4)),
    'selfplay-forward': ('Self-play, forward reward and kills', 6, dict(r_forward=1.)),
    'selfplay-recent-forward': ('Self-play (recent 5 copies 80/20), forward reward and kills', 6,
                                dict(r_forward=1., recent_k=5, recent_share=0.80)),
    'selfplay-recent-progress': ('Self-play (recent 5 copies 80/20), progress only', 6,
                                 dict(r_forward=1., r_kill=0., terminal={'win': 1., 'loss': -1., 'timeout': 0.},
                                      recent_k=5, recent_share=0.80)),
    'selfplay-recent-progress-anc25': ('Self-play (recent 5 copies 80/20, 25% anchors), progress only', 6,
                                       dict(r_forward=1., r_kill=0., terminal={'win': 1., 'loss': -1., 'timeout': 0.},
                                            recent_k=5, recent_share=0.80, train_anchor_share=0.25)),
    'selfplay-recent-progress-hold4': ('Self-play (recent 5 copies 80/20), progress only, holds a move 4 steps', 6,
                                       dict(r_forward=1., r_kill=0., terminal={'win': 1., 'loss': -1., 'timeout': 0.},
                                            recent_k=5, recent_share=0.80, hold=4, n_step=4)),
    'selfplay-recent-apex': ('Self-play (recent 5 copies 80/20), progress only, Ape-X eps', 6,
                             dict(r_forward=1., r_kill=0., terminal={'win': 1., 'loss': -1., 'timeout': 0.},
                                  recent_k=5, recent_share=0.80, apex_eps=True)),
    # Ruggero 2026-12-28: play the best copy so far (AlphaZero-style promotion), longer matches, faster wins pay more.
    'selfplay-best-long': ('Self-play against the best copy (promoted at >55% of 40 check matches), 180 s matches, '
                           'faster wins pay more', 6,
                           dict(r_forward=1., r_kill=0., terminal={'win': 1., 'loss': -1., 'timeout': 0.},
                                recent_k=5, recent_share=0.80, T_max=180., win_speed_bonus=1.,
                                gate=dict(every=250, n=40, threshold=0.55, best_share=0.5, older_share=0.25))),
    # Next variant (2026-12-28): the same, with the reward that won the reward test (forward + kills, a timeout costs as a loss).
    'selfplay-best-long-fwd': ('Self-play against the best copy, 180 s matches, faster wins pay more, forward reward and kills, '
                               'timeout costs as a loss', 6,
                               dict(r_forward=1., r_kill=0.05, terminal={'win': 1., 'loss': -1., 'timeout': -1.},
                                    recent_k=5, recent_share=0.80, T_max=180., win_speed_bonus=1.,
                                    gate=dict(every=250, n=40, threshold=0.55, best_share=0.5, older_share=0.25))),
    # Next (2026-12-29): the same as selfplay-best-long-fwd, but a win pays 5 (the agent pushes forward and never finishes).
    'selfplay-best-long-win5': ('Self-play against the best copy, 180 s matches, a win pays 5 and faster wins pay more, forward reward '
                                'and kills, timeout costs as a loss', 6,
                                dict(r_forward=1., r_kill=0.05, terminal={'win': 5., 'loss': -1., 'timeout': -1.},
                                     recent_k=5, recent_share=0.80, T_max=180., win_speed_bonus=1.,
                                     gate=dict(every=250, n=40, threshold=0.55, best_share=0.5, older_share=0.25))),
    # Next (2026-12-29): as selfplay-best-long-win5, but a copy becomes best when it pushes >= 0.5 rooms further on average
    # over 40 check matches and wins no fewer than it loses (every win/timeout-only check so far was 40/40 timeouts).
    'selfplay-best-rooms': ('Self-play against the best copy, a copy becomes best when it pushes 0.5 rooms further on average, '
                            '180 s matches, a win pays 5, forward reward and kills, timeout costs as a loss', 6,
                            dict(r_forward=1., r_kill=0.05, terminal={'win': 5., 'loss': -1., 'timeout': -1.},
                                 recent_k=5, recent_share=0.80, T_max=180., win_speed_bonus=1.,
                                 gate=dict(every=250, n=40, threshold=0.5, metric='rooms', best_share=0.5, older_share=0.25))),
    'selfplay-recent-decay': ('Self-play (recent 5 copies 80/20), forward decay 1->0 from Run C', 6,
                              dict(r_forward=1., r_kill=0.05, r_death=0.,
                                   terminal={'win': 1., 'loss': -1., 'timeout': -1.},
                                   recent_k=5, recent_share=0.80, match_offset=5000, decay_matches=1000,
                                   continue_from=dict(ckpt_path=RUN_C_CKPT, ckpt_sha256=RUN_C_CKPT_SHA,
                                                      pool_path=RUN_C_POOL, pool_sha256=RUN_C_POOL_SHA))),
}
STREAM_FIRST, STREAM_STARTS, GAME_IDS = 64, 3, 272


def apex_eps(width):
    """Fixed per-session exploration rates (Ape-X, Horgan et al. 2018): 0.4 ** (1 + 7 * i / (width - 1))."""
    return [0.4 ** (1 + 7 * i / (width - 1)) for i in range(width)] if width > 1 else [0.4]


def settings(option, start, width=2):
    if option in STREAM:
        if type(width) is not int or width < 1 or type(start) is not int or start not in range(STREAM_STARTS):
            raise ValueError('unknown random start or number of games')
        name, block, reward = STREAM[option]
        first = STREAM_FIRST + width * (STREAM_STARTS * block + start)
        if block == 5:  # the sessions 38-61 of the finished 8-session runs
            first = 38 + width * start
        elif block == 6:  # selfplay-forward: dedicated block of 80 games (192-271)
            first = 192 + width * start
        limit = 62 if block == 5 else (272 if block == 6 else 192)
        if first + width > limit:
            raise ValueError('not enough games for this width and random start')
        cfg = dict(dict(run_name=f'{name}, {width} sessions', option=option, seed=start, random_start=start,
                          instances=list(range(first, first + width)), games_per_run=width, r_kill=0.05, r_death=0.,
                          r_forward=0., hold=1, terminal={'win': 1., 'loss': -1., 'timeout': -1.}), **reward)
        if cfg.pop('apex_eps', False):
            cfg['session_eps'] = apex_eps(width)
        return cfg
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
    wide = f'-w{width}' if width > 2 or option in STREAM else ''
    return f"{cfg['option']}{wide}-s{cfg['random_start']}"


def match_row(cfg, iid, rec):
    if iid not in cfg['instances']:
        raise ValueError('game does not belong to this run')
    return {**rec, 'run_name': cfg['run_name'], 'option': cfg['option'],
            'random_start': cfg['random_start'], 'game_instance': iid,
            'match_number': rec['episode_id'], 'kills': rec['kills_ours'],
            'deaths': rec['kills_theirs'], 'return': rec['return_total']}
