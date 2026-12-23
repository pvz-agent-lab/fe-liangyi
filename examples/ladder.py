"""Replay a privately supplied operation prefix and compare fixed continuations."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from pvz_control import Client, ControlError
from .native_opening import SCENE, check

PREFIX = 'a3c425aefecedc321395bccaec138726d3d3ac31ef3cc7e53bf0db38887dbeb8'
PARENT = 'ceba5d4e715078b45cd6335c4b099d366b2dbe9b42d4e4bf5353932a27427219'
CASES = [(ice, doom, 'base') for ice in (51115, 50474, 50650, 50745, 50915)
         for doom in (True, False)] + [(51215, True, 'base'), (51215, True, 'retry'),
                                       (50474, True, 'pepper'), (50474, False, 'pepper'),
                                       (50474, True, 'delay-doom')]


def prefix(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = [tuple(int(r[k]) for k in ('tick', 'slot', 'row', 'col'))
                for r in csv.DictReader(f) if int(r['seq']) <= 6584
                and r['op'] == 'commit.plant' and r['result'] == 'ok']
    encoded = json.dumps(rows, separators=(',', ':')).encode()
    check(hashlib.sha256(encoded).hexdigest() == PREFIX, 'not the audited prefix')
    return rows


def suffix(ice, doom, variant):
    actions = [(ice, 1, 6, 1), (50865, 6, 5, 2), (51245, 8, 6, 1), (52645, 8, 6, 1),
               (52795, 5, 1 if variant == 'pepper' else 6, 2), (52795, 4, 5, 4),
               (53364, 7, 4, 7), (53364, 2, 6, 4), (53914, 6, 4, 6),
               (55239, 8, 2, 3), (55764, 7, 3, 4), (55764, 3, 3, 4),
               (56164, 1, 2, 3), (56364, 0, 0, 0)]
    if doom:
        actions.append((52200 if variant == 'delay-doom' else 50745, 3, 2, 4))
    if variant == 'retry':
        actions.append((56216, 1, 2, 3))
    return sorted(actions, key=lambda a: a[0])


def compare(client, rows):
    current = client.create(233026638, scenario=SCENE)
    sid, lease = current['session_id'], current['lease']

    def write(op, *args):
        nonlocal current
        current = op(sid, *args, at=current['at'], lease=lease)

    def tick():
        return current['boundary']['tick']

    def play(actions, variant):
        nonlocal current
        rejected = []
        for i, (t, slot, row, col) in enumerate(actions):
            if i % 10 == 0:
                client.request('lease.renew', session=sid, at=current['at'], lease=lease)
            while t > tick():
                try:
                    write(client.advance, min(t - tick(), 3000))
                except ControlError as e:
                    if e.code != 'game_lost' or not e.reply.get('checkout_allowed'):
                        raise
                    current = e.reply
                    return rejected
            if not slot:
                continue
            columns = [2, 4, 6, 7, 8, 9, 5, 3, 1] if variant == 'pepper' and slot == 5 else [col]
            for c in columns:
                try:
                    write(client.plant, slot, row, c)
                    break
                except ControlError as e:
                    if variant == 'prefix' or e.code not in ('invalid_target', 'card_unavailable'):
                        raise
                    rejected.append((t, slot, row, c, e.code))
        return rejected

    try:
        play(rows, 'prefix')
        check(tick() == 50460 and current['state_hash'] == PARENT, 'prefix diverged')
        write(client.capture)
        checkpoint = current['checkpoint']
        for case in CASES:
            write(client.checkout, checkpoint)
            check(current['state_hash'] == PARENT, 'restore diverged')
            rejected = play(suffix(*case), case[2])
            print(json.dumps(dict(case=case, tick=tick(), phase=current['boundary']['phase'],
                                  wave=client.observe(sid)['observation']['wave'], rejected=rejected)),
                  flush=True)
        write(client.checkout, checkpoint)
        write(client.release, checkpoint)
    finally:
        # Use only this session's last confirmed boundary. Never retry an ambiguous write.
        write(client.close)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ops', type=Path)
    parser.add_argument('--socket', required=True)
    args = parser.parse_args()
    with Client(args.socket) as client:
        compare(client, prefix(args.ops))
