"""PtwCache port metadata and Bundle channel bindings."""

from toffee import Bundle, Field


def _build_port_spec():
    widths = {}
    inputs = set()
    outputs = set()

    def add_in(name, width):
        if name in widths:
            raise ValueError(f"duplicate port {name}")
        widths[name] = width
        inputs.add(name)

    def add_out(name, width):
        if name in widths:
            raise ValueError(f"duplicate port {name}")
        widths[name] = width
        outputs.add(name)

    add_in("clock", 1)
    add_in("reset", 1)
    add_in("io_csr_mPBMTE", 1)
    add_in("io_csr_hPBMTE", 1)

    add_out("io_req_ready", 1)
    add_in("io_req_valid", 1)
    add_in("io_req_bits_req_info_vpn", 38)
    add_in("io_req_bits_req_info_s2xlate", 2)
    add_in("io_req_bits_req_info_source", 2)
    add_in("io_req_bits_isFirst", 1)
    add_in("io_req_bits_isHptwReq", 1)
    add_in("io_req_bits_hptwId", 3)
    add_in("io_resp_ready", 1)

    add_out("io_resp_valid", 1)
    for name, width in (
        ("io_resp_bits_req_info_vpn", 38),
        ("io_resp_bits_req_info_s2xlate", 2),
        ("io_resp_bits_req_info_source", 2),
        ("io_resp_bits_isFirst", 1),
        ("io_resp_bits_hit", 1),
        ("io_resp_bits_prefetch", 1),
        ("io_resp_bits_bypassed", 1),
        ("io_resp_bits_toFsm_l3Hit", 1),
        ("io_resp_bits_toFsm_l2Hit", 1),
        ("io_resp_bits_toFsm_l1Hit", 1),
        ("io_resp_bits_toFsm_ppn", 38),
        ("io_resp_bits_toFsm_stage1Hit", 1),
        ("io_resp_bits_toFsm_bitmapCheck_jmp_bitmap_check", 1),
        ("io_resp_bits_toFsm_bitmapCheck_toLLPTW", 1),
        ("io_resp_bits_toFsm_bitmapCheck_hitway", 4),
        ("io_resp_bits_toFsm_bitmapCheck_pte", 64),
        ("io_resp_bits_toFsm_bitmapCheck_SPlevel", 2),
        ("io_resp_bits_stage1_not_super", 1),
        ("io_resp_bits_isHptwReq", 1),
        ("io_resp_bits_toHptw_l3Hit", 1),
        ("io_resp_bits_toHptw_l2Hit", 1),
        ("io_resp_bits_toHptw_l1Hit", 1),
        ("io_resp_bits_toHptw_ppn", 36),
        ("io_resp_bits_toHptw_id", 3),
        ("io_resp_bits_toHptw_resp_entry_tag", 38),
        ("io_resp_bits_toHptw_resp_entry_vmid", 14),
        ("io_resp_bits_toHptw_resp_entry_n", 1),
        ("io_resp_bits_toHptw_resp_entry_pbmt", 2),
        ("io_resp_bits_toHptw_resp_entry_ppn", 38),
        ("io_resp_bits_toHptw_resp_entry_perm_d", 1),
        ("io_resp_bits_toHptw_resp_entry_perm_a", 1),
        ("io_resp_bits_toHptw_resp_entry_perm_x", 1),
        ("io_resp_bits_toHptw_resp_entry_perm_w", 1),
        ("io_resp_bits_toHptw_resp_entry_perm_r", 1),
        ("io_resp_bits_toHptw_resp_entry_level", 2),
        ("io_resp_bits_toHptw_resp_gpf", 1),
        ("io_resp_bits_toHptw_bypassed", 1),
        ("io_resp_bits_toHptw_bitmapCheck_jmp_bitmap_check", 1),
        ("io_resp_bits_toHptw_bitmapCheck_hitway", 4),
        ("io_resp_bits_toHptw_bitmapCheck_pte", 64),
        ("io_resp_bits_toHptw_bitmapCheck_fromSP", 1),
        ("io_resp_bits_toHptw_bitmapCheck_SPlevel", 2),
    ):
        add_out(name, width)

    for idx in range(8):
        add_out(f"io_resp_bits_toFsm_bitmapCheck_ptes_{idx}", 64)
        add_out(f"io_resp_bits_toFsm_bitmapCheck_cfs_{idx}", 1)
        add_out(f"io_resp_bits_stage1_pteidx_{idx}", 1)
        add_out(f"io_resp_bits_toHptw_bitmapCheck_ptes_{idx}", 64)
        entry = f"io_resp_bits_stage1_entry_{idx}_"
        for suffix, width in (
            ("tag", 35),
            ("asid", 16),
            ("vmid", 14),
            ("n", 1),
            ("pbmt", 2),
            ("perm_d", 1),
            ("perm_a", 1),
            ("perm_g", 1),
            ("perm_u", 1),
            ("perm_x", 1),
            ("perm_w", 1),
            ("perm_r", 1),
            ("level", 2),
            ("v", 1),
            ("ppn", 41),
            ("ppn_low", 3),
            ("pf", 1),
            ("cf", 1),
        ):
            add_out(entry + suffix, width)

    add_in("io_refill_valid", 1)
    add_in("io_refill_bits_ptes", 512)
    for level in ("sp", "l0", "l1", "l2", "l3"):
        add_in(f"io_refill_bits_levelOH_{level}", 1)
    for dup in range(3):
        add_in(f"io_refill_bits_req_info_dup_{dup}_vpn", 38)
        add_in(f"io_refill_bits_req_info_dup_{dup}_s2xlate", 2)
        if dup < 2:
            add_in(f"io_refill_bits_req_info_dup_{dup}_source", 2)
    for dup in range(3):
        add_in(f"io_refill_bits_level_dup_{dup}", 2)
        add_in(f"io_refill_bits_sel_pte_dup_{dup}", 64)

    add_out("io_l0_way_info", 4)

    add_in("io_sfence_dup_0_valid", 1)
    add_in("io_sfence_dup_0_bits_rs1", 1)
    add_in("io_sfence_dup_0_bits_rs2", 1)
    add_in("io_sfence_dup_0_bits_addr", 50)
    add_in("io_sfence_dup_0_bits_id", 16)
    add_in("io_sfence_dup_0_bits_hv", 1)
    add_in("io_sfence_dup_0_bits_hg", 1)
    add_in("io_sfence_dup_1_valid", 1)
    add_in("io_sfence_dup_1_bits_id", 16)
    add_in("io_sfence_dup_2_valid", 1)
    add_in("io_sfence_dup_2_bits_rs1", 1)
    add_in("io_sfence_dup_2_bits_rs2", 1)
    add_in("io_sfence_dup_2_bits_id", 16)

    csr_common = (
        ("satp_asid", 16),
        ("satp_changed", 1),
        ("vsatp_asid", 16),
        ("vsatp_changed", 1),
        ("hgatp_mode", 4),
        ("hgatp_vmid", 16),
        ("hgatp_changed", 1),
        ("priv_virtChanged", 1),
        ("priv_fenceVirt", 1),
    )
    for dup in range(3):
        prefix = f"io_csr_dup_{dup}_"
        for suffix, width in csr_common:
            add_in(prefix + suffix, width)
        if dup == 0:
            add_in(prefix + "mbmc_BME", 1)
            add_in(prefix + "mbmc_CMODE", 1)

    add_out("io_bitmap_wakeup_ready", 1)
    add_in("io_bitmap_wakeup_valid", 1)
    add_in("io_bitmap_wakeup_bits_setIndex", 6)
    add_in("io_bitmap_wakeup_bits_tag", 38)
    add_in("io_bitmap_wakeup_bits_way_info", 4)
    add_in("io_bitmap_wakeup_bits_pte_index", 3)
    add_in("io_bitmap_wakeup_bits_check_success", 1)
    add_in("io_bitmap_wakeup_bits_s2xlate", 2)

    for idx in range(8):
        add_out(f"io_perf_{idx}_value", 6)

    add_in("boreChildrenBd_bore_array", 6)
    add_in("boreChildrenBd_bore_all", 1)
    add_in("boreChildrenBd_bore_req", 1)
    add_out("boreChildrenBd_bore_ack", 1)
    add_in("boreChildrenBd_bore_writeen", 1)
    add_in("boreChildrenBd_bore_be", 1)
    add_in("boreChildrenBd_bore_addr", 3)
    add_in("boreChildrenBd_bore_indata", 131)
    add_in("boreChildrenBd_bore_readen", 1)
    add_in("boreChildrenBd_bore_addr_rd", 3)
    add_out("boreChildrenBd_bore_outdata", 131)
    add_in("boreChildrenBd_bore_1_array", 7)
    add_in("boreChildrenBd_bore_1_all", 1)
    add_in("boreChildrenBd_bore_1_req", 1)
    add_out("boreChildrenBd_bore_1_ack", 1)
    add_in("boreChildrenBd_bore_1_writeen", 1)
    add_in("boreChildrenBd_bore_1_be", 2)
    add_in("boreChildrenBd_bore_1_addr", 7)
    add_in("boreChildrenBd_bore_1_indata", 114)
    add_in("boreChildrenBd_bore_1_readen", 1)
    add_in("boreChildrenBd_bore_1_addr_rd", 7)
    add_out("boreChildrenBd_bore_1_outdata", 114)

    sram_suffixes = (
        ("ram_hold", 1),
        ("ram_bypass", 1),
        ("ram_bp_clken", 1),
        ("ram_aux_clk", 1),
        ("ram_aux_ckbp", 1),
        ("ram_mcp_hold", 1),
        ("cgen", 1),
    )
    for idx in range(17):
        prefix = "sigFromSrams_bore_" if idx == 0 else f"sigFromSrams_bore_{idx}_"
        for suffix, width in sram_suffixes:
            add_in(prefix + suffix, width)
    add_in("cg_bore_cgen", 1)

    return widths, inputs, outputs


PORT_WIDTHS, INPUT_PORTS, OUTPUT_PORTS = _build_port_spec()
TOTAL_PORTS = len(PORT_WIDTHS)
if TOTAL_PORTS != 454:
    raise RuntimeError(f"expected 454 PtwCache ports, found {TOTAL_PORTS}")


def _channel_name(name, is_input):
    if is_input:
        if name in {"clock", "reset", "io_csr_mPBMTE", "io_csr_hPBMTE"}:
            return "top"
        if name == "io_resp_ready":
            return "resp_ready"
        if name.startswith("io_req_"):
            return "req"
        if name.startswith("io_refill_"):
            return "refill"
        if name.startswith("io_sfence_"):
            return "sfence"
        if name.startswith("io_csr_dup_"):
            return "csr"
        if name.startswith("io_bitmap_wakeup_"):
            return "wakeup"
        if (
            name.startswith("boreChildrenBd_")
            or name.startswith("sigFromSrams_")
            or name == "cg_bore_cgen"
        ):
            return "d"
    else:
        if name == "io_req_ready":
            return "req_ready"
        if name == "io_resp_valid" or name.startswith("io_resp_bits_"):
            return "resp"
        if name == "io_l0_way_info":
            return "l0_way"
        if name == "io_bitmap_wakeup_ready":
            return "wakeup_ready"
        if name.startswith("io_perf_"):
            return "perf"
        if name.startswith("boreChildrenBd_"):
            return "d"
    raise RuntimeError(f"unclassified port {name}")


def _group_ports(names, is_input):
    grouped = {}
    for name in sorted(names):
        channel = _channel_name(name, is_input)
        grouped.setdefault(channel, []).append(name)
    return grouped


INPUT_CHANNELS = _group_ports(INPUT_PORTS, True)
OUTPUT_CHANNELS = _group_ports(OUTPUT_PORTS, False)


def validate_direction(dut):
    input_type = dut.clock.mIOType
    output_type = dut.io_req_ready.mIOType
    if input_type == output_type:
        raise RuntimeError("unable to distinguish input/output mIOType")
    for name in sorted(INPUT_PORTS):
        pin = getattr(dut, name, None)
        if pin is None:
            raise RuntimeError(f"missing input port {name}")
        if pin.mIOType != input_type:
            raise RuntimeError(f"port {name} is not an input")
    for name in sorted(OUTPUT_PORTS):
        pin = getattr(dut, name, None)
        if pin is None:
            raise RuntimeError(f"missing output port {name}")
        if pin.mIOType != output_type:
            raise RuntimeError(f"port {name} is not an output")


def bind_channels(dut):
    validate_direction(dut)
    inputs = {}
    outputs = {}
    seen_inputs = set()
    seen_outputs = set()
    for channel, names in INPUT_CHANNELS.items():
        schema = {name: Field(name, width=PORT_WIDTHS[name]) for name in names}
        inputs[channel] = Bundle.bind(dut, schema, path=f"in.{channel}")
        seen_inputs.update(names)
    for channel, names in OUTPUT_CHANNELS.items():
        schema = {name: Field(name) for name in names}
        outputs[channel] = Bundle.bind(dut, schema, path=f"out.{channel}")
        seen_outputs.update(names)
    if seen_inputs != INPUT_PORTS:
        raise RuntimeError("input channel coverage mismatch")
    if seen_outputs != OUTPUT_PORTS:
        raise RuntimeError("output channel coverage mismatch")
    if seen_inputs & seen_outputs:
        raise RuntimeError("port claimed by both input and output channels")
    if len(seen_inputs) + len(seen_outputs) != TOTAL_PORTS:
        raise RuntimeError("port ownership mismatch")
    return inputs, outputs


def actual_port_widths(dut):
    widths = {}
    for name in sorted(PORT_WIDTHS):
        pin = getattr(dut, name)
        widths[name] = int(pin.mWidth)
    return widths


def port_width_mismatches(dut):
    actual = actual_port_widths(dut)
    return {
        name: (PORT_WIDTHS[name], actual[name])
        for name in PORT_WIDTHS
        if actual[name] != PORT_WIDTHS[name]
    }
