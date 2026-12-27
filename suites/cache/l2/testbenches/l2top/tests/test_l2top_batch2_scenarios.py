"""Second batch of active L2Top scenario implementations.

All comparisons are made on transactions driven through the public DUT inputs
and sampled from the real registered native instance.  The expected values are
the RTL-inferred contracts recorded in docs/spec/verification/l2top.md.
"""

import pytest

from ..env.fabric import drive_sideband, read_sideband

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.mmio_bridge import OrderedMmioMonitor
from suites.cache.l2.testbenches.l2top.transactions import IrqLevels


def _compare_all(ut_check, checks):
    failures = []
    for matrix_id, expected, actual in checks:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except Exception as exc:
            failures.append(exc)
    if failures:
        raise failures[0]


def _public_pins(dut):
    port = dut.GetXPort()
    return {
        name: getattr(dut, name)
        for name in port.GetKeys()
        if name != "clock" and getattr(dut, name).IsInIO()
    }


def _zero_other_inputs(dut, keep=()):
    pins = _public_pins(dut)
    for name, pin in pins.items():
        if name not in keep:
            pin.ImmSet(0)
    return pins


def _reset_clean(dut):
    pins = _zero_other_inputs(dut, keep={"reset"})
    pins["io_dft_reset_mode"].ImmSet(0)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    pins["reset"].ImmSet(1)
    dut.RefreshComb()
    dut.Step(2)
    pins["reset"].ImmSet(0)
    dut.Step(3)
    dut.RefreshComb()
    return pins


def _release_initial_reset(dut):
    pins = _zero_other_inputs(dut, keep={
        "reset", "io_dft_reset_mode", "io_dft_reset_scan_mode",
        "io_dft_reset_lgc_rst_n",
    })
    pins["io_dft_reset_mode"].ImmSet(0)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    dut.RefreshComb()
    dut.Step(2)
    pins["reset"].ImmSet(0)
    dut.Step(3)
    dut.RefreshComb()
    return pins


@pytest.mark.scenario("S-RESETGEN")
def test_resetgen(l2top_reset_asserted_before_first_eval, ut_check):
    dut = l2top_reset_asserted_before_first_eval
    pins = _zero_other_inputs(dut, keep={
        "reset", "io_dft_reset_mode", "io_dft_reset_scan_mode",
        "io_dft_reset_lgc_rst_n",
    })
    pins["io_dft_reset_mode"].ImmSet(0)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    pins["reset"].ImmSet(1)
    dut.RefreshComb()
    dut.Step(2)
    dut.RefreshComb()
    functional = [(int(dut.reset_core.value), int(dut.auto_inner_intBuffer_out_0.value))]
    pins["reset"].ImmSet(0)
    for _ in range(4):
        dut.Step(1)
        dut.RefreshComb()
        functional.append((
            int(dut.reset_core.value), int(dut.auto_inner_intBuffer_out_0.value),
        ))

    pins["io_dft_reset_mode"].ImmSet(1)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(0)
    dut.Step(1)
    dut.RefreshComb()
    dft = [(int(dut.reset_core.value), int(dut.auto_inner_intBuffer_out_0.value))]
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    for _ in range(4):
        dut.Step(1)
        dut.RefreshComb()
        dft.append((
            int(dut.reset_core.value), int(dut.auto_inner_intBuffer_out_0.value),
        ))

    pins["io_dft_reset_scan_mode"].ImmSet(1)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(0)
    dut.RefreshComb()
    scan = [(int(dut.reset_core.value), int(dut.auto_inner_intBuffer_out_0.value))]
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    dut.RefreshComb()
    scan.append((int(dut.reset_core.value), int(dut.auto_inner_intBuffer_out_0.value)))

    _compare_all(ut_check, (
        ("M-RESETGEN-FUNC",
         ((1, 0), (1, 0), (1, 0), (0, 0), (0, 0)), tuple(functional)),
        ("M-RESETGEN-DFT",
         ((1, 0), (1, 0), (1, 0), (0, 0), (0, 0)), tuple(dft)),
        ("M-RESETGEN-SCAN", ((1, 0), (0, 0)), tuple(scan)),
    ))


@pytest.mark.scenario("S-RSTVEC")
def test_rstvec(l2top_reset_asserted_before_first_eval, ut_check):
    dut = l2top_reset_asserted_before_first_eval
    pins = _release_initial_reset(dut)
    a = tuple(0x111100000000 + 0x101 * index for index in range(8))
    b = tuple(0x222200000000 + 0x101 * index for index in range(5))
    offered = a + b + (0,) * 5
    observed_core = []
    observed = []
    for index, value in enumerate(offered):
        pins["io_reset_vector_fromTile"].ImmSet(value)
        pins["reset"].ImmSet(int(index in (3, 4)))
        dut.Step(1)
        dut.RefreshComb()
        observed_core.append(int(dut.reset_core.value))
        observed.append(read_sideband(dut, "io_reset_vector_toCore"))
    expected_delivery = offered[:len(observed) - 4]
    actual_delivery = tuple(observed[4:])
    _compare_all(ut_check, (
        ("M-RSTVEC-DELAY", expected_delivery, actual_delivery),
        ("M-RSTVEC-NOCLEAR", (1, expected_delivery[:9]), (
            max(observed_core[3:]), actual_delivery[:9],
        )),
    ))


@pytest.mark.scenario("S-MSI-STAGE")
def test_msi_stage(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins = _reset_clean(dut)
    values = (
        (1, 0xA), (1, 0xB), (0, 0xC), (0, 0xD),
        (1, 0xE), (0, 0xF), (1, 0x1), (0, 0x2),
    )
    valid = []
    bits = []
    for offered_valid, offered_bits in values:
        pins["io_msiInfo_fromTile_valid"].ImmSet(offered_valid)
        pins["io_msiInfo_fromTile_bits"].ImmSet(offered_bits)
        dut.Step(1)
        dut.RefreshComb()
        valid.append(read_sideband(dut, "io_msiInfo_toCore_valid"))
        bits.append(read_sideband(dut, "io_msiInfo_toCore_bits"))
    _compare_all(ut_check, (
        ("M-MSI-VALID", tuple(item[0] for item in values), tuple(valid)),
        ("M-MSI-BITS", (0xA, 0xB, 0xB, 0xB, 0xE, 0xE, 0x1, 0x1), tuple(bits)),
    ))


@pytest.mark.scenario("S-WFI-STAGE")
def test_wfi_stage(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins = _reset_clean(dut)
    sequence = (0, 1, 1, 0, 1, 0, 1, 0)
    observed = []
    for value in sequence:
        pins["io_cpu_wfi_fromCore"].ImmSet(value)
        dut.Step(1)
        dut.RefreshComb()
        observed.append(read_sideband(dut, "io_cpu_wfi_toTile"))
    _compare_all(ut_check, (("M-WFI-DELAY", sequence, tuple(observed)),))


@pytest.mark.scenario("S-TRACE-ENC")
def test_trace_enc(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins = _reset_clean(dut)
    sequence = ((0, 0), (0, 1), (1, 0), (1, 1), (0, 0), (1, 0))
    observed = []
    for enable, stall in sequence:
        pins["io_traceCoreInterface_toTile_fromEncoder_enable"].ImmSet(enable)
        pins["io_traceCoreInterface_toTile_fromEncoder_stall"].ImmSet(stall)
        dut.Step(1)
        dut.RefreshComb()
        observed.append((
            read_sideband(dut, "io_traceCoreInterface_fromCore_fromEncoder_enable"),
            read_sideband(dut, "io_traceCoreInterface_fromCore_fromEncoder_stall"),
        ))
    _compare_all(ut_check, (("M-TRACE-ENC", sequence, tuple(observed)),))


def _trace_reg_stimulus():
    rows = []
    for index in range(10):
        rows.append(dict(
            mstatus=0x8100000000000000 + index,
            trap_cause=0x100 + index,
            trap_tval=0x2000 + index,
            priv=(index % 8),
            valid=(index & 1, (index >> 1) & 1, (index >> 2) & 1),
            iaddr=tuple(0x10000 + index * 0x100 + group * 0x40 for group in range(3)),
            itype=tuple((index + group) % 4 for group in range(3)),
            iretire=tuple((0x10 + index + group) & 0xFF for group in range(3)),
            ilastsize=tuple((index + group) & 1 for group in range(3)),
        ))
    return rows


@pytest.mark.scenario("S-TRACE-REG")
def test_trace_reg(l2top_reset_asserted_before_first_eval, ut_check):
    dut = l2top_reset_asserted_before_first_eval
    pins = _zero_other_inputs(dut, keep={
        "reset", "io_dft_reset_mode", "io_dft_reset_scan_mode",
        "io_dft_reset_lgc_rst_n",
    })
    pins["io_dft_reset_mode"].ImmSet(0)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    dut.RefreshComb()
    reset_valid = []
    for _ in range(2):
        dut.Step(1)
        dut.RefreshComb()
        reset_valid.append(tuple(
            int(getattr(dut, f"io_traceCoreInterface_toTile_toEncoder_groups_{group}_valid").value)
            for group in range(3)
        ))
    pins["reset"].ImmSet(0)
    dut.Step(3)
    dut.RefreshComb()

    rows = _trace_reg_stimulus()
    actual_valid = []
    actual_fields = []
    for row in rows:
        pins["io_traceCoreInterface_fromCore_toEncoder_mstatus"].ImmSet(row["mstatus"])
        pins["io_traceCoreInterface_fromCore_toEncoder_trap_cause"].ImmSet(row["trap_cause"])
        pins["io_traceCoreInterface_fromCore_toEncoder_trap_tval"].ImmSet(row["trap_tval"])
        pins["io_traceCoreInterface_fromCore_toEncoder_priv"].ImmSet(row["priv"])
        for group in range(3):
            prefix = f"io_traceCoreInterface_fromCore_toEncoder_groups_{group}_"
            pins[prefix + "valid"].ImmSet(row["valid"][group])
            pins[prefix + "bits_iaddr"].ImmSet(row["iaddr"][group])
            pins[prefix + "bits_itype"].ImmSet(row["itype"][group])
            pins[prefix + "bits_iretire"].ImmSet(row["iretire"][group])
            pins[prefix + "bits_ilastsize"].ImmSet(row["ilastsize"][group])
        dut.Step(1)
        dut.RefreshComb()
        prefix = "io_traceCoreInterface_toTile_toEncoder_"
        actual_valid.append(tuple(
            int(getattr(dut, f"{prefix}groups_{group}_valid").value)
            for group in range(3)
        ))
        actual_fields.append((
            int(getattr(dut, prefix + "mstatus").value),
            tuple((int(getattr(dut, f"{prefix}groups_{group}_bits_itype").value),
                   int(getattr(dut, f"{prefix}groups_{group}_bits_iretire").value))
                  for group in range(3)),
        ))
    expected_valid = tuple(reset_valid) + tuple(row["valid"] for row in rows)
    expected_fields = tuple(
        (row["mstatus"], tuple((row["itype"][group], row["iretire"][group])
                               for group in range(3)))
        for row in rows
    )
    _compare_all(ut_check, (
        ("M-TRACE-VALID", expected_valid, tuple(reset_valid) + tuple(actual_valid)),
        ("M-TRACE-FIELDS", expected_fields, tuple(actual_fields)),
    ))


def _trace_capture_patterns():
    return (
        (1, 1, 1, 1), (0, 1, 0, 2), (1, 0, 1, 0), (0, 0, 0, 3),
        (1, 1, 1, 3), (1, 1, 1, 1), (0, 1, 0, 2), (1, 0, 1, 2),
        (0, 0, 0, 0), (1, 1, 1, 0), (1, 1, 1, 2), (0, 0, 0, 1),
        (1, 0, 1, 1), (0, 1, 0, 2), (1, 1, 0, 3), (0, 0, 1, 1),
        (1, 1, 1, 2), (0, 0, 0, 0), (1, 1, 1, 1), (0, 1, 1, 0),
    )


@pytest.mark.scenario("S-TRACE-CAPTURE")
def test_trace_capture(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins = _reset_clean(dut)
    expected_g0 = []
    expected_trap = []
    expected_g12 = []
    actual_g0 = []
    actual_trap = []
    actual_g12 = []
    state_g0 = state_trap = state_g12 = None
    for index, (v0, v1, v2, itype) in enumerate(_trace_capture_patterns()):
        values = dict(
            mstatus=0x8200000000000000 + index,
            trap_cause=0x400 + index,
            trap_tval=0x5000 + index,
            priv=index % 8,
            iaddr=(0x110000 + index * 0x80, 0x220000 + index * 0x80,
                   0x330000 + index * 0x80),
            ilast=(index & 1, (index + 1) & 1, (index + 2) & 1),
        )
        pins["io_traceCoreInterface_fromCore_toEncoder_mstatus"].ImmSet(values["mstatus"])
        pins["io_traceCoreInterface_fromCore_toEncoder_trap_cause"].ImmSet(values["trap_cause"])
        pins["io_traceCoreInterface_fromCore_toEncoder_trap_tval"].ImmSet(values["trap_tval"])
        pins["io_traceCoreInterface_fromCore_toEncoder_priv"].ImmSet(values["priv"])
        for group, valid in enumerate((v0, v1, v2)):
            prefix = f"io_traceCoreInterface_fromCore_toEncoder_groups_{group}_"
            pins[prefix + "valid"].ImmSet(valid)
            pins[prefix + "bits_iaddr"].ImmSet(values["iaddr"][group])
            pins[prefix + "bits_itype"].ImmSet(itype if group == 0 else (index + group) % 4)
            pins[prefix + "bits_iretire"].ImmSet((index + group) & 0xFF)
            pins[prefix + "bits_ilastsize"].ImmSet(values["ilast"][group])

        if v0:
            state_g0 = (values["priv"], values["iaddr"][0], values["ilast"][0])
        if v0 and itype in (1, 2):
            state_trap = (values["trap_cause"], values["trap_tval"])
        if state_g12 is None:
            state_g12 = [None, None]
        if v1:
            state_g12[0] = (values["iaddr"][1], values["ilast"][1])
        if v2:
            state_g12[1] = (values["iaddr"][2], values["ilast"][2])

        dut.Step(1)
        dut.RefreshComb()
        prefix = "io_traceCoreInterface_toTile_toEncoder_"
        actual_g0.append((
            int(getattr(dut, prefix + "priv").value),
            int(getattr(dut, prefix + "groups_0_bits_iaddr").value),
            int(getattr(dut, prefix + "groups_0_bits_ilastsize").value),
        ))
        actual_trap.append((
            int(getattr(dut, prefix + "trap_cause").value),
            int(getattr(dut, prefix + "trap_tval").value),
        ))
        actual_g12.append((
            int(getattr(dut, prefix + "groups_1_bits_iaddr").value),
            int(getattr(dut, prefix + "groups_1_bits_ilastsize").value),
            int(getattr(dut, prefix + "groups_2_bits_iaddr").value),
            int(getattr(dut, prefix + "groups_2_bits_ilastsize").value),
        ))
        expected_g0.append(state_g0)
        expected_trap.append(state_trap)
        expected_g12.append((state_g12[0], state_g12[1]))

    _compare_all(ut_check, (
        ("M-TRACE-G0-CAP", tuple(expected_g0), tuple(actual_g0)),
        ("M-TRACE-TRAP", tuple(expected_trap), tuple(actual_trap)),
        ("M-TRACE-G12-CAP", tuple(
            ((g1 or (None, None)) + (g2 or (None, None))) for g1, g2 in expected_g12
        ), tuple(actual_g12)),
    ))


@pytest.mark.scenario("S-TOPPASS")
async def test_toppass(l2top_native_dut, l2top_env, ut_check):
    dut = l2top_native_dut
    hart_values = (0x0123456789ABCDEF, 0x1122334455667788, 0xA5A5A5A55A5A5A5A)
    hart_expected = []
    hart_actual = []
    ack_expected = []
    ack_actual = []
    int_expected = []
    int_actual = []
    for lane_index, lane in enumerate(IRQ_LANE_NAMES):
        async with l2top_env.irq_level(lane) as agent:
            phases = (
                ("baseline", IrqLevels(), 0),
                ("asserted", IrqLevels((lane,)), 1),
                ("held_across_edge", IrqLevels((lane,)), 1),
                ("cleared", IrqLevels(), 0),
            )
            for phase_index, (phase, levels, high) in enumerate(phases):
                if phase == "held_across_edge":
                    hart = hart_expected[-1]
                    ack = ack_expected[-1]
                    window = await agent.hold(phase)
                else:
                    hart = hart_values[(lane_index + phase_index) % len(hart_values)]
                    ack = (lane_index + phase_index) & 1
                    drive_sideband(dut, hart, ack)
                    window = await agent.drive(phase, levels)
                hart_expected.append(hart)
                hart_actual.append(read_sideband(dut, "io_hartId_toCore"))
                ack_expected.append(ack)
                ack_actual.append(read_sideband(dut, "io_msiAck_toTile"))
                int_expected.append(tuple(high if name == lane else 0 for name in IRQ_LANE_NAMES))
                int_actual.append(window.outputs)
            agent.finish()
    _compare_all(ut_check, (
        ("M-TOPPASS-HARTID", tuple(hart_expected), tuple(hart_actual)),
        ("M-TOPPASS-MSIACK", tuple(ack_expected), tuple(ack_actual)),
        ("M-TOPPASS-INT", tuple(int_expected), tuple(int_actual)),
    ))


@pytest.mark.scenario("S-PERF-CONST")
def test_perf_const(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins = _reset_clean(dut)
    outputs = (
        "io_perfEvents_3_value", "io_perfEvents_20_value",
        "io_perfEvents_37_value", "io_perfEvents_54_value",
    )
    idle = []
    for _ in range(6):
        dut.Step(1)
        dut.RefreshComb()
        idle.append(tuple(int(getattr(dut, name).value) for name in outputs))
    active = []
    harts = (0x0101010101010101, 0x0202020202020202, 0x0303030303030303)
    for index in range(6):
        pins["io_hartId_fromTile"].ImmSet(harts[index % 3])
        pins["io_msiAck_fromCore"].ImmSet(index & 1)
        dut.Step(1)
        dut.RefreshComb()
        active.append(tuple(int(getattr(dut, name).value) for name in outputs))
    zero = tuple((0, 0, 0, 0) for _ in range(6))
    _compare_all(ut_check, (
        ("M-PERF-CONST-IDLE", zero, tuple(idle)),
        ("M-PERF-CONST-ACTIVE", zero, tuple(active)),
    ))


@pytest.mark.scenario("S-MMIO-BRIDGE")
def test_mmio_bridge(l2top_reset_asserted_before_first_eval, record_property, ut_check):
    from .test_chi_coherence_replay import bound_outer_projection

    changes = bound_outer_projection(
        "mmio-bridge-ordered-20261222", "late",
        "dbbc02593d99a51b286f5416fb8e54fbc8a77e5bc4ada7b569a26297c4e7679d",
        "b4d2eb061c7e458cbded83bc257bcf6ab25c9937f29b5f0de82d557f5471276b",
        1222, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = OrderedMmioMonitor(dut)
    replay_public_inputs(dut, changes, 1222, monitor.sample)
    monitor.finish()

    keys = (
        "opcode", "param", "size", "source", "address",
        "user_memBackType_MM", "user_memPageType_NC", "mask", "data", "corrupt",
    )
    actual_a = tuple(
        tuple(fields[key] for key in keys)
        for _, ready, fields in monitor.requests["local"] if ready
    )
    expected_a = tuple(
        (4, 0, 3, source, address, 1, 1, 0xFF, 0, 0)
        for source, address in enumerate((0x80200000, 0x80200028))
    )
    response_keys = ("opcode", "size", "source", "param", "sink", "denied", "corrupt")
    actual_d = tuple(
        tuple(fields[key] for key in response_keys)
        for _, ready, fields in monitor.responses["outer"][1] if ready
    )
    expected_d = tuple(
        (1, 3, source, 0, 0, 0, 0) for source in range(2)
    )
    _compare_all(ut_check, (
        ("M-MMIO-BRIDGE-A", expected_a, actual_a),
        ("M-MMIO-BRIDGE-RESP", expected_d, actual_d),
    ))
