"""Read-only internal observations of the registered native CDP build."""

from types import MappingProxyType

from .bundle import PortBindingError


_ROOT = "CdpPrefetcherDut_top.CDPPrefetcher."
_QUEUE_STATE = {"tail": ("enq_ptr", 4), "head": ("deq_ptr", 4),
                "valid": ("io_deq_0_valid", 1), "ready": ("io_deq_0_ready", 1)}
_MEMORY_BINDINGS = {
    "vpn_storage": ("vpnTrainReqBuf.ram_ext.Memory", 135),
    "filter_storage": ("filterTrainReqBuf.ram_ext.Memory", 135),
}


def _signals():
    specifications = {}

    def group(name, path, fields):
        specifications[name] = {
            field: (path + "." + signal, width) for field, (signal, width) in fields.items()
        }

    for lane in range(4):
        group(f"detect{lane}", f"detectTrigQueueSeq_{lane}", _QUEUE_STATE | {
            "write0": ("_enq_ptrs_ptrs_1_T", 1), "write1": ("_GEN_2", 1),
            "data": ("io_deq_0_bits_data", 256), "depth": ("io_deq_0_bits_pfDepth", 2),
            "hit": ("io_deq_0_bits_isHit", 1),
        })
        group(f"degree{lane}", f"degreeBufSeq_{lane}", _QUEUE_STATE | {
            "write0": ("_enq_ptrs_ptrs_1_T", 1), "write1": ("_enq_ptrs_ptrs_2_T", 1),
            "write2": ("_GEN_1", 1), "address": ("io_deq_0_bits_pfVAddr", 50),
            "depth": ("io_deq_0_bits_pfDepth", 2),
        })
        group(f"slot{lane}", f"detectPipeSeq_{lane}", {
            "valid": ("io_detectReq_valid", 1),
            "depth": ("io_detectReq_bits_pfDepth", 2), "hit": ("io_detectReq_bits_isHit", 1),
            "s1": ("s1_req_valid_REG", 1), "s1_data": ("s1_req_bits_r_data", 64),
            "main": ("io_vtQueryReq_bits_mainIdx", 2), "sub": ("io_vtQueryReq_bits_subIdx", 2),
            "s2": ("s2_req_valid_REG", 1), "s2_data": ("s2_req_bits_r_data", 64),
            "candidate": ("io_pftReq_valid", 1), "address": ("io_pftReq_bits_pfVAddr", 50),
            "candidate_depth": ("io_pftReq_bits_pfDepth", 2),
        })
    for name, path in (("vpn", "vpnTrainReqBuf"), ("filter", "filterTrainReqBuf")):
        payload = ({
            "vaddr": ("io_deq_bits_vaddr", 44), "hit": ("io_deq_bits_hit", 1),
            "pf_source": ("io_deq_bits_pfsource", 4),
        } if name == "vpn" else {
            "tag": ("io_deq_bits_tag", 32), "set": ("io_deq_bits_set", 10),
            "evict_tag": ("io_deq_bits_evict_tag", 32), "evict_set": ("io_deq_bits_evict_set", 10),
            "filter_hit": ("io_deq_bits_cdp_filter_train_hit", 1),
            "filter_evict": ("io_deq_bits_cdp_filter_train_evict", 1),
        })
        group(name, path, payload | {
            "tail": ("enq_ptr_value", 3), "head": ("deq_ptr_value", 3),
            "maybe_full": ("maybe_full", 1), "write": ("do_enq", 1), "take": ("do_deq", 1),
        })
    # FIFO fields present on the leaf queues but unused by their consumers.
    group("vpn_storage", "vpnTrainReqBuf", {
        "head": ("deq_ptr_value", 3), "read": ("ram_ext.R0_en", 1),
    })
    group("filter_storage", "filterTrainReqBuf", {
        "head": ("deq_ptr_value", 3), "read": ("ram_ext.R0_en", 1),
    })
    group("vpn_table", "vpnTable", {
        "count": ("refreshCnt", 32), "proposal": ("io_trainReq_valid", 1),
        "write": ("_GEN_71", 1), "tag": ("io_trainReq_bits_tag", 10),
        "main": ("io_trainReq_bits_mainIdx", 2), "sub": ("io_trainReq_bits_subIdx", 2),
        "way": ("io_trainReq_bits_targetWay", 2), "alloc_main": ("io_trainReq_bits_allocMain", 1),
        "alloc_sub": ("io_trainReq_bits_allocSub", 1),
    })
    pipeline = {"addr_state": ("addrState", 2), "conflict": ("sameAddr", 1),
                "sub1": ("s1_sub_idx", 2), "head_main": ("s0_main_idx", 2),
                "head_tag": ("s0_tag", 10)}
    for stage in range(1, 5):
        pipeline[f"valid{stage}"] = (f"stage_valid_{stage}_REG", 1)
        pipeline[f"main{stage}"] = (f"s{stage}_main_idx" if stage < 4 else "s4_update_info_mainIdx", 2)
        pipeline[f"tag{stage}"] = (f"s{stage}_tag" if stage < 4 else "s4_update_info_tag", 10)
    group("vpn_pipe", "vtTrainPipe", pipeline)
    for port in range(5):
        group(f"vpn_lookup{port}", "vpnTable", {
            "main": (f"io_queryReq_{port}_bits_mainIdx", 2),
            "sub": (f"io_queryReq_{port}_bits_subIdx", 2),
        } | {
            f"{logical}{way}": (f"io_queryRsp_{port}_{native}_{way}", width)
            for way in range(4)
            for logical, native, width in (("tag", "tagVec", 10), ("valid", "subValidVec", 1))
        })
    group("vpn_state", "vpnTable", {
        f"tag{main}{way}": (f"tagArray_{main}_{way}", 10)
        for main in range(4) for way in range(4)
    } | {
        f"valid{main}{way}{sub}": (f"validArray_{main}_{way}_{sub}", 1)
        for main in range(4) for way in range(4) for sub in range(4)
    })
    group("query", "ftQueryArb", {
        "train_ready": ("io_in_0_ready", 1), "train_valid": ("io_in_0_valid", 1),
        "train_group": ("io_in_0_bits_setIdx", 6), "send_ready": ("io_in_1_ready", 1),
        "send_valid": ("io_in_1_valid", 1), "send_group": ("io_in_1_bits_setIdx", 6),
        "ready": ("io_out_ready", 1), "valid": ("io_out_valid", 1),
        "group": ("io_out_bits_setIdx", 6), "chosen": ("io_chosen", 1),
    })
    group("table", "filterTable", {
        "response": ("io_queryRsp_valid", 1), "train_proposal": ("io_trainReq_valid", 1),
        "train_write": ("trainFire", 1),
    })
    for bank, name, width in ((0, "metaArray", 100), (1, "satBanks_0", 256),
                              (2, "satBanks_1", 256)):
        group(f"bank{bank}", f"filterTable.{name}.array", {
            "en": ("RW0_en", 1), "write": ("RW0_wmode", 1), "row": ("RW0_addr", 6),
            "mask": ("RW0_wmask", 4), "data": ("RW0_wdata", width),
        })
        # The array's Memory[...] alias is not accepted by the native XSignalCFG
        # expression compiler. rdataReg is the full-width registered readback
        # updated on the response edge, so consumers read its post-edge snapshot.
        specifications[f"bank{bank}"]["readback"] = (
            f"filterTable.{name}.rdataReg", width,
        )
        group(f"bank{bank}_read", f"filterTable.{name}", {
            "ready": ("io_r_req_ready", 1), "valid": ("io_r_req_valid", 1),
        })
    group("sweep", "filterTable.metaArray", {
        "active": ("_resetState", 1), "row": ("_resetSet", 6),
    })
    def branch_payload(prefix):
        return {
            f"{field}{way}": (f"{prefix}_{suffix}_{way}", width)
            for field, suffix, width in (("valid", "validVec", 1), ("tag", "tagVec", 24))
            for way in range(4)
        }

    group("filter_pipe", "ftTrainPipe", {
        "consume": ("s2_valid", 1), "consume_group": ("s2_task_setIdx", 6),
        "consume_tag": ("s2_task_tag", 24), "consume_offset": ("s2_task_offset", 6),
    } | branch_payload("io_queryRsp"))
    group("send", "sendUnit", {
        "valid": ("io_in_valid", 1), "address": ("io_in_bits_pfVAddr", 50),
        "depth": ("io_in_bits_pfDepth", 2),
        "tlb_s2_valid": ("tlb_s2_valid", 1), "tlb_s2_address": ("tlb_s2_addr", 50),
        "tlb_s3_valid": ("tlb_s3_valid", 1), "tlb_s3_address": ("tlb_s3_addr", 50),
        "tlb_response_valid": ("tlb_s3_rsp_valid", 1), "tlb_paddr": ("tlb_s3_rsp_bits_paddr_0", 48),
        "consume": ("pft_s1_valid", 1), "query_slot": ("pft_s1_chosen_idx", 4),
        "result": ("pft_s2_valid", 1), "result_slot": ("pft_s2_chosen_idx", 4),
        "allows_l2": ("canPft", 1), "release": ("_GEN_145", 1),
    } | branch_payload("io_ftQueryRsp"))
    group("tlb_stage", "sendUnit", {"tlb_s1_valid": ("tlb_s1_valid", 1)})
    for slot in range(16):
        group(f"eligible{slot}", "sendUnit.tlbArb", {"valid": (f"io_in_{slot}_valid", 1)})
    group("send_alloc", "sendUnit", {
        "slot": ("freeEntryIdx", 4),
    })
    for slot in range(16):
        group(f"entry{slot}", "sendUnit", {
            "valid": (f"valids_{slot}", 1),
            "inflight": (f"reqInflight_{slot}", 1),
            "vline": (f"entries_{slot}_vTag", 44),
            "depth": (f"entries_{slot}_pfDepth", 2),
            "physical_valid": (f"entries_{slot}_paddrValid", 1),
            "pline": (f"entries_{slot}_pTag", 42),
            "retry": (f"entries_{slot}_retryEn", 1),
            "timer": (f"entries_{slot}_retryTimer", 4),
        })
    specifications["route"] = {
        "owner": ("ftQueryChosen", 1),
        "train": ("_ftTrainPipe_io_queryRsp_T_1", 1),
        "send": ("_sendUnit_io_ftQueryRsp_T_1", 1),
    }
    return specifications


class InternalMonitor:
    """Lazily bind reviewed logical groups, exposing values and missing paths."""

    def __init__(self, dut):
        self._dut = dut
        self._names = None
        self._groups = {}
        self._specifications = _signals()

    def select(self, groups):
        if self._names is None:
            self._names = frozenset(self._dut.GetInternalSignalList())
        bindings = {}
        missing = []
        for group in groups:
            for field, (path, width) in self._specifications[group].items():
                name = _ROOT + path
                if group == "route" and field == "train" and name not in self._names:
                    # CDPPrefetcher.sv:689-690. This export can inline the train gate.
                    field = "_table_response"
                    name = _ROOT + "filterTable.io_queryRsp_valid"
                if name not in self._names:
                    missing.append(name)
                    continue
                signal = self._dut.GetInternalSignal(name)
                if signal is None or max(1, signal.mWidth) != width:
                    raise PortBindingError(f"CDP read-only {name}: expected {width} bits")
                bindings.setdefault(group, {})[field] = signal
        for group, (path, width) in _MEMORY_BINDINGS.items():
            if group not in groups:
                continue
            name = _ROOT + path
            if name not in self._names:
                missing.append(name)
                continue
            entries = []
            for index in range(8):
                signal = self._dut.GetInternalSignal(name, index=index)
                if signal is None or max(1, signal.mWidth) != width:
                    raise PortBindingError(f"CDP read-only {name}[{index}]: expected {width} bits")
                entries.append(signal)
            bindings[group]["_memory"] = entries
        self._groups = bindings
        return tuple(missing)

    def sample(self):
        sampled = {}
        for group, fields in self._groups.items():
            values = {}
            for field, signal in fields.items():
                values[field] = ([entry.value for entry in signal]
                                 if field == "_memory" else signal.value)
            sampled[group] = values
        route = sampled.get("route", {})
        if "_table_response" in route:
            route["train"] = route.pop("_table_response") & (route["owner"] ^ 1)
        if "send_alloc" in sampled:
            required = {"send", *(f"entry{slot}" for slot in range(16))}
            if not required <= sampled.keys():
                raise PortBindingError("send_alloc reconstruction needs send and all entry groups")
            send = sampled["send"]
            entries = [sampled[f"entry{slot}"] for slot in range(16)]
            line = send["address"] >> 6
            duplicate = any(entry["valid"] and entry["vline"] == line for entry in entries)
            full = all(entry["valid"] for entry in entries)
            # The current native export optimizes away SentUnit._GEN_64, so
            # reconstruct that admission predicate from its preserved signals.
            sampled["send_alloc"]["enable"] = int(bool(send["valid"]) and not duplicate and not full)
        if "vpn_storage" in sampled:
            storage = sampled["vpn_storage"]
            packed = storage.pop("_memory")[storage.pop("head")]
            storage["tag"] = (packed >> 103) & ((1 << 32) - 1)
            storage["set"] = (packed >> 93) & ((1 << 10) - 1)
        if "filter_storage" in sampled:
            storage = sampled["filter_storage"]
            packed = storage.pop("_memory")[storage.pop("head")]
            storage["vaddr"] = (packed >> 49) & ((1 << 44) - 1)
        return MappingProxyType({
            group: MappingProxyType(values) for group, values in sampled.items()
        })
