import unittest
from tools import baseline_runs as runs


class BaselineNames(unittest.TestCase):
    def test_labels_and_games(self):
        games = []
        paths = set()
        for start in (0, 1):
            for option, name, death in [('base-death-cost', 'Baseline: death costs 0.05', -0.05),
                                        ('base-death-free', 'Baseline: death free', 0.)]:
                cfg = runs.settings(option, start)
                self.assertEqual((cfg['run_name'], cfg['r_death']), (name, death))
                self.assertEqual(cfg['terminal'], {'win': 1., 'loss': -1., 'timeout': -1.})
                self.assertEqual(cfg['r_kill'], 0.05)
                paths.add(runs.folder(option, start))
                games.extend(cfg['instances'])
                for iid in cfg['instances']:
                    rec = dict(episode_id=14, outcome='loss', kills_ours=3, kills_theirs=2, return_total=-.8)
                    row = runs.match_row(cfg, iid, rec)
                    self.assertEqual([row[k] for k in ('run_name', 'option', 'random_start', 'game_instance',
                                                      'match_number', 'outcome', 'kills', 'deaths', 'return')],
                                     [name, option, start, iid, 14, 'loss', 3, 2, -.8])
        self.assertEqual(sorted(games), list(range(8)))
        self.assertEqual(paths, {'base-death-cost-s0', 'base-death-cost-s1',
                                 'base-death-free-s0', 'base-death-free-s1'})

    def test_sixteen_starts_use_games_0_to_63_once(self):
        games = [i for o in runs.OPTIONS for s in range(runs.STARTS) for i in runs.settings(o, s)['instances']]
        self.assertEqual(sorted(games), list(range(64)))
        self.assertEqual(runs.settings('base-death-cost', 2)['instances'], [8, 9])
        self.assertEqual(runs.settings('base-death-free', 15)['instances'], [62, 63])
        self.assertEqual(runs.folder('base-death-free', 7), 'base-death-free-s7')

    def test_eight_games_per_run(self):
        games = [i for o in runs.OPTIONS for s in range(3) for i in runs.settings(o, s, 8)['instances']]
        self.assertEqual(len(set(games)), 48)
        self.assertTrue(set(games).isdisjoint({*range(10), 36, 37}))  # games of starts 0-2 with two games
        self.assertEqual(runs.folder('base-death-cost', 1, 8), 'base-death-cost-w8-s1')
        self.assertEqual(runs.settings('base-death-cost', 0, 2), runs.settings('base-death-cost', 0))
        for start, width in ((3, 8), (0, 3), (0, 0), (0, True)):
            with self.assertRaises(ValueError):
                runs.settings('base-death-cost', start, width)

    def test_reject_old_ids_or_wrong_game(self):
        for option, start in [('v12a', 0), ('v12b', 1), ('base-death-cost', 16), ('base-death-free', -1)]:
            with self.assertRaises(ValueError):
                runs.folder(option, start)
        with self.assertRaises(ValueError):
            runs.match_row(runs.settings('base-death-cost', 0), 7, {})
