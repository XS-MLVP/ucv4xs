from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


def level_bins():
    return {
        "l0": Bin.values(0),
        "l1": Bin.values(1),
        "l2": Bin.values(2),
        "l3": Bin.values(3),
    }

COV_READ_DEF = CoverGroupDef(
    "COV-READ",
    (
        CoverPointDef(
            "slot_event",
            {
                "accept": Bin.values("accept"),
                "busy_offer": Bin.values("busy_offer"),
                "release": Bin.values("release"),
                "reset_first_accept": Bin.values("reset_first_accept"),
                "overlap_reject": Bin.values("overlap_reject"),
                "orphan_d": Bin.values("orphan_d"),
            },
            source="event",
            iff=Iff(
                "event",
                (
                    "accept",
                    "busy_offer",
                    "release",
                    "reset_first_accept",
                    "overlap_reject",
                    "orphan_d",
                ),
            ),
            description=(
                "[CK-ENV] (FC-BUS/COV-READ) 单槽入口事件：Q.valid&Q.ready 接受、槽忙时 Q.valid 等待且 Q.ready=0、"
                "R.valid&R.ready 消费后释放、复位释放后首个无冲刷上升沿接受、复位或冲刷与 Q 重叠不建立存活请求、"
                "无对应未答 M 的 D 不计入；观察 Q.valid/Q.ready、Q.ready 次拍恢复、R.valid/R.ready、io_mem_resp_valid 与 reset/flush"
            ),
        ),
        CoverPointDef(
            "handshake_channel",
            {
                "m": Bin.values("m"),
                "b": Bin.values("b"),
                "br": Bin.values("br"),
                "r": Bin.values("r"),
            },
            source="channel",
            iff=Iff.equals("event", "handshake"),
            description=(
                "[CK-ENV] (FC-BUS/COV-READ) M/B/BR/R 仅在 valid 与 ready 同沿交接的通道事件；"
                "观察各通道握手沿及等待期间载荷稳定"
            ),
        ),
        CoverPointDef(
            "hgatp_mode",
            {
                "mode9": Bin.values("mode9"),
                "non9": Bin.values("non9"),
            },
            source="mode",
            iff=Iff.equals("event", "walk"),
            description=(
                "[CK-ADDR] (FC-PATH/COV-READ) hgatp_mode=9 与非 9 模式的根/非根地址与 F 旁带观察；"
                "观察 io_csr_hgatp_mode、io_pmp_req_bits_addr、io_mem_req_bits_addr、io_refill_req_info_vpn/source/level"
            ),
        ),
        CoverPointDef(
            "walk_kind",
            {
                "root": Bin.values("root"),
                "nonroot": Bin.values("nonroot"),
            },
            source="walk_kind",
            iff=Iff.equals("event", "walk"),
            description=(
                "[CK-ADDR] 根访问（hgatp_ppn 低两位与 G 位拼接）与非根续查（36 位基页号、G 层字段与三零）地址；"
                "观察 io_pmp_req_bits_addr 与 io_mem_req_bits_addr"
            ),
        ),
        CoverPointDef(
            "start_level",
            {
                "l0": Bin.values(0),
                "l1": Bin.values(1),
                "l2": Bin.values(2),
                "l3": Bin.values(3),
            },
            source="start_level",
            iff=Iff.equals("event", "walk"),
            description=(
                "[CK-ADDR] 由 hgatp_mode 与 l1Hit/l2Hit/l3Hit 决定的起始层 0–3；"
                "观察 Q 接受后首个保护采样/M 拍呈现的层，mode9 可达 0–3，非 9 忽略 l3Hit 仅达 0–2"
            ),
        ),
        CoverPointDef(
            "walk_layer",
            level_bins(),
            source="layer",
            iff=Iff.equals("event", "walk"),
            description=(
                "[CK-ADDR] 逐级查询层 level 0–3 与 F 旁带；"
                "观察每级保护采样拍与 M 握手拍的层、F vpn/source/level 及 48 位地址"
            ),
        ),
        CoverPointDef(
            "af_level",
            level_bins(),
            source="af_level",
            iff=Iff.equals("event", "prot_sample"),
            description=(
                "[CK-ADDR] 保护层 af_level 取值 0–3，与查询层 level 分别取值并各自采样；"
                "在保护采样拍与 M 握手拍分别观察 PMP/M 地址、GAF R.level 并与独立模型比对层级来源"
            ),
        ),
        CoverPointDef(
            "pmp_result",
            {
                "allow": Bin.values("allow"),
                "ld_deny": Bin.values("ld_deny"),
                "mmio_deny": Bin.values("mmio_deny"),
            },
            source="pmp_result",
            iff=Iff.equals("event", "pmp_sample"),
            description=(
                "[CK-ADDR] PMP 同拍保护响应：放行、io_pmp_resp_ld=1 读拒绝与 io_pmp_resp_mmio=1 MMIO "
                "均阻止 M.valid 发读并形成访问故障；观察 io_pmp_req_bits_addr、io_pmp_resp_ld/mmio、"
                "io_mem_req_valid 与后续 R.gaf"
            ),
        ),
        CoverPointDef(
            "base_source",
            {
                "req_ppn": Bin.values("req_ppn"),
                "pte_ppn": Bin.values("pte_ppn"),
            },
            source="base_source",
            iff=Iff.equals("event", "walk"),
            description=(
                "[CK-ADDR] 按保护层与命中位选择已存基页号 req_ppn 或实时 PTE 页号 pte_ppn；"
                "观察 M/PMP 地址页号高段与 Q.ppn、D.bits[45:10] 的可区分取值"
            ),
        ),
        CoverPointDef(
            "mask_retry",
            {
                "masked_revoke": Bin.values("masked_revoke"),
                "retry_unmasked": Bin.values("retry_unmasked"),
            },
            source="mask_state",
            iff=Iff.equals("event", "mask_sample"),
            description=(
                "[CK-ADDR] M 有效且 ready 低时 io_mem_mask=1 撤销 valid，解除后重试地址保持不变；"
                "观察 io_mem_req_valid、io_mem_req_bits_addr 与 io_mem_mask"
            ),
        ),
    ),
    (
        CrossDef(
            "mode_x_kind",
            ("hgatp_mode", "walk_kind"),
            description=(
                "[CK-ADDR] 模式 9/非 9 × 根/非根逐级查询地址组合；"
                "观察 io_csr_hgatp_mode 与 PMP/M 地址拼接结果"
            ),
        ),
        CrossDef(
            "mode_x_start_level",
            ("hgatp_mode", "start_level"),
            include=(
                ("mode9", "l0"),
                ("mode9", "l1"),
                ("mode9", "l2"),
                ("mode9", "l3"),
                ("non9", "l0"),
                ("non9", "l1"),
                ("non9", "l2"),
            ),
            description=(
                "[CK-ADDR] 模式 × 起始层组合：mode9 起始层 0–3，非 9 仅按 l1Hit 优先取 0、否则 l2Hit 取 1、否则取 2；"
                "观察 Q 命中字段与首个查询拍层"
            ),
        ),
    ),
    description=(
        "COV-READ: P-WALK 逐级查询地址、层级、PMP 保护与入口/M/D 握手观察；"
        "关联 FG-API/FC-BUS (CK-ENV) 与 FG-CORE/FC-PATH (CK-ADDR)。"
    ),
)


COV_BITS_DEF = CoverGroupDef(
    "COV-BITS",
    (
        CoverPointDef(
            "b_source",
            {
                "normal": Bin.values("normal"),
                "fromSP": Bin.values("fromSP"),
                "index8": Bin.values("index8"),
            },
            source="b_source",
            iff=Iff.equals("event", "bits_b"),
            description=(
                "[CK-BITS] (FC-PATH/COV-BITS) 位图请求来源：普通读回合格叶、fromSP=1 单项 pte、"
                "fromSP=0 按 gvpn[2:0] 八选一 ptes_N；观察 B.valid&ready 握手拍的 bmppn/vpn/level/way_info/"
                "hptw_bypassed/n 与 Q.fromSP/gvpn[2:0]"
            ),
        ),
        CoverPointDef(
            "b_level",
            level_bins(),
            source="b_level",
            iff=Iff.equals("event", "bits_b"),
            description=(
                "[CK-BITS] B.level 查询层 0–3（普通叶当前层或 fromSP 的 SPlevel）；"
                "观察 B.valid&ready 同沿的 level 字段"
            ),
        ),
        CoverPointDef(
            "b_way_source",
            {
                "normal_d_plus_1_way": Bin.values("normal_d_plus_1_way"),
                "jump_hitway": Bin.values("jump_hitway"),
            },
            source="way_source",
            iff=Iff.equals("event", "bits_b"),
            description=(
                "[CK-BITS] 路号来源：普通请求取 D 后一拍 io_l0_way_info 直通并捕获，跳转取已存 Q.hitway；"
                "观察 D 后一拍 WAY、Q.hitway 与 B.way_info"
            ),
        ),
        CoverPointDef(
            "jump_index",
            {
                "i0": Bin.values(0),
                "i1": Bin.values(1),
                "i2": Bin.values(2),
                "i3": Bin.values(3),
                "i4": Bin.values(4),
                "i5": Bin.values(5),
                "i6": Bin.values(6),
                "i7": Bin.values(7),
            },
            source="jump_index",
            iff=Iff.equals("event", "bits_jump_index"),
            description=(
                "[CK-BITS] fromSP=0 显式跳转按 gvpn[2:0] 八选一选择 ptes_0..ptes_7；"
                "观察 Q.gvpn[2:0]、Q.ptes_* 与 B.bmppn/n 字段"
            ),
        ),
        CoverPointDef(
            "bits_filter",
            {
                "bitmap_disabled": Bin.values("bitmap_disabled"),
                "nonleaf_no_b": Bin.values("nonleaf_no_b"),
                "pagefault_no_b": Bin.values("pagefault_no_b"),
                "high_ppn_still_b": Bin.values("high_ppn_still_b"),
            },
            source="filter_case",
            iff=Iff.equals("event", "bits_filter"),
            description=(
                "[CK-BITS] 位图过滤与配置：BME/CMODE 禁用时普通读回跳过 B、非叶与页故障样本不提出 B，"
                "高页号非零合格叶仍提出 B 并在 R 处形成候选访问故障；"
                "观察 io_bitmap_req_valid、Q/CFG/D 条件与 R.gaf"
            ),
        ),
        CoverPointDef(
            "br_cf",
            {
                "cf0": Bin.values(0),
                "cf1": Bin.values(1),
            },
            source="br_cf",
            iff=Iff.equals("event", "bits_br"),
            description=(
                "[CK-BITS] BR.valid&ready 握手拍 bits_cf 0/1 仅在 BR 握手后贡献访问故障；"
                "观察 io_bitmap_resp_valid/ready/bits_cf 与后续 R.gaf"
            ),
        ),
        CoverPointDef(
            "bits_timing",
            {
                "normal_b_d_plus_2": Bin.values("normal_b_d_plus_2"),
                "jump_b_q_plus_1": Bin.values("jump_b_q_plus_1"),
                "br_after_b": Bin.values("br_after_b"),
                "r_after_br": Bin.values("r_after_br"),
            },
            source="timing",
            iff=Iff("event", ("bits_b", "bits_br", "bits_timing")),
            description=(
                "[CK-BITS] 位图时序：普通合格叶 D 后第二拍提出 B、跳转 Q 接受后下一拍提出 B、"
                "BR 最早 B 接受后下一拍、R 最早 BR 接受后一拍；观察 Q/M/D/B/BR/R 握手拍周期关系"
            ),
        ),
    ),
    (),
    description=(
        "COV-BITS: P-BITMAP 的 B/BR 相继握手、来源选择、字段、路号与失败位观察；"
        "关联 FG-CORE/FC-PATH (CK-BITS)。"
    ),
)


COV_WAIT_DEF = CoverGroupDef(
    "COV-WAIT",
    (
        CoverPointDef(
            "wait_channel",
            {
                "b": Bin.values("b"),
                "r": Bin.values("r"),
            },
            source="channel",
            iff=Iff.equals("event", "wait_segment"),
            description=(
                "[CK-WAIT] (FC-BUS/COV-WAIT) B 或 R valid 且 ready=0 的等待段接口；"
                "观察 io_bitmap_req_valid&~io_bitmap_req_ready 或 io_resp_valid&~io_resp_ready"
            ),
        ),
        CoverPointDef(
            "wait_duration",
            {
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
            },
            source="duration",
            iff=Iff.equals("event", "wait_segment"),
            description=(
                "[CK-WAIT] 等待段持续拍数：单拍与多拍（≥2）；观察同一通道连续 valid&~ready 拍数"
            ),
        ),
    ),
    (
        CrossDef(
            "channel_x_duration",
            ("wait_channel", "wait_duration"),
            description=(
                "[CK-WAIT] B/R 接口 × 单拍/多拍四类等待组合；"
                "每段同时断言 Q.ready=0、已接受上下文与输出载荷/F 旁带稳定、不额外消费或同拍换入"
            ),
        ),
    ),
    description=(
        "COV-WAIT: P-BITMAP 与 P-RETURN 的 B/R 背压等待段及持续时间观察；"
        "关联 FG-API/FC-BUS (CK-WAIT)。"
    ),
)


COV_END_DEF = CoverGroupDef(
    "COV-END",
    (
        CoverPointDef(
            "result_domain",
            {
                "ok": Bin.values("ok"),
                "gpf": Bin.values("gpf"),
                "gaf_protect": Bin.values("gaf_protect"),
                "gaf_candidate": Bin.values("gaf_candidate"),
            },
            source="outcome",
            iff=Iff.equals("event", "result"),
            description=(
                "[CK-RESULT] (FC-END/COV-END) R.valid&R.ready 同沿结果域：成功、页故障 GPF、"
                "保护拒绝 GAF 与候选访问故障 GAF；观察 R 的 gpf/gaf/ppn/pbmt/n/perm/level/tag/vmid/id "
                "与独立 PTE 判定模型"
            ),
        ),
        CoverPointDef(
            "fault_priority",
            {
                "none": Bin.values("none"),
                "gpf_over_candidate": Bin.values("gpf_over_candidate"),
                "protect_over_gpf": Bin.values("protect_over_gpf"),
            },
            source="contention",
            iff=Iff.equals("event", "result"),
            description=(
                "[CK-RESULT] 故障优先级：页故障压过候选访问故障、保护拒绝 GAF 优先于页故障；"
                "观察同时存在竞争的合法激励与 R.gpf/gaf/level 比对结果"
            ),
        ),
        CoverPointDef(
            "zeroing",
            {
                "gpf_preserves": Bin.values("gpf_preserves"),
                "gaf_clears": Bin.values("gaf_clears"),
            },
            source="zeroing",
            iff=Iff.equals("event", "result"),
            description=(
                "[CK-RESULT] 故障字段清零：仅 GPF 不清零页号/PBMT/N/权限，GAF 清零页号/PBMT/N/权限；"
                "观察 R.valid&R.ready 同沿各字段与独立模型"
            ),
        ),
        CoverPointDef(
            "result_timing",
            {
                "bitmap_off_d_plus_1": Bin.values("bitmap_off_d_plus_1"),
                "bitmap_on_exempt_d_plus_2": Bin.values("bitmap_on_exempt_d_plus_2"),
                "jump_br_plus_1": Bin.values("jump_br_plus_1"),
                "protect_gaf_sample_plus_2": Bin.values("protect_gaf_sample_plus_2"),
            },
            source="timing",
            iff=Iff.equals("event", "result"),
            description=(
                "[CK-RESULT] R 有效拍路径与拍数：位图关闭 D 后一拍、位图开启但免检 D 后两拍、"
                "跳转 BR 接受后一拍、保护拒绝采样后第二拍；观察各握手拍周期关系"
            ),
        ),
        CoverPointDef(
            "cancel_kind",
            {
                "sfence": Bin.values("sfence"),
                "satp": Bin.values("satp"),
                "vsatp": Bin.values("vsatp"),
                "hgatp": Bin.values("hgatp"),
                "priv": Bin.values("priv"),
                "reset": Bin.values("reset"),
            },
            source="cancel_kind",
            iff=Iff.equals("event", "cancel"),
            description=(
                "[CK-RESULT] 取消源：io_sfence_valid、io_csr_satp_changed、io_csr_vsatp_changed、"
                "io_csr_hgatp_changed、io_csr_priv_virtChanged 五路同步冲刷与异步高复位；"
                "观察取消沿后首拍输出概览与旧 R 未提交"
            ),
        ),
        CoverPointDef(
            "cancel_phase",
            {
                "wait_d": Bin.values("wait_d"),
                "wait_b_br": Bin.values("wait_b_br"),
                "resp_visible": Bin.values("resp_visible"),
            },
            source="cancel_phase",
            iff=Iff.equals("event", "cancel"),
            description=(
                "[CK-RESULT] 取消阶段：等待 D、等待 B/BR、R.valid 可见三阶段；"
                "观察取消时在途状态及取消后 M/B/R 与 BR.ready 输出"
            ),
        ),
        CoverPointDef(
            "cancel_recovery",
            {
                "old_not_submitted": Bin.values("old_not_submitted"),
                "new_r_identity_matched": Bin.values("new_r_identity_matched"),
            },
            source="recovery",
            iff=Iff.equals("event", "cancel_aftermath"),
            description=(
                "[CK-RESULT] 取消后恢复：无旧结果提交或自动重放，首笔新 R 匹配新请求 id/source/tag；"
                "观察取消后首拍无旧 R 与后续新请求握手"
            ),
        ),
        CoverPointDef(
            "reset_q_ready",
            {"ready_high": Bin.values(1)},
            source="q_ready",
            iff=Iff.equals("event", "reset_state"),
            description=(
                "[CK-RESULT] 异步复位生效后 Q.ready 为高；观察 reset 有效后的 io_req_ready"
            ),
        ),
        CoverPointDef(
            "reset_valid_clear",
            {"m_b_r_valid_low": Bin.values(0)},
            source="valid_or",
            iff=Iff.equals("event", "reset_state"),
            description=(
                "[CK-RESULT] 异步复位生效后 M/B/R valid 与 BR.ready 均为低（合并值 io_mem_req_valid|"
                "io_bitmap_req_valid|io_resp_valid|io_bitmap_resp_ready=0）；观察复位期间端口状态"
            ),
        ),
        CoverPointDef(
            "reset_refill_level",
            {"level3": Bin.values(3)},
            source="refill_level",
            iff=Iff.equals("event", "reset_state"),
            description=(
                "[CK-RESULT] 异步复位生效后 F 旁带层为 3 且无效载荷不作零值承诺；"
                "观察 io_refill_level 与复位期间无效数据"
            ),
        ),
    ),
    (),
    description=(
        "COV-END: P-RETURN 的 R 消费、故障结果域、取消与复位后首笔新消费观察；"
        "关联 FG-RECOVERY/FC-END (CK-RESULT)。"
    ),
)


cov_read = COV_READ_DEF.instantiate("hptw.cov_read")
cov_bits = COV_BITS_DEF.instantiate("hptw.cov_bits")
cov_wait = COV_WAIT_DEF.instantiate("hptw.cov_wait")
cov_end = COV_END_DEF.instantiate("hptw.cov_end")

COVERAGE_GROUPS = (cov_read, cov_bits, cov_wait, cov_end)

_READ_DEFAULTS = {
    "event": "",
    "channel": "",
    "mode": "",
    "start_level": -1,
    "walk_kind": "",
    "layer": -1,
    "af_level": -1,
    "pmp_result": "",
    "base_source": "",
    "mask_state": "",
}

_BITS_DEFAULTS = {
    "event": "",
    "b_source": "",
    "b_level": -1,
    "way_source": "",
    "jump_index": -1,
    "filter_case": "",
    "br_cf": -1,
    "timing": "",
}

_WAIT_DEFAULTS = {
    "event": "",
    "channel": "",
    "duration": "",
}

_END_DEFAULTS = {
    "event": "",
    "outcome": "",
    "contention": "",
    "zeroing": "",
    "timing": "",
    "cancel_kind": "",
    "cancel_phase": "",
    "recovery": "",
    "q_ready": -1,
    "valid_or": -1,
    "refill_level": -1,
}


def _sample(group, defaults, event, fields):
    record = dict(defaults)
    record["event"] = event
    record.update(fields)
    return group.sample(record, details=False)


def sample_read_event(event, **fields):
    return _sample(cov_read, _READ_DEFAULTS, event, fields)


def sample_bits_event(event, **fields):
    return _sample(cov_bits, _BITS_DEFAULTS, event, fields)


def sample_wait_segment(channel, duration):
    return _sample(
        cov_wait,
        _WAIT_DEFAULTS,
        "wait_segment",
        {"channel": channel, "duration": duration},
    )


def sample_end_event(event, **fields):
    return _sample(cov_end, _END_DEFAULTS, event, fields)


COVERAGE_BINDINGS = {
    "hptw.cov_read": {
        "definition": COV_READ_DEF,
        "instance": cov_read,
        "sample": sample_read_event,
        "source": "monitor transaction snapshot at Q/M/D/B/BR/R handshakes and reset/flush/protection phases",
    },
    "hptw.cov_bits": {
        "definition": COV_BITS_DEF,
        "instance": cov_bits,
        "sample": sample_bits_event,
        "source": "monitor transaction snapshot at B/BR/D/WAY handshakes and bitmap filter decisions",
    },
    "hptw.cov_wait": {
        "definition": COV_WAIT_DEF,
        "instance": cov_wait,
        "sample": sample_wait_segment,
        "source": "monitor backpressure segment tracker for B and R channels",
    },
    "hptw.cov_end": {
        "definition": COV_END_DEF,
        "instance": cov_end,
        "sample": sample_end_event,
        "source": "monitor transaction snapshot at R handshake, cancel/reset observation and recovery checks",
    },
}
