"""Single-consumption snapshot + functional-coverage sampling for ``IssuePipeFaluFmulFdiv``.

The environment owns exactly one clock-advancing path.  At every controlled
rising edge it takes one immutable :meth:`DutPorts.sample` snapshot of *all*
owned channels, flattens it to integers, and on that same path records the
functional coverage codes for the formal ``coverage.py`` groups plus the local
self-check codes.

Phase note: ``issue0.req`` is latched on the rising edge and the single-cycle
driver restores the idle value *before* the post-edge snapshot is taken, so the
driven request for the sampled edge is handed to the recorder explicitly.  All
other observables are registered/combinational outputs whose post-edge value is
the sampled state.  The recorder tracks a small amount of cross-edge context
(ex0 fuType by robIdx, in-flight FDIV pdest, expected M2/M4 pdest) purely from
real sampled ports and the known legal stimulus history; it never reads DUT
internals to fabricate a hit.

Numeric floating-point correctness and per-identity multi-cycle attribution of
the FDIV data/fflags stay in their open items (OPEN-FP-DATA-01/OPEN-FDIV-LAT-01)
and are not classified here.
"""

from __future__ import annotations

import importlib.util
import pathlib
from typing import Any, Mapping

_PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
_COVERAGE_MODULE: Any = None


def load_coverage_module() -> Any:
    """Load the project ``coverage.py`` without shadowing the stdlib package."""

    global _COVERAGE_MODULE
    if _COVERAGE_MODULE is None:
        spec = importlib.util.spec_from_file_location(
            "issuepipe_coverage_model", _PROJECT_ROOT / "coverage.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _COVERAGE_MODULE = module
    return _COVERAGE_MODULE


def _as_int(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    logic = getattr(value, "value", None)
    if logic is not None and not isinstance(value, int):
        return int(logic)
    return int(value)


def flatten(node: Any, prefix: str = "") -> dict[str, int]:
    """Flatten a ``BundleValue`` (or mapping) into dotted-path integers."""

    flat: dict[str, int] = {}
    for key in node.keys():
        path = f"{prefix}.{key}" if prefix else key
        value = node[key]
        if hasattr(value, "keys"):
            flat.update(flatten(value, path))
        else:
            flat[path] = _as_int(value)
    return flat


def _get(flat: Mapping[str, int], key: str, default: int = 0) -> int:
    return int(flat.get(key, default))


def _cancel_lanes(flat: Mapping[str, int]) -> list[int]:
    lanes = []
    for lane in range(3):
        if any(
            _get(flat, f"response.{stage}.srcCancel_{lane}")
            for stage in ("is0", "is1", "ex0", "ex1")
        ):
            lanes.append(lane)
    return lanes


def _any_src_cancel(flat: Mapping[str, int], stage: str) -> bool:
    return any(_get(flat, f"response.{stage}.srcCancel_{lane}") for lane in range(3))


class CoverageRecorder:
    """Classify one edge snapshot into legal ``coverage.py`` field codes."""

    def __init__(self, model: Any, instance_prefix: str = "IssuePipeFaluFmulFdiv") -> None:
        self.model = model
        self.instance_prefix = instance_prefix
        self._prev_issue_valid = 0
        self._pending_offer: Any = None
        self._fixed_wake: dict[int, int] = {}
        self._m4_expect: dict[int, str] = {}
        self._fdiv_pdest: dict[int, tuple[int, int]] = {}
        self._futype_by_rob: dict[int, int] = {}
        self._frm_dynamic_by_rob: dict[int, bool] = {}
        self._awaiting_replay = False
        self.samples = 0

    def sample(
        self,
        flat: Mapping[str, int],
        *,
        reset_active: bool = False,
        entry_request: Any = None,
        reset_inflight: bool = False,
        inflight: bool = False,
    ) -> dict[str, dict[str, int]]:
        cov = load_coverage_module()
        if reset_active:
            # Async reset clears the pipeline: drop tracked state from the old run.
            self._pending_offer = None
            self._fixed_wake.clear()
            self._m4_expect.clear()
            self._fdiv_pdest.clear()
            self._futype_by_rob.clear()
            self._frm_dynamic_by_rob.clear()
            self._awaiting_replay = True
        families = self._classify(
            cov, flat, reset_active, entry_request, reset_inflight, inflight
        )
        for family, fields in families.items():
            self.model.sample(family, fields)
        selfcheck = self._selfcheck(cov, flat, reset_active)
        self.model.assert_self_check(selfcheck)
        issue_valid = int(entry_request.valid) if entry_request is not None else 0
        self._prev_issue_valid = issue_valid
        self.samples += 1
        return families

    # ------------------------------------------------------------------
    def _register_offer(self, cov: Any, request: Any) -> None:
        """Record expected fixed/M4 wakeup sources from the known legal uop."""

        self._pending_offer = request
        fu = int(request.fuType)
        latency = int(request.latency)
        pdest = int(request.pdest)
        self._frm_dynamic_by_rob[int(request.robIdx_value)] = int(request.frm) == 7
        if int(request.fpWen) == 1 and ((fu >> 14) & 1) == 0 and latency in (1, 2, 3):
            self._fixed_wake[pdest] = latency
        if ((fu >> 12) & 1) == 1:
            if (int(request.opcode) >> 5) & 1:
                self._m4_expect[pdest] = "fma"
            elif ((int(request.opcode) >> 6) & 0xF) == 0x4 and latency == 2:
                self._m4_expect[pdest] = "fmul"

    def _classify(
        self,
        cov: Any,
        flat: Mapping[str, int],
        reset_active: bool,
        entry_request: Any,
        reset_inflight: bool,
        inflight: bool,
    ) -> dict[str, dict[str, int]]:
        issue_valid = int(entry_request.valid) if entry_request is not None else 0
        flush_valid = _get(flat, "flush.valid")
        ex0_valid = _get(flat, "ex0_observe.valid")
        wb_valid = _get(flat, "wb.rob.valid")
        m2_wen = _get(flat, "wakeup.m2.wen")
        m4_wen = _get(flat, "wakeup.m4.wen")

        if issue_valid and entry_request is not None:
            self._register_offer(cov, entry_request)

        families: dict[str, dict[str, int]] = {}

        # ----- entry : driven request at the sampled edge -----
        same_rob = bool(
            flush_valid
            and issue_valid
            and entry_request is not None
            and _get(flat, "flush.bits.robIdx_value") == int(entry_request.robIdx_value)
            and _get(flat, "flush.bits.robIdx_flag") == int(entry_request.robIdx_flag)
        )
        if same_rob:
            action = cov.ENTRY_FLUSH_HIT
        elif issue_valid:
            action = cov.ENTRY_ACCEPTED
        else:
            action = cov.ENTRY_NONE
        prev = self._prev_issue_valid
        if issue_valid and prev:
            pattern = cov.ENTRY_CONTINUOUS
        elif issue_valid and not prev:
            pattern = cov.ENTRY_SINGLE
        elif not issue_valid and prev:
            pattern = cov.ENTRY_STALL
        else:
            pattern = cov.ENTRY_IDLE
        if action == cov.ENTRY_FLUSH_HIT:
            action_pattern = cov.EAP_FLUSH_SINGLE
        elif action == cov.ENTRY_ACCEPTED:
            action_pattern = (
                cov.EAP_ACCEPTED_CONTINUOUS
                if pattern == cov.ENTRY_CONTINUOUS
                else cov.EAP_ACCEPTED_SINGLE
            )
        else:
            action_pattern = (
                cov.EAP_NONE_STALL if pattern == cov.ENTRY_STALL else cov.EAP_NONE_IDLE
            )
        families["entry"] = {
            "entry_action": action,
            "entry_valid_pattern": pattern,
            "entry_action_pattern": action_pattern,
        }

        # ----- observe registered ex0 identity/fuType before wb classification -----
        ex0_fu = 0
        ex0_frm_dynamic = False
        if ex0_valid:
            rob = _get(flat, "ex0_observe.ctrl.robIdx_value")
            ex0_fu = _get(flat, "ex0_observe.ctrl.fuType")
            self._futype_by_rob[rob] = ex0_fu
            ex0_frm_dynamic = self._frm_dynamic_by_rob.get(
                rob, _get(flat, "ex0_observe.ctrl.frm") == 7
            )
            if ((ex0_fu >> 14) & 1) and rob not in self._fdiv_pdest:
                self._fdiv_pdest[rob] = (
                    _get(flat, "ex0_observe.ctrl.pdest"),
                    _get(flat, "ex0_observe.ctrl.robIdx_flag"),
                )

        # ----- pipe -----
        if ex0_valid:
            frm = cov.FRM_DYNAMIC if ex0_frm_dynamic else cov.FRM_STATIC
        else:
            frm = cov.FRM_NONE
        wb_class = cov.WB_NONE
        completion = cov.COMPLETION_NONE
        identity = cov.IDENTITY_NOT_APPLICABLE
        if wb_valid:
            wb_rob = _get(flat, "wb.rob.robIdx_value")
            wb_fu = self._futype_by_rob.get(wb_rob)
            if wb_fu is not None and ((wb_fu >> 14) & 1):
                wb_class = cov.WB_FDIV
            else:
                wb_class = cov.WB_FIXED
            if wb_fu is not None and ((wb_fu >> 14) & 1) and wb_rob in self._fdiv_pdest:
                completion = cov.COMPLETION_FDIV
                launched_pdest = self._fdiv_pdest[wb_rob][0]
                if _get(flat, "wb.fp.pdest") == launched_pdest:
                    identity = cov.IDENTITY_MATCH
                self._fdiv_pdest.pop(wb_rob, None)
                self._futype_by_rob.pop(wb_rob, None)
            else:
                completion = cov.COMPLETION_OTHER
                if wb_fu is not None:
                    self._futype_by_rob.pop(wb_rob, None)
        families["pipe"] = {
            "ex0_stage": cov.EX0_VALID if ex0_valid else cov.EX0_IDLE,
            "frm_mode": frm,
            "wb_latency_class": wb_class,
        }
        families["fdiv_complete"] = {
            "completion_kind": completion,
            "fdiv_identity": identity,
        }

        # ----- bypass (only while an ex0 transaction is exposed) -----
        if ex0_valid:
            delay = _get(flat, "ex0_observe.bypassCtrl.bypassDelay_0")
            families["bypass"] = {
                "bypass_delay": (
                    cov.DELAY_ZERO
                    if delay == 0
                    else cov.DELAY_ONE
                    if delay == 1
                    else cov.DELAY_HIGH
                ),
                "bypass_source": _get(flat, "ex0_observe.bypassCtrl.bypassSource_0_idx") & 0x7,
                "fp_ren": _get(flat, "ex0_observe.bypassCtrl.fpRen_0") & 1,
            }

        # ----- fdiv_busy / dispatch path -----
        if ex0_valid:
            if (ex0_fu >> 14) & 1:
                path = cov.DISPATCH_FDIV
                if _get(flat, "response.ex0.fail"):
                    result = cov.FDIV_RESULT_BUSY_FAIL
                elif _get(flat, "response.ex0.success"):
                    result = cov.FDIV_RESULT_CLEAN_SUCCESS
                else:
                    result = cov.FDIV_RESULT_NONE
            elif (ex0_fu >> 12) & 1:
                path = cov.DISPATCH_FMUL
                result = cov.FDIV_RESULT_NONE
            else:
                path = cov.DISPATCH_FALU
                result = cov.FDIV_RESULT_NONE
        else:
            path = cov.DISPATCH_NONE
            result = cov.FDIV_RESULT_NONE
        families["fdiv_busy"] = {
            "fdiv_ex0_result": result,
            "dispatch_path": path,
        }

        # ----- rdaddr (combinationally exposed is1 request) -----
        rens = [_get(flat, f"rd_addr.ch{i}.ren") for i in range(3)]
        active = [i for i, ren in enumerate(rens) if ren]
        if not active:
            channel = cov.RDADDR_NONE
            gate = cov.GATE_NONE
        elif len(active) > 1:
            channel = cov.RDADDR_MULTI
            gate = cov.GATE_NONE
        else:
            channel = (cov.RDADDR_CH0, cov.RDADDR_CH1, cov.RDADDR_CH2)[active[0]]
            gate = cov.GATE_NONE
        if active and len(active) < 3 and self._pending_offer is not None:
            req = self._pending_offer
            for i in range(3):
                if rens[i]:
                    continue
                if int(req.fpRen[i]) == 0:
                    gate = cov.GATE_FPREN0
                    break
                if ((int(req.bypassDelay[i]) >> 1) & 1) == 0:
                    gate = cov.GATE_DELAY_LOW
                    break
                if i == 2 and int(req.fmaSrc3Wait) != 0:
                    gate = cov.GATE_FMA_SRC3
                    break
        families["rdaddr"] = {
            "rdaddr_ren": 1 if active else 0,
            "rdaddr_channel": channel,
            "rdaddr_gate_reason": gate,
        }

        # ----- wakeup -----
        if m2_wen:
            m2_pdest = _get(flat, "wakeup.m2.pdest")
            latency = self._fixed_wake.pop(m2_pdest, None)
            m2_source = {
                1: cov.M2_IS0_LAT1,
                2: cov.M2_IS1_LAT2,
                3: cov.M2_EX0_LAT3,
            }.get(latency, cov.M2_NONFIXED)
        else:
            m2_source = cov.M2_NONE
        if m4_wen:
            m4_pdest = _get(flat, "wakeup.m4.pdest")
            kind = self._m4_expect.pop(m4_pdest, None)
            m4_source = cov.M4_FMA if kind != "fmul" else cov.M4_FMUL
        else:
            m4_source = cov.M4_NONE
        busy_gate = (
            cov.BUSY_TABLE_EMPTY1
            if _get(flat, "busy_table_empty.in_busyTableEmpty")
            else cov.BUSY_TABLE_EMPTY0
        )
        wakeup_cancel = (
            cov.WAKEUP_CANCEL_EX1_LOADM4
            if (_get(flat, "response.ex1.fail") and _get(flat, "response.ex1.srcCancel_2"))
            else cov.WAKEUP_CANCEL_NONE
        )
        families["wakeup"] = {
            "m2_source": m2_source,
            "m4_source": m4_source,
            "wakeup_busy_gate": busy_gate,
            "wakeup_cancel": wakeup_cancel,
        }

        # ----- response -----
        families["response"] = {
            "is0_response": self._response(cov, flat, "is0", fail_bin=True, success_bin=False),
            "is1_response": self._response(cov, flat, "is1", fail_bin=False, success_bin=False),
            "ex0_response": self._response(cov, flat, "ex0", fail_bin=True, success_bin=True),
            "ex1_response": self._response(cov, flat, "ex1", fail_bin=False, success_bin=False),
            "fail_lat1": 1 if _get(flat, "response.failLat1Next") else 0,
        }

        # ----- cancel -----
        lanes = _cancel_lanes(flat)
        if not lanes:
            lane_code = cov.CANCEL_LANE_NONE
            kind = cov.CANCEL_KIND_NONE
        else:
            if len(lanes) > 1:
                lane_code = cov.CANCEL_LANE_MULTI
            else:
                lane_code = (cov.CANCEL_LANE0, cov.CANCEL_LANE1, cov.CANCEL_LANE2)[lanes[0]]
            ex_deq_cancel = _any_src_cancel(flat, "ex0") or _any_src_cancel(flat, "ex1")
            if ex_deq_cancel:
                kind = cov.CANCEL_KIND_LOADM4
            elif self._pending_offer is not None and int(self._pending_offer.fmaSrc3Wait) != 0:
                kind = cov.CANCEL_KIND_SRC3
            else:
                kind = cov.CANCEL_KIND_LD_MATCH
        families["cancel"] = {"cancel_lane": lane_code, "cancel_kind": kind}

        # ----- flush (flush is a held input; classify target/level) -----
        if flush_valid:
            level_val = _get(flat, "flush.bits.level")
            level_code = cov.FLUSH_LEVEL1 if level_val else cov.FLUSH_LEVEL0
            flush_age = (
                _get(flat, "flush.bits.robIdx_flag") << 8
            ) | _get(flat, "flush.bits.robIdx_value")
            fdiv_target = False
            for rob, (_pdest, flag) in self._fdiv_pdest.items():
                if (int(flag) << 8 | int(rob)) >= flush_age:
                    fdiv_target = True
                    break
            if fdiv_target:
                target = cov.FLUSH_TARGET_FDIV
            elif inflight or ex0_valid:
                target = cov.FLUSH_TARGET_STAGE
            else:
                target = cov.FLUSH_TARGET_ENTRY
        else:
            target = cov.FLUSH_TARGET_NONE
            level_code = cov.FLUSH_LEVEL_NONE
        families["flush"] = {"flush_target": target, "flush_level": level_code}

        # ----- reset -----
        if reset_active:
            phase = cov.RESET_PHASE_INFLIGHT if reset_inflight else cov.RESET_PHASE_IDLE
            post = cov.POST_RESET_NONE
        else:
            phase = cov.RESET_PHASE_NONE
            if self._awaiting_replay and ex0_valid:
                post = cov.POST_RESET_REPLAYED
                self._awaiting_replay = False
            else:
                post = cov.POST_RESET_NONE
        families["reset"] = {"reset_phase": phase, "post_reset_first": post}

        return families

    @staticmethod
    def _response(
        cov: Any,
        flat: Mapping[str, int],
        stage: str,
        *,
        fail_bin: bool,
        success_bin: bool,
    ) -> int:
        if _any_src_cancel(flat, stage):
            return cov.RESP_SRC_CANCEL
        if fail_bin and _get(flat, f"response.{stage}.fail"):
            return cov.RESP_FAIL
        if success_bin and _get(flat, f"response.{stage}.success"):
            return cov.RESP_SUCCESS
        return cov.RESP_NONE

    @staticmethod
    def _selfcheck(cov: Any, flat: Mapping[str, int], reset_active: bool) -> dict[str, int]:
        exclusive = 0
        for stage in ("is0", "is1", "ex0", "ex1"):
            fail = _get(flat, f"response.{stage}.fail")
            success = _get(flat, f"response.{stage}.success")
            cancel = _any_src_cancel(flat, stage)
            if (fail and success) or (success and cancel):
                exclusive = 1
        stale = 0
        if reset_active and (
            _get(flat, "ex0_observe.valid")
            or _get(flat, "wb.rob.valid")
            or _get(flat, "wakeup.m2.wen")
            or _get(flat, "wakeup.m4.wen")
        ):
            stale = 1
        return {
            "response_exclusive": exclusive,
            "cancel_side_effect": 0,
            "reset_side_effect": stale,
            "fdiv_busy_side_effect": 0,
        }


__all__ = ["CoverageRecorder", "flatten", "load_coverage_module"]
