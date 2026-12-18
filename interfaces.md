# 策略加载与 replay · 待讨论

## 目前可以复用什么

- [策略对象](https://github.com/pvz-agent-lab/pvz-control/blob/8df9afe1658146f22e7044db4eb8adb794de322d/pvz_control/policies.py) 已有初始化、观察、记忆和决策接口。SDK 接受策略实例，CLI 按名称、版本和参数解析，目前只认内置的 pepper-watch。
- [路线重放测试](https://github.com/pvz-agent-lab/pvz-control/blob/8df9afe1658146f22e7044db4eb8adb794de322d/tests/playback.py) 从指定种子开新副本，按序执行已确认的操作，逐段核对时钟和轨迹哈希。测试还包含路线专属的终局检查。
- [轨迹记录设计](https://github.com/pvz-agent-lab/design/blob/main/repos/trajectory-recorder/README.md) 描述通用边界、动作、分支和回执。跨仓可依赖的版本及读取接口仍需约定。

## 建议的分工

**运行策略**　两仪仓维护 base 的规则、版本和默认参数。建议由调用端从本地安装的策略包解析指定版本，让 CLI 与 SDK 得到同一实现。Daemon 继续接收通用操作。记录策略代码版本、参数、起点及续跑所需的记忆和下次决策点。

**重放动作**　从确定的起点按真实顺序执行已选动作和推进，保留同 tick 操作顺序、实际执行量、终局及每段核验信息。即使旧策略已卸载，也应能复核已选路线。重新运行策略是另一项测试，可比较首个决策分歧。

**离线复盘**　由通用读取接口提供带版本的边界、事件、动作与证据引用。两仪只解释节奏、控场和阵损。材料不足时保留未知，尤其要区分观察到举锤和确认落锤命中。

以上均为接口建议。加载方式、包名、事件字段和兼容承诺尚未冻结。
