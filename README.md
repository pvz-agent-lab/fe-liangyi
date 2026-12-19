# fe-liangyi · 雾夜两仪无炮

FE 指雾夜（Fog Endless）。本仓维护两仪的打法草案和离线复盘工具。工具读取已有轨迹，无需启动游戏或 Daemon。双冰 C2 仍是讨论稿，尚无可加载策略。

1. 先看 [双冰 C2 基准策略](base.md)，弄清本轮预期操作和额外干预的边界。
2. 再看 [实战复盘](review.md)，从刷新倒计时和目标状态判断何时偏离计划。
3. [与 pvz-control 的接口讨论](interfaces.md) 区分复现一次操作与重新运行策略。

复盘时区分三件事。**约定**描述想怎么打，**观察**描述这一局发生的事，**假设**需要从同一局面做对照。后两者不能直接改写基准策略。

## 复现两组实录

需要 Python 3.10 以上。[pvz-control](https://github.com/pvz-agent-lab/pvz-control/tree/7edaa315ba2862e6cd088158129f7c702f8a229c) 提供轨迹 Reader 和[两份实录](https://github.com/pvz-agent-lab/pvz-control/tree/7edaa315ba2862e6cd088158129f7c702f8a229c/tests/fixtures/trajectory)，[pvz-events](https://github.com/pvz-agent-lab/pvz-events/tree/1566afc67055baaf92c755f5a8bb7e5318c31087) 提供独立的事件规则。`fe-liangyi` 同时使用两个包。建议在虚拟环境中操作。

只安装复盘工具时，在本仓根目录运行 `python -m pip install -r requirements.txt`。该文件固定经过验证的两个上游提交。安装后可在任意位置运行 `liangyi-review 文件路径 --branch 分支名`。

若要复现两组实录，可把上面三个仓库的对应版本放在同一目录下。已有相邻源码时，在 `fe-liangyi` 根目录直接从本地安装。

```sh
python -m pip install ../pvz-control ../pvz-events .
```

安装后运行以下命令。若实录另存，请替换两个文件路径并为测试设置 `PVZ_SAMPLE_DIR`。

```sh
python -X utf8 -m fe_liangyi.review ../pvz-control/tests/fixtures/trajectory/recovery.pvz --branch b1
python -X utf8 -m fe_liangyi.review ../pvz-control/tests/fixtures/trajectory/hammer.pvz --branch keep --compare shovel --zombie 3749380103
python -m unittest discover -s tests -v
```

- 第一条命令读取调整路线及其共享前缀。默认波长目标取自本仓的双冰 C2 约定，可用 `--target-cs` 改变。目标只影响偏差，波首倒计时推算的波末独立计算。
- 第二条命令从共同父帧开始逐支复盘。两支必须引用同一父帧，且起点能观察到指定的巨人。按僵尸实例筛选举锤和死亡状态，按南瓜实例计算观测到的净减量，主动铲除另列。血量变化不能确定攻击者。
- 两条复盘命令都可加 `--json` 查看规则版本、时间精度与原始帧引用。观测有缺口时保留缺口，不跨缺口推算冰卡等待等时长。没有观测到起始边界的波次不计算完整波长。

示例预期值和战术问题见 [实战复盘](review.md)。[pyproject.toml](pyproject.toml) 声明支持的依赖范围，安装包不含原始会话和实录。
