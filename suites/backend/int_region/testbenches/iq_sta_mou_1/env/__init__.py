"""Real-pin bindings for IssueQueueStaMou_1.

The input and output bundles are intentionally separate.  This keeps driver
ownership and observation ownership disjoint while still checking every
physical pin name and width through ``Bundle.bind``.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee import (
    Bundle,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from suites.backend.int_region.testbenches.iq_sta_mou_1.coverage import FunctionalCoverage
from suites.backend.int_region.testbenches.iq_sta_mou_1.transactions import EnqueueTransaction


def _f(name: str, width: int = 1) -> Field:
    return Field(name, width=width)


def _field_names(schema: Mapping[str, Any]) -> list[str]:
    names: list[str] = []
    for value in schema.values():
        if isinstance(value, Field):
            names.append(value.source)
        else:
            names.extend(_field_names(value))
    return names


def _enq_schema(channel: int) -> dict[str, Field]:
    prefix = f"io_enq_{channel}_bits_"
    schema = {
        "valid": _f(f"io_enq_{channel}_valid"),
        "bits": {
            "isRVC": _f(prefix + "isRVC"),
            "ftqPtr_flag": _f(prefix + "ftqPtr_flag"),
            "ftqPtr_value": _f(prefix + "ftqPtr_value", 6),
            "ftqOffset": _f(prefix + "ftqOffset", 5),
            "srcType_0": _f(prefix + "srcType_0", 4),
            "fuType": _f(prefix + "fuType", 32),
            "fuOpType": _f(prefix + "fuOpType", 12),
            "rfWen": _f(prefix + "rfWen"),
            "selImm": _f(prefix + "selImm", 4),
            "imm": _f(prefix + "imm", 32),
            "vtype_illegal": _f(prefix + "vtype_illegal"),
            "vtype_vma": _f(prefix + "vtype_vma"),
            "vtype_vta": _f(prefix + "vtype_vta"),
            "vtype_vsew": _f(prefix + "vtype_vsew", 3),
            "vtype_vlmul": _f(prefix + "vtype_vlmul", 3),
            "robIdx_flag": _f(prefix + "robIdx_flag"),
            "robIdx_value": _f(prefix + "robIdx_value", 8),
            "robIdx_isFormer": _f(prefix + "robIdx_isFormer"),
            "chanelIdx": _f(prefix + "chanelIdx", 3),
            "psrc_0": _f(prefix + "psrc_0", 8),
            "psrcVl": _f(prefix + "psrcVl", 5),
            "pdest": _f(prefix + "pdest", 8),
            "storeSetHit": _f(prefix + "storeSetHit"),
            "ssid": _f(prefix + "ssid", 6),
            "srcState_0": _f(prefix + "srcState_0"),
            "srcLoadDependency_0_0": _f(prefix + "srcLoadDependency_0_0", 2),
            "srcLoadDependency_0_1": _f(prefix + "srcLoadDependency_0_1", 2),
            "srcLoadDependency_0_2": _f(prefix + "srcLoadDependency_0_2", 2),
            "useRegCache_0": _f(prefix + "useRegCache_0"),
            "regCacheIdx_0": _f(prefix + "regCacheIdx_0", 6),
            "srcStateV0": _f(prefix + "srcStateV0"),
            "srcStateVl": _f(prefix + "srcStateVl"),
            "sqIdx_first_flag": _f(prefix + "sqIdx_first_flag"),
            "sqIdx_second_flag": _f(prefix + "sqIdx_second_flag"),
            "sqIdx_value": _f(prefix + "sqIdx_value", 6),
        },
    }
    return schema


def _wakeup_iq_schema(prefix: str, *, delayed: bool) -> dict[str, Any]:
    base = f"io_wakeupFrom{'IQDelayed' if delayed else 'IQ'}_{prefix}_bits_"
    schema: dict[str, Any] = {
        "rfWen": _f(base + "rfWen"),
        "pdest": _f(base + "pdest", 8),
        "rcDest": _f(base + "rcDest", 6),
    }
    if int(prefix) <= 5:
        schema.update(
            {
                "loadDependency_0": _f(base + "loadDependency_0", 2),
                "loadDependency_1": _f(base + "loadDependency_1", 2),
                "loadDependency_2": _f(base + "loadDependency_2", 2),
                "is0Lat": _f(base + "is0Lat"),
            }
        )
    return schema


INPUT_SCHEMA: dict[str, Any] = {
    "reset": _f("reset"),
    "flush": {
        "valid": _f("io_flush_valid"),
        "bits": {
            "level": _f("io_flush_bits_level"),
            "robIdx_flag": _f("io_flush_bits_robIdx_flag"),
            "robIdx_value": _f("io_flush_bits_robIdx_value", 8),
            "robIdx_isFormer": _f("io_flush_bits_robIdx_isFormer"),
        },
    },
    "enq_0": _enq_schema(0),
    "enq_1": _enq_schema(1),
    "resp": {
        "og0_failed": _f("io_og0Resp_0_failed"),
        "s0_failed": _f("io_s0Resp_0_failed"),
        "s2_failed": _f("io_s2Resp_0_failed"),
        "s2_finalSuccess": _f("io_s2Resp_0_finalSuccess"),
    },
    "wakeup_wb": {
        "valid": _f("io_wakeupFromWB_1_valid"),
        "bits": {
            "rfWen": _f("io_wakeupFromWB_1_bits_rfWen"),
            "pdest": _f("io_wakeupFromWB_1_bits_pdest", 8),
        },
    },
    "wakeup_iq": {
        f"iq_{index}": _wakeup_iq_schema(str(index), delayed=False)
        for index in range(8, -1, -1)
    },
    "wakeup_wb_delayed": {
        "valid": _f("io_wakeupFromWBDelayed_1_valid"),
        "bits": {
            "rfWen": _f("io_wakeupFromWBDelayed_1_bits_rfWen"),
            "pdest": _f("io_wakeupFromWBDelayed_1_bits_pdest", 8),
        },
    },
    "wakeup_iq_delayed": {
        f"iq_{index}": _wakeup_iq_schema(str(index), delayed=True)
        for index in range(8, -1, -1)
    },
    "og0Cancel": {
        f"cancel_{index}": _f(f"io_og0Cancel_{index}")
        for index in (0, 2, 4, 6, 7, 8)
    },
    "ldCancel": {
        f"ld_{index}": _f(f"io_ldCancel_{index}_ld2Cancel")
        for index in range(3)
    },
    "deqDelay_ready": _f("io_deqDelay_0_ready"),
}

OUTPUT_SCHEMA: dict[str, Any] = {
    "enq_0_ready": _f("io_enq_0_ready"),
    "wakeupToLRQ": {
        "valid": _f("io_wakeupToLRQ_0_valid"),
        "bits": {
            "sqIdx_first_flag": _f("io_wakeupToLRQ_0_bits_sqIdx_first_flag"),
            "sqIdx_second_flag": _f("io_wakeupToLRQ_0_bits_sqIdx_second_flag"),
            "sqIdx_value": _f("io_wakeupToLRQ_0_bits_sqIdx_value", 6),
        },
    },
    "validCntDeqVec_0": _f("io_validCntDeqVec_0", 5),
    "deqDelay": {
        "valid": _f("io_deqDelay_0_valid"),
        "bits": {
            "rcIdx_0": _f("io_deqDelay_0_bits_rcIdx_0", 6),
            "fuType": _f("io_deqDelay_0_bits_fuType", 32),
            "robIdx_flag": _f("io_deqDelay_0_bits_robIdx_flag"),
            "robIdx_value": _f("io_deqDelay_0_bits_robIdx_value", 8),
            "robIdx_isFormer": _f("io_deqDelay_0_bits_robIdx_isFormer"),
            "chanelIdx": _f("io_deqDelay_0_bits_chanelIdx", 3),
            "rfBankRen_0_0": _f("io_deqDelay_0_bits_rfBankRen_0_0"),
            "rfBankRen_0_1": _f("io_deqDelay_0_bits_rfBankRen_0_1"),
            "rfBankRen_0_2": _f("io_deqDelay_0_bits_rfBankRen_0_2"),
            "rfBankRen_0_3": _f("io_deqDelay_0_bits_rfBankRen_0_3"),
            "v0Ren": _f("io_deqDelay_0_bits_v0Ren"),
            "vlRen": _f("io_deqDelay_0_bits_vlRen"),
            "rfWen": _f("io_deqDelay_0_bits_rfWen"),
            "pdest": _f("io_deqDelay_0_bits_pdest", 8),
            "ftqIdx_flag": _f("io_deqDelay_0_bits_ftqIdx_flag"),
            "ftqIdx_value": _f("io_deqDelay_0_bits_ftqIdx_value", 6),
            "ftqOffset": _f("io_deqDelay_0_bits_ftqOffset", 5),
            "dataSources_0_value": _f("io_deqDelay_0_bits_dataSources_0_value", 4),
            "exuSources_0_value": _f("io_deqDelay_0_bits_exuSources_0_value", 4),
            "loadDependency_0": _f("io_deqDelay_0_bits_loadDependency_0", 2),
            "loadDependency_1": _f("io_deqDelay_0_bits_loadDependency_1", 2),
            "loadDependency_2": _f("io_deqDelay_0_bits_loadDependency_2", 2),
        },
    },
    "deqOg1Payload": {
        "isRVC": _f("io_deqOg1Payload_0_isRVC"),
        "fuOpType": _f("io_deqOg1Payload_0_fuOpType", 12),
        "selImm": _f("io_deqOg1Payload_0_selImm", 4),
        "imm": _f("io_deqOg1Payload_0_imm", 12),
        "vtype_illegal": _f("io_deqOg1Payload_0_vtype_illegal"),
        "vtype_vma": _f("io_deqOg1Payload_0_vtype_vma"),
        "vtype_vta": _f("io_deqOg1Payload_0_vtype_vta"),
        "vtype_vsew": _f("io_deqOg1Payload_0_vtype_vsew", 3),
        "vtype_vlmul": _f("io_deqOg1Payload_0_vtype_vlmul", 3),
        "psrc_0": _f("io_deqOg1Payload_0_psrc_0", 8),
        "psrcV0": _f("io_deqOg1Payload_0_psrcV0", 5),
        "psrcVl": _f("io_deqOg1Payload_0_psrcVl", 5),
        "storeSetHit": _f("io_deqOg1Payload_0_storeSetHit"),
        "ssid": _f("io_deqOg1Payload_0_ssid", 6),
        "sqIdx_first_flag": _f("io_deqOg1Payload_0_sqIdx_first_flag"),
        "sqIdx_second_flag": _f("io_deqOg1Payload_0_sqIdx_second_flag"),
        "sqIdx_value": _f("io_deqOg1Payload_0_sqIdx_value", 6),
    },
}


class IssueQueueBundles:
    """Bind and expose the real IssueQueueStaMou_1 pin surface."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.inputs = Bundle.bind(dut, INPUT_SCHEMA, path="IssueQueueStaMou_1.inputs")
        self.outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="IssueQueueStaMou_1.outputs")
        for pin_name in _field_names(INPUT_SCHEMA):
            getattr(dut, pin_name).AsImmWrite()

    def drive(self, values: Mapping[str, Any]) -> None:
        self.inputs.drive(values)

    def sample(self):
        return self.outputs.sample()


def _zero_inputs(schema: Mapping[str, Any]) -> dict[str, Any]:
    state: dict[str, Any] = {}
    for key, value in schema.items():
        if isinstance(value, Field):
            state[key] = 0
        else:
            state[key] = _zero_inputs(value)
    return state


def _ones_inputs(schema: Mapping[str, Any]) -> dict[str, Any]:
    state: dict[str, Any] = {}
    for key, value in schema.items():
        if isinstance(value, Field):
            state[key] = 1
        else:
            state[key] = _ones_inputs(value)
    return state


def _plain(value: Any) -> Any:
    if hasattr(value, "as_dict"):
        value = value.as_dict()
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if hasattr(value, "as_int"):
        return value.as_int()
    return value


def _widths(value: Any, schema: Mapping[str, Any]) -> Any:
    if isinstance(schema, Field):
        return getattr(value, "width", None)
    return {key: _widths(value[key], node) for key, node in schema.items()}


def _merge_state(base: Mapping[str, Any], patch: Mapping[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(dict(base))
    for key, value in patch.items():
        if isinstance(value, Mapping):
            current = result.get(key)
            if not isinstance(current, dict):
                current = {}
                result[key] = current
            result[key] = _merge_state(current, value)
        else:
            result[key] = value
    return result


def _validate_patch_keys(schema: Mapping[str, Any], patch: Mapping[str, Any], path: str = "") -> None:
    for key, value in patch.items():
        if key not in schema:
            raise KeyError(f"unknown input field: {path}{key}")
        node = schema[key]
        if isinstance(node, Field):
            if isinstance(value, Mapping):
                raise TypeError(f"{path}{key} must be a scalar")
        else:
            if not isinstance(value, Mapping):
                raise TypeError(f"{path}{key} must be a mapping")
            _validate_patch_keys(node, value, f"{path}{key}.")


@dataclass(frozen=True)
class CycleObservation:
    cycle: int
    tick: int | None
    inputs: dict[str, Any]
    actual_inputs: dict[str, Any]
    outputs: dict[str, Any]
    output_widths: dict[str, Any]

    @property
    def deq_valid(self) -> bool:
        return bool(self.outputs["deqDelay"]["valid"])

    @property
    def deq_bits(self) -> dict[str, int]:
        return self.outputs["deqDelay"]["bits"]

    @property
    def og1_payload(self) -> dict[str, int]:
        return self.outputs["deqOg1Payload"]

    @property
    def lrq_valid(self) -> bool:
        return bool(self.outputs["wakeupToLRQ"]["valid"])

    @property
    def lrq_bits(self) -> dict[str, int]:
        return self.outputs["wakeupToLRQ"]["bits"]

    @property
    def valid_count(self) -> int:
        return int(self.outputs["validCntDeqVec_0"])


class OutstandingTransactionsError(AssertionError):
    """Raised when finish is asked to accept unresolved DUT obligations."""


@dataclass(frozen=True)
class EnqueueAcceptance:
    transaction: EnqueueTransaction
    observation: CycleObservation


@dataclass(frozen=True)
class DequeueResponse:
    transaction: EnqueueTransaction
    observation: CycleObservation
    deq_widths: dict[str, Any]
    og1_widths: dict[str, Any]


class IssueQueueEnv:
    """Cycle-level transaction environment over one real DUT Execution."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundles = IssueQueueBundles(dut)
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self.monitor: SamplingMonitor | None = None
        self._idle_inputs = _zero_inputs(INPUT_SCHEMA)
        self.history: list[CycleObservation] = []
        self.previous_outputs: dict[str, Any] | None = None
        self.cycle_count = 0
        self.accepted: list[EnqueueTransaction] = []
        self.observed_deq: list[tuple[CycleObservation, EnqueueTransaction | None]] = []
        self._unread_deq: list[tuple[CycleObservation, EnqueueTransaction | None]] = []
        self._pending_acceptance: dict[tuple[int, ...], EnqueueTransaction] = {}
        self._issued_outstanding: dict[tuple[int, ...], tuple[EnqueueTransaction, int]] = {}
        self._completed: set[tuple[int, ...]] = set()
        self.checker = Scoreboard("IssueQueueStaMou_1.deq")
        self.coverage = FunctionalCoverage()

    async def __aenter__(self) -> "IssueQueueEnv":
        native_clock = self.dut.GetXClock()
        if not native_clock.HasClockPin(self.dut.clock):
            native_clock.AddPin(self.dut.clock)
        self.backend = XCommClockBackend(self.dut)
        self.clock = self.dut.clock
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=lambda _event: {
                "inputs": self.bundles.inputs.sample(),
                "outputs": self.bundles.outputs.sample(),
            },
            delivery="lossless",
            capacity=100000,
        )
        self.execution = Execution(self.backend, monitors=[self.monitor])
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, tb)
        finally:
            if self.backend is not None:
                self.backend.close()

    async def step(self, *patches: Mapping[str, Any], cycles: int = 1) -> list[CycleObservation]:
        """Drive a full input state, then capture the stable post-edge snapshot."""
        if self.execution is None or self.monitor is None:
            raise RuntimeError("IssueQueueEnv must be entered before stepping")
        merged = _merge_state(self._idle_inputs, {})
        for patch in patches:
            _validate_patch_keys(INPUT_SCHEMA, patch)
            merged = _merge_state(merged, patch)

        observations: list[CycleObservation] = []
        for _ in range(cycles):
            prior_ready = None if self.previous_outputs is None else int(
                self.previous_outputs["enq_0_ready"]
            )
            await FallingEdge(self.clock)
            self.bundles.drive(merged)
            await RisingEdge(self.clock)
            transfer = await self.monitor.recv()
            raw_captured = transfer.value
            captured = _plain(raw_captured)
            obs = CycleObservation(
                cycle=self.cycle_count,
                tick=getattr(transfer.event, "tick", None),
                inputs=copy.deepcopy(merged),
                actual_inputs=captured["inputs"],
                outputs=captured["outputs"],
                output_widths=_widths(raw_captured["outputs"], OUTPUT_SCHEMA),
            )
            outputs = obs.outputs
            self.history.append(obs)
            self._record_cycle(obs, prior_ready)
            self.previous_outputs = outputs
            self.cycle_count += 1
            observations.append(obs)
        return observations

    def _record_cycle(self, obs: CycleObservation, prior_ready: int | None) -> None:
        reset = bool(obs.inputs["reset"])
        flush = bool(obs.inputs["flush"]["valid"])

        if obs.deq_valid:
            matched = self._match_output(obs)
            self.observed_deq.append((obs, matched))
            self._unread_deq.append((obs, matched))
            if matched is not None:
                identity = matched.identity
                self._pending_acceptance.pop(identity, None)
                self._issued_outstanding[identity] = (matched, obs.cycle)

        response = obs.inputs["resp"]
        if response["s2_finalSuccess"]:
            if len(self._issued_outstanding) == 1:
                identity, (txn, _issued_cycle) = next(iter(self._issued_outstanding.items()))
                self._issued_outstanding.pop(identity)
                self._completed.add(identity)
                self._pending_acceptance.pop(identity, None)
        elif response["og0_failed"] or response["s0_failed"] or response["s2_failed"]:
            if len(self._issued_outstanding) == 1:
                identity, (txn, _issued_cycle) = next(iter(self._issued_outstanding.items()))
                self._issued_outstanding.pop(identity)
                self._pending_acceptance[identity] = txn

        if flush and obs.inputs["flush"]["bits"]["level"] == 1:
            flush_bits = obs.inputs["flush"]["bits"]
            for ledger in (self._pending_acceptance, self._issued_outstanding):
                for identity in list(ledger):
                    txn = ledger[identity] if ledger is self._pending_acceptance else ledger[identity][0]
                    if (
                        txn.rob_flag,
                        txn.rob_value,
                        txn.rob_is_former,
                    ) == (
                        flush_bits["robIdx_flag"],
                        flush_bits["robIdx_value"],
                        flush_bits["robIdx_isFormer"],
                    ):
                        ledger.pop(identity)

        if not reset and not flush and prior_ready == 1:
            for channel in (0, 1):
                enq = obs.inputs[f"enq_{channel}"]
                if enq["valid"]:
                    txn = self._transaction_from_input(channel, enq)
                    if txn.identity in self._pending_acceptance or txn.identity in self._issued_outstanding:
                        raise ValueError(f"duplicate outstanding identity accepted: {txn.identity}")
                    self.accepted.append(txn)
                    self._pending_acceptance[txn.identity] = txn

    def _transaction_from_input(self, channel: int, enq: Mapping[str, Any]) -> EnqueueTransaction:
        bits = enq["bits"]
        return EnqueueTransaction(
            channel=channel,
            rob_flag=bits["robIdx_flag"],
            rob_value=bits["robIdx_value"],
            rob_is_former=bits["robIdx_isFormer"],
            chanel_idx=bits["chanelIdx"],
            ftq_ptr_flag=bits["ftqPtr_flag"],
            ftq_ptr_value=bits["ftqPtr_value"],
            ftq_offset=bits["ftqOffset"],
            src_type=bits["srcType_0"],
            fu_type=bits["fuType"],
            fu_op_type=bits["fuOpType"],
            rf_wen=bits["rfWen"],
            sel_imm=bits["selImm"],
            imm=bits["imm"],
            is_rvc=bits["isRVC"],
            vtype_illegal=bits["vtype_illegal"],
            vtype_vma=bits["vtype_vma"],
            vtype_vta=bits["vtype_vta"],
            vtype_vsew=bits["vtype_vsew"],
            vtype_vlmul=bits["vtype_vlmul"],
            psrc_0=bits["psrc_0"],
            psrc_vl=bits["psrcVl"],
            pdest=bits["pdest"],
            store_set_hit=bits["storeSetHit"],
            ssid=bits["ssid"],
            src_state_0=bits["srcState_0"],
            src_load_dependency_0=bits["srcLoadDependency_0_0"],
            src_load_dependency_1=bits["srcLoadDependency_0_1"],
            src_load_dependency_2=bits["srcLoadDependency_0_2"],
            use_reg_cache=bits["useRegCache_0"],
            reg_cache_idx=bits["regCacheIdx_0"],
            src_state_v0=bits["srcStateV0"],
            src_state_vl=bits["srcStateVl"],
            sq_idx_first_flag=bits["sqIdx_first_flag"],
            sq_idx_second_flag=bits["sqIdx_second_flag"],
            sq_idx_value=bits["sqIdx_value"],
        )

    def _match_output(self, obs: CycleObservation) -> EnqueueTransaction | None:
        bits = obs.deq_bits
        payload = obs.og1_payload
        actual_key = (
            bits["robIdx_flag"],
            bits["robIdx_value"],
            bits["robIdx_isFormer"],
            bits["chanelIdx"],
            bits["ftqIdx_flag"],
            bits["ftqIdx_value"],
            bits["ftqOffset"],
            bits["pdest"],
            payload["sqIdx_first_flag"],
            payload["sqIdx_second_flag"],
            payload["sqIdx_value"],
        )
        for txn in reversed(self.accepted):
            if txn.identity == actual_key:
                return txn
        return None

    async def reset(self, cycles: int = 2) -> list[CycleObservation]:
        held = await self.step({"reset": 1}, cycles=cycles)
        released = await self.step({"reset": 0})
        self.accepted.clear()
        self.observed_deq.clear()
        self._unread_deq.clear()
        self._pending_acceptance.clear()
        self._issued_outstanding.clear()
        self._completed.clear()
        return [*held, *released]

    async def enqueue(
        self,
        txn: EnqueueTransaction,
        timeout_cycles: int = 8,
    ) -> EnqueueAcceptance:
        """Offer one legal transaction and return only after real acceptance."""
        observation = await self.offer(txn, timeout_cycles=timeout_cycles)
        return EnqueueAcceptance(transaction=txn, observation=observation)

    async def offer(self, txn: EnqueueTransaction, timeout_cycles: int = 8) -> CycleObservation:
        if txn.channel not in (0, 1):
            raise ValueError("invalid enqueue channel")
        for _ in range(timeout_cycles):
            prior_ready = None if self.previous_outputs is None else int(
                self.previous_outputs["enq_0_ready"]
            )
            obs = (await self.step({f"enq_{txn.channel}": txn.to_bundle()}))[0]
            if prior_ready == 1:
                return obs
        raise TimeoutError(f"enqueue {txn.identity} was not accepted within {timeout_cycles} cycles")

    async def offer_dual(
        self, txn0: EnqueueTransaction, txn1: EnqueueTransaction
    ) -> CycleObservation:
        if txn0.channel != 0 or txn1.channel != 1:
            raise ValueError("offer_dual requires channel-0 and channel-1 transactions")
        prior_ready = None if self.previous_outputs is None else int(
            self.previous_outputs["enq_0_ready"]
        )
        obs = (
            await self.step(
                {"enq_0": txn0.to_bundle(), "enq_1": txn1.to_bundle()}
            )
        )[0]
        if prior_ready != 1:
            raise TimeoutError("dual enqueue was not accepted")
        return obs

    async def idle(self, cycles: int = 1, *, deq_ready: int = 1) -> list[CycleObservation]:
        return await self.step({"deqDelay_ready": deq_ready}, cycles=cycles)

    async def exercise_idle_input_pattern(self) -> list[CycleObservation]:
        """Toggle idle payload bits while reset/flush/enq/wakeup-valid stay inactive."""
        high = _ones_inputs(INPUT_SCHEMA)
        high["reset"] = 0
        high["flush"]["valid"] = 0
        high["enq_0"]["valid"] = 0
        high["enq_1"]["valid"] = 0
        high["wakeup_wb"]["valid"] = 0
        high["wakeup_wb_delayed"]["valid"] = 0
        high["deqDelay_ready"] = 1
        return [*(await self.step(high)), *(await self.step({"deqDelay_ready": 1}))]

    async def exercise_idle_wakeup_pattern(self) -> list[CycleObservation]:
        """Toggle all wakeup/cancel inputs with an empty queue and inactive enqueue."""
        high = _ones_inputs(INPUT_SCHEMA)
        high["reset"] = 0
        high["flush"]["valid"] = 0
        high["enq_0"]["valid"] = 0
        high["enq_1"]["valid"] = 0
        high["wakeup_wb"]["valid"] = 1
        high["wakeup_wb_delayed"]["valid"] = 1
        high["deqDelay_ready"] = 0
        return [*(await self.step(high)), *(await self.step({"deqDelay_ready": 1}))]

    async def send_wakeups(
        self,
        *wakeups: WakeupTransaction,
        deq_ready: int = 1,
        og0_cancel: tuple[int, ...] = (),
        ld_cancel: tuple[int, ...] = (),
    ) -> CycleObservation:
        patches: list[Mapping[str, Any]] = [{"deqDelay_ready": deq_ready}]
        patches.extend(wakeup.to_bundle() for wakeup in wakeups)
        if og0_cancel:
            patches.append({"og0Cancel": {f"cancel_{index}": 1 for index in og0_cancel}})
        if ld_cancel:
            patches.append({"ldCancel": {f"ld_{index}": 1 for index in ld_cancel}})
        return (await self.step(*patches))[0]

    async def send_response(
        self,
        response: ResponseTransaction,
        *,
        deq_ready: int = 1,
    ) -> CycleObservation:
        return (await self.step(response.to_bundle(), {"deqDelay_ready": deq_ready}))[0]

    async def send_flush(
        self,
        flush: FlushTransaction,
        *,
        enq0: EnqueueTransaction | None = None,
        deq_ready: int = 1,
    ) -> CycleObservation:
        patches: list[Mapping[str, Any]] = [flush.to_bundle(), {"deqDelay_ready": deq_ready}]
        if enq0 is not None:
            patches.append({"enq_0": enq0.to_bundle()})
        return (await self.step(*patches))[0]

    def expected_valid_count(self) -> int:
        """Independent count from the accepted/issued ledger, capped per candidate contract."""
        valid_entries = len(self._pending_acceptance) + len(self._issued_outstanding)
        issued_discount = min(len(self._issued_outstanding), 3)
        return valid_entries - issued_discount

    def check_deq(self, obs: CycleObservation, txn: EnqueueTransaction) -> None:
        """Compare one captured deq transaction with the accepted input ledger."""
        expected_bits = txn.expected_deq_bits()
        expected_payload = txn.expected_og1_payload()
        self.checker.check(expected=True, actual=obs.deq_valid)
        self.checker.check(
            expected={"bits": expected_bits, "payload": expected_payload},
            actual={
                "bits": {key: obs.deq_bits[key] for key in expected_bits},
                "payload": obs.og1_payload,
            },
        )

    def _dequeue_response(
        self,
        observation: CycleObservation,
        txn: EnqueueTransaction | None,
    ) -> DequeueResponse:
        if txn is None:
            raise AssertionError(
                f"deq output at cycle {observation.cycle} does not match any accepted identity: "
                f"{observation.deq_bits}"
            )
        return DequeueResponse(
            transaction=txn,
            observation=observation,
            deq_widths=dict(observation.output_widths["deqDelay"]["bits"]),
            og1_widths=dict(observation.output_widths["deqOg1Payload"]),
        )

    async def receive_deq(self, timeout_cycles: int = 8) -> DequeueResponse:
        """Return the first captured deq response, never polling for expected values."""
        if self._unread_deq:
            observation, txn = self._unread_deq.pop(0)
            return self._dequeue_response(observation, txn)
        for _ in range(timeout_cycles):
            await self.step({"deqDelay_ready": 1})
            if self._unread_deq:
                observation, txn = self._unread_deq.pop(0)
                return self._dequeue_response(observation, txn)
        raise TimeoutError(f"no deqDelay valid observed within {timeout_cycles} cycles")

    async def finish(self, *, timeout_cycles: int = 0, observe_cycles: int = 0) -> None:
        """Check obligations without resetting, synthesizing responses, or clearing debt."""
        if timeout_cycles > 0:
            for _ in range(timeout_cycles):
                if not self._pending_acceptance:
                    break
                await self.step({"deqDelay_ready": 1})
        if observe_cycles > 0:
            await self.step({"deqDelay_ready": 1}, cycles=observe_cycles)
        outstanding = {
            "pending_issue": [txn.identity for txn in self._pending_acceptance.values()],
            "issued": [txn.identity for txn, _ in self._issued_outstanding.values()],
        }
        if outstanding["pending_issue"] or outstanding["issued"]:
            raise OutstandingTransactionsError(f"unresolved DUT obligations: {outstanding}")


__all__ = [
    "CycleObservation",
    "DequeueResponse",
    "EnqueueAcceptance",
    "INPUT_SCHEMA",
    "IssueQueueBundles",
    "IssueQueueEnv",
    "OUTPUT_SCHEMA",
    "OutstandingTransactionsError",
]
