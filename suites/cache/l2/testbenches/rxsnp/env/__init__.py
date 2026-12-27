"""Reset helpers for the generated RXSNP native DUT."""

_IDLE_CHANNEL_INPUTS = (
    "io_rxsnp_valid",
    "io_rxsnp_bits_qos",
    "io_rxsnp_bits_srcID",
    "io_rxsnp_bits_txnID",
    "io_rxsnp_bits_fwdNID",
    "io_rxsnp_bits_fwdTxnID",
    "io_rxsnp_bits_opcode",
    "io_rxsnp_bits_addr",
    "io_rxsnp_bits_ns",
    "io_rxsnp_bits_doNotGoToSD",
    "io_rxsnp_bits_retToSrc",
    "io_rxsnp_bits_traceTag",
    "io_rxsnp_bits_mpam_perfMonGroup",
    "io_rxsnp_bits_mpam_partID",
    "io_rxsnp_bits_mpam_mpamNS",
    "io_task_ready",
)

_MSHR_FIELDS = (
    "valid",
    "bits_set",
    "bits_reqTag",
    "bits_willFree",
    "bits_aliasTask",
    "bits_blockRefill",
    "bits_meta_dirty",
    "bits_meta_state",
    "bits_meta_clients",
    "bits_meta_alias",
    "bits_meta_prefetch",
    "bits_meta_prefetchSrc",
    "bits_meta_accessed",
    "bits_meta_tagErr",
    "bits_meta_dataErr",
    "bits_meta_cdpPfDepth",
    "bits_metaTag",
    "bits_dirHit",
    "bits_w_grantfirst",
    "bits_s_release",
    "bits_s_cmoresp",
    "bits_s_cmometaw",
    "bits_w_releaseack",
    "bits_w_replResp",
    "bits_w_rprobeacklast",
    "bits_replaceData",
    "bits_releaseToClean",
)


def drive_idle(dut):
    """Drive every generated RXSNP transaction input to its idle value."""
    for name in _IDLE_CHANNEL_INPUTS:
        getattr(dut, name).value = 0

    for index in range(16):
        for field in _MSHR_FIELDS:
            getattr(dut, f"io_msInfo_{index}_{field}").value = 0


def reset_native_dut(dut):
    """Apply active-high reset and return with one idle post-reset cycle."""
    drive_idle(dut)
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.Step(1)
