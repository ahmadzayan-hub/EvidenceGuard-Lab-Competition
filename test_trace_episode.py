import json
import os
import unittest
from unittest.mock import patch

from trace_episode import run_trace, validate_capture, hosted_provider


class TraceTests(unittest.TestCase):
    def test_real_episode_has_one_linked_trace_without_network(self):
        with patch('socket.create_connection', side_effect=AssertionError('network forbidden')):
            report = run_trace(seed=100002, level='hard')
        self.assertTrue(report['capture_valid'])
        self.assertFalse(report['hosted_dashboard_validated'])
        self.assertFalse(report['hosted_evaluation_validated'])
        spans = report['spans']
        self.assertEqual(len(spans), 4)
        root = next(s for s in spans if s['parent_id'] is None)
        self.assertEqual({s['trace_id'] for s in spans}, {root['trace_id']})
        self.assertEqual({s['parent_id'] for s in spans if s != root}, {root['span_id']})
        self.assertNotIn('receipt', json.dumps(spans))
        self.assertEqual(report['evaluation']['reward'], 1)

    def test_wrong_decision_still_has_valid_format_but_fails_task(self):
        report = run_trace(seed=100002, level='hard', strategy='always_accept')
        self.assertTrue(report['capture_valid'])
        self.assertTrue(report['evaluation']['sdk_json_pass'])
        self.assertFalse(report['evaluation']['task_correct'])
        self.assertEqual(report['evaluation']['reward'], -1)

    def test_capture_rejects_missing_or_broken_parent(self):
        report = run_trace()
        self.assertFalse(validate_capture(report['spans'][:-1]))
        report['spans'][0]['parent_id'] = '0' * 16
        self.assertFalse(validate_capture(report['spans']))

    def test_capture_rejects_cross_trace_or_wrong_eval(self):
        report = run_trace()
        report['spans'][0]['trace_id'] = '1' * 32
        self.assertFalse(validate_capture(report['spans']))
        report = run_trace()
        evaluation = next(s for s in report['spans'] if s['name'] == 'evidenceguard.evaluate')
        evaluation['attrs']['task.correct'] = not evaluation['attrs']['task.correct']
        self.assertFalse(validate_capture(report['spans']))

    def test_missing_credentials_fail_before_register(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, 'FI_API_KEY and FI_SECRET_KEY'):
                hosted_provider()

    def test_invalid_strategy_or_difficulty(self):
        for kwargs in [{'strategy':'unknown'}, {'level':'unknown'}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                run_trace(**kwargs)

    def test_ambient_sampling_cannot_silently_drop_local_capture(self):
        with patch.dict(os.environ, {'OTEL_TRACES_SAMPLER':'always_off'}):
            self.assertTrue(run_trace()['capture_valid'])

    def test_futureagi_sdk_with_real_local_exporter(self):
        from fi_instrumentation import register
        from fi_instrumentation.fi_types import ProjectType
        from opentelemetry.sdk.trace.sampling import ALWAYS_ON
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
        exporter = InMemorySpanExporter()
        with patch('socket.create_connection', side_effect=AssertionError('network forbidden')):
            provider = register(project_name='evidenceguard-synthetic-test',
                                project_type=ProjectType.OBSERVE, sampler=ALWAYS_ON,
                                span_exporter=exporter, batch=False, verbose=False)
            try:
                report = run_trace(provider=provider)
                self.assertTrue(report['capture_valid'])
                self.assertEqual(len(exporter.get_finished_spans()), 4)
            finally:
                provider.shutdown()

    def test_hosted_endpoint_override_fails_before_register(self):
        with patch.dict(os.environ,{"FI_API_KEY":"synthetic-test","FI_SECRET_KEY":"synthetic-test","FI_TRACES_URL":"https://example.invalid"},clear=True):
            with self.assertRaisesRegex(ValueError,"unexpected endpoint"):
                hosted_provider()
