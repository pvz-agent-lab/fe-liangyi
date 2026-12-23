"""Check three independent sessions from the native save on a dedicated daemon."""
import argparse
import hashlib
import json
from pathlib import Path

from pvz_control import Client

SCENE = Path(__file__).resolve().parents[1] / 'scenarios/2022/scenario.json'
SAVE = SCENE.with_name('game1_14.dat')
SHA = '86a94e250d5919afe65bf5c1b7544e21ff03192da446a1d264328ca72fad31b5'
DECK = [14, 63, 15, 2, 20, 30, 16, 8, 27, 17]


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(client, seed):
    r = client.create(seed, scenario=SCENE)
    sid, lease = r['session_id'], r['lease']
    try:
        obs = client.observe(sid)['observation']
        check(r['scenario']['save_sha256'] == SHA and r['scenario']['mode'] == 14,
              'wrong save or mode')
        check((r['boundary']['tick'], obs['wave'], r['flags'], obs['sun']) ==
              (1, 0, 2022, 9990), 'unexpected first fight frame')
        cards = [(c['slot'], c['type'], c['imitator']) for c in obs['cards']]
        check(cards == [(i, 48, 14) if v == 63 else (i, v, -1)
                        for i, v in enumerate(DECK, 1)], 'deck mismatch')
        board = sorted((p['row'], p['col'], p['type'], p['hp']) for p in obs['plants'])
        types = [p[2] for p in board]
        check((len(types), types.count(16), types.count(30)) == (26, 8, 6), 'layer mismatch')
        hashes = [r['state_hash']]
        for op, args in [(client.advance, (654,)), (client.plant, (2, 6, 1)),
                         (client.advance, (445,))]:
            r = op(sid, *args, at=r['at'], lease=lease)
            hashes.append(r['state_hash'])
        return board, obs['zombie_types'], hashes
    finally:
        client.close(sid, at=r['at'], lease=lease)


def exercise(client):
    before = [p.read_bytes() for p in (SCENE, SAVE)]
    check(hashlib.sha256(before[1]).hexdigest() == SHA, 'unexpected input')
    first, repeat, other = [run(client, s) for s in (233026638, 233026638, 1773310299)]
    check(first == repeat, 'same-seed replay mismatch')
    check(first[0] == other[0] and first[1] != other[1], 'seed comparison failed')
    check(before == [p.read_bytes() for p in (SCENE, SAVE)], 'inputs modified')
    return dict(sessions=3, same_seed=True, same_board=True, different_types=True,
                inputs_unchanged=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket', required=True)
    with Client(parser.parse_args().socket) as client:
        print(json.dumps(exercise(client)))
