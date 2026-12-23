"""Caller-owned comparison demo on a dedicated, idle PvZ API session controller."""
import argparse
import json
from pathlib import Path

from pvz_control import Client, ControlError
from .experiment import compare, run_policy

HERE = Path(__file__).resolve().parent
SCENE = HERE.parent / 'scenarios' / 'fe-2022.json'


def plan(name):
    return json.loads((HERE / 'plans' / (name + '.json')).read_text(encoding='utf-8'))


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def exercise(client):
    # Use the historical layout and seed only for this comparison fixture.
    root = client.create(1773310299, scenario=SCENE)
    sid, lease = root['session_id'], root['lease']
    parent = client.advance(sid, 1100, at=root['at'], lease=lease)

    def run(spec, target=0):
        now = client.observe(sid)
        check(now['state_hash'] == parent['state_hash'], 'not at the shared parent')
        report = compare(client, sid, spec, at=now['at'], lease=lease, target=target)
        check(report['returned_to_parent'] and report['selected_action'] is None, 'trial boundary')
        check('mt' not in report['observation_now'], 'unexpected private state')
        check(client.observe(sid)['state_hash'] == parent['state_hash'], 'parent mismatch')
        return report['teacher_futures']

    stages = run(plan('ice-doom-puff'), target=3749576708)
    hp = [stages[k]['target']['last_hp'] for k in 'AB']
    check(hp == [2700, 2640], 'target HP mismatch')
    check(all(stages[k]['target']['first_hammer_tick'] is None for k in 'AB'), 'unexpected hammer')
    # Check the high-level report against the corresponding protocol receipts.
    for arm in 'AB':
        for event in stages[arm]['events']:
            response = client.query(event['request_id'])['response']
            check(response['branch'] == stages[arm]['branch']
                  and response['receipt']['trace_sha256'] == event['trace_sha256'], 'trace mismatch')

    spec = plan('shovel-shell')
    shells = run(spec)
    check(not any(shells[k]['plant_changes'] for k in 'AB'), 'spurious HP drop')
    removed, = shells['B']['explicit_shell_removals']
    check((removed['row'], removed['col'], removed['hp_before']) == (5, 2, 4000), 'missing shovel')
    spec['intervention'] *= 2
    try:
        run(spec)
    except ControlError as exc:
        check(exc.code == 'no_pumpkin' and exc.reply.get('returned_to_parent'), 'failed recovery')
    else:
        raise RuntimeError('two removals unexpectedly succeeded')

    reactive = plan('pepper-watch')
    trial = run(reactive, target=3749576708)
    a, b = trial['A'], trial['B']
    check(a['policy_hash'] == b['policy_hash'], 'different base policies')
    check([d['elapsed'] for d in a['decisions'] if d['action']] == [900], 'expected pepper')
    check(not any(d['action'] for d in b['decisions']), 'unexpected pepper after freeze')
    shots = [trial[k]['continuation']['memory']['shots'] for k in 'AB']
    check(shots == [1, 0], 'memory shared between arms')
    check(not client.request('checkpoint.list', session=sid)['checkpoints'], 'capture leaked')

    saved = client.capture(sid, at=client.observe(sid)['at'], lease=lease)
    def play(cursor, **kwargs):
        return run_policy(client, sid, reactive, at=cursor['at'], lease=lease, **kwargs)

    split = play(saved, steps=963)
    check(split['continuation']['due'] == 1000, 'lost pending wait')
    try:
        play(split, arm='B', resume=split['continuation'])
    except ControlError as exc:
        check(exc.code == 'policy_error', 'wrong continuation error')
    else:
        raise RuntimeError('continuation was accepted for the other arm')
    resumed = play(split, resume=split['continuation'])
    check(resumed['state_hash'] == a['end_hash']
          and not any(d['action'] for d in resumed['decisions']), 'double fire or continuation drift')
    back = client.checkout(sid, saved['checkpoint'], at=resumed['at'], lease=lease)
    other = play(back, arm='B')
    check(other['state_hash'] == b['end_hash'], 'standalone intervention drift')
    back = client.checkout(sid, saved['checkpoint'], at=other['at'], lease=lease)
    check(back['state_hash'] == parent['state_hash'], 'lost parent')
    client.release(sid, saved['checkpoint'], at=back['at'], lease=lease)
    closed = client.close(sid, at=back['at'], lease=lease)
    return dict(seed=root['seed'], target_hp=hp, verified_shovel=removed['hp_before'],
                rejected_second_shovel=True, shots=shots, resumed=True, closed=closed['closed'],
                traces={k: [e['trace_sha256'] for e in stages[k]['events']] for k in 'AB'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket', required=True, help='Unix socket of a dedicated idle daemon')
    with Client(parser.parse_args().socket) as client:
        print(json.dumps(exercise(client), indent=2))
