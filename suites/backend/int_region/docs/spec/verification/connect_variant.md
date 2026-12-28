
# NewPipelineConnectPipe 验证规格

按单槽事务历史区分空满、连续替换、停顿、消费及取消恢复。以全零、全一和不等字段抽样宽数据，识别卡位和串线。停顿时改变无效输入以识别误写，取消后另送新值识别旧项复活。model 保留输入事务，checker 逐拍比较，覆盖按四种事件采样。无效负载无协议意义。全部待测，父级许可和异步时序需同版独立协议复核。

```yaml
kind: verification
dut: NewPipelineConnectPipe
scenarios:
  - {"id":"S-LOAD","requirement":"FC-LOAD","stimulus":"复位释放后上游以 io_in_valid 配合 io_in_bits 在上升沿送数，下游以 io_rightOutFire 单拍消费。空槽送A，再消费A并同拍送互补B","expected":"按输入快照核对当沿后唯一新项及全部位，到期即判缺失，收尾排空，协议待确认","oracle":"依据 chisel.md#connect 意图建立单槽事务守恒模型，仅由输入历史推演，生产协议待证","completion":"接收端每个上升沿后比较 io_out_valid 与有效的 io_out_bits，消费沿前核旧项，末项消费或取消后再空闲一拍不得重现","status":"active"}
  - {"id":"S-HOLD","requirement":"FC-HOLD","stimulus":"复位释放后上游以 io_in_valid 配合 io_in_bits 在上升沿送数，下游以 io_rightOutFire 单拍消费。空满各停留多拍并扰动无效输入","expected":"逐拍与未消费队首或空状态比较，到期即判缺失，收尾排空，协议待确认","oracle":"依据 chisel.md#connect 意图建立单槽事务守恒模型，仅由输入历史推演，生产协议待证","completion":"接收端每个上升沿后比较 io_out_valid 与有效的 io_out_bits，消费沿前核旧项，末项消费或取消后再空闲一拍不得重现","status":"active"}
  - {"id":"S-POP","requirement":"FC-POP","stimulus":"复位释放后上游以 io_in_valid 配合 io_in_bits 在上升沿送数，下游以 io_rightOutFire 单拍消费。装入A后仅消费一次再空闲","expected":"消费前核对队首，当沿后及后续空闲必须无效，到期即判缺失，收尾排空，协议待确认","oracle":"依据 chisel.md#connect 意图建立单槽事务守恒模型，仅由输入历史推演，生产协议待证","completion":"接收端每个上升沿后比较 io_out_valid 与有效的 io_out_bits，消费沿前核旧项，末项消费或取消后再空闲一拍不得重现","status":"active"}
  - {"id":"S-KILL","requirement":"FC-KILL","stimulus":"复位释放后上游以 io_in_valid 配合 io_in_bits 在上升沿送数，下游以 io_rightOutFire 单拍消费。有项时分别复位和冲刷，加入补入碰撞再恢复，reset 高电平与 io_isFlush 单拍分开施加","expected":"取消后队列立即空，解除后无残留再检查新项，到期即判缺失，收尾排空，协议待确认","oracle":"依据 chisel.md#connect 意图建立单槽事务守恒模型，仅由输入历史推演，生产协议待证","completion":"接收端每个上升沿后比较 io_out_valid 与有效的 io_out_bits，消费沿前核旧项，末项消费或取消后再空闲一拍不得重现","status":"active"}
behavior_matrix:
  - {"id":"M-LOAD-VALID","scenario":"S-LOAD","checkpoint":"CK-LOAD","outcome":"有效位当拍与单槽占用一致且无重复","status":"planned"}
  - {"id":"M-LOAD-DATA","scenario":"S-LOAD","checkpoint":"CK-LOAD","outcome":"有效时十五字段逐位等于所属事务","status":"planned"}
  - {"id":"M-HOLD-VALID","scenario":"S-HOLD","checkpoint":"CK-HOLD","outcome":"有效位当拍与单槽占用一致且无重复","status":"planned"}
  - {"id":"M-HOLD-DATA","scenario":"S-HOLD","checkpoint":"CK-HOLD","outcome":"有效时十五字段逐位等于所属事务","status":"planned"}
  - {"id":"M-POP-VALID","scenario":"S-POP","checkpoint":"CK-POP","outcome":"有效位当拍与单槽占用一致且无重复","status":"planned"}
  - {"id":"M-POP-DATA","scenario":"S-POP","checkpoint":"CK-POP","outcome":"有效时十五字段逐位等于所属事务","status":"planned"}
  - {"id":"M-KILL-VALID","scenario":"S-KILL","checkpoint":"CK-KILL","outcome":"有效位当拍与单槽占用一致且无重复","status":"planned"}
  - {"id":"M-KILL-DATA","scenario":"S-KILL","checkpoint":"CK-KILL","outcome":"有效时十五字段逐位等于所属事务","status":"planned"}
```
