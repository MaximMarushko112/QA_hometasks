"""Синтетические unit-фикстуры проверяют анализатор, не являются замерами сервера."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from analyze import analyze, metric, render_report
from monitor import docker_sample, memory_bytes


def summary_fixture():
    m = {'load_origin_ms': {'values': {'value': 1000000}}}
    for i in range(1, 6):
        suffix = f'{{stage:s{i},window:steady}}'
        m['load_duration' + suffix] = {'values': {'med': 1, 'p(95)': 20, 'p(99)': 30}}
        m['load_http_failed' + suffix] = {'values': {'rate': 0}}
        m['checks' + f'{{phase:load,stage:s{i},window:steady}}'] = {'values': {'rate': 1}}
        m['load_requests' + suffix] = {'values': {'count': 240}}
    return {'metrics': m, 'profile': {'rates': [10, 20, 30, 40, 50], 'stageSeconds': 25,
                                    'settleSeconds': 5, 'steadySeconds': 20, 'verifyOnly': False}}


class AnalyzerTests(unittest.TestCase):
    def test_metric_tag_order_is_irrelevant(self):
        s = {'metrics': {'m{b:two,a:one}': {'values': {'rate': .5}}}}
        self.assertEqual(metric(s, 'm', a='one', b='two'), {'rate': .5})

    def test_docker_memory_units(self):
        self.assertEqual(memory_bytes('1.5MiB / 512MiB'), 1.5 * 1024**2)
        self.assertEqual(memory_bytes('500MB / 1GB'), 500 * 10**6)
        self.assertIsNone(memory_bytes('unknown'))

    def test_docker_stats_accepts_plain_and_terminal_wrapped_json(self):
        raw = '{"CPUPerc":"42.50%","MemUsage":"100MiB / 512MiB"}'
        for line in (raw, f'\x1b[2J\x1b[H{raw}\x1b[K\n'):
            sample = docker_sample(line, 123)
            self.assertEqual(sample['epoch'], 123)
            self.assertEqual(sample['cpu_percent'], 42.5)
            self.assertEqual(sample['memory_bytes'], 100 * 1024**2)

    def test_stats_are_joined_by_stage_time_and_transition_is_excluded(self):
        samples = [{'epoch': 1004, 'cpu_percent': 99, 'memory_bytes': 1},
                   {'epoch': 1005, 'cpu_percent': 45, 'memory_bytes': 1024},
                   {'epoch': 1025, 'cpu_percent': 70, 'memory_bytes': 1}]
        result = analyze(summary_fixture(), samples)
        self.assertEqual(result['rows'][0]['cpu']['avg'], 45)
        self.assertEqual(result['rows'][0]['actual_rps'], 12)
        self.assertTrue(result['rows'][0]['slo'])

    def test_strict_slo_boundaries(self):
        for key, field, value in [('load_duration{stage:s1,window:steady}', 'p(95)', 150),
                                  ('load_http_failed{stage:s1,window:steady}', 'rate', .01),
                                  ('checks{phase:load,stage:s1,window:steady}', 'rate', .99)]:
            s = summary_fixture()
            s['metrics'][key]['values'][field] = value
            self.assertFalse(analyze(s)['rows'][0]['slo'])

    def test_partial_docker_samples_do_not_count_toward_use_coverage(self):
        samples = [{'epoch': 1005, 'cpu_percent': 0, 'memory_bytes': None},
                   {'epoch': 1006, 'cpu_percent': float('nan'), 'memory_bytes': 1024},
                   {'epoch': 1007, 'cpu_percent': 10, 'memory_bytes': 1024}]
        row = analyze(summary_fixture(), samples)['rows'][0]
        self.assertEqual(row['server_samples'], 1)
        self.assertEqual(row['cpu']['avg'], 10)
        self.assertEqual(row['memory']['avg'], 1024)

    def test_missing_origin_cannot_create_capacity_report(self):
        s = summary_fixture()
        del s['metrics']['load_origin_ms']
        with self.assertRaises(ValueError):
            analyze(s)

    def test_native_data_without_limits_never_becomes_confirmed_capacity(self):
        report = render_report(analyze(summary_fixture()), {})
        self.assertIn('неполный/проверочный', report)
        self.assertIn('Максимальный RPS по заданию не подтверждён', report)
        self.assertNotIn('**Наибольшая подтверждённая нагрузка', report)

    def test_verify_only_flag_overrides_apparent_resource_metadata(self):
        result = analyze(summary_fixture())
        result['profile']['verifyOnly'] = True
        for row in result['rows']:
            row['server_samples'] = 5
        report = render_report(result, {'limits_verified': True, 'k6_exit': 0})
        self.assertNotIn('**Наибольшая подтверждённая нагрузка', report)

    def test_passing_window_is_reported_despite_earlier_underdelivery(self):
        s = summary_fixture()
        s['metrics']['load_requests{stage:s1,window:steady}']['values']['count'] = 200
        s['metrics']['load_requests{stage:s2,window:steady}']['values']['count'] = 480
        s['metrics']['load_duration{stage:s3,window:steady}']['values']['p(95)'] = 250
        samples = [{'epoch': 1005 + stage * 25 + sample, 'cpu_percent': 20, 'memory_bytes': 1024}
                   for stage in range(5) for sample in range(3)]
        report = render_report(analyze(s, samples), {'limits_verified': True, 'k6_exit': 99})
        self.assertIn('нагрузка в стабильном окне — 24.0 RPS', report)
        self.assertIn('На ступени 3 с целью 36.0 RPS', report)
        self.assertIn('Ступени 1 не выполнили все критерии', report)


if __name__ == '__main__':
    unittest.main()
