
# perfEventsModule 设计规格

## 范围与退出条件

依据 perfEventsModule/README.md 选择 public-9b0eeb0a5 DefaultConfig 的 perfEventsModule 单实例。design.md 的 public-e716c7658 样本仅供定位。chisel.md 描述通用 CSR 意图，缺本版字段表和上游写许可协议。以 clock 上升沿的 reset、w_wen、64 位 w_wdata 和沿后 64 位 rdata 为边界。父级地址译码、权限、事件统计及溢出产生留给集成验证。

覆盖复位抢写、空闲保持、连续覆盖、事件及禁止位隔离、三个操作字段合法与保留编码混写、读掩码。重点排查整字误拒、错位及旧值残留。端口压力与生产可达分列。逐拍全字比较并用错误对照验证判别力，功能点逐项关联实际命中与检查，原生行、分支、翻转按配置核查缺口。

报告可披露 FAIL 或 INCOMPLETE。硬件通过要求当前真实全量运行中所有必测义务有独立依据、已观察且比较通过，覆盖达标且无未决必测项。缺字段定义时请设计负责人提供同版 CSR bundle、合法编码表及父级写协议后重启核对。当前尚未执行。

```yaml
kind: design
dut: perfEventsModule
behavior_groups:
  - id: FG-STATE
    behavior: 复位与写禁止优先级
    source: perfEventsModule/chisel.md#CSRModule
    responsibility: 本级CSR的复位与写禁止优先级，上游负责写许可
    requirements: [Q-RESET, Q-HOLD]
  - id: FG-WRITE
    behavior: 字段更新与局部拒写
    source: perfEventsModule/chisel.md#CSRModule
    responsibility: 本级CSR的字段更新与局部拒写，上游负责写许可
    requirements: [Q-DATA, Q-OP]
  - id: FG-READ
    behavior: 读出屏蔽
    source: perfEventsModule/chisel.md#CSRModule
    responsibility: 本级CSR的读出屏蔽，上游负责写许可
    requirements: [Q-MASK]
requirements:
  - id: Q-RESET
    statement: 异步置零且抢占写入
    precondition: reset=1，写使能任意，另在两时钟沿间断言并稳定后检查清零
    observation: rdata 全64位核对异步置零且抢占写入
    timing: clock 上升沿采样输入，沿后稳定时比较
    source: perfEventsModule/rtl/perfEventsModule.sv#reg_OF
    basis: inferred
    next_action: 请设计方提供9b0eeb0a5字段声明和写许可协议复核异步置零且抢占写入
  - id: Q-HOLD
    statement: 保持前一拍全部字段
    precondition: 复位后 reset=0 且 w_wen=0
    observation: rdata 全64位核对保持前一拍全部字段
    timing: clock 上升沿采样输入，沿后稳定时比较
    source: perfEventsModule/rtl/perfEventsModule.sv#reg_OF
    basis: inferred
    next_action: 请设计方提供9b0eeb0a5字段声明和写许可协议复核保持前一拍全部字段
  - id: Q-DATA
    statement: 覆盖低40位中四个十位事件段和高六位 OF 与禁止位
    precondition: reset=0 且 w_wen=1
    observation: rdata 全64位核对覆盖低40位中四个十位事件段和高六位 OF 与禁止位
    timing: clock 上升沿采样输入，沿后稳定时比较
    source: perfEventsModule/rtl/perfEventsModule.sv#reg_OF
    basis: inferred
    next_action: 请设计方提供9b0eeb0a5字段声明和写许可协议复核覆盖低40位中四个十位事件段和高六位 OF 与禁止位
  - id: Q-OP
    statement: 从位40起三个五位段各自接受0、1、2、4，其余保留各段原值
    precondition: 复位后非复位写入，各段独立解码
    observation: rdata 全64位核对从位40起三个五位段各自接受0、1、2、4，其余保留各段原值
    timing: clock 上升沿采样输入，沿后稳定时比较
    source: perfEventsModule/rtl/perfEventsModule.sv#reg_OPTYPE0
    basis: inferred
    next_action: 请设计方提供9b0eeb0a5字段声明和写许可协议复核从位40起三个五位段各自接受0、1、2、4，其余保留各段原值
  - id: Q-MASK
    statement: 读值位57至55恒零，其余反映更新后字段
    precondition: 复位后任意写或保持
    observation: rdata 全64位核对读值位57至55恒零，其余反映更新后字段
    timing: clock 上升沿采样输入，沿后稳定时比较
    source: perfEventsModule/rtl/perfEventsModule.sv#reg_OF
    basis: inferred
    next_action: 请设计方提供9b0eeb0a5字段声明和写许可协议复核读值位57至55恒零，其余反映更新后字段
checkpoints:
  - id: CK-RESET
    requirement: Q-RESET
    stimulus: 非零预装后复位并同拍写全一，reset=1，写使能任意
    observation: 每个上升沿稳定后采集完整 rdata，当拍缺样即失败
    comparison: 从输入历史维护字段表，异步置零且抢占写入，重组全字逐位比对并核对样本数，字段合同待确认
  - id: CK-HOLD
    requirement: Q-HOLD
    stimulus: 写入交错图案后禁写并反转数据，复位后 reset=0 且 w_wen=0
    observation: 每个上升沿稳定后采集完整 rdata，当拍缺样即失败
    comparison: 从输入历史维护字段表，保持前一拍全部字段，重组全字逐位比对并核对样本数，字段合同待确认
  - id: CK-DATA
    requirement: Q-DATA
    stimulus: 连续写不同事件编号及单热控制位，reset=0 且 w_wen=1
    observation: 每个上升沿稳定后采集完整 rdata，当拍缺样即失败
    comparison: 从输入历史维护字段表，覆盖四个低十位事件段和高六位 OF 与禁止位，重组全字逐位比对并核对样本数，字段合同待确认
  - id: CK-OP
    requirement: Q-OP
    stimulus: 预装不同合法值后混写3、4、31并轮换，复位后非复位写入，各段独立解码
    observation: 每个上升沿稳定后采集完整 rdata，当拍缺样即失败
    comparison: 从输入历史维护字段表，从位40起三个五位段各自接受0、1、2、4，其余保留各段原值，重组全字逐位比对并核对样本数，字段合同待确认
  - id: CK-MASK
    requirement: Q-MASK
    stimulus: 仅翻转保留位并穿插邻位写入，复位后任意写或保持
    observation: 每个上升沿稳定后采集完整 rdata，当拍缺样即失败
    comparison: 从输入历史维护字段表，读值位57至55恒零，其余反映更新后字段，重组全字逐位比对并核对样本数，字段合同待确认
```
