from toffee import Bundle, Field


CH0_BITS = {
    "source": 4,
    "pf_source": 3,
    "cmd": 5,
    "addr": 48,
    "vaddr": 50,
    "vaddrAlias": 2,
    "vaddrSet": 8,
    "full_overwrite": 1,
    "word_idx": 3,
    "amo_data": 128,
    "amo_mask": 16,
    "amo_cmp": 128,
    "req_coh_state": 2,
    "id": 6,
    "isBtoT": 1,
    "occupy_way": 4,
    "cancel": 1,
    "store_data": 512,
    "store_mask": 64,
}

CH123_BITS = {
    "source": 4,
    "cmd": 5,
    "addr": 48,
    "vaddr": 50,
    "vaddrAlias": 2,
    "vaddrSet": 8,
    "req_coh_state": 2,
    "id": 6,
    "isBtoT": 1,
    "occupy_way": 4,
    "cancel": 1,
    "isSpecMiss": 1,
}


def channel_bits(channel):
    return CH0_BITS if channel == 0 else CH123_BITS


def build_input_schema():
    schema = {}
    for ch in range(4):
        bits = channel_bits(ch)
        schema[f"ch{ch}"] = {
            "in_valid": Field(f"io_in_{ch}_valid", width=1),
            "in_bits": {
                name: Field(f"io_in_{ch}_bits_{name}", width=width)
                for name, width in bits.items()
            },
            "queryMQ_ready": Field(f"io_queryMQ_{ch}_ready", width=1),
        }
    return schema


def build_output_schema():
    schema = {}
    for ch in range(4):
        bits = channel_bits(ch)
        schema[f"ch{ch}"] = {
            "in_ready": Field(f"io_in_{ch}_ready", width=1),
            "queryMQ_valid": Field(f"io_queryMQ_{ch}_req_valid", width=1),
            "queryMQ_bits": {
                name: Field(f"io_queryMQ_{ch}_req_bits_{name}", width=width)
                for name, width in bits.items()
            },
        }
    return schema


def bind_bundles(dut):
    inputs = Bundle.bind(dut, build_input_schema(), path="mrg.inputs")
    outputs = Bundle.bind(dut, build_output_schema(), path="mrg.outputs")
    return inputs, outputs
