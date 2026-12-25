# 监视器事件审计

以 [版本表](sleep.json) 中的 Git 对象复核父关系、sleep.ltl、sleep.c、生成头、跟踪接口、Kconfig 和 include/rv/ltl_monitor.h。每一处原子写入的版本、行号、处理函数、目标及赋值表达式见 [逐原子表](atoms.csv)。逐对读取 git diff 与提交说明，原件及完整消息留在私有目录。

|版本对|实物变化与评价范围|
|---|---|
|[L1](https://github.com/torvalds/linux/commit/00f0dadde8c5036fe6462621a6920549036dce70)|将 epoll_wait 纳入允许理由，新增 syscall 入口位，退出复位。旧式没有此位。区分时让 EPOLL_WAIT 单独提供允许理由。|
|[L2](https://github.com/torvalds/linux/commit/42545589e36390e74a848c517a62eafaa6b8526c)|提交意图是改善错误触发时的诊断上下文。旧 sched_wakeup 的 task 上发 WAKE，新 sched_exit_tp 在 current 上发 SCHEDULE_IN，均为脉冲。两者可与允许唤醒异序，保留两位。|
|[L3](https://github.com/torvalds/linux/commit/8fc4e16c75c012c93721a5b87f35d9f7e198dd01)|旧入口采集 MONOTONIC 和 TAI，新入口采集 REALTIME，仍检查 ABSTIME。提交说明提及 BOOTTIME 等其他时钟。窄域仅作反事实控制，广域另有非单热赋值。|
|[L4](https://github.com/torvalds/linux/commit/28e68d3cdc8adf6215e6334222b710d07fb1c1c5)|目标改为用户线程，移除内核线程的若干例外、迁移与 RCU 标记、kthread 停止唤醒。初始化由任务标志设置新条件。广域未把旧版缺席信号赋假，未强加跨版本互补。补全已知新前件。|

每个监视器面向任务。RT 在更新时由 rt_or_dl_task 取值。TASK_INTERRUPTIBLE 与 TASK_RUNNING 分别涉及 SLEEP 和 ABORT_SLEEP。唤醒者中断上下文、NMI、任务优先级通过 sched_waking 对目标任务发脉冲。阻塞锁跟随 contention_begin/end。系统调用在进入时按参数设置时钟位并更新，等待和 PI 锁随命令更新，退出清位。初始化的未知量只在有证据处转为已知。ltl_atom_set 直接置位，update 抓取当前属性并尝试启动或验证，pulse 随后反置并再验证。一个程序事件可能涉及多个模型步骤。

六个固定版本在该目录均无 sleep_kunit.c。[导航版本测试](https://github.com/torvalds/linux/blob/a79543c10b2022bbe6bc557a4c2f945f3b959e9e/kernel/trace/rv/monitors/sleep/sleep_kunit.c) 第 12–55 行给出两段模拟前缀。前者设置实时优先级，进入 REALTIME nanosleep 并在进入中断睡眠处期望反应。后者进入 FUTEX_WAIT，睡眠后由较低优先级唤醒，在调度返回处期望反应。两者从模拟任务创建起就缺少与六个原版本完全对应的已知原子序列。L2 提交中的现场栈也没有从任务建立起的完整历史。没有可重建的真实闭合事件记录，真实训练词 0，窄程序域 B 为 NOT_ESTABLISHED。所有正式 Linux 词与反例仅按布尔源规约解释。
