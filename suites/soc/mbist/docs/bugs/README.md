# 问题汇总

同一问题保留稳定 ID；当前状态由 open/closed 目录决定。

<!-- ucv:bugs:start -->

由 `ucv docs --write` 生成；目录表示当前处理状态，版本结论见各记录。

当前工程基线：`public-9b0eeb0a5`。未复验项不继承历史通过结论。

## 未解决（7）

| ID | 问题 | 类型 | 本基线结论 | 关闭原因 |
|---|---|---|---|---|
| [MBISTPIPE-ALL-REVOKE-STUCK](open/MBISTPIPE-ALL-REVOKE-STUCK.md) | MbistPipeFrontend 撤销 all/req 后仍保持全选读写使能 | investigation | 未解决 | — |
| [MBISTPIPE-BACK-TO-BACK-WRONG-DATA](open/MBISTPIPE-BACK-TO-BACK-WRONG-DATA.md) | MbistPipeFrontend 背靠背第二笔请求在 ack 拍返回零而非目标标记 | investigation | 未解决 | — |
| [MBISTPIPE-ILLEGAL-ARRAY-ACK](open/MBISTPIPE-ILLEGAL-ARRAY-ACK.md) | MbistPipeFrontend 对非法阵列号仍锁存请求并可能被未选 ack 确认 | investigation | 未解决 | — |
| [MBISTPIPE-PIPE-SWITCH-STALE-RETURN](open/MBISTPIPE-PIPE-SWITCH-STALE-RETURN.md) | MbistPipeFrontend 从 p0 切换 p2 时 ack 拍未携带当前返回标记 | investigation | 未解决 | — |
| [MBISTPIPE-RESET-RETURN-LEAK](open/MBISTPIPE-RESET-RETURN-LEAK.md) | MbistPipeFrontend 复位后仍暴露复位前捕获的流水线返回标记 | investigation | 未解决 | — |
| [MBISTPIPE-REVOKE-WRITEEN-LEAK](open/MBISTPIPE-REVOKE-WRITEEN-LEAK.md) | MbistPipeFrontend 写请求撤销后 pipeline10_writeen 仍保持 | investigation | 未解决 | — |
| [MBISTPIPE-UNSELECTED-ACK-COMPLETE](open/MBISTPIPE-UNSELECTED-ACK-COMPLETE.md) | MbistPipeFrontend 当前请求被未选流水线 ack 提前完成 | investigation | 未解决 | — |

## 已关闭（0）

暂无登记条目。

<!-- ucv:bugs:end -->
