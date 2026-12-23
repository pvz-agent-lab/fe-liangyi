"""用公开轨迹和事件规则离线复盘两仪的节奏，或对照同父分支的举锤与壳损。"""

import argparse
import json
from pathlib import Path

from pvz_control.trajectory import Recording
from pvz_events import analyze


ICE, DOOM, PAD, PUMPKIN, IMITATOR = 14, 15, 16, 30, 48
GIANTS = (23, 32)
DEFAULT_TARGET_CS = 2500


def rhythm(branch, target_cs=DEFAULT_TARGET_CS):
    """按观察到的相邻波首计算波长。每次种冰只消费同槽位上次出牌后的就绪证据。"""
    if target_cs <= 0:
        raise ValueError("波长目标必须为正数")
    waves, jumps, plants, ices, gaps = [], [], [], [], []
    start = None
    full, usable, active = {}, {}, {}
    for event in analyze(branch).events:
        kind, data = event.kind, event.data
        if kind == "gap":
            gaps.append(event.as_dict())
            missing = set(data["fields"])
            if missing & {"wave", "refresh"}:
                start = None
            if missing & {"cards", "plants"}:
                full.clear()
                usable.clear()
            if missing & {"plants", "zombies"}:
                active.clear()
        elif kind == "wave_start":
            if start and data["wave"] == start.data["wave"] + 1:
                length = event.tick - start.tick
                predicted = start.tick + start.data["refresh"]
                waves.append(dict(wave=start.data["wave"], start=start.as_dict(),
                                  end=event.as_dict(), length_cs=length,
                                  target_delta_cs=length - target_cs, predicted_end=predicted,
                                  early_cs=predicted - event.tick))
            start = event
        elif kind == "refresh_jump":
            jumps.append(event.as_dict())
        elif kind in ("card_full", "card_usable", "plant"):
            card = (data["slot"], data["type"], data.get("imitator"))
            if kind == "card_full":
                full[card] = event.as_dict()
                usable.pop(card, None)
                continue
            if kind == "card_usable":
                usable[card] = event.as_dict()
                continue
            charged = full.pop(card, None)
            ready = usable.pop(card, None)
            if data["type"] in (PAD, DOOM):
                plants.append(event.as_dict())
            if data["type"] == ICE or (data["type"] == IMITATOR and data.get("imitator") == ICE):
                ice = dict(plant=event.as_dict(), full=charged, usable=ready,
                           wait_cs=event.tick - ready["tick"] if ready else None,
                           transform=None, effect=None, effect_wave_start=None, offset_cs=None)
                ices.append(ice)
                if data["id"] is not None:
                    active[data["id"]] = ice
        elif kind == "transform" and data["type"] == ICE:
            ice = active.pop(data["from_id"], None)
            if ice:
                ice["transform"] = event.as_dict()
                active[data["id"]] = ice
        elif kind == "ice_effect":
            ice = active.pop(data["id"], None)
            if ice:
                ice["effect"] = event.as_dict()
                if start:
                    ice["effect_wave_start"] = start.as_dict()
                    ice["offset_cs"] = event.tick - start.tick
    return dict(branch=branch.branch_id, target_cs=target_cs, waves=waves,
                refresh_jumps=jumps, pad_and_doom=plants, ice=ices, gaps=gaps)


def _arm(branch, zombie):
    report = analyze(branch, target=zombie, start=branch.parent)
    observations = {kind: dict(status=report.status(kind), events=[])
                    for kind in ("hammer_observed", "death_observed", "hammer_hit", "damage_source")}
    changes, removals, gaps = {}, [], []
    for event in report.events:
        data = event.data
        if event.kind in observations:
            observations[event.kind]["events"].append(event.as_dict())
        elif event.kind == "gap":
            gaps.append(event.as_dict())
        elif event.kind == "shovel" and data["type"] == PUMPKIN:
            removals.append(event.as_dict())
        elif event.kind == "hp_change" and data["type"] == PUMPKIN:
            changes.setdefault(data["id"], []).append(event.as_dict())

    shells = []
    missing_hp = any("plants" in gap["data"]["fields"] for gap in gaps)
    for shell_id, events in changes.items():
        first, last = events[0]["data"], events[-1]["data"]
        loss = None if missing_hp else first["before"] - last["after"]
        shells.append(dict(id=shell_id, row=first["row"], col=first["col"],
                           net_loss=loss, changes=events))
    end = next(branch.frames(start=branch.tip))
    return dict(branch=branch.branch_id, tip=branch.tip.as_dict(), end_tick=end.tick,
                plants_collected="plants" in branch.coverage()["state"],
                observations=observations, shells=shells, removals=removals, gaps=gaps)


def compare(a, b, zombie):
    """只比较两个实际共享父边界的后缀。主动铲除单独列出。"""
    if a.branch_id == b.branch_id or a.parent is None or a.parent != b.parent:
        raise ValueError("对照需要两个不同且具有同一父帧的分支")
    parent = next(a.frames(start=a.parent))
    if "zombies" not in parent.state:
        raise ValueError("共同父帧缺少僵尸采样，无法核实举锤目标")
    target = next((z for z in parent.state["zombies"] if z["id"] == zombie), None)
    if target is None or target["type"] not in GIANTS:
        raise ValueError(f"共同父帧未观察到巨人实例 {zombie}")
    return dict(zombie=zombie, parent=a.parent.as_dict(), parent_tick=parent.tick,
                lane=target["lane"], hp=target["hp"], arms=[_arm(a, zombie), _arm(b, zombie)])


def _tick(event):
    return event["tick"] if event else "未知"


def rhythm_lines(report):
    yield f"{report['branch']} · 双冰 C2 · 波长目标 {report['target_cs']} cs"
    for wave in report["waves"]:
        yield (f"W{wave['wave']}  {_tick(wave['start'])} → {_tick(wave['end'])}，"
               f"波长 {wave['length_cs']} cs，距目标 {wave['target_delta_cs']:+d} cs，"
               f"波首倒计时预计 {wave['predicted_end']}，提前量 {wave['early_cs']} cs")
    if not report["waves"]:
        yield "没有可计算完整波长的相邻波首"
    for event in report["refresh_jumps"]:
        d = event["data"]
        yield (f"W{d['wave']}  {d['before_tick']} → {event['tick']}，"
               f"刷新倒计时 {d['before']} → {d['after']}")
    for event in report["pad_and_doom"]:
        d = event["data"]
        yield f"{event['tick']}  {d['row']}-{d['col']} 种下{'荷叶' if d['type'] == PAD else '核'}"
    for ice in report["ice"]:
        white = ice["plant"]["data"]["type"] == IMITATOR
        wait = f"{ice['wait_cs']} cs" if ice["wait_cs"] is not None else "未知"
        line = (f"{'模仿冰' if white else '原版冰'}  冷却计数到顶 {_tick(ice['full'])}，"
                f"可用标志置位 {_tick(ice['usable'])}，种下 {_tick(ice['plant'])}，就绪后等待 {wait}")
        if white:
            line += f"，变身 {_tick(ice['transform'])}"
        line += f"，推断生效 {_tick(ice['effect'])}"
        if ice["effect_wave_start"]:
            wave = ice["effect_wave_start"]["data"]["wave"]
            line += f"（W{wave} +{ice['offset_cs']} cs）"
        yield line
    if report["gaps"]:
        yield "存在观测缺口，未跨缺口计算波长、等待或生效偏移"


def compare_lines(report):
    statuses = {"confirmed": "已确认", "excluded": "可排除",
                "not_collected": "未知（未采集）", "gap": "未知（观测有缺口）"}
    labels = {"hammer_observed": "观察到举锤", "death_observed": "观察到死亡状态",
              "hammer_hit": "落锤命中", "damage_source": "伤害来源"}
    yield (f"同父对照 · 起点 {report['parent_tick']} · {report['lane']} 路巨人 "
           f"{report['zombie']} · {report['hp']} HP")
    if report["arms"][0]["end_tick"] != report["arms"][1]["end_tick"]:
        yield "两支的观测时长不同，不能直接比较累计阵损"
    for arm in report["arms"]:
        yield f"{arm['branch']}  观察至 {arm['end_tick']}"
        for kind, query in arm["observations"].items():
            result = statuses[query["status"]]
            if query["events"]:
                event = query["events"][0]
                result = f"{event['tick']}" + ("（起点已观察到）" if event["data"].get("at_start") else "")
            yield f"  {labels[kind]}  {result}"
        for shell in arm["shells"]:
            loss = shell["net_loss"] if shell["net_loss"] is not None else "未知"
            yield f"  {shell['row']}-{shell['col']} 南瓜观测净减 {loss} HP"
        for event in arm["removals"]:
            d = event["data"]
            yield f"  {event['tick']} 主动铲除 {d['row']}-{d['col']} 南瓜，铲前 {d['hp_before']} HP"
        if not arm["plants_collected"]:
            yield "  壳损未知（未采集植物状态）"
        if arm["gaps"]:
            yield "  存在观测缺口"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="封存的公共轨迹文件")
    parser.add_argument("--branch", required=True, help="要复盘的分支")
    parser.add_argument("--target-cs", type=int, default=DEFAULT_TARGET_CS, help="战术波长目标，默认 2500 cs")
    parser.add_argument("--compare", help="与本分支同父的另一支，进入举锤对照模式")
    parser.add_argument("--zombie", type=int, help="对照模式的僵尸实例 ID")
    parser.add_argument("--json", action="store_true", help="输出含事件证据的 JSON")
    args = parser.parse_args(argv)
    if (args.compare is None) != (args.zombie is None):
        parser.error("--compare 和 --zombie 必须一起使用")
    try:
        record = Recording.open(args.recording)
        branch = record.branch(args.branch)
        if args.compare is not None:
            report = compare(branch, record.branch(args.compare), args.zombie)
            lines = compare_lines(report)
        else:
            report = rhythm(branch, args.target_cs)
            lines = rhythm_lines(report)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else "\n".join(lines))


if __name__ == "__main__":
    main()
