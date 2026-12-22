# 雾夜两仪无炮

**可从 2022 旗开始自己打。** 本仓提供雾夜无尽（Fog Endless）的[原生存档和选卡清单](scenarios/2022/README.md)。打法还在研究中，没有自动出牌或评分程序。

## 在 WSL2 开局

准备 x86-64 WSL2 或 Linux、能运行 `docker info` 的本机 Docker、Bash、curl，以及自己的原版英文 1.0.0.1051 游戏 ZIP。无需解压。首次下载约 651 MiB，建议预留 5 GiB。

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/pvz-agent-lab/fe-liangyi/main/install.sh | bash
```

安装器自动安装或复用 [PvZ API v0.3.1](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.3.1)，从[固定提交](https://github.com/pvz-agent-lab/fe-liangyi/tree/cef7c052299b73ac00f660971809c51cb2a96bf5/scenarios/2022)取得两个场景文件并校验摘要。可以重复运行。看到 `"start_flags":2022` 表示场景已就绪。

改成实际的 WSL 游戏路径。**每次独立调用都先回到同一目录。已有对局时跳过 play。**

```bash
cd "$HOME/pvz-games/fe-liangyi-2022"
./pvz play --game "/mnt/c/Users/你的用户名/Downloads/Plants_vs._Zombies_1.0.0.1051_EN.zip" --scenario scenarios/2022/scenario.json --seed random
./pvz observe --brief
```

- `play` 应返回 `ok=true`、`flags=2022`、`boundary.phase=fight`。记下 `seed` 和 `context`。简报里确认 `sun=9990`，用 `zombie_type_names` 看选卡时的明牌。
- 卡槽从 1 开始，依次是冰、模仿冰、核、樱、椒、南瓜、荷叶、小喷、三叶、窝瓜。用 `./pvz observe` 查每株植物、僵尸和卡槽。
- 一轮结束以 `outcome=round_complete` 且 `flags=2024` 为准。第 20 波开始时还在战斗。结束后用 `./pvz close` 关闭本局。

## 试招与回档

以下是可选的操作示例。按实际局面决定是否出牌，每步检查 JSON 回执。若要保留试招结果，跳过 checkout。

```bash
./pvz advance 1100
./pvz checkpoint capture --name opening
./pvz plant 1 1 4
./pvz advance 300
./pvz observe --brief
./pvz checkout opening
./pvz checkpoint release opening
```

## 打法研究

1. 先看 [双冰 C2 基准策略](base.md)，弄清本轮预期操作和额外干预的边界。
2. 再看 [实战复盘](review.md)，从刷新倒计时和目标状态判断何时偏离计划。
3. [与 PvZ API 的接口讨论](interfaces.md) 区分复现一次操作与重新运行策略。

复盘时区分三件事。**约定**描述想怎么打，**观察**描述这一局发生的事，**假设**需要从同一局面做对照。后两者不能直接改写基准策略。
