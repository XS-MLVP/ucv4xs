"""Port bindings for the ProbeQueue verification environment.

The bundle layer maps transaction-friendly names onto the actual native DUT
ports.  Widths are intentionally read from the bound signals instead of being
assumed here; independent port tests compare them with the specification.
"""

from toffee import Bundle


INPUT_PORTS = {
    "reset": "reset",
    "probe_valid": "io_mem_probe_valid",
    "probe_param": "io_mem_probe_bits_param",
    "probe_address": "io_mem_probe_bits_address",
    "probe_data": "io_mem_probe_bits_data",
    "tag_evict_valid": "io_tag_evict_valid",
    "tag_evict_addr": "io_tag_evict_bits_addr",
    "tag_evict_vaddr": "io_tag_evict_bits_vaddr",
    "tag_evict_way_en": "io_tag_evict_bits_way_en",
    "tag_evict_clean_only": "io_tag_evict_bits_clean_only",
    "tag_evict_probe": "io_tag_evict_bits_probe",
    "tag_evict_probe_id": "io_tag_evict_bits_probe_id",
    "data_evict_valid": "io_data_evict_valid",
    "data_evict_addr": "io_data_evict_bits_addr",
    "data_evict_vaddr": "io_data_evict_bits_vaddr",
    "data_evict_way_en": "io_data_evict_bits_way_en",
    "data_evict_clean_only": "io_data_evict_bits_clean_only",
    "data_evict_probe": "io_data_evict_bits_probe",
    "data_evict_probe_id": "io_data_evict_bits_probe_id",
    "pipe_req_ready": "io_pipe_req_ready",
    "pipe_resp_valid": "io_pipe_resp_valid",
    "pipe_resp_id": "io_pipe_resp_bits_id",
    "pipe_resp_replay": "io_pipe_resp_bits_replay",
    "lrsc_locked_block_valid": "io_lrsc_locked_block_valid",
    "lrsc_locked_block_bits": "io_lrsc_locked_block_bits",
    "update_resv_set": "io_update_resv_set",
    "evict_done_valid": "io_evict_done_valid",
    "evict_done_bits": "io_evict_done_bits",
}


OUTPUT_PORTS = {
    "probe_ready": "io_mem_probe_ready",
    "tag_evict_ready": "io_tag_evict_ready",
    "data_evict_ready": "io_data_evict_ready",
    "pipe_req_valid": "io_pipe_req_valid",
    "pipe_req_local_evict": "io_pipe_req_bits_local_evict",
    "pipe_req_local_evict_tag": "io_pipe_req_bits_local_evict_tag",
    "pipe_req_local_evict_clean_only": "io_pipe_req_bits_local_evict_clean_only",
    "pipe_req_local_evict_way_en": "io_pipe_req_bits_local_evict_way_en",
    "pipe_req_probe_param": "io_pipe_req_bits_probe_param",
    "pipe_req_probe_need_data": "io_pipe_req_bits_probe_need_data",
    "pipe_req_cmd": "io_pipe_req_bits_cmd",
    "pipe_req_vaddr": "io_pipe_req_bits_vaddr",
    "pipe_req_addr": "io_pipe_req_bits_addr",
    "pipe_req_id": "io_pipe_req_bits_id",
    "perf_0_value": "io_perf_0_value",
    "perf_1_value": "io_perf_1_value",
    "perf_2_value": "io_perf_2_value",
    "perf_3_value": "io_perf_3_value",
    "perf_4_value": "io_perf_4_value",
}


class ProbeQueueBundle:
    """Bind all ProbeQueue inputs and outputs exactly once."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle.bind(dut, INPUT_PORTS, path="probe_queue.inputs")
        self.outputs = Bundle.bind(dut, OUTPUT_PORTS, path="probe_queue.outputs")

    def sample_outputs(self):
        """Capture one immutable snapshot of every output channel."""
        return self.outputs.sample()

    def input_widths(self):
        """Return the currently bound input widths without assuming spec values."""
        return {name: self.inputs[name].width for name in INPUT_PORTS}

    def output_widths(self):
        """Return the currently bound output widths without assuming spec values."""
        return {name: self.outputs[name].width for name in OUTPUT_PORTS}
