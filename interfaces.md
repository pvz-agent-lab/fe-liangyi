# 策略加载与 replay · 待讨论

## 目前可以复用什么

- [策略对象](https://github.com/pvz-agent-lab/pvz-control/blob/8df9afe1658146f22e7044db4eb8adb794de322d/pvz_control/policies.py) 已有初始化、观察、记忆和决策接口。SDK 接受策略实例，CLI 按名称、版本和参数解析，目前只认内置的 pepper-watch。
- [路线重放测试](https://github.com/pvz-agent-lab/pvz-control/blob/8df9afe1658146f22e7044db4eb8adb794de322d/tests/playback.py) 从指定种子开新副本，按序执行已确认的操作，逐段核对时钟和轨迹哈希。测试还包含路线专属的终局检查。
- [公共轨迹协议](https://github.com/pvz-agent-lab/pvz-control/blob/7edaa315ba2862e6cd088158129f7c702f8a229c/trajectory.md) 描述通用边界、动作、分支和回执。[复盘工具](fe_liangyi/review.py) 通过 `pvz_control.trajectory.Recording.open(path).branch(name)` 读轨迹，再调用独立仓库 [pvz-events](https://github.com/pvz-agent-lab/pvz-events) 的 `analyze` 获取带证据的事件和覆盖情况。

## 建议的分工

**运行策略**　两仪仓维护 base 的规则、版本和默认参数。建议由调用端从本地安装的策略包解析指定版本，让 CLI 与 SDK 得到同一实现。Daemon 继续接收通用操作。记录策略代码版本、参数、起点及续跑所需的记忆和下次决策点。

**重放动作**　从确定的起点按真实顺序执行已选动作和推进，保留同 tick 操作顺序、实际执行量、终局及每段核验信息。即使旧策略已卸载，也应能复核已选路线。重新运行策略是另一项测试，可比较首个决策分歧。

**离线复盘**　当前工具把已观察的波首、刷新变化和用冰时机与两仪的节奏目标对照。举锤案例从共同父帧开始，按指定实例查询观察状态。材料不足时保留未知，尤其要区分观察到举锤和确认落锤命中。调用示例见 [README](README.md#复现两组实录)。

策略加载方式仍待讨论。离线复盘只依赖公开的轨迹和事件包，不读取 Daemon 的会话目录或测试脚本内部格式。
