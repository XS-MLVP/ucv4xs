
# NewPipelineConnectPipe 设计规格

## 范围与退出条件

依据 NewPipelineConnectPipe/README.md，本次仅验 public-9b0eeb0a5 DefaultConfig 的固定整数流水寄存级，top 无可调参数。输入清单见 results/input_inventory.json，工程从 env/__init__.py 和 tests 接入。design.md 的 public-e716c7658 实例仅作历史定位，verification.md 为未实现草稿。chisel.md 提供同版设计意图，缺父级接线及独立生产协议。

核对单槽接收、保持、消费、替换与取消，重点防止复位或冲刷后旧事务重现、同拍丢新项和十五字段错位。实际端口缺 ready 和 isOlder，父级调度、背压、年龄仲裁、指令编码合法性和 ALU 运算不作本级结论。

目标为全部必测行为与关键并发均有实际采样和独立比较，检查正反对照，逐项审查行、分支、翻转缺口。硬件通过要求本版真实全量回归全部必测通过、限时义务清零、合法域与判据有独立支持且无未决必测缺口。报告可如实交付 FAIL 或 INCOMPLETE，列出节点、证据、缺项及关闭办法。当前尚未验证。

clock、reset、io_in_valid、io_rightOutFire、io_isFlush 为一位输入，io_out_valid 为一位输出。io_in_bits 到 io_out_bits 按位透传 ctrl 下 fuType/32、fuOpType/12、rfWen/1、ftqIdx_flag/1、ftqIdx_value/6、ftqOffset/5，data 下 src_0、src_1、imm 各64、pc/50、nextPcOffset/7，robIdx 下 flag/1、value/8、isFormer/1 和 toRF_pdest/8。装入后 valid=1，保持时 valid 不变，单独消费和取消后 valid=0，撤销复位不会自行恢复。无效数据不判。以接受拍标识事务。假设上游仅在空槽或消费时发新项，下游仅对有效项报告消费。满槽强写与空消费仅作端口压力。复位异步性来自 RTL，通用 connect 的 left.fire 在本实例如何化简仍需父级证据。

```yaml
kind: design
dut: NewPipelineConnectPipe
behavior_groups:
  - {"id":"FG-LOAD","behavior":"新事务占槽并完整传递，消费旧项同拍可补入","source":"NewPipelineConnectPipe/chisel.md#connect","responsibility":"本层负责新事务占槽并完整传递，消费旧项同拍可补入，父级提供合法许可和事件","requirements":["FC-LOAD"]}
  - {"id":"FG-HOLD","behavior":"无事件时保留旧项或维持空槽","source":"NewPipelineConnectPipe/chisel.md#connect","responsibility":"本层负责无事件时保留旧项或维持空槽，父级提供合法许可和事件","requirements":["FC-HOLD"]}
  - {"id":"FG-POP","behavior":"单独消费只撤销当前项且不重复输出","source":"NewPipelineConnectPipe/chisel.md#connect","responsibility":"本层负责单独消费只撤销当前项且不重复输出，父级提供合法许可和事件","requirements":["FC-POP"]}
  - {"id":"FG-KILL","behavior":"复位或冲刷取消全部有效义务，压过写入","source":"NewPipelineConnectPipe/chisel.md#connect","responsibility":"本层负责复位或冲刷取消全部有效义务，压过写入，父级提供合法许可和事件","requirements":["FC-KILL"]}
requirements:
  - {"id":"FC-LOAD","statement":"新事务占槽并完整传递，消费旧项同拍可补入","precondition":"无取消，输入有效且空槽或旧项消费","observation":"io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","timing":"clock 上升沿前观察旧项，沿后检查新状态","basis":"inferred","source":"NewPipelineConnectPipe/chisel.md#connect","next_action":"补充同版整数区接线和消费许可、取消优先级协议后重启核对"}
  - {"id":"FC-HOLD","statement":"无事件时保留旧项或维持空槽","precondition":"无取消、无输入且无消费","observation":"io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","timing":"clock 上升沿前观察旧项，沿后检查新状态","basis":"inferred","source":"NewPipelineConnectPipe/chisel.md#connect","next_action":"补充同版整数区接线和消费许可、取消优先级协议后重启核对"}
  - {"id":"FC-POP","statement":"单独消费只撤销当前项且不重复输出","precondition":"槽满且仅 rightOutFire 有效","observation":"io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","timing":"clock 上升沿前观察旧项，沿后检查新状态","basis":"inferred","source":"NewPipelineConnectPipe/chisel.md#connect","next_action":"补充同版整数区接线和消费许可、取消优先级协议后重启核对"}
  - {"id":"FC-KILL","statement":"复位或冲刷取消全部有效义务，压过写入","precondition":"reset 或 isFlush 有效，允许碰撞输入","observation":"io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","timing":"高有效异步复位，冲刷在上升沿后生效","basis":"inferred","source":"NewPipelineConnectPipe/chisel.md#connect","next_action":"补充同版整数区接线和消费许可、取消优先级协议后重启核对"}
checkpoints:
  - {"id":"CK-LOAD","requirement":"FC-LOAD","stimulus":"空槽送A，再消费A并同拍送互补B","observation":"clock 上升沿前观察旧项，沿后检查新状态，io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","comparison":"按输入快照核对当沿后唯一新项及全部位，到期即判缺失，收尾排空，协议待确认"}
  - {"id":"CK-HOLD","requirement":"FC-HOLD","stimulus":"空满各停留多拍并扰动无效输入","observation":"clock 上升沿前观察旧项，沿后检查新状态，io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","comparison":"逐拍与未消费队首或空状态比较，到期即判缺失，收尾排空，协议待确认"}
  - {"id":"CK-POP","requirement":"FC-POP","stimulus":"装入A后仅消费一次再空闲","observation":"clock 上升沿前观察旧项，沿后检查新状态，io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","comparison":"消费前核对队首，当沿后及后续空闲必须无效，到期即判缺失，收尾排空，协议待确认"}
  - {"id":"CK-KILL","requirement":"FC-KILL","stimulus":"有项时分别复位和冲刷，加入补入碰撞再恢复","observation":"高有效异步复位，冲刷在上升沿后生效，io_out_valid 和有效时 io_out_bits 全十五字段，下一空闲拍查残留","comparison":"取消后队列立即空，解除后无残留再检查新项，到期即判缺失，收尾排空，协议待确认"}
```
