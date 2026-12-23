# 同父对照与策略示例

实验代码放在 [examples](examples/experiment.py) 中，使用 pvz-api 的公开命令。具体辣椒规则在 [pepper_watch.py](examples/pepper_watch.py)。[三份计划](examples/plans)分别对照冰核与小喷、主动铲壳、冰冻与辣椒。它们用于复核接口和编排，不代表完整的双冰 C2 策略。

## 在独立的空闲服务上运行

在本仓的源码根目录操作。使用配套 pvz-control Python 包 0.2.0、pvz-events 0.1.1 及已经安装的 Go 程序与 Worker 镜像。下列验收固定 PvZ API v0.3.0 的程序与同版镜像，Python 依赖见根目录 requirements.txt。

```bash
python3 -m pip install -r requirements.txt
python3 -m unittest examples.test_experiment
run=$(mktemp -d /var/tmp/liangyi-XXXXXXXX)
echo "$run/control.sock"
pvz daemon --game "$GAME_ZIP" --state "$run/state" --socket "$run/control.sock"
```

在第二个终端进入同一仓库，传入刚才打印的完整 socket 路径。

```bash
python3 -m examples.native_opening --socket /path/to/control.sock
python3 -m examples.verify --socket /path/to/control.sock
```

[verify.py](examples/verify.py) 使用历史布局和固定种子新建专用局，比较两条试验路线，验证主动铲除、拒绝、两支记忆独立和中断续跑，成功后关闭游戏。若服务正忙，程序不会接管别人的局。验证异常时保留私有目录和请求日志，先核对原请求再处置现场。

## 迁移和边界

- 以前的 `client.compare(sid, plan, ...)` 改用 `examples.experiment.compare(client, sid, plan, ...)`。基准与干预由调用者指定。该过程会改变实际游戏，过轮或未知结果时不能假定已经回到父局面。
- 以前的 `client.run_policy(...)` 改用 `examples.experiment.run_policy(client, ...)`。每次决策读实际观察。分支记忆、计划版本和等待时间由示例程序保存。没有自动补壳或隐式干预。
- 从 pvz-events 获取窗口事实或离线事件。观测到举锤不足以判定命中，消失不直接计为损伤。核心位置、壳的价值、阳光损益及最终选择归任务。
- 重放只执行已确认输入并校验结果。重新运行策略还要恢复决策状态，分别报告首个操作和状态分歧。查看[离线复盘说明](README.md#复现两组实录)。
