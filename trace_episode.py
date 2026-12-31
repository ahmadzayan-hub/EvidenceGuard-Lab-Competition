"""Trace one synthetic ALK episode. Offline by default; hosted export is opt-in.

Sources:
https://opentelemetry.io/docs/languages/python/instrumentation/#creating-spans
https://docs.futureagi.com/reference/python/fi-instrumentation-otel/otel/register
"""
import argparse
import json
import os
import random
import re

from opentelemetry import context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from rl_lab import Lab, Policy, LEVELS, features


def hosted_provider():
    """Configure export only after an explicit CLI choice and credential preflight."""
    from hosted_smoke import hosted_config_error
    error=hosted_config_error()
    if error=='blocked_missing_credentials':
        raise ValueError('Hosted export requires FI_API_KEY and FI_SECRET_KEY in the environment')
    if error:
        raise ValueError('Hosted export rejects unexpected endpoint overrides')
    from fi_instrumentation import register
    from fi_instrumentation.fi_types import ProjectType
    return register(project_name='evidenceguard-synthetic', project_type=ProjectType.OBSERVE,
                    batch=False, verbose=False, set_global_tracer_provider=False, sampler=ALWAYS_ON)


def validate_capture(spans):
    """Verify capture structure and local scoring consistency, never hosted ingestion."""
    names = {'evidenceguard.episode', 'evidenceguard.lookup',
             'evidenceguard.submit', 'evidenceguard.evaluate'}
    if len(spans) != 4 or {s['name'] for s in spans} != names:
        return False
    roots = [s for s in spans if s['parent_id'] is None]
    if len(roots) != 1 or roots[0]['name'] != 'evidenceguard.episode':
        return False
    root = roots[0]
    if len({s['span_id'] for s in spans}) != 4:
        return False
    for span in spans:
        if (span['trace_id'] != root['trace_id'] or
                not re.fullmatch('[0-9a-f]{32}', span['trace_id']) or
                not re.fullmatch('[0-9a-f]{16}', span['span_id']) or
                not root['start_ns'] <= span['start_ns'] <= span['end_ns'] <= root['end_ns']):
            return False
        if span is not root and span['parent_id'] != root['span_id']:
            return False
    by_name = {s['name']: s for s in spans}
    lookup, submit, evaluation = [by_name['evidenceguard.' + n] for n in ('lookup', 'submit', 'evaluate')]
    if not lookup['end_ns'] <= submit['start_ns'] <= submit['end_ns'] <= evaluation['start_ns']:
        return False
    decision = submit['attrs'].get('decision.accepted')
    expected = evaluation['attrs'].get('reference.accepted')
    correct = evaluation['attrs'].get('task.correct')
    return (type(decision) is bool and type(expected) is bool and type(correct) is bool and
            correct == (decision == expected) and
            evaluation['attrs'].get('task.reward') == (1 if correct else -1) and
            submit['attrs'].get('format.is_json') is True)


def run_trace(seed=100002, level='hard', strategy='learned', provider=None):
    if level not in LEVELS or strategy not in ('learned', 'always_accept', 'always_reject'):
        raise ValueError('Unknown difficulty or strategy')
    # No global tracer configuration, environment-derived exporter or external calls in local mode.
    own_provider = provider is None
    if own_provider:
        provider = TracerProvider(sampler=ALWAYS_ON, resource=Resource({'service.name':'evidenceguard-lab',
                                                    'project_name':'evidenceguard-synthetic'}))
    capture = InMemorySpanExporter()
    processor = SimpleSpanProcessor(capture)
    provider.add_span_processor(processor)
    rng = random.Random(901)
    policy, training = Policy(), Lab()
    for i in range(900):
        policy.episode(training, i, LEVELS[i % 3], rng, True)
    env = Lab()
    claim = env.reset(seed=seed, level=level).state['claim']
    tracer = provider.get_tracer('evidenceguard.trace_episode', '2.2')
    # Explicit empty parent context keeps independent episodes out of an ambient trace.
    with tracer.start_as_current_span('evidenceguard.episode', context=context.Context()) as root:
        root.set_attributes({'synthetic':True, 'episode.seed':seed, 'episode.difficulty':level,
                             'policy.kind':strategy, 'training.trials':900})
        root.set_attribute('input.value', json.dumps(claim, sort_keys=True))
        with tracer.start_as_current_span('evidenceguard.lookup') as span:
            span.set_attribute('input.value', json.dumps({'source':claim['source']}))
            lookup = env.handle_tool_call({'name':'lookup','arguments':{'source':claim['source']}})
            # Capture only synthetic source content. The ephemeral control token is excluded.
            span.set_attribute('output.value', json.dumps({'record':lookup.result['record']}))
            span.set_attribute('tool.success', lookup.success)
        action = policy.choose(features(claim, lookup.result['record']), rng)
        if strategy != 'learned':
            action = strategy == 'always_accept'
        with tracer.start_as_current_span('evidenceguard.submit') as span:
            result = env.handle_tool_call({'name':'submit','arguments':{
                'accepted':action, 'receipt':lookup.result['receipt']}})
            span.set_attributes({'decision.accepted':action, 'tool.success':result.success,
                                 'format.is_json':result.result['sdk_json_pass']})
        reward = env.finish()
        # Ground truth enters the audit record only after the agent submits its decision.
        with tracer.start_as_current_span('evidenceguard.evaluate') as span:
            evaluation = {'reference.accepted':env._expected, 'task.correct':result.result['correct'],
                          'task.reward':reward, 'evaluation.origin':'local_synthetic_ground_truth'}
            span.set_attributes(evaluation)
        root.set_attribute('output.value', json.dumps({'accepted':action,'reward':reward}))
    flushed = provider.force_flush(timeout_millis=10000)
    spans = []
    for span in sorted(capture.get_finished_spans(), key=lambda s:s.start_time):
        spans.append({'name':span.name, 'trace_id':format(span.context.trace_id,'032x'),
                      'span_id':format(span.context.span_id,'016x'),
                      'parent_id':format(span.parent.span_id,'016x') if span.parent else None,
                      'start_ns':span.start_time, 'end_ns':span.end_time,
                      'attrs':dict(span.attributes), 'resource':dict(span.resource.attributes)})
    if own_provider:
        provider.shutdown()
    report = {'schema':'evidenceguard.local-otel-capture.v1', 'synthetic':True,
              'seed':seed, 'difficulty':level, 'strategy':strategy,
              'capture_valid':validate_capture(spans), 'flush_completed':bool(flushed),
              'hosted_dashboard_validated':False, 'hosted_evaluation_validated':False,
              'evaluation':{'sdk_json_pass':result.result['sdk_json_pass'],
                            'task_correct':result.result['correct'], 'reward':reward}, 'spans':spans}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=100002)
    parser.add_argument('--level', choices=LEVELS, default='hard')
    parser.add_argument('--strategy', choices=('learned','always_accept','always_reject'), default='learned')
    parser.add_argument('--hosted', action='store_true', help='Explicitly send synthetic spans to Future AGI')
    args = parser.parse_args()
    provider = None
    try:
        if args.hosted:
            provider = hosted_provider()
        report = run_trace(args.seed, args.level, args.strategy, provider)
        report['hosted_export_requested'] = args.hosted
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0 if report['capture_valid'] and report['flush_completed'] else 1
    finally:
        if provider is not None:
            provider.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
