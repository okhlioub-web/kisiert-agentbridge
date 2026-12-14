"""Compare direct model calls with AgentBridge using a harmless fixture."""
import argparse
import json
import platform
import statistics
import time

from kisiert_agentbridge.core import BridgeError, prepare, validate_response
from kisiert_agentbridge.server import backend


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', required=True)
    parser.add_argument('--bridge', default='http://127.0.0.1:8010/v1')
    parser.add_argument('--model', required=True)
    parser.add_argument('--runs', type=int, default=10)
    parser.add_argument('--label', default='', help='Backend version and model quantization')
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('--runs must be positive')

    import os

    endpoints = {
        'direct': backend(args.backend, 120, os.getenv('KISIERT_BACKEND_API_KEY')),
        'bridge': backend(args.bridge, 120, None),
    }
    rows = {name: [] for name in endpoints}
    for index in range(-1, args.runs):
        expected = f'fixture-{index}'
        request = {
            'model': args.model, 'temperature': 0, 'max_tokens': 128,
            'messages': [{'role': 'user', 'content': f'Call record_label once with label {expected}.'}],
            'tool_choice': 'required',
            'tools': [{'type': 'function', 'function': {
                'name': 'record_label', 'description': 'Record a synthetic label for a test.',
                'parameters': {'type': 'object', 'properties': {'label': {'type': 'string'}},
                               'required': ['label'], 'additionalProperties': False},
            }}],
        }
        validators, choice = prepare(request)
        order = list(endpoints) if index % 2 == 0 else list(reversed(endpoints))
        for name in order:
            started = time.monotonic()
            try:
                response = endpoints[name]('/chat/completions', request)
                error = validate_response(response, validators, choice, parallel=False)
                outcome = 'invalid' if error else 'wrong_label'
                if error is None:
                    call = response['choices'][0]['message']['tool_calls'][0]
                    if json.loads(call['function']['arguments'])['label'] == expected:
                        outcome = 'correct'
            except BridgeError:
                outcome = 'http_error'
            if index >= 0:
                rows[name].append({'outcome': outcome, 'ms': round((time.monotonic() - started) * 1000, 2)})
    summary = {}
    for name, records in rows.items():
        correct = [row['ms'] for row in records if row['outcome'] == 'correct']
        summary[name] = {'correct': len(correct), 'median_success_ms': statistics.median(correct) if correct else None}
    print(json.dumps({'platform': platform.platform(), 'model': args.model, 'label': args.label,
                      'runs': args.runs, 'summary': summary, 'samples': rows}, indent=2))
    return 0 if all(value['correct'] for value in summary.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
