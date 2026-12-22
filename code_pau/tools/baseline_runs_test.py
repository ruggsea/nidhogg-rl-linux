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

    def test_reject_old_ids_or_wrong_game(self):
        for option, start in [('v12a', 0), ('v12b', 1), ('base-death-cost', 2)]:
            with self.assertRaises(ValueError):
                runs.folder(option, start)
        with self.assertRaises(ValueError):
            runs.match_row(runs.settings('base-death-cost', 0), 7, {})
