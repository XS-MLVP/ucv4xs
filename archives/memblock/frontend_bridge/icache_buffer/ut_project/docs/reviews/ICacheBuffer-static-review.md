
# ICacheBuffer 静态候选审查

## 审阅范围与依据

本审查对照 `ut_project/docs/spec/design/ICacheBuffer.md` 与 `ut_project/results/input_inventory.json` 已盘点的 6 份 RTL/源文件，逐份核对控制、状态、位宽、时序与并发。设计规格中的行为要求仍为 inferred/open；候选状态只反映静态证据，本阶段不运行 DUT，也不生成波形或 Bug 证据。

## 逐源与待确认事项

A/D 通道均为两级 2 项 FIFO 串联；静态审阅确认握手、指针、满空判断、位域拼接与顶层连接一致，未发现可证伪的 RTL 缺陷候选。设计规格中已登记的观察与合同残余仍待独立合同确认和后续动态验证，不能当作已验证结论。

```yaml
kind: static_review
dut: ICacheBuffer
sources:
  - path: ICacheBuffer/ICacheBuffer.sv
    review: 逐行核对 L2-L36 顶层端口与 L60-L163 四个 Queue2 连接。A 通道 nodeOut_a_q 固定 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、mask=32'hFFFFFFFF、data=256'h0、corrupt=1'h0，source/address/user_alias 直连，第二级参数透传后由 auto_out_a_ready 驱动 deq_ready；D 通道 nodeIn_d_q 级联 nodeIn_d_q_1，第一级 enq_ready 接 auto_out_d_ready，第二级 deq_ready 固定 1'h1，L156-L159 的 param/size/sink 为 unused。握手均接线到对端 enq_ready/deq_valid，未见漏接或位宽裁剪；D 第二级满不可达与 A 总容量 4 项属结构推断，已在设计规格按 inferred/open 记录。本文件未发现可证伪的 RTL 缺陷候选。
  - path: ICacheBuffer/Queue2_TLBundleA_7.sv
    review: 核对 L75-L155：1 bit 入/出指针与 maybe_full 构成 2 项 FIFO；ptr_match/empty/full、do_enq=~full&io_enq_valid、do_deq=io_deq_ready&~empty、do_enq!=do_deq 时更新 maybe_full 均符合标准队列语义，1 bit 指针减 1 等价于翻转；L84-L98 异步复位清零三个寄存器且 RAM 内容不复位。RAM 写地址=enq_ptr、读地址=deq_ptr，满时禁入且空时禁出，因此同拍读写不会访问同一地址。L132-L142 的 358 bit 拼接与 L146-L155 切片逐字段核对一致（4+3+3+4+48+2+5+32+256+1=358）。未发现控制、状态、位宽或并发缺陷；满队列同拍出队时 enq_ready 仍为 0 的单拍气泡属标准 Queue2 行为，吞吐时序要求仍为 inferred。
  - path: ICacheBuffer/Queue2_TLBundleD_7.sv
    review: 核对 L71-L147：与 A 队列同构的 2 项 FIFO，握手、满空、maybe_full 更新和异步复位逻辑一致；L128-L136 的 281 bit 拼接与 L140-L147 切片逐字段一致（4+2+3+4+10+1+256+1=281）。顶层第二级 deq_ready 恒 1 使第二级至多驻留 1 项、结构上不会 full，故第一级 enq_ready 恒高、总在途至多 2 项，与设计规格推断一致。未发现可证伪的 RTL 缺陷候选。
  - path: ICacheBuffer/ram_2x281.sv
    review: 核对 L60-L91：2 项 281 bit 存储，W0_clk 上升沿且 W0_en 有效时写入 Memory[W0_addr]，R0_data 组合读取 Memory[R0_addr]，R0_clk/R0_en 未参与逻辑属 firtool 生成形式。初始化块边界与位宽自洽。L59 的 VCS coverage exclude_file 仅影响原生覆盖采集，需在覆盖阶段按实际 CoverageInfo 核对而不是跳过。未发现功能缺陷。
  - path: ICacheBuffer/ram_2x358.sv
    review: 核对 L60-L91：2 项 358 bit 存储，写入与组合读取语义同 ram_2x281；初始化循环按 384 bit 随机源写入后截取 358 bit。L59 的 coverage exclude_file 仅影响原生覆盖采集。未发现功能缺陷。
  - path: ICacheBuffer/MemBlock.scala
    review: 核对 L292-L315：ICacheBufferImpl 对 A 通道 out.a <> BufferParams.default(BufferParams.default(in.a))、对 D 通道 in.d <> BufferParams.default(BufferParams.default(out.d))，与生成 RTL 每通道两级 Queue2 的结构一致；L292 注释所述 L1I$-L2 路径三重缓冲（本模块两级、L2Top 一级）与本模块边界相符。未发现职责边界或连接缺陷。
candidates: []
```

## 后续实验与残余

- 本阶段没有可证伪的静态 RTL 候选，保留 `candidates: []`，不制造 Bug 或波形占位。
- 设计规格中按 inferred/open 保留的事项（A 字段常量与 mask/data 观察盲区、D param/size/sink 未导出、D 无 ready 的逐拍输出语义、A 容量与满条件、D 满状态不可达、在途复位合同）均需独立合同确认及后续阶段的合法激励、独立判据和动态证据；本阶段不将其记为已验证。
- ram_2x281/ram_2x358 的 coverage exclude_file 注释需在覆盖阶段以实际 CoverageInfo 结果核对。
