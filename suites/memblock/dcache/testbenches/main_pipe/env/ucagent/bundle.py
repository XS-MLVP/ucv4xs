"""Port binding for the real MainPipe DUT.

All names and widths are checked against the compiled Picker package through
Bundle.bind(..., Field(name, width=...)).  Inputs are driven only by the
environment; tests consume immutable output snapshots.
"""

from toffee import Bundle, Field


def _schema(entries):
    return {name: Field(name, width=width) for name, width in entries}


_INPUT_FIELDS = [
    ("reset", 1),
    ("io_probe_req_valid", 1),
    ("io_probe_req_bits_miss", 1),
    ("io_probe_req_bits_miss_id", 4),
    ("io_probe_req_bits_occupy_way", 4),
    ("io_probe_req_bits_miss_fail_cause_evict_btot", 1),
    ("io_probe_req_bits_probe", 1),
    ("io_probe_req_bits_local_evict", 1),
    ("io_probe_req_bits_local_evict_tag", 1),
    ("io_probe_req_bits_local_evict_clean_only", 1),
    ("io_probe_req_bits_local_evict_way_en", 4),
    ("io_probe_req_bits_probe_param", 2),
    ("io_probe_req_bits_probe_need_data", 1),
    ("io_probe_req_bits_source", 4),
    ("io_probe_req_bits_cmd", 5),
    ("io_probe_req_bits_vaddr", 50),
    ("io_probe_req_bits_addr", 48),
    ("io_probe_req_bits_store_data", 512),
    ("io_probe_req_bits_store_mask", 64),
    ("io_probe_req_bits_word_idx", 3),
    ("io_probe_req_bits_amo_data", 128),
    ("io_probe_req_bits_amo_mask", 16),
    ("io_probe_req_bits_amo_cmp", 128),
    ("io_probe_req_bits_replace", 1),
    ("io_probe_req_bits_pf_source", 3),
    ("io_probe_req_bits_access", 1),
    ("io_probe_req_bits_id", 6),
    ("io_refill_req_valid", 1),
    ("io_refill_req_bits_miss_id", 4),
    ("io_refill_req_bits_occupy_way", 4),
    ("io_refill_req_bits_miss_fail_cause_evict_btot", 1),
    ("io_refill_req_bits_source", 4),
    ("io_refill_req_bits_cmd", 5),
    ("io_refill_req_bits_vaddr", 50),
    ("io_refill_req_bits_addr", 48),
    ("io_refill_req_bits_word_idx", 3),
    ("io_refill_req_bits_amo_data", 128),
    ("io_refill_req_bits_amo_mask", 16),
    ("io_refill_req_bits_amo_cmp", 128),
    ("io_refill_req_bits_pf_source", 3),
    ("io_refill_req_bits_access", 1),
    ("io_refill_req_bits_id", 6),
    ("io_refill_info_valid", 1),
    ("io_refill_info_bits_store_data", 512),
    ("io_refill_info_bits_store_mask", 64),
    ("io_refill_info_bits_miss_param", 2),
    ("io_refill_info_bits_error_tl_denied", 1),
    ("io_refill_info_bits_error_tl_corrupt", 1),
    ("io_refill_info_bits_refill_latency", 16),
    ("io_prefetch_req_valid", 1),
    ("io_prefetch_req_bits_paddr", 48),
    ("io_prefetch_req_bits_vaddr", 50),
    ("io_prefetch_req_bits_pf_source_value", 3),
    ("io_store_req_valid", 1),
    ("io_store_req_bits_vaddr", 50),
    ("io_store_req_bits_addr", 48),
    ("io_store_req_bits_data", 512),
    ("io_store_req_bits_mask", 64),
    ("io_store_req_bits_id", 6),
    ("io_atomic_req_valid", 1),
    ("io_atomic_req_bits_cmd", 5),
    ("io_atomic_req_bits_vaddr", 50),
    ("io_atomic_req_bits_addr", 48),
    ("io_atomic_req_bits_word_idx", 3),
    ("io_atomic_req_bits_amo_data", 128),
    ("io_atomic_req_bits_amo_mask", 16),
    ("io_atomic_req_bits_amo_cmp", 128),
    ("io_tag_read_ready", 1),
    ("io_data_readline_ready", 1),
    ("io_miss_req_ready", 1),
    ("io_wb_ready", 1),
    ("io_tag_evict_ready", 1),
    ("io_data_evict_ready", 1),
    ("io_wbq_block_miss_req", 1),
    ("io_replace_block", 1),
    ("io_store_block_block", 1),
    ("io_invalid_resv_set", 1),
    ("io_replace_way_way", 2),
    ("io_btot_ways_for_set", 4),
]

for _i in range(4):
    _INPUT_FIELDS.extend(
        [
            (f"io_meta_resp_{_i}_coh_state", 2),
            (f"io_extra_meta_resp_{_i}_error_tl_denied", 1),
            (f"io_extra_meta_resp_{_i}_error_tl_corrupt", 1),
            (f"io_extra_meta_resp_{_i}_prefetch", 3),
            (f"io_extra_meta_resp_{_i}_access", 1),
            (f"io_extra_meta_resp_{_i}_latency", 16),
            (f"io_tag_resp_{_i}", 43),
        ]
    )

for _i in range(32):
    _INPUT_FIELDS.extend(
        [
            (f"io_data_resp_{_i}_raw_data", 16),
            (f"io_data_ecc_{_i}_errorMask", 16),
            (f"io_data_ecc_{_i}_correctable", 1),
            (f"io_data_ecc_{_i}_uncorrectable", 1),
        ]
    )

_OUTPUT_FIELDS = [
    ("io_probe_req_ready", 1),
    ("io_store_req_ready", 1),
    ("io_atomic_req_ready", 1),
    ("io_refill_req_ready", 1),
    ("io_prefetch_req_ready", 1),
    ("io_store_replay_resp_valid", 1),
    ("io_store_replay_resp_bits_id", 6),
    ("io_store_hit_resp_valid", 1),
    ("io_store_hit_resp_bits_id", 6),
    ("io_atomic_resp_valid", 1),
    ("io_atomic_resp_bits_source", 4),
    ("io_atomic_resp_bits_data", 128),
    ("io_atomic_resp_bits_miss", 1),
    ("io_atomic_resp_bits_miss_id", 4),
    ("io_atomic_resp_bits_replay", 1),
    ("io_atomic_resp_bits_error", 1),
    ("io_atomic_resp_bits_tl_error_tl_denied", 1),
    ("io_atomic_resp_bits_tl_error_tl_corrupt", 1),
    ("io_atomic_resp_bits_ack_miss_queue", 1),
    ("io_atomic_resp_bits_id", 6),
    ("io_miss_req_valid", 1),
    ("io_miss_req_bits_source", 4),
    ("io_miss_req_bits_pf_source", 3),
    ("io_miss_req_bits_cmd", 5),
    ("io_miss_req_bits_addr", 48),
    ("io_miss_req_bits_vaddr", 50),
    ("io_miss_req_bits_vaddrAlias", 2),
    ("io_miss_req_bits_vaddrSet", 8),
    ("io_miss_req_bits_full_overwrite", 1),
    ("io_miss_req_bits_word_idx", 3),
    ("io_miss_req_bits_amo_data", 128),
    ("io_miss_req_bits_amo_mask", 16),
    ("io_miss_req_bits_amo_cmp", 128),
    ("io_miss_req_bits_req_coh_state", 2),
    ("io_miss_req_bits_id", 6),
    ("io_miss_req_bits_isBtoT", 1),
    ("io_miss_req_bits_occupy_way", 4),
    ("io_miss_req_bits_cancel", 1),
    ("io_miss_req_bits_store_data", 512),
    ("io_miss_req_bits_store_mask", 64),
    ("io_mainpipe_info_s2_valid", 1),
    ("io_mainpipe_info_s2_miss_id", 4),
    ("io_mainpipe_info_s2_replay_to_mq", 1),
    ("io_mainpipe_info_s2_evict_BtoT_way", 1),
    ("io_mainpipe_info_s2_next_evict_way", 4),
    ("io_mainpipe_info_s3_valid", 1),
    ("io_mainpipe_info_s3_miss_id", 4),
    ("io_mainpipe_info_s3_refill_resp", 1),
    ("io_mainpipe_info_s3_replay_to_mq", 1),
    ("io_wb_valid", 1),
    ("io_wb_bits_param", 3),
    ("io_wb_bits_voluntary", 1),
    ("io_wb_bits_hasData", 1),
    ("io_wb_bits_corrupt", 1),
    ("io_wb_bits_addr", 48),
    ("io_wb_bits_data", 512),
    ("io_probe_resp_valid", 1),
    ("io_probe_resp_bits_id", 3),
    ("io_probe_resp_bits_replay", 1),
    ("io_evict_done_valid", 1),
    ("io_evict_done_bits", 1),
    ("io_error_valid", 1),
    ("io_error_bits_errorPaddr", 48),
    ("io_error_bits_severity", 2),
    ("io_error_bits_errorSource", 1),
    ("io_lrsc_locked_block_valid", 1),
    ("io_lrsc_locked_block_bits", 48),
    ("io_update_resv_set", 1),
    ("io_block_lr", 1),
    ("io_tag_evict_valid", 1),
    ("io_tag_evict_bits_addr", 48),
    ("io_tag_evict_bits_vaddr", 50),
    ("io_tag_evict_bits_way_en", 4),
    ("io_tag_evict_bits_probe", 1),
    ("io_tag_evict_bits_probe_id", 3),
    ("io_data_evict_valid", 1),
    ("io_data_evict_bits_addr", 48),
    ("io_data_evict_bits_vaddr", 50),
    ("io_data_evict_bits_way_en", 4),
    ("io_data_evict_bits_probe", 1),
    ("io_data_evict_bits_probe_id", 3),
    ("io_tag_read_valid", 1),
    ("io_tag_read_bits_idx", 8),
    ("io_meta_read_valid", 1),
    ("io_meta_read_bits_idx", 8),
    ("io_data_readline_valid", 1),
    ("io_data_readline_bits_addr", 48),
    ("io_data_readline_bits_rmask", 32),
    ("io_data_readline_bits_way", 2),
    ("io_data_readline_can_go", 1),
    ("io_data_readline_stall", 1),
    ("io_data_readline_can_resp", 1),
    ("io_data_write_valid", 1),
    ("io_data_write_bits_wmask", 32),
    *[(f"io_data_write_bits_data_{i}", 16) for i in range(32)],
    ("io_meta_write_valid", 1),
    ("io_meta_write_bits_idx", 8),
    ("io_meta_write_bits_way_en", 4),
    ("io_meta_write_bits_meta_coh_state", 2),
    ("io_tag_write_valid", 1),
    ("io_tag_write_bits_idx", 8),
    ("io_tag_write_bits_way_en", 4),
    ("io_tag_write_bits_tag", 36),
    ("io_error_flag_write_valid", 1),
    ("io_error_flag_write_bits_idx", 8),
    ("io_error_flag_write_bits_way_en", 4),
    ("io_error_flag_write_bits_error_tl_denied", 1),
    ("io_error_flag_write_bits_error_tl_corrupt", 1),
    ("io_prefetch_flag_write_valid", 1),
    ("io_prefetch_flag_write_bits_idx", 8),
    ("io_prefetch_flag_write_bits_way_en", 4),
    ("io_prefetch_flag_write_bits_source", 3),
    ("io_access_flag_write_valid", 1),
    ("io_access_flag_write_bits_idx", 8),
    ("io_access_flag_write_bits_way_en", 4),
    ("io_access_flag_write_bits_flag", 1),
    ("io_latency_flag_write_valid", 1),
    ("io_latency_flag_write_bits_idx", 8),
    ("io_latency_flag_write_bits_way_en", 4),
    ("io_latency_flag_write_bits_latency", 16),
    ("io_replace_access_valid", 1),
    ("io_replace_access_bits_set", 8),
    ("io_replace_access_bits_way", 2),
    ("io_replace_way_set_bits", 8),
    ("io_evict_set", 8),
    ("io_replace_req_bits_addr", 48),
    ("io_replace_req_bits_vaddr", 50),
    ("io_store_block_req_valid", 1),
    ("io_store_block_req_bits_addr", 48),
    ("io_sms_agt_evict_req_valid", 1),
    ("io_sms_agt_evict_req_bits_vaddr", 50),
    ("io_wbq_conflict_check_valid", 1),
    ("io_wbq_conflict_check_bits", 48),
    ("io_misstrack_install_valid", 1),
    ("io_misstrack_install_bits_vaddr", 50),
    ("io_misstrack_install_bits_way", 4),
    ("io_tag_write_intend", 1),
]

Outputs = dict((name, width) for name, width in _OUTPUT_FIELDS)


def build_inputs(dut):
    return Bundle.bind(dut, _schema(_INPUT_FIELDS), path="mainpipe.inputs")


def build_outputs(dut):
    return Bundle.bind(dut, _schema(_OUTPUT_FIELDS), path="mainpipe.outputs")


def default_inputs():
    values = {name: 0 for name, _ in _INPUT_FIELDS}
    values["io_tag_read_ready"] = 1
    values["io_data_readline_ready"] = 1
    values["io_miss_req_ready"] = 1
    values["io_wb_ready"] = 1
    values["io_tag_evict_ready"] = 1
    values["io_data_evict_ready"] = 1
    return values


def flat_snapshot(bundle_value):
    """Convert a sampled BundleValue into a plain immutable dict of ints."""
    result = {}
    for name, width in _OUTPUT_FIELDS:
        value = bundle_value[name]
        result[name] = value.as_int()
    return result
