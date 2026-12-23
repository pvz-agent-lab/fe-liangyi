# 雾夜两仪无炮

[PvZ API](https://github.com/pvz-agent-lab/pvz-api) 提供观察、动作、推进和回档。两仪的选卡、节奏、干预和阵损评价由本仓定义。

FE 指雾夜（Fog Endless）。本仓维护[2022 旗开局存档](scenarios/2022/README.md)、两仪打法草案和离线复盘工具。开局材料可以独立交给在线 CLI，使用时无需安装复盘包。离线工具读取已有轨迹，无需启动游戏或 Daemon。双冰 C2 仍是讨论稿，尚无可加载策略。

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
3. [调用者示例与复验](interfaces.md) 说明如何通过公开控制原语比较两条路线和运行辣椒实验。示例不随离线复盘包安装。

复盘时区分三件事。**约定**描述想怎么打，**观察**描述这一局发生的事，**假设**需要从同一局面做对照。后两者不能直接改写基准策略。

## 复现两组实录

需要 Python 3.10 以上。[pvz-api](https://github.com/pvz-agent-lab/pvz-api/tree/db3c18c9cd7a2696f42ef410fcfd105ac88c04b0) 提供轨迹 Reader 和[两份实录](https://github.com/pvz-agent-lab/pvz-api/tree/db3c18c9cd7a2696f42ef410fcfd105ac88c04b0/tests/fixtures/trajectory)，[pvz-events](https://github.com/pvz-agent-lab/pvz-events/tree/4957178dd8ff00acaba77fdca0a2e823c8c6a9a7) 提供独立的事件规则。`fe-liangyi` 同时使用两个包。建议在虚拟环境中操作。

只安装复盘工具时，在本仓根目录运行 `python -m pip install -r requirements.txt`。该文件固定经过验证的两个上游提交。安装后可在任意位置运行 `liangyi-review 文件路径 --branch 分支名`。

若要复现两组实录，可把上面三个仓库的对应版本放在同一目录下。已有相邻源码时，在 `fe-liangyi` 根目录直接从本地安装。

```sh
python -m pip install ../pvz-api ../pvz-events .
```

安装后运行以下命令。若实录另存，请替换两个文件路径并为测试设置 `PVZ_SAMPLE_DIR`。

```sh
python -X utf8 -m fe_liangyi.review ../pvz-api/tests/fixtures/trajectory/recovery.pvz --branch b1
python -X utf8 -m fe_liangyi.review ../pvz-api/tests/fixtures/trajectory/hammer.pvz --branch keep --compare shovel --zombie 3749380103
python -m unittest discover -s tests -v
```

- 第一条命令读取调整路线及其共享前缀。默认波长目标取自本仓的双冰 C2 约定，可用 `--target-cs` 改变。目标只影响偏差，波首倒计时推算的波末独立计算。
- 第二条命令从共同父帧开始逐支复盘。两支必须引用同一父帧，且起点能观察到指定的巨人。按僵尸实例筛选举锤和死亡状态，按南瓜实例计算观测到的净减量，主动铲除另列。血量变化不能确定攻击者。
- 两条复盘命令都可加 `--json` 查看规则版本、时间精度与原始帧引用。观测有缺口时保留缺口，不跨缺口推算冰卡等待等时长。没有观测到起始边界的波次不计算完整波长。

示例预期值和战术问题见 [实战复盘](review.md)。[pyproject.toml](pyproject.toml) 声明支持的依赖范围，安装包不含原始会话和实录。
