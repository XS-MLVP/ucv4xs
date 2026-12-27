
# MbistIntfFrontend 设计规格

## 本轮范围与退出条件

MbistIntfFrontend/README.md 指定 public-9b0eeb0a5 DefaultConfig。以 results/input_inventory.json 登记的单文件 top 为对象，入口 env/__init__.py 和 tests。设计草稿的 public-e716c7658 实例只供定位，验证草稿无可继承结果。两份草稿均未提供本版协议。

按 RTL 端口暂推断无时钟复位的单路组合桥。MBIST 向 pipeline 0 送九个字段，反向返回 ack 和读数据。检查数组号 8 位、双地址各 10 位、使能掩码 76 位、双向数据各 192 位及单比特控制。重点防范高位截断、地址互换、控制误门控、返回串扰和旧值残留。按位宽构造二态压力，生产端许可、握手顺序仍待确认。父级调度、存储阵列效果及物理延迟由集成验证负责。

三个独立判据分别要求命令元组一致、载荷元组一致和返回元组一致。前向字段共用 mbist_ 输入前缀，输出只换为 toPipeline_0_，反向相反。相等按原始位向量定义，地址不换算单位，be 不按数据字节数重算。每次驱动对应一次观察，即便 req 或 ack 为零也检查透传假设。接口无事务编号，不据此推断接受、背压或取消语义。

目标是各字段稳定后全宽比较、各位双向翻转、独立变化和双向并发，逐项核对功能与原生覆盖缺口。报告可披露未完成项，列出实际运行、失败、未测范围和补证责任。硬件通过还要求设计方补齐本版接口映射、合法输入与采样合同，独立预期和正反对照成立，真实 DUT 必测场景全部比较完成且通过，覆盖目标达成，无未解释缺口。实测违约保留 FAIL，缺证保留 INCOMPLETE。本阶段尚未执行。

```yaml
kind: design
dut: MbistIntfFrontend
behavior_groups:
  - id: FG-FORWARD
    behavior: 请求控制与载荷同次送至唯一流水线入口
    source: MbistIntfFrontend/rtl/MbistIntfFrontend.sv#L27-35
    responsibility: 前端保持字段身份与精度，控制器决定操作许可，阵列执行访问
    requirements: [FC-CMD, FC-DATA]
  - id: FG-REVERSE
    behavior: 下游应答与读值返回控制器
    source: MbistIntfFrontend/rtl/MbistIntfFrontend.sv#L36-37
    responsibility: 前端传递响应，下游产生应答并负责读值内容，控制器解释完成
    requirements: [FC-RETURN]
requirements:
  - id: FC-CMD
    statement: mbist_array[7:0]、all、req、writeen、readen逐位同序传递，不因其他字段变化而门控或保留旧值
    precondition: 单路所有输入按声明宽度稳定驱动二态值，控制组合仅作端口压力，生产许可待定
    observation: toPipeline_0_ 同名选择与控制与本次输入逐位对照
    timing: 每次换向量组合求值稳定后立即采样，无时钟、复位或额外等待
    source: MbistIntfFrontend/rtl/MbistIntfFrontend.sv#L27-35
    basis: inferred
    next_action: 设计方提供 public-9b0eeb0a5 CMD 字段对应表、有效条件和采样时序，重启盘点后复核
  - id: FC-DATA
    statement: mbist_be[75:0]、addr[9:0]、addr_rd[9:0]、indata[191:0]逐位同序传递，不因其他字段变化而门控或保留旧值
    precondition: 单路所有输入按声明宽度稳定驱动二态值，控制组合仅作端口压力，生产许可待定
    observation: toPipeline_0_ 同名掩码、双地址和写数据与本次输入逐位对照
    timing: 每次换向量组合求值稳定后立即采样，无时钟、复位或额外等待
    source: MbistIntfFrontend/rtl/MbistIntfFrontend.sv#L31-35
    basis: inferred
    next_action: 设计方提供 public-9b0eeb0a5 DATA 字段对应表、有效条件和采样时序，重启盘点后复核
  - id: FC-RETURN
    statement: toPipeline_0_ack、toPipeline_0_outdata[191:0]逐位同序传递，不因其他字段变化而门控或保留旧值
    precondition: 单路所有输入按声明宽度稳定驱动二态值，控制组合仅作端口压力，生产许可待定
    observation: mbist_ack 和 mbist_outdata[191:0]与本次输入逐位对照
    timing: 每次换向量组合求值稳定后立即采样，无时钟、复位或额外等待
    source: MbistIntfFrontend/rtl/MbistIntfFrontend.sv#L36-37
    basis: inferred
    next_action: 设计方提供 public-9b0eeb0a5 RETURN 字段对应表、有效条件和采样时序，重启盘点后复核
checkpoints:
  - id: CK-CMD
    requirement: FC-CMD
    stimulus: 数组号逐位变化并独立切换四个控制位，限位宽内端口压力
    observation: 组合稳定后同次采集toPipeline_0_ 同名选择与控制及全部旁路输出
    comparison: 以驱动前保存的mbist_array[7:0]、all、req、writeen、readen为候选期望，逐字段全宽相等且其他输出对应各自输入，每向量恰一次快照，缺失或重复立即失败，待独立合同确认
  - id: CK-DATA
    requirement: FC-DATA
    stimulus: 读写地址取互补值，掩码与写数据遍历单热及其反码，限位宽内端口压力
    observation: 组合稳定后同次采集toPipeline_0_ 同名掩码、双地址和写数据及全部旁路输出
    comparison: 以驱动前保存的mbist_be[75:0]、addr[9:0]、addr_rd[9:0]、indata[191:0]为候选期望，逐字段全宽相等且其他输出对应各自输入，每向量恰一次快照，缺失或重复立即失败，待独立合同确认
  - id: CK-RETURN
    requirement: FC-RETURN
    stimulus: 应答独立翻转，返回数据与写值相异且覆盖最高位，限位宽内端口压力
    observation: 组合稳定后同次采集mbist_ack 和 mbist_outdata[191:0]及全部旁路输出
    comparison: 以驱动前保存的toPipeline_0_ack、toPipeline_0_outdata[191:0]为候选期望，逐字段全宽相等且其他输出对应各自输入，每向量恰一次快照，缺失或重复立即失败，待独立合同确认
```
