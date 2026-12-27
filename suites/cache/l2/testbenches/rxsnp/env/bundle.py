"""Checked Toffee binding for the generated RXSNP DefaultConfig export."""

from toffee import Bundle, Field

from suites.cache.l2.testbenches.rxsnp.transactions import SLOT_COUNT, SLOT_WIDTHS, SNOOP_ATTRIBUTE_WIDTHS, TASK_WIDTHS


SOURCE_FIELDS = {
    "qos": ("qos", SNOOP_ATTRIBUTE_WIDTHS["qos"]),
    "src_id": ("srcID", 11),
    "txn_id": ("txnID", 12),
    "fwd_nid": ("fwdNID", SNOOP_ATTRIBUTE_WIDTHS["fwd_nid"]),
    "fwd_txn_id": ("fwdTxnID", SNOOP_ATTRIBUTE_WIDTHS["fwd_txn_id"]),
    "opcode": ("opcode", 5),
    "addr": ("addr", 45),
    "ns": ("ns", SNOOP_ATTRIBUTE_WIDTHS["ns"]),
    "do_not_go_to_sd": (
        "doNotGoToSD",
        SNOOP_ATTRIBUTE_WIDTHS["do_not_go_to_sd"],
    ),
    "ret_to_src": ("retToSrc", SNOOP_ATTRIBUTE_WIDTHS["ret_to_src"]),
    "trace_tag": ("traceTag", SNOOP_ATTRIBUTE_WIDTHS["trace_tag"]),
    "mpam_perf_mon_group": (
        "mpam_perfMonGroup",
        SNOOP_ATTRIBUTE_WIDTHS["mpam_perf_mon_group"],
    ),
    "mpam_part_id": ("mpam_partID", SNOOP_ATTRIBUTE_WIDTHS["mpam_part_id"]),
    "mpam_mpam_ns": ("mpam_mpamNS", SNOOP_ATTRIBUTE_WIDTHS["mpam_mpam_ns"]),
}

TASK_FIELDS = {
    "set": ("set", TASK_WIDTHS["set"]),
    "tag": ("tag", TASK_WIDTHS["tag"]),
    "off": ("off", TASK_WIDTHS["off"]),
    "snp_hit_release": (
        "snpHitRelease",
        TASK_WIDTHS["snp_hit_release"],
    ),
    "snp_hit_release_to_inval": (
        "snpHitReleaseToInval",
        TASK_WIDTHS["snp_hit_release_to_inval"],
    ),
    "snp_hit_release_to_clean": (
        "snpHitReleaseToClean",
        TASK_WIDTHS["snp_hit_release_to_clean"],
    ),
    "snp_hit_release_with_data": (
        "snpHitReleaseWithData",
        TASK_WIDTHS["snp_hit_release_with_data"],
    ),
    "snp_hit_release_idx": (
        "snpHitReleaseIdx",
        TASK_WIDTHS["snp_hit_release_idx"],
    ),
    "snp_hit_release_meta_dirty": (
        "snpHitReleaseMeta_dirty",
        TASK_WIDTHS["snp_hit_release_meta_dirty"],
    ),
    "snp_hit_release_meta_state": (
        "snpHitReleaseMeta_state",
        TASK_WIDTHS["snp_hit_release_meta_state"],
    ),
    "snp_hit_release_meta_clients": (
        "snpHitReleaseMeta_clients",
        TASK_WIDTHS["snp_hit_release_meta_clients"],
    ),
    "snp_hit_release_meta_alias": (
        "snpHitReleaseMeta_alias",
        TASK_WIDTHS["snp_hit_release_meta_alias"],
    ),
    "snp_hit_release_meta_prefetch": (
        "snpHitReleaseMeta_prefetch",
        TASK_WIDTHS["snp_hit_release_meta_prefetch"],
    ),
    "snp_hit_release_meta_prefetch_src": (
        "snpHitReleaseMeta_prefetchSrc",
        TASK_WIDTHS["snp_hit_release_meta_prefetch_src"],
    ),
    "snp_hit_release_meta_accessed": (
        "snpHitReleaseMeta_accessed",
        TASK_WIDTHS["snp_hit_release_meta_accessed"],
    ),
    "snp_hit_release_meta_tag_err": (
        "snpHitReleaseMeta_tagErr",
        TASK_WIDTHS["snp_hit_release_meta_tag_err"],
    ),
    "snp_hit_release_meta_data_err": (
        "snpHitReleaseMeta_dataErr",
        TASK_WIDTHS["snp_hit_release_meta_data_err"],
    ),
    "snp_hit_release_meta_cdp_pf_depth": (
        "snpHitReleaseMeta_cdpPfDepth",
        TASK_WIDTHS["snp_hit_release_meta_cdp_pf_depth"],
    ),
    "src_id": ("srcID", TASK_WIDTHS["src_id"]),
    "txn_id": ("txnID", TASK_WIDTHS["txn_id"]),
    "fwd_nid": ("fwdNID", TASK_WIDTHS["fwd_nid"]),
    "fwd_txn_id": ("fwdTxnID", TASK_WIDTHS["fwd_txn_id"]),
    "chi_opcode": ("chiOpcode", TASK_WIDTHS["chi_opcode"]),
    "ret_to_src": ("retToSrc", TASK_WIDTHS["ret_to_src"]),
    "trace_tag": ("traceTag", TASK_WIDTHS["trace_tag"]),
}

_SLOT_SUFFIXES = {
    "set": "set",
    "req_tag": "reqTag",
    "will_free": "willFree",
    "alias_task": "aliasTask",
    "block_refill": "blockRefill",
    "meta_dirty": "meta_dirty",
    "meta_state": "meta_state",
    "meta_clients": "meta_clients",
    "meta_alias": "meta_alias",
    "meta_prefetch": "meta_prefetch",
    "meta_prefetch_src": "meta_prefetchSrc",
    "meta_accessed": "meta_accessed",
    "meta_tag_err": "meta_tagErr",
    "meta_data_err": "meta_dataErr",
    "meta_cdp_pf_depth": "meta_cdpPfDepth",
    "meta_tag": "metaTag",
    "dir_hit": "dirHit",
    "w_grantfirst": "w_grantfirst",
    "s_release": "s_release",
    "s_cmoresp": "s_cmoresp",
    "s_cmometaw": "s_cmometaw",
    "w_releaseack": "w_releaseack",
    "w_repl_resp": "w_replResp",
    "w_rprobeacklast": "w_rprobeacklast",
    "replace_data": "replaceData",
    "release_to_clean": "releaseToClean",
}
SLOT_FIELDS = {
    name: (suffix, SLOT_WIDTHS[name]) for name, suffix in _SLOT_SUFFIXES.items()
}


def fields(prefix, definitions):
    """Bind one named field group without defaulting absent export fields."""
    return {
        name: Field(prefix + suffix, width=width)
        for name, (suffix, width) in definitions.items()
    }


def _leaves(group):
    return tuple(group.values())


class RxsnpBundle:
    """Map logical channels to real pins and fail on export or ownership drift."""

    EXPECTED_INPUT_COUNT = 450
    EXPECTED_OUTPUT_COUNT = 27
    EXPECTED_DRIVEN_COUNT = 449

    def __init__(self, dut):
        self.control = Bundle.bind(
            dut,
            {
                "clock": Field("clock", width=1),
                "reset": Field("reset", width=1),
            },
            path="rxsnp.control",
        )
        self.source = Bundle.bind(
            dut,
            {
                "valid": Field("io_rxsnp_valid", width=1),
                "ready": Field("io_rxsnp_ready", width=1),
                "payload": fields("io_rxsnp_bits_", SOURCE_FIELDS),
            },
            path="rxsnp.source",
        )
        self.target = Bundle.bind(
            dut,
            {
                "ready": Field("io_task_ready", width=1),
                "valid": Field("io_task_valid", width=1),
                "payload": fields("io_task_bits_", TASK_FIELDS),
            },
            path="rxsnp.target",
        )
        self.slots = tuple(
            Bundle.bind(
                dut,
                {
                    "valid": Field(f"io_msInfo_{index}_valid", width=1),
                    **fields(f"io_msInfo_{index}_bits_", SLOT_FIELDS),
                },
                path=f"rxsnp.slots[{index}]",
            )
            for index in range(SLOT_COUNT)
        )

        self.driven = (
            self.control.reset,
            self.source.valid,
            *_leaves(self.source.payload),
            self.target.ready,
            *(pin for slot in self.slots for pin in _leaves(slot)),
        )
        outputs = (
            self.source.ready,
            self.target.valid,
            *_leaves(self.target.payload),
        )
        self._check_shape((self.control.clock, *self.driven), outputs)

    @classmethod
    def _check_shape(cls, inputs, outputs):
        inputs = tuple(inputs)
        outputs = tuple(outputs)
        if any(not pin.IsInIO() for pin in inputs):
            raise ValueError("RXSNP Bundle direction mismatch: expected input pins")
        if any(not pin.IsOutIO() for pin in outputs):
            raise ValueError("RXSNP Bundle direction mismatch: expected output pins")
        identities = [pin.CSelf() for pin in (*inputs, *outputs)]
        if len(identities) != len(set(identities)):
            raise ValueError("RXSNP Bundle contains duplicate physical signals")
        if len(inputs) != cls.EXPECTED_INPUT_COUNT:
            raise ValueError(
                f"RXSNP Bundle input count mismatch: {len(inputs)} != {cls.EXPECTED_INPUT_COUNT}"
            )
        if len(outputs) != cls.EXPECTED_OUTPUT_COUNT:
            raise ValueError(
                f"RXSNP Bundle output count mismatch: {len(outputs)} != {cls.EXPECTED_OUTPUT_COUNT}"
            )
