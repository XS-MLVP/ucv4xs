"""Port bundles for the IssueQueueVialu_1 native DUT.

Every bundle field is bound to a real exported pin.  Binding validates the
pin exists, its width matches the frozen port metadata, its direction matches
the owning channel, and that no physical pin is claimed by more than one
channel.  Missing pins, width changes, duplicate claims and unclaimed exports
raise instead of being silently zero-filled.
"""

from toffee import Bundle, Field


IN = "in"
OUT = "out"


class PortMapError(ValueError):
    """The exported port set does not match the declared bundle map."""


class PortConflictError(PortMapError):
    """A physical pin is claimed by more than one bundle field."""


ENQ_FIELDS = (
    ("valid", 1),
    ("bits_fuType", 32),
    ("bits_opcode", 12),
    ("bits_vm", 1),
    ("bits_src12Rev", 1),
    ("bits_vtype_illegal", 1),
    ("bits_vtype_vma", 1),
    ("bits_vtype_vta", 1),
    ("bits_vtype_vsew", 3),
    ("bits_vtype_vlmul", 3),
    ("bits_srcType_0", 4),
    ("bits_srcType_1", 4),
    ("bits_srcType_2", 4),
    ("bits_v0Ren", 1),
    ("bits_vlRen", 1),
    ("bits_uopIdx", 3),
    ("bits_vpWen", 1),
    ("bits_v0Wen", 1),
    ("bits_selImm", 4),
    ("bits_imm", 32),
    ("bits_vxsatWen", 1),
    ("bits_latency", 3),
    ("bits_robIdx_flag", 1),
    ("bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", 1),
    ("bits_chanelIdx", 3),
    ("bits_psrc_0", 8),
    ("bits_psrc_1", 8),
    ("bits_psrc_2", 8),
    ("bits_psrcV0", 5),
    ("bits_psrcVl", 5),
    ("bits_pdest", 8),
    ("bits_pdestV0", 5),
    ("bits_srcState_0", 1),
    ("bits_srcState_1", 1),
    ("bits_srcState_2", 1),
    ("bits_srcStateV0", 1),
    ("bits_srcStateVl", 1),
)

FLUSH_FIELDS = (
    ("valid", 1),
    ("bits_level", 1),
    ("bits_robIdx_flag", 1),
    ("bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", 1),
)

RESPONSE_FIELDS = (
    ("is0_0_fail", 1),
    ("is0_0_success", 1),
    ("is1_0_fail", 1),
    ("is1_0_success", 1),
)

BUSY_READ_FIELDS = (
    ("vpWbFuBusyTableRead_0", 12),
    ("v0WbFuBusyTableRead_0", 12),
)

ISSUE_FIELDS = (
    ("valid", 1),
    ("bits_fuType", 32),
    ("bits_opcode", 12),
    ("bits_robIdx_flag", 1),
    ("bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", 1),
    ("bits_chanelIdx", 3),
    ("bits_uopIdx", 3),
    ("bits_gpRen_0", 1),
    ("bits_gpRen_1", 1),
    ("bits_gpRen_2", 1),
    ("bits_fpRen_0", 1),
    ("bits_fpRen_1", 1),
    ("bits_fpRen_2", 1),
    ("bits_vpRen_0", 1),
    ("bits_vpRen_1", 1),
    ("bits_vpRen_2", 1),
    ("bits_psrc_0", 8),
    ("bits_psrc_1", 8),
    ("bits_psrc_2", 8),
    ("bits_psrcV0_valid", 1),
    ("bits_psrcV0_bits", 5),
    ("bits_psrcVl_valid", 1),
    ("bits_psrcVl_bits", 5),
    ("bits_imm", 5),
    ("bits_immType", 4),
    ("bits_bypassDelay_0", 2),
    ("bits_bypassDelay_1", 2),
    ("bits_bypassDelay_2", 2),
    ("bits_bypassSource_0_idx", 4),
    ("bits_bypassSource_1_idx", 4),
    ("bits_bypassSource_2_idx", 4),
    ("bits_vpWen", 1),
    ("bits_pdest", 8),
    ("bits_v0Wen", 1),
    ("bits_pdestV0", 5),
    ("bits_vxsatWen", 1),
    ("bits_latency", 3),
    ("bits_vm", 1),
    ("bits_src12Rev", 1),
    ("bits_vtype_illegal", 1),
    ("bits_vtype_vma", 1),
    ("bits_vtype_vta", 1),
    ("bits_vtype_vsew", 3),
    ("bits_vtype_vlmul", 3),
)

BUSY_OUT_FIELDS = (
    ("valid", 1),
    ("bits", 4),
)

STATUS_FIELDS = (
    ("canAccept", 1),
    ("validNum", 5),
)

WAKEUP_GROUPS = (
    ("gpWbVec", 9, (("wen", 1), ("pdest", 8))),
    ("fpWbVec", 7, (("wen", 1), ("pdest", 8), ("delay", 2))),
    ("v0WbVec", 7, (("wen", 1), ("pdest", 5))),
    ("vlWb0Vec", 1, (("wen", 1), ("pdest", 5))),
    ("vpWbM3Vec", 7, (("wen", 1), ("pdest", 7), ("delay", 2))),
)


def _build_schema(dut, group, prefix, expected_direction, claims, owner):
    schema = {}
    for name, width in group:
        full = f"{prefix}{name}"
        try:
            signal = getattr(dut, full)
        except AttributeError as exc:
            raise PortMapError(f"{owner}: missing exported pin {full}") from exc
        if signal.IsInIO():
            actual_direction = IN
        elif signal.IsOutIO():
            actual_direction = OUT
        else:
            actual_direction = "inout"
        if actual_direction != expected_direction:
            raise PortMapError(
                f"{owner}.{name} ({full}) direction mismatch: "
                f"expected={expected_direction}, actual={actual_direction}"
            )
        if full in claims:
            raise PortConflictError(
                f"pin {full} claimed by {claims[full]} and {owner}.{name}"
            )
        claims[full] = f"{owner}.{name}"
        schema[name] = Field(signal, width)
    return schema


def _actual_pin_names(dut):
    inputs, outputs = set(), set()
    for name, value in vars(dut).items():
        if not hasattr(value, "IsInIO") or not hasattr(value, "IsOutIO"):
            continue
        if value.IsInIO():
            inputs.add(name)
        elif value.IsOutIO():
            outputs.add(name)
    return inputs, outputs


class IssueQueueVialuBundles:
    """Direction-checked, uniquely owned bundles over the frozen DUT pins."""

    def __init__(self, dut):
        self.dut = dut
        self._claims = {}
        self._build()

    def _schema(self, group, prefix, direction, owner):
        return _build_schema(
            self.dut, group, prefix, direction, self._claims, owner
        )

    def _build(self):
        dut = self.dut
        clock_reset = (
            ("clock", 1),
            ("reset", 1),
        )
        self.clock_reset = Bundle.bind(
            dut, self._schema(clock_reset, "", IN, "clock_reset"), path="clock_reset"
        )
        self.flush = Bundle.bind(
            dut, self._schema(FLUSH_FIELDS, "in_flush_", IN, "flush"), path="flush"
        )
        self.enq0 = Bundle.bind(
            dut, self._schema(ENQ_FIELDS, "in_enq_0_", IN, "enq0"), path="enq0"
        )
        self.enq1 = Bundle.bind(
            dut, self._schema(ENQ_FIELDS, "in_enq_1_", IN, "enq1"), path="enq1"
        )
        self.response = Bundle.bind(
            dut,
            self._schema(RESPONSE_FIELDS, "in_resps_", IN, "response"),
            path="response",
        )
        self.busy_read = Bundle.bind(
            dut,
            self._schema(
                BUSY_READ_FIELDS, "in_fromWbFuBusyTable_", IN, "busy_read"
            ),
            path="busy_read",
        )
        wakeup = {}
        for group, count, fields in WAKEUP_GROUPS:
            wakeup[group] = tuple(
                Bundle.bind(
                    dut,
                    self._schema(
                        fields,
                        f"in_wakeup_{group}_{index}_",
                        IN,
                        f"wakeup.{group}[{index}]",
                    ),
                    path=f"wakeup.{group}[{index}]",
                )
                for index in range(count)
            )
        self.wakeup = Bundle(wakeup, path="wakeup")
        self.issue = Bundle.bind(
            dut, self._schema(ISSUE_FIELDS, "out_deq_0_", OUT, "issue"), path="issue"
        )
        busy_out = {}
        for name in ("vpWbFuBusyTable", "v0WbFuBusyTable"):
            prefix = f"out_toWbFuBusyTable_{name}In_fromIssueQueue_0_"
            schema = self._schema(
                BUSY_OUT_FIELDS, prefix, OUT, f"busy_out.{name}"
            )
            busy_out[name] = Bundle.bind(dut, schema, path=f"busy_out.{name}")
        self.busy_out = Bundle(busy_out, path="busy_out")
        self.status = Bundle.bind(
            dut, self._schema(STATUS_FIELDS, "out_", OUT, "status"), path="status"
        )
        self._verify_inventory()

    def _verify_inventory(self):
        actual_inputs, actual_outputs = _actual_pin_names(self.dut)
        actual = actual_inputs | actual_outputs
        claimed = set(self._claims)
        missing = sorted(actual - claimed)
        stale = sorted(claimed - actual)
        if missing:
            raise PortMapError("unclaimed exported pins: " + ", ".join(missing))
        if stale:
            raise PortMapError(
                "bundle fields without exported pins: " + ", ".join(stale)
            )
        wrong_direction = []
        for name in sorted(actual_inputs & claimed):
            if not getattr(self.dut, name).IsInIO():
                wrong_direction.append(name)
        for name in sorted(actual_outputs & claimed):
            if not getattr(self.dut, name).IsOutIO():
                wrong_direction.append(name)
        if wrong_direction:
            raise PortMapError(
                "direction mismatch on exported pins: "
                + ", ".join(wrong_direction)
            )
        self.inputs = frozenset(actual_inputs)
        self.outputs = frozenset(actual_outputs)

    def ownership(self):
        return dict(self._claims)
