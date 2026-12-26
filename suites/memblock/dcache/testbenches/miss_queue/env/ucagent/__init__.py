"""MissQueue transaction environment over the real compiled Picker DUT.

The environment binds the actual generated port names with Toffee Bundles,
drives inputs on the falling-edge drive window, and samples public outputs at
the rising edge (or combinational settle for blocking/status checks).  It keeps
only public-port observations and independent transaction inputs; it does not
read internal RTL state as an oracle.
"""
from __future__ import annotations

from typing import Any

from toffee import (
    Bundle,
    CombStable,
    FallingEdge,
    RisingEdge,
    Scoreboard,
)

from suites.memblock.dcache.testbenches.miss_queue.coverage.ucagent import MissQueueCoverage

BLOCK_BYTES = 64
BEAT_BYTES = 32
MSHR_STORE = 1
LOAD_SOURCE = 0
MSHR_ID_COUNT = 16

TL_ACQUIRE_BLOCK = 6
TL_ACQUIRE_PERM = 7
TL_GRANT_DATA = 5
TL_CBO_ACK = 8
TL_CBO_CLEAN = 12
TL_CBO_FLUSH = 13
TL_CBO_INVAL = 14

M_XRD = 0
M_XWR = 1
M_XA_SWAP = 4
M_XA_ADD = 8


def dcache_alias(vaddr: int) -> int:
    """Independent get_alias(vaddr) helper for the default DCache config."""
    bit0 = 0
    bit1 = 0
    for i in range(12, 48, 2):
        bit0 ^= (vaddr >> i) & 1
        bit1 ^= (vaddr >> (i + 1)) & 1
    return bit0 | (bit1 << 1)


def block_addr(paddr: int) -> int:
    return paddr & ~(BLOCK_BYTES - 1)


def channel_of(paddr: int) -> int:
    return (block_addr(paddr) >> 6) & 1


def beat_pattern(base: int) -> int:
    return int.from_bytes(
        bytes(((base + i) & 0xFF) for i in range(BEAT_BYTES)), "little"
    )


def line_from_beats(beat0: int, beat1: int) -> int:
    return (beat0 & ((1 << 256) - 1)) | (
        (beat1 & ((1 << 256) - 1)) << 256
    )


def merge_store_bytes(background: int, stores: list[tuple[int, int]]) -> int:
    """Independent byte ledger: overlay each (data, mask) on a 64B line."""
    result = background
    for data, mask in stores:
        for byte in range(64):
            if (mask >> byte) & 1:
                value = (data >> (8 * byte)) & 0xFF
                result &= ~(0xFF << (8 * byte))
                result |= value << (8 * byte)
    return result


def first(snapshots: list[dict], key: str, value: Any = 1,
          subkey: str | None = None) -> dict | None:
    for snap in snapshots:
        item = snap.get(key)
        if subkey is not None:
            if isinstance(item, list):
                for entry in item:
                    if isinstance(entry, dict) and entry.get(subkey) == value:
                        return snap
            elif isinstance(item, dict) and item.get(subkey) == value:
                return snap
        elif item == value:
            return snap
    return None


def _require_uint(name: str, value: Any, bits: int) -> int:
    if type(value) is not int or value < 0 or value >= (1 << bits):
        raise ValueError(
            f"{name} must be an unsigned {bits}-bit integer, got {value!r}"
        )
    return value


def _require_flag(name: str, value: Any) -> int:
    if type(value) not in (bool, int) or value not in (False, True, 0, 1):
        raise ValueError(f"{name} must be bool or 0/1, got {value!r}")
    return int(value)


def _is_store_or_amo_cmd(cmd: int) -> bool:
    amo_cmds = {4, 8, 9, 10, 11, 12, 13, 14, 15, 24, 26, 27, 28, 29}
    return cmd in (1, 17) or cmd in amo_cmds


QUERY_REQUEST_KEYS = frozenset({
    "port", "paddr", "vaddr", "cmd", "source", "req_id", "store_data",
    "store_mask", "full_overwrite", "is_btot", "occupy_way", "coh", "alias",
    "pf_source", "word_idx", "amo_data", "amo_mask", "amo_cmp", "cancel",
    "is_spec",
})


def _query0_schema(prefix: str) -> dict[str, str]:
    return {
        "valid": prefix + "_req_valid",
        "source": prefix + "_req_bits_source",
        "pf_source": prefix + "_req_bits_pf_source",
        "cmd": prefix + "_req_bits_cmd",
        "addr": prefix + "_req_bits_addr",
        "vaddr": prefix + "_req_bits_vaddr",
        "alias": prefix + "_req_bits_vaddrAlias",
        "vaddr_set": prefix + "_req_bits_vaddrSet",
        "full_overwrite": prefix + "_req_bits_full_overwrite",
        "word_idx": prefix + "_req_bits_word_idx",
        "amo_data": prefix + "_req_bits_amo_data",
        "amo_mask": prefix + "_req_bits_amo_mask",
        "amo_cmp": prefix + "_req_bits_amo_cmp",
        "coh": prefix + "_req_bits_req_coh_state",
        "id": prefix + "_req_bits_id",
        "is_btot": prefix + "_req_bits_isBtoT",
        "occupy_way": prefix + "_req_bits_occupy_way",
        "cancel": prefix + "_req_bits_cancel",
        "store_data": prefix + "_req_bits_store_data",
        "store_mask": prefix + "_req_bits_store_mask",
    }


def _query_other_schema(prefix: str) -> dict[str, str]:
    return {
        "valid": prefix + "_req_valid",
        "source": prefix + "_req_bits_source",
        "cmd": prefix + "_req_bits_cmd",
        "addr": prefix + "_req_bits_addr",
        "vaddr": prefix + "_req_bits_vaddr",
        "alias": prefix + "_req_bits_vaddrAlias",
        "vaddr_set": prefix + "_req_bits_vaddrSet",
        "coh": prefix + "_req_bits_req_coh_state",
        "id": prefix + "_req_bits_id",
        "is_btot": prefix + "_req_bits_isBtoT",
        "occupy_way": prefix + "_req_bits_occupy_way",
        "cancel": prefix + "_req_bits_cancel",
        "is_spec": prefix + "_req_bits_isSpecMiss",
    }


def _acquire_schema(ch: int) -> dict[str, str]:
    prefix = f"io_mem_acquire_{ch}"
    return {
        "valid": prefix + "_valid",
        "opcode": prefix + "_bits_opcode",
        "param": prefix + "_bits_param",
        "size": prefix + "_bits_size",
        "source": prefix + "_bits_source",
        "address": prefix + "_bits_address",
        "alias": prefix + "_bits_user_alias",
        "vaddr": prefix + "_bits_user_vaddr",
        "req_source": prefix + "_bits_user_reqSource",
        "need_hint": prefix + "_bits_user_needHint",
    }


def _grant_schema(ch: int) -> dict[str, str]:
    prefix = f"io_mem_grant_{ch}"
    return {
        "valid": prefix + "_valid",
        "opcode": prefix + "_bits_opcode",
        "param": prefix + "_bits_param",
        "size": prefix + "_bits_size",
        "source": prefix + "_bits_source",
        "sink": prefix + "_bits_sink",
        "denied": prefix + "_bits_denied",
        "corrupt": prefix + "_bits_corrupt",
        "data": prefix + "_bits_data",
    }


def _finish_schema(ch: int) -> dict[str, str]:
    prefix = f"io_mem_finish_{ch}"
    return {
        "valid": prefix + "_valid",
        "sink": prefix + "_bits_sink",
    }


def _main_pipe_req_schema() -> dict[str, str]:
    prefix = "io_main_pipe_req"
    return {
        "valid": prefix + "_valid",
        "miss_id": prefix + "_bits_miss_id",
        "occupy_way": prefix + "_bits_occupy_way",
        "miss_fail_cause_evict_btot": prefix + "_bits_miss_fail_cause_evict_btot",
        "source": prefix + "_bits_source",
        "cmd": prefix + "_bits_cmd",
        "vaddr": prefix + "_bits_vaddr",
        "addr": prefix + "_bits_addr",
        "word_idx": prefix + "_bits_word_idx",
        "amo_data": prefix + "_bits_amo_data",
        "amo_mask": prefix + "_bits_amo_mask",
        "amo_cmp": prefix + "_bits_amo_cmp",
        "pf_source": prefix + "_bits_pf_source",
        "access": prefix + "_bits_access",
        "id": prefix + "_bits_id",
    }


def _main_pipe_info_schema() -> dict[str, str]:
    return {
        "s2_valid": "io_mainpipe_info_s2_valid",
        "s2_miss_id": "io_mainpipe_info_s2_miss_id",
        "s2_replay_to_mq": "io_mainpipe_info_s2_replay_to_mq",
        "s2_evict_btot_way": "io_mainpipe_info_s2_evict_BtoT_way",
        "s2_next_evict_way": "io_mainpipe_info_s2_next_evict_way",
        "s3_valid": "io_mainpipe_info_s3_valid",
        "s3_miss_id": "io_mainpipe_info_s3_miss_id",
        "s3_refill_resp": "io_mainpipe_info_s3_refill_resp",
        "s3_replay_to_mq": "io_mainpipe_info_s3_replay_to_mq",
    }


def _refill_info_schema() -> dict[str, str]:
    prefix = "io_refill_info"
    return {
        "valid": prefix + "_valid",
        "data": prefix + "_bits_store_data",
        "mask": prefix + "_bits_store_mask",
        "param": prefix + "_bits_miss_param",
        "denied": prefix + "_bits_error_tl_denied",
        "corrupt": prefix + "_bits_error_tl_corrupt",
        "latency": prefix + "_bits_refill_latency",
    }


class MissQueueEnv:
    """Public-port transaction environment for the MissQueue DUT."""

    def __init__(self, dut, coverage: MissQueueCoverage | None = None) -> None:
        self.dut = dut
        self.coverage = coverage if coverage is not None else MissQueueCoverage()
        self._phase = "rising"
        self.acquire_ready = [1, 1]
        self.finish_ready = [1, 1]
        self.main_pipe_req_ready = 1
        self.cmo_resp_ready = 1
        self.wbq_block_state = [0, 0, 0, 0]

        self.bundles: dict[str, Any] = {}
        self._build_bundles()
        self._input_zero_names = self._collect_zero_input_names()
        self._enable_immediate_writes()
        self._init_inputs()
        self.sampled_widths = self.sample_widths()

    def _enable_immediate_writes(self) -> None:
        for name in set(self._input_zero_names + ["reset"]):
            getattr(self.dut, name).AsImmWrite()

    def sample_widths(self) -> dict[str, int]:
        """Record the actual readable width of every bound output field."""
        widths: dict[str, int] = {}
        for port in range(4):
            snap = self.bundles[f"query_ready_{port}"].sample()
            widths[f"queryMQ_{port}_ready"] = snap["ready"].width
        for port in range(1, 4):
            snap = self.bundles[f"resp_{port}"].sample()
            for key in ("handled", "id"):
                widths[f"resp_{port}_{key}"] = snap[key].width
        for ch in range(2):
            for key in _acquire_schema(ch):
                widths[f"mem_acquire_{ch}_{key}"] = (
                    self.bundles[f"acquire_out_{ch}"].sample()[key].width
                )
            widths[f"mem_grant_{ch}_ready"] = (
                self.bundles[f"grant_ready_{ch}"].sample()["ready"].width
            )
            for key in _finish_schema(ch):
                widths[f"mem_finish_{ch}_{key}"] = (
                    self.bundles[f"finish_out_{ch}"].sample()[key].width
                )
        for key in _main_pipe_req_schema():
            widths[f"main_pipe_req_{key}"] = (
                self.bundles["main_pipe_req"].sample()[key].width
            )
        for key in _refill_info_schema():
            widths[f"refill_info_{key}"] = (
                self.bundles["refill_info"].sample()[key].width
            )
        for name in ("probe_out", "replace_out", "store_block_out"):
            widths[name] = self.bundles[name].sample()["block"].width
        widths["cmo_req_ready"] = (
            self.bundles["cmo_req_ready"].sample()["ready"].width
        )
        for key in ("valid", "denied", "corrupt"):
            widths[f"cmo_resp_{key}"] = (
                self.bundles["cmo_resp_out"].sample()[key].width
            )
        for key in ("full", "mshr_store_empty"):
            widths[f"state_{key}"] = (
                self.bundles["state_out"].sample()[key].width
            )
        return widths

    def check(self, name: str, expected: Any, actual: Any) -> Any:
        """Compare complete independent expectations using Toffee's checker."""
        Scoreboard(name).check(expected=expected, actual=actual)
        return actual

    # --------------------------------------------------------------- bindings
    def _build_bundles(self) -> None:
        dut = self.dut
        self.bundles["query_in_0"] = Bundle.bind(
            dut, _query0_schema("io_queryMQ_0"), path="queryMQ_0.in"
        )
        self.bundles["query_ready_0"] = Bundle.bind(
            dut, {"ready": "io_queryMQ_0_ready"}, path="queryMQ_0.out"
        )
        for port in range(1, 4):
            prefix = f"io_queryMQ_{port}"
            self.bundles[f"query_in_{port}"] = Bundle.bind(
                dut, _query_other_schema(prefix), path=f"queryMQ_{port}.in"
            )
            self.bundles[f"query_ready_{port}"] = Bundle.bind(
                dut, {"ready": prefix + "_ready"}, path=f"queryMQ_{port}.out"
            )
        for port in range(1, 4):
            self.bundles[f"resp_{port}"] = Bundle.bind(
                dut,
                {
                    "handled": f"io_resp_{port}_handled",
                    "id": f"io_resp_{port}_id",
                },
                path=f"resp_{port}",
            )
        for ch in range(2):
            self.bundles[f"acquire_out_{ch}"] = Bundle.bind(
                dut, _acquire_schema(ch), path=f"mem_acquire_{ch}.out"
            )
            self.bundles[f"acquire_ready_{ch}"] = Bundle.bind(
                dut,
                {"ready": f"io_mem_acquire_{ch}_ready"},
                path=f"mem_acquire_{ch}.in",
            )
            self.bundles[f"grant_in_{ch}"] = Bundle.bind(
                dut, _grant_schema(ch), path=f"mem_grant_{ch}.in"
            )
            self.bundles[f"grant_ready_{ch}"] = Bundle.bind(
                dut,
                {"ready": f"io_mem_grant_{ch}_ready"},
                path=f"mem_grant_{ch}.out",
            )
            self.bundles[f"finish_out_{ch}"] = Bundle.bind(
                dut, _finish_schema(ch), path=f"mem_finish_{ch}.out"
            )
            self.bundles[f"finish_ready_{ch}"] = Bundle.bind(
                dut,
                {"ready": f"io_mem_finish_{ch}_ready"},
                path=f"mem_finish_{ch}.in",
            )
        self.bundles["main_pipe_req"] = Bundle.bind(
            dut, _main_pipe_req_schema(), path="main_pipe_req"
        )
        self.bundles["main_pipe_req_ready"] = Bundle.bind(
            dut, {"ready": "io_main_pipe_req_ready"}, path="main_pipe_req.in"
        )
        self.bundles["main_pipe_resp"] = Bundle.bind(
            dut,
            {
                "valid": "io_main_pipe_resp_valid",
                "miss_id": "io_main_pipe_resp_bits_miss_id",
                "ack": "io_main_pipe_resp_bits_ack_miss_queue",
            },
            path="main_pipe_resp.in",
        )
        self.bundles["main_pipe_info"] = Bundle.bind(
            dut, _main_pipe_info_schema(), path="main_pipe_info.in"
        )
        self.bundles["refill_info"] = Bundle.bind(
            dut, _refill_info_schema(), path="refill_info"
        )
        self.bundles["probe_in"] = Bundle.bind(
            dut,
            {
                "addr": "io_probe_req_bits_addr",
                "vaddr": "io_probe_req_bits_vaddr",
            },
            path="probe.in",
        )
        self.bundles["probe_out"] = Bundle.bind(
            dut, {"block": "io_probe_block"}, path="probe.out"
        )
        self.bundles["replace_in"] = Bundle.bind(
            dut,
            {
                "addr": "io_replace_req_bits_addr",
                "vaddr": "io_replace_req_bits_vaddr",
            },
            path="replace.in",
        )
        self.bundles["replace_out"] = Bundle.bind(
            dut, {"block": "io_replace_block"}, path="replace.out"
        )
        self.bundles["store_block_in"] = Bundle.bind(
            dut,
            {
                "valid": "io_store_block_req_valid",
                "addr": "io_store_block_req_bits_addr",
            },
            path="store_block.in",
        )
        self.bundles["store_block_out"] = Bundle.bind(
            dut, {"block": "io_store_block_block"}, path="store_block.out"
        )
        self.bundles["cmo_req_in"] = Bundle.bind(
            dut,
            {
                "valid": "io_cmo_req_valid",
                "opcode": "io_cmo_req_bits_opcode",
                "address": "io_cmo_req_bits_address",
            },
            path="cmo.req.in",
        )
        self.bundles["cmo_req_ready"] = Bundle.bind(
            dut, {"ready": "io_cmo_req_ready"}, path="cmo.req.out"
        )
        self.bundles["cmo_resp_in"] = Bundle.bind(
            dut, {"ready": "io_cmo_resp_ready"}, path="cmo.resp.in"
        )
        self.bundles["cmo_resp_out"] = Bundle.bind(
            dut,
            {
                "valid": "io_cmo_resp_valid",
                "denied": "io_cmo_resp_bits_denied",
                "corrupt": "io_cmo_resp_bits_corrupt",
            },
            path="cmo.resp.out",
        )
        self.bundles["state_out"] = Bundle.bind(
            dut,
            {
                "full": "io_full",
                "mshr_store_empty": "io_mshr_store_empty",
            },
            path="state.out",
        )
        self.bundles["wbq_block_in"] = Bundle.bind(
            dut,
            {f"wbq{i}": f"io_wbq_block_miss_req_{i}" for i in range(4)},
            path="wbq_block.in",
        )

    # ------------------------------------------------------------- low level
    def _collect_zero_input_names(self) -> list[str]:
        names: list[str] = []
        names += [
            "io_cmo_req_valid",
            "io_cmo_req_bits_opcode",
            "io_cmo_req_bits_address",
        ]
        names += list(_query0_schema("io_queryMQ_0").values())
        for port in range(1, 4):
            names += list(_query_other_schema(f"io_queryMQ_{port}").values())
            names.append(f"io_queryMQ_{port}_req_bits_isSpecMiss")
        for port in range(3):
            prefix = f"io_spec_query_{port}_req"
            names += [
                prefix + "_valid",
                prefix + "_bits_vaddr",
                prefix + "_bits_paddr",
                prefix + "_bits_grow",
            ]
            names.append(f"io_spec_fabric_candidate_{port}_ready")
        for ch in range(2):
            names += list(_grant_schema(ch).values()) + [
                f"io_mem_acquire_{ch}_ready",
                f"io_mem_finish_{ch}_ready",
                f"io_l2_hint_{ch}_valid",
                f"io_l2_hint_{ch}_bits_sourceId",
            ]
        names += ["io_main_pipe_req_ready"]
        names += [
            "io_main_pipe_resp_valid",
            "io_main_pipe_resp_bits_miss_id",
            "io_main_pipe_resp_bits_ack_miss_queue",
        ]
        names += list(_main_pipe_info_schema().values())
        names += [
            "io_probe_req_bits_addr",
            "io_probe_req_bits_vaddr",
            "io_replace_req_bits_addr",
            "io_replace_req_bits_vaddr",
            "io_store_block_req_valid",
            "io_store_block_req_bits_addr",
            "io_evict_set",
            "io_occupy_set_0",
            "io_occupy_set_1",
            "io_occupy_set_2",
            "io_l2_pf_store_only",
            "io_wfi_wfiReq",
        ]
        for i in range(4):
            names.append(f"io_wbq_block_miss_req_{i}")
        for i in range(3):
            names += [
                f"io_forward_{i}_s0Req_valid",
                f"io_forward_{i}_s0Req_bits_mshrId",
                f"io_forward_{i}_s1Req_paddr",
                f"io_forward_stData_{i}_s0Req_valid",
                f"io_forward_stData_{i}_s1Req_paddr",
            ]
        return sorted(set(names))

    def _set(self, name: str, value: int) -> None:
        getattr(self.dut, name).Set(value)

    def _get(self, name: str) -> int:
        return int(getattr(self.dut, name).value)

    def _init_inputs(self) -> None:
        for name in self._input_zero_names:
            self._set(name, 0)
        self._set("io_cmo_resp_ready", 1)
        self._set("io_mem_acquire_0_ready", 1)
        self._set("io_mem_acquire_1_ready", 1)
        self._set("io_mem_finish_0_ready", 1)
        self._set("io_mem_finish_1_ready", 1)
        self._set("io_main_pipe_req_ready", 1)
        self._set_query_idle(0)
        for port in range(1, 4):
            self._set_query_idle(port)
        for ch in range(2):
            self._set_grant_idle(ch)
        self._set("io_main_pipe_resp_valid", 0)
        self._set("io_mainpipe_info_s2_valid", 0)
        self._set("io_mainpipe_info_s3_valid", 0)
        self._set("io_cmo_req_valid", 0)
        self._set("io_store_block_req_valid", 0)
        for i in range(4):
            self._set(f"io_wbq_block_miss_req_{i}", 0)

    def _set_query_idle(self, port: int) -> None:
        if port == 0:
            schema = _query0_schema("io_queryMQ_0")
            values = {key: 0 for key in schema}
        else:
            schema = _query_other_schema(f"io_queryMQ_{port}")
            values = {key: 0 for key in schema}
            values["is_spec"] = 0
        self.bundles[f"query_in_{port}"].drive(values)

    def _set_grant_idle(self, channel: int) -> None:
        schema = _grant_schema(channel)
        self.bundles[f"grant_in_{channel}"].drive({key: 0 for key in schema})

    def _drive_query(self, port: int, request: dict) -> None:
        if port == 0:
            schema = _query0_schema("io_queryMQ_0")
        else:
            schema = _query_other_schema(f"io_queryMQ_{port}")
        values = {key: 0 for key in schema}
        for key in list(values):
            if key in request and request[key] is not None:
                values[key] = request[key]
        if port != 0:
            values["is_spec"] = request.get("is_spec", 0)
        self.bundles[f"query_in_{port}"].drive(values)

    def _drive_query_idle_all(self) -> None:
        for port in range(4):
            self._set_query_idle(port)

    def _drive_grant(self, channel: int, beat: dict) -> None:
        schema = _grant_schema(channel)
        values = {key: 0 for key in schema}
        values.update(beat)
        self.bundles[f"grant_in_{channel}"].drive(values)

    # -------------------------------------------------------------- snapping
    def snapshot(self) -> dict:
        val = self._get
        snap: dict[str, Any] = {
            "query_ready": [val(f"io_queryMQ_{p}_ready") for p in range(4)],
            "query_valid": [val(f"io_queryMQ_{p}_req_valid") for p in range(4)],
            "resp": [],
            "acquire": [],
            "grant_ready": [],
            "finish": [],
            "wbq_block": [val(f"io_wbq_block_miss_req_{p}") for p in range(4)],
            "full": val("io_full"),
            "mshr_store_empty": val("io_mshr_store_empty"),
            "probe_block": val("io_probe_block"),
            "replace_block": val("io_replace_block"),
            "store_block": val("io_store_block_block"),
            "probe_addr": val("io_probe_req_bits_addr"),
            "replace_addr": val("io_replace_req_bits_addr"),
            "store_block_addr": val("io_store_block_req_bits_addr"),
            "store_block_valid": val("io_store_block_req_valid"),
            "cmo_ready": val("io_cmo_req_ready"),
            "cmo_resp": val("io_cmo_resp_valid"),
            "cmo_denied": val("io_cmo_resp_bits_denied"),
            "cmo_corrupt": val("io_cmo_resp_bits_corrupt"),
            "main_pipe_resp_ack": val("io_main_pipe_resp_bits_ack_miss_queue"),
            "info_s2_valid": val("io_mainpipe_info_s2_valid"),
            "info_s3_valid": val("io_mainpipe_info_s3_valid"),
        }
        snap["resp"] = [{"handled": 0, "id": 0}] + [
            {
                "handled": val(f"io_resp_{p}_handled"),
                "id": val(f"io_resp_{p}_id"),
            }
            for p in range(1, 4)
        ]
        for ch in range(2):
            snap["acquire"].append(
                {
                    "valid": val(f"io_mem_acquire_{ch}_valid"),
                    "ready": val(f"io_mem_acquire_{ch}_ready"),
                    "opcode": val(f"io_mem_acquire_{ch}_bits_opcode"),
                    "param": val(f"io_mem_acquire_{ch}_bits_param"),
                    "size": val(f"io_mem_acquire_{ch}_bits_size"),
                    "source": val(f"io_mem_acquire_{ch}_bits_source"),
                    "address": val(f"io_mem_acquire_{ch}_bits_address"),
                    "alias": val(f"io_mem_acquire_{ch}_bits_user_alias"),
                    "vaddr": val(f"io_mem_acquire_{ch}_bits_user_vaddr"),
                    "req_source": val(f"io_mem_acquire_{ch}_bits_user_reqSource"),
                    "need_hint": val(f"io_mem_acquire_{ch}_bits_user_needHint"),
                }
            )
            snap["grant_ready"].append(val(f"io_mem_grant_{ch}_ready"))
            snap["finish"].append(
                {
                    "valid": val(f"io_mem_finish_{ch}_valid"),
                    "ready": val(f"io_mem_finish_{ch}_ready"),
                    "sink": val(f"io_mem_finish_{ch}_bits_sink"),
                }
            )
        snap["main_pipe_req"] = {
            "valid": val("io_main_pipe_req_valid"),
            "ready": val("io_main_pipe_req_ready"),
            "miss_id": val("io_main_pipe_req_bits_miss_id"),
            "occupy_way": val("io_main_pipe_req_bits_occupy_way"),
            "miss_fail_cause_evict_btot": val(
                "io_main_pipe_req_bits_miss_fail_cause_evict_btot"
            ),
            "source": val("io_main_pipe_req_bits_source"),
            "cmd": val("io_main_pipe_req_bits_cmd"),
            "vaddr": val("io_main_pipe_req_bits_vaddr"),
            "addr": val("io_main_pipe_req_bits_addr"),
            "word_idx": val("io_main_pipe_req_bits_word_idx"),
            "amo_data": val("io_main_pipe_req_bits_amo_data"),
            "amo_mask": val("io_main_pipe_req_bits_amo_mask"),
            "amo_cmp": val("io_main_pipe_req_bits_amo_cmp"),
            "pf_source": val("io_main_pipe_req_bits_pf_source"),
            "access": val("io_main_pipe_req_bits_access"),
            "id": val("io_main_pipe_req_bits_id"),
        }
        snap["refill_info"] = {
            "valid": val("io_refill_info_valid"),
            "data": val("io_refill_info_bits_store_data"),
            "mask": val("io_refill_info_bits_store_mask"),
            "param": val("io_refill_info_bits_miss_param"),
            "denied": val("io_refill_info_bits_error_tl_denied"),
            "corrupt": val("io_refill_info_bits_error_tl_corrupt"),
            "latency": val("io_refill_info_bits_refill_latency"),
        }
        snap["widths"] = dict(self.sampled_widths)
        return snap

    # -------------------------------------------------------------- stepping
    async def _ensure_falling(self) -> None:
        if self._phase != "falling":
            await FallingEdge(self.dut.clock)
            self._phase = "falling"

    async def _step(self, drive=None) -> tuple[dict, dict]:
        await self._ensure_falling()
        if drive is not None:
            drive()
        await CombStable()
        pre = self.snapshot()
        await RisingEdge(self.dut.clock)
        self._phase = "rising"
        post = self.snapshot()
        return pre, post

    async def start(self) -> None:
        """Initialize/reset the DUT and leave it idle after the reset edge."""
        await self.reset()

    async def close(self) -> None:
        self._drive_query_idle_all()
        for ch in range(2):
            self._set_grant_idle(ch)
        self._set("io_cmo_req_valid", 0)
        self._set("io_main_pipe_resp_valid", 0)
        self._set("io_mainpipe_info_s2_valid", 0)
        self._set("io_mainpipe_info_s3_valid", 0)
        self._set("io_mainpipe_info_s3_refill_resp", 0)
        self._set("io_store_block_req_valid", 0)

    async def reset(self, reset_cycles: int = 4, settle_cycles: int = 2) -> None:
        self._init_inputs()
        await FallingEdge(self.dut.clock)
        self._phase = "falling"
        self._set("reset", 1)
        await CombStable()
        for _ in range(reset_cycles):
            await RisingEdge(self.dut.clock)
        await FallingEdge(self.dut.clock)
        self._phase = "falling"
        self._set("reset", 0)
        await CombStable()
        for _ in range(settle_cycles):
            await RisingEdge(self.dut.clock)
        self._phase = "rising"

    async def run_cycles(self, cycles: int = 1, drive=None) -> list[dict]:
        _require_uint("cycles", cycles, 16)
        if cycles < 1:
            raise ValueError("cycles must be at least 1")
        if drive is not None and not callable(drive):
            raise TypeError("drive must be callable or None")
        snaps: list[dict] = []
        for index in range(cycles):
            _, post = await self._step(drive if index == 0 else None)
            snaps.append(post)
        return snaps

    # --------------------------------------------------------------- request
    def _validate_query_request(
        self, *, port: int, paddr: int, vaddr: int, cmd: int, source: int,
        req_id: int, store_data: int, store_mask: int,
        full_overwrite: Any, is_btot: Any, occupy_way: int, coh: int,
        alias: int | None, pf_source: int, word_idx: int, amo_data: int,
        amo_mask: int, amo_cmp: int, cancel: Any, is_spec: Any,
    ) -> dict:
        _require_uint("port", port, 2)
        _require_uint("paddr", paddr, 48)
        _require_uint("vaddr", vaddr, 50)
        _require_uint("cmd", cmd, 5)
        _require_uint("source", source, 4)
        _require_uint("req_id", req_id, 6)
        _require_uint("store_data", store_data, 512)
        _require_uint("store_mask", store_mask, 64)
        _require_uint("occupy_way", occupy_way, 4)
        _require_uint("coh", coh, 2)
        _require_uint("pf_source", pf_source, 3)
        _require_uint("word_idx", word_idx, 3)
        _require_uint("amo_data", amo_data, 128)
        _require_uint("amo_mask", amo_mask, 16)
        _require_uint("amo_cmp", amo_cmp, 128)
        full_overwrite_i = _require_flag("full_overwrite", full_overwrite)
        is_btot_i = _require_flag("is_btot", is_btot)
        cancel_i = _require_flag("cancel", cancel)
        is_spec_i = _require_flag("is_spec", is_spec)
        if alias is not None:
            _require_uint("alias", alias, 2)
        if port != 0:
            if any([
                store_data, store_mask, full_overwrite_i, is_btot_i,
                occupy_way, amo_data, amo_mask, amo_cmp, word_idx, pf_source,
            ]):
                raise ValueError(
                    "store/AMO/整行覆盖字段只允许从 queryMQ_0 构造"
                )
            if _is_store_or_amo_cmd(cmd):
                raise ValueError(
                    "store/AMO cmd 只允许从 queryMQ_0 构造"
                )
        return {
            "valid": 1,
            "source": source,
            "cmd": cmd,
            "addr": paddr,
            "vaddr": vaddr,
            "alias": dcache_alias(vaddr) if alias is None else alias,
            "vaddr_set": (vaddr >> 6) & 0xFF,
            "coh": coh,
            "id": req_id,
            "is_btot": is_btot_i,
            "occupy_way": occupy_way,
            "cancel": cancel_i,
            "pf_source": pf_source,
            "word_idx": word_idx,
            "amo_data": amo_data,
            "amo_mask": amo_mask,
            "amo_cmp": amo_cmp,
            "full_overwrite": full_overwrite_i,
            "store_data": store_data,
            "store_mask": store_mask,
            "is_spec": is_spec_i,
        }

    async def enqueue(self, *, port: int = 0, paddr: int, vaddr: int,
                      cmd: int = M_XRD, source: int = LOAD_SOURCE,
                      req_id: int = 0, store_data: int = 0,
                      store_mask: int = 0, full_overwrite: bool = False,
                      is_btot: bool = False, occupy_way: int = 0, coh: int = 0,
                      alias: int | None = None, wbq_block: int = 0,
                      wait_cycles: int = 1, tail_cycles: int = 2,
                      pf_source: int = 0, word_idx: int = 0,
                      amo_data: int = 0, amo_mask: int = 0,
                      amo_cmp: int = 0, cancel: int = 0,
                      is_spec: int = 0) -> dict:
        _require_uint("wbq_block", wbq_block, 4)
        _require_uint("wait_cycles", wait_cycles, 16)
        _require_uint("tail_cycles", tail_cycles, 16)
        if wait_cycles < 1:
            raise ValueError("wait_cycles must be at least 1")
        request = self._validate_query_request(
            port=port, paddr=paddr, vaddr=vaddr, cmd=cmd, source=source,
            req_id=req_id, store_data=store_data, store_mask=store_mask,
            full_overwrite=full_overwrite, is_btot=is_btot,
            occupy_way=occupy_way, coh=coh, alias=alias,
            pf_source=pf_source, word_idx=word_idx, amo_data=amo_data,
            amo_mask=amo_mask, amo_cmp=amo_cmp, cancel=cancel, is_spec=is_spec,
        )
        self.set_wbq_block(wbq_block)
        accepted = False
        accepted_on = None
        ready_history: list[int] = []
        pre_snaps: list[dict] = []
        snaps: list[dict] = []
        for cycle in range(max(1, wait_cycles)):
            def drive() -> None:
                self._drive_query_idle_all()
                self._drive_query(port, request)

            pre, post = await _step_parent(self, drive)
            pre_snaps.append(pre)
            snaps.append(post)
            ready = pre["query_ready"][port]
            ready_history.append(ready)
            if ready and not accepted:
                accepted = True
                accepted_on = cycle
                break
        if accepted or wait_cycles > 0:
            pre, post = await self._step(self._drive_query_idle_all)
            pre_snaps.append(pre)
            snaps.append(post)
        for index in range(max(0, tail_cycles - 1)):
            pre, post = await self._step()
            pre_snaps.append(pre)
            snaps.append(post)
        if accepted and self.coverage is not None:
            self.coverage.sample_alloc(
                cmd, full_overwrite, store_mask, bool(is_btot),
                channel_of(paddr), port,
            )
        return {
            "accepted": accepted,
            "accepted_on": accepted_on,
            "ready_history": ready_history,
            "port": port,
            "pre": pre_snaps,
            "snaps": snaps,
            "paddr": paddr,
            "vaddr": vaddr,
            "widths": dict(self.sampled_widths),
        }

    async def enqueue_parallel(self, requests: list[dict], *,
                               wait_cycles: int = 1,
                               tail_cycles: int = 1) -> dict:
        """Drive several queryMQ ports in the same cycle(s)."""
        _require_uint("wait_cycles", wait_cycles, 16)
        _require_uint("tail_cycles", tail_cycles, 16)
        if wait_cycles < 1:
            raise ValueError("wait_cycles must be at least 1")
        if not isinstance(requests, (list, tuple)):
            raise TypeError("requests must be a list of request mappings")
        validated = []
        seen_ports = set()
        for index, raw in enumerate(requests):
            if not isinstance(raw, dict):
                raise TypeError(f"requests[{index}] must be a dict")
            unknown = set(raw) - QUERY_REQUEST_KEYS
            if unknown:
                raise ValueError(
                    f"requests[{index}] has unknown fields: {sorted(unknown)}"
                )
            missing = {"port", "paddr", "vaddr"} - set(raw)
            if missing:
                raise ValueError(
                    f"requests[{index}] missing required fields: {sorted(missing)}"
                )
            values = self._validate_query_request(
                port=raw["port"],
                paddr=raw["paddr"],
                vaddr=raw["vaddr"],
                cmd=raw.get("cmd", M_XRD),
                source=raw.get("source", LOAD_SOURCE),
                req_id=raw.get("req_id", 0),
                store_data=raw.get("store_data", 0),
                store_mask=raw.get("store_mask", 0),
                full_overwrite=raw.get("full_overwrite", False),
                is_btot=raw.get("is_btot", False),
                occupy_way=raw.get("occupy_way", 0),
                coh=raw.get("coh", 0),
                alias=raw.get("alias"),
                pf_source=raw.get("pf_source", 0),
                word_idx=raw.get("word_idx", 0),
                amo_data=raw.get("amo_data", 0),
                amo_mask=raw.get("amo_mask", 0),
                amo_cmp=raw.get("amo_cmp", 0),
                cancel=raw.get("cancel", 0),
                is_spec=raw.get("is_spec", 0),
            )
            port = raw["port"]
            if port in seen_ports:
                raise ValueError(f"duplicate queryMQ port {port} in parallel request")
            seen_ports.add(port)
            validated.append((port, values, raw))
        active = list(range(len(validated)))
        accepted = [False] * len(validated)
        ready_history: list[list[int]] = []
        pre_snaps: list[dict] = []
        snaps: list[dict] = []
        for _ in range(wait_cycles):
            def drive() -> None:
                self._drive_query_idle_all()
                for index in active:
                    port, values, _raw = validated[index]
                    self._drive_query(port, values)

            pre, post = await _step_parent(self, drive)
            pre_snaps.append(pre)
            snaps.append(post)
            readies = [pre["query_ready"][port] for port, _v, _r in validated]
            ready_history.append(readies)
            for index in active:
                if readies[index]:
                    accepted[index] = True
            active = [i for i in active if not accepted[i]]
            if not active:
                break
        pre, post = await self._step(self._drive_query_idle_all)
        pre_snaps.append(pre)
        snaps.append(post)
        for _ in range(max(0, tail_cycles - 1)):
            pre, post = await self._step()
            pre_snaps.append(pre)
            snaps.append(post)
        for index, (_port, _values, raw) in enumerate(validated):
            if accepted[index] and self.coverage is not None:
                self.coverage.sample_alloc(
                    raw.get("cmd", M_XRD),
                    bool(raw.get("full_overwrite", False)),
                    raw.get("store_mask", 0),
                    bool(raw.get("is_btot", False)),
                    channel_of(raw["paddr"]),
                    raw["port"],
                )
        return {
            "accepted": accepted,
            "ready_history": ready_history,
            "pre": pre_snaps,
            "snaps": snaps,
            "widths": dict(self.sampled_widths),
        }

    async def enqueue_staggered(self, requests: list[dict], *,
                                tail_cycles: int = 1) -> dict:
        """Drive one queryMQ request per consecutive cycle."""
        _require_uint("tail_cycles", tail_cycles, 16)
        if not isinstance(requests, (list, tuple)) or not requests:
            raise TypeError("requests must be a non-empty list of request mappings")
        validated = []
        for index, raw in enumerate(requests):
            if not isinstance(raw, dict):
                raise TypeError(f"requests[{index}] must be a dict")
            unknown = set(raw) - QUERY_REQUEST_KEYS
            if unknown:
                raise ValueError(
                    f"requests[{index}] has unknown fields: {sorted(unknown)}"
                )
            missing = {"port", "paddr", "vaddr"} - set(raw)
            if missing:
                raise ValueError(
                    f"requests[{index}] missing required fields: {sorted(missing)}"
                )
            values = self._validate_query_request(
                port=raw["port"],
                paddr=raw["paddr"],
                vaddr=raw["vaddr"],
                cmd=raw.get("cmd", M_XRD),
                source=raw.get("source", LOAD_SOURCE),
                req_id=raw.get("req_id", 0),
                store_data=raw.get("store_data", 0),
                store_mask=raw.get("store_mask", 0),
                full_overwrite=raw.get("full_overwrite", False),
                is_btot=raw.get("is_btot", False),
                occupy_way=raw.get("occupy_way", 0),
                coh=raw.get("coh", 0),
                alias=raw.get("alias"),
                pf_source=raw.get("pf_source", 0),
                word_idx=raw.get("word_idx", 0),
                amo_data=raw.get("amo_data", 0),
                amo_mask=raw.get("amo_mask", 0),
                amo_cmp=raw.get("amo_cmp", 0),
                cancel=raw.get("cancel", 0),
                is_spec=raw.get("is_spec", 0),
            )
            validated.append((raw["port"], values, raw))
        accepted = [False] * len(validated)
        ready_history: list[list[int]] = []
        pre_snaps: list[dict] = []
        snaps: list[dict] = []
        for index, (port, values, _raw) in enumerate(validated):
            def drive(port=port, values=values) -> None:
                self._drive_query_idle_all()
                self._drive_query(port, values)

            pre, post = await _step_parent(self, drive)
            pre_snaps.append(pre)
            snaps.append(post)
            ready_history.append(list(pre["query_ready"]))
            accepted[index] = bool(pre["query_ready"][port])
        pre, post = await self._step(self._drive_query_idle_all)
        pre_snaps.append(pre)
        snaps.append(post)
        for _ in range(max(0, tail_cycles - 1)):
            pre, post = await self._step()
            pre_snaps.append(pre)
            snaps.append(post)
        for index, (_port, _values, raw) in enumerate(validated):
            if accepted[index] and self.coverage is not None:
                self.coverage.sample_alloc(
                    raw.get("cmd", M_XRD),
                    bool(raw.get("full_overwrite", False)),
                    raw.get("store_mask", 0),
                    bool(raw.get("is_btot", False)),
                    channel_of(raw["paddr"]),
                    raw["port"],
                )
        return {
            "accepted": accepted,
            "ready_history": ready_history,
            "pre": pre_snaps,
            "snaps": snaps,
            "widths": dict(self.sampled_widths),
        }

    # ---------------------------------------------------------------- refill
    async def send_grant_beat(self, *, channel: int, miss_id: int,
                              beat_index: int, data: int,
                              denied: bool = False, corrupt: bool = False,
                              opcode: int = TL_GRANT_DATA, size: int = 6,
                              param: int = 1, sink: int = 7,
                              wait_cycles: int = 8) -> dict:
        _require_uint("channel", channel, 1)
        _require_uint("miss_id", miss_id, 4)
        _require_uint("beat_index", beat_index, 1)
        _require_uint("data", data, 256)
        _require_uint("opcode", opcode, 4)
        _require_uint("size", size, 3)
        _require_uint("param", param, 2)
        _require_uint("sink", sink, 10)
        denied_i = _require_flag("denied", denied)
        corrupt_i = _require_flag("corrupt", corrupt)
        _require_uint("wait_cycles", wait_cycles, 16)
        if wait_cycles < 1:
            raise ValueError("wait_cycles must be at least 1")
        beat = {
            "valid": 1,
            "opcode": opcode,
            "param": param,
            "size": size,
            "source": miss_id,
            "sink": sink,
            "denied": denied_i,
            "corrupt": corrupt_i,
            "data": data,
        }
        accepted = False
        ready_history: list[int] = []
        pre_snaps: list[dict] = []
        snaps: list[dict] = []
        for _ in range(max(1, wait_cycles)):
            def drive() -> None:
                for ch in range(2):
                    if ch == channel:
                        self._drive_grant(ch, beat)
                    else:
                        self._set_grant_idle(ch)

            pre, post = await _step_parent(self, drive)
            pre_snaps.append(pre)
            snaps.append(post)
            ready = pre["grant_ready"][channel]
            ready_history.append(ready)
            if ready:
                accepted = True
                break
        pre, post = await self._step(
            lambda: [self._set_grant_idle(ch) for ch in range(2)]
        )
        pre_snaps.append(pre)
        snaps.append(post)
        return {
            "accepted": accepted,
            "beat_index": beat_index,
            "channel": channel,
            "ready_history": ready_history,
            "pre": pre_snaps,
            "snaps": snaps,
            "widths": dict(self.sampled_widths),
        }

    async def refill(self, *, miss_id: int, beat0: int, beat1: int,
                     denied: bool | tuple[bool, bool] = False,
                     corrupt: bool | tuple[bool, bool] = False,
                     channel: int = 0, sink: int = 7, param: int = 1,
                     s2_cycles: int = 5, drive_s2: bool = True,
                     tail_cycles: int = 1) -> dict:
        _require_uint("miss_id", miss_id, 4)
        _require_uint("beat0", beat0, 256)
        _require_uint("beat1", beat1, 256)
        _require_uint("channel", channel, 1)
        _require_uint("sink", sink, 10)
        _require_uint("param", param, 2)
        _require_uint("s2_cycles", s2_cycles, 16)
        _require_uint("tail_cycles", tail_cycles, 16)
        if s2_cycles < 1:
            raise ValueError("s2_cycles must be at least 1")
        _require_flag("drive_s2", drive_s2)

        def per_beat(value, index: int) -> int:
            if isinstance(value, (tuple, list)):
                if len(value) != 2:
                    raise ValueError("per-beat error flags must have length 2")
                return _require_flag(f"error[{index}]", value[index])
            return _require_flag("error", value)

        snaps: list[dict] = []
        pre_snaps: list[dict] = []
        beat_results = []
        for index, data in enumerate((beat0, beat1)):
            result = await self.send_grant_beat(
                channel=channel, miss_id=miss_id, beat_index=index,
                data=data, denied=per_beat(denied, index),
                corrupt=per_beat(corrupt, index), param=param, sink=sink,
            )
            beat_results.append(result)
            pre_snaps += result["pre"]
            snaps += result["snaps"]
            if not result["accepted"]:
                raise AssertionError(
                    f"refill beat {index} not accepted: miss_id={miss_id}, "
                    f"channel={channel}, ready_history={result['ready_history']}"
                )
        if drive_s2:
            def drive_info() -> None:
                self._set("io_mainpipe_info_s2_valid", 1)
                self._set("io_mainpipe_info_s2_miss_id", miss_id)
                self._set("io_mainpipe_info_s2_replay_to_mq", 0)
                self._set("io_mainpipe_info_s2_evict_BtoT_way", 0)
                self._set("io_mainpipe_info_s2_next_evict_way", 0)

            for _ in range(max(1, s2_cycles)):
                pre, post = await self._step(drive_info)
                pre_snaps.append(pre)
                snaps.append(post)
            pre, post = await self._step(
                lambda: self._set("io_mainpipe_info_s2_valid", 0)
            )
            pre_snaps.append(pre)
            snaps.append(post)
            for _ in range(max(0, tail_cycles - 1)):
                pre, post = await self._step()
                pre_snaps.append(pre)
                snaps.append(post)
        if self.coverage is not None:
            trace = pre_snaps + snaps
            main_req_seen = any(
                snapshot["main_pipe_req"]["valid"] for snapshot in trace
            )
            info = next(
                (
                    snapshot["refill_info"]
                    for snapshot in trace
                    if snapshot["refill_info"]["valid"]
                ),
                None,
            )
            if main_req_seen and info is not None:
                if info["denied"] and info["corrupt"]:
                    error = "denied_and_corrupt"
                elif info["denied"]:
                    error = "denied"
                elif info["corrupt"]:
                    error = "corrupt"
                else:
                    error = "clean"
                self.coverage.sample_refill(error)
        return {
            "beats": beat_results,
            "pre": pre_snaps,
            "snaps": snaps,
            "miss_id": miss_id,
            "channel": channel,
            "widths": dict(self.sampled_widths),
        }

    async def complete(self, *, miss_id: int, idle: int = 4,
                       ack: bool = True,
                       s3_refill_resp: bool = True) -> dict:
        _require_uint("miss_id", miss_id, 4)
        _require_uint("idle", idle, 16)
        if idle < 1:
            raise ValueError("idle must be at least 1")
        ack_i = _require_flag("ack", ack)
        s3_refill_resp_i = _require_flag("s3_refill_resp", s3_refill_resp)

        def drive_complete() -> None:
            self._set("io_mainpipe_info_s3_valid", 1)
            self._set("io_mainpipe_info_s3_miss_id", miss_id)
            self._set("io_mainpipe_info_s3_refill_resp", s3_refill_resp_i)
            self._set("io_main_pipe_resp_valid", 1)
            self._set("io_main_pipe_resp_bits_miss_id", miss_id)
            self._set("io_main_pipe_resp_bits_ack_miss_queue", ack_i)

        def drive_idle() -> None:
            self._set("io_mainpipe_info_s3_valid", 0)
            self._set("io_mainpipe_info_s3_refill_resp", 0)
            self._set("io_main_pipe_resp_valid", 0)
            self._set("io_main_pipe_resp_bits_ack_miss_queue", 0)
            self._set("io_mainpipe_info_s3_miss_id", 0)
            self._set("io_main_pipe_resp_bits_miss_id", 0)

        pre, post = await self._step(drive_complete)
        pre_snaps = [pre]
        snaps = [post]
        for _ in range(max(1, idle)):
            pre, post = await self._step(drive_idle)
            pre_snaps.append(pre)
            snaps.append(post)
        return {
            "pre": pre_snaps,
            "snaps": snaps,
            "miss_id": miss_id,
            "widths": dict(self.sampled_widths),
        }

    async def mainpipe_feedback(self, *, miss_id: int, replay: bool = False,
                                evict_btot: bool = False,
                                next_way: int = 0, cycles: int = 1) -> dict:
        _require_uint("miss_id", miss_id, 4)
        replay_i = _require_flag("replay", replay)
        evict_btot_i = _require_flag("evict_btot", evict_btot)
        _require_uint("next_way", next_way, 4)
        _require_uint("cycles", cycles, 16)
        if cycles < 1:
            raise ValueError("cycles must be at least 1")

        def drive_info() -> None:
            self._set("io_mainpipe_info_s2_valid", 1)
            self._set("io_mainpipe_info_s2_miss_id", miss_id)
            self._set("io_mainpipe_info_s2_replay_to_mq", replay_i)
            self._set("io_mainpipe_info_s2_evict_BtoT_way", evict_btot_i)
            self._set("io_mainpipe_info_s2_next_evict_way", next_way)

        snaps, pre_snaps = [], []
        for _ in range(max(1, cycles)):
            pre, post = await self._step(drive_info)
            pre_snaps.append(pre)
            snaps.append(post)
        pre, post = await self._step(
            lambda: (
                self._set("io_mainpipe_info_s2_valid", 0),
                self._set("io_mainpipe_info_s2_replay_to_mq", 0),
                self._set("io_mainpipe_info_s2_evict_BtoT_way", 0),
            )
        )
        pre_snaps.append(pre)
        snaps.append(post)
        return {
            "pre": pre_snaps,
            "snaps": snaps,
            "widths": dict(self.sampled_widths),
        }

    # ---------------------------------------------------------------- block
    async def check_block(self, *, paddr: int, vaddr: int) -> dict:
        _require_uint("paddr", paddr, 48)
        _require_uint("vaddr", vaddr, 50)

        def drive() -> None:
            self.bundles["probe_in"].drive({"addr": paddr, "vaddr": vaddr})
            self.bundles["replace_in"].drive({"addr": paddr, "vaddr": vaddr})

        pre, _post = await self._step(drive)
        return pre

    async def check_store_block(self, *, paddr: int, valid: int = 1) -> dict:
        _require_uint("paddr", paddr, 48)
        valid_i = _require_flag("valid", valid)
        await self._ensure_falling()
        self.bundles["store_block_in"].drive(
            {"valid": valid_i, "addr": paddr}
        )
        await CombStable()
        return self.snapshot()

    def set_wbq_block(self, mask: int) -> None:
        _require_uint("wbq_block", mask, 4)
        self.wbq_block_state = [(mask >> i) & 1 for i in range(4)]
        self.bundles["wbq_block_in"].drive(
            {f"wbq{i}": self.wbq_block_state[i] for i in range(4)}
        )

    async def full_state(self) -> bool:
        return bool(self.snapshot()["full"])

    # ------------------------------------------------------------------ cmo
    async def cmo_request(self, *, opcode: int, address: int,
                          denied: bool = False, corrupt: bool = False,
                          channel: int | None = None,
                          wait_cycles: int = 4,
                          response_cycles: int = 8,
                          next_opcode: int | None = None,
                          next_address: int | None = None) -> dict:
        _require_uint("opcode", opcode, 3)
        if opcode > 2:
            raise ValueError("CMO opcode must be 0 (clean), 1 (flush), or 2 (inval)")
        _require_uint("address", address, 64)
        denied_i = _require_flag("denied", denied)
        corrupt_i = _require_flag("corrupt", corrupt)
        if channel is not None:
            _require_uint("channel", channel, 1)
        _require_uint("wait_cycles", wait_cycles, 16)
        _require_uint("response_cycles", response_cycles, 16)
        if wait_cycles < 1 or response_cycles < 1:
            raise ValueError("wait_cycles and response_cycles must be at least 1")
        if (next_opcode is None) != (next_address is None):
            raise ValueError("next_opcode and next_address must be provided together")
        if next_opcode is not None:
            _require_uint("next_opcode", next_opcode, 3)
            if next_opcode > 2:
                raise ValueError("next_opcode must be 0, 1, or 2")
            _require_uint("next_address", next_address, 64)
        req = {"valid": 1, "opcode": opcode, "address": address}
        accepted = False
        ready_history: list[int] = []
        pre_snaps: list[dict] = []
        snaps: list[dict] = []
        for _ in range(max(1, wait_cycles)):
            def drive() -> None:
                self.bundles["cmo_req_in"].drive(req)

            pre, post = await _step_parent(self, drive)
            pre_snaps.append(pre)
            snaps.append(post)
            ready = pre["cmo_ready"]
            ready_history.append(ready)
            if ready:
                accepted = True
                break
        pre, post = await self._step(
            lambda: self.bundles["cmo_req_in"].drive(
                {"valid": 0, "opcode": 0, "address": 0}
            )
        )
        pre_snaps.append(pre)
        snaps.append(post)
        issued_channel = channel_of(address) if channel is None else channel
        # A channel request is visible after acceptance; leave ready high.
        # Drive the CBOAck on the selected channel and observe the response.
        def drive_grant() -> None:
            beat = {
                "valid": 1,
                "opcode": TL_CBO_ACK,
                "param": 0,
                "size": 6,
                "source": 0,
                "sink": 0,
                "denied": denied_i,
                "corrupt": corrupt_i,
                "data": 0,
            }
            for ch in range(2):
                if ch == issued_channel:
                    self._drive_grant(ch, beat)
                else:
                    self._set_grant_idle(ch)

        response = None
        response_pre = None
        for _ in range(max(1, response_cycles)):
            pre, post = await _step_parent(self, drive_grant)
            pre_snaps.append(pre)
            snaps.append(post)
            if pre["cmo_resp"] and response is None:
                response = pre
                response_pre = pre
            if post["cmo_resp"] and response is None:
                response = post
            if pre["grant_ready"][issued_channel]:
                break
        pre, post = await self._step(
            lambda: [self._set_grant_idle(ch) for ch in range(2)]
        )
        pre_snaps.append(pre)
        snaps.append(post)
        if response is None and post["cmo_resp"]:
            response = post
        if accepted and self.coverage is not None:
            self.coverage.sample_cmo_request(opcode, issued_channel)
        if response is not None and self.coverage is not None:
            resp_kind = "denied" if response["cmo_denied"] else (
                "corrupt" if response["cmo_corrupt"] else "ok"
            )
            self.coverage.sample_cmo_response(
                opcode, issued_channel, resp_kind,
                next_accepted=False,
            )
        next_result = None
        if next_opcode is not None and next_address is not None:
            next_result = await self.cmo_request(
                opcode=next_opcode, address=next_address,
                wait_cycles=wait_cycles, response_cycles=response_cycles,
            )
            if response is not None and self.coverage is not None and \
                    next_result["accepted"]:
                resp_kind = "denied" if response["cmo_denied"] else (
                    "corrupt" if response["cmo_corrupt"] else "ok"
                )
                self.coverage.sample_cmo_response(
                    opcode, issued_channel, resp_kind, next_accepted=True
                )
        return {
            "accepted": accepted,
            "ready_history": ready_history,
            "channel": issued_channel,
            "response": response,
            "pre": pre_snaps,
            "snaps": snaps,
            "next": next_result,
            "widths": dict(self.sampled_widths),
        }

    # ----------------------------------------------------------- set readies
    def set_ready(self, *, acquire: list[int] | None = None,
                  finish: list[int] | None = None,
                  main_pipe: int | None = None,
                  cmo_resp: int | None = None) -> None:
        if acquire is not None:
            if len(acquire) != 2:
                raise ValueError("acquire ready must contain channel 0 and 1")
            self.acquire_ready = [
                _require_flag(f"acquire[{i}]", value)
                for i, value in enumerate(acquire)
            ]
            for ch in range(2):
                self.bundles[f"acquire_ready_{ch}"].drive(
                    {"ready": self.acquire_ready[ch]}
                )
        if finish is not None:
            if len(finish) != 2:
                raise ValueError("finish ready must contain channel 0 and 1")
            self.finish_ready = [
                _require_flag(f"finish[{i}]", value)
                for i, value in enumerate(finish)
            ]
            for ch in range(2):
                self.bundles[f"finish_ready_{ch}"].drive(
                    {"ready": self.finish_ready[ch]}
                )
        if main_pipe is not None:
            self.main_pipe_req_ready = _require_flag("main_pipe", main_pipe)
            self.bundles["main_pipe_req_ready"].drive(
                {"ready": self.main_pipe_req_ready}
            )
        if cmo_resp is not None:
            self.cmo_resp_ready = _require_flag("cmo_resp", cmo_resp)
            self.bundles["cmo_resp_in"].drive({"ready": self.cmo_resp_ready})


async def _step_parent(env: MissQueueEnv, drive) -> tuple[dict, dict]:
    return await env._step(drive)
