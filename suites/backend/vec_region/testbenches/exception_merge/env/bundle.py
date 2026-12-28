"""Port bindings for the generated VecExcpDataMergeModule wrapper."""

from toffee import Bundle, Field


def _input_schema():
    schema = {
        "reset": Field("reset", width=1),
        "ex": {
            "valid": Field("i_fromExceptionGen_valid", width=1),
            "vstart": Field("i_fromExceptionGen_bits_vstart", width=7),
            "vsew": Field("i_fromExceptionGen_bits_vsew", width=3),
            "veew": Field("i_fromExceptionGen_bits_veew", width=3),
            "vlmul": Field("i_fromExceptionGen_bits_vlmul", width=3),
            "nf": Field("i_fromExceptionGen_bits_nf", width=3),
            "is_stride": Field("i_fromExceptionGen_bits_isStride", width=1),
            "is_indexed": Field("i_fromExceptionGen_bits_isIndexed", width=1),
            "is_whole": Field("i_fromExceptionGen_bits_isWhole", width=1),
            "is_vlm": Field("i_fromExceptionGen_bits_isVlm", width=1),
        },
        "rab": {},
        "rat": {},
        "rdata": {},
    }
    for idx in range(8):
        schema["rab"][f"m{idx}"] = {
            "valid": Field(f"i_fromRab_logicPhyRegMap_{idx}_valid", width=1),
            "lreg": Field(f"i_fromRab_logicPhyRegMap_{idx}_bits_lreg", width=6),
            "preg": Field(f"i_fromRab_logicPhyRegMap_{idx}_bits_preg", width=7),
        }
        schema["rat"][f"m{idx}"] = {
            "valid": Field(f"i_fromRat_vecOldVdPdest_{idx}_valid", width=1),
            "bits": Field(f"i_fromRat_vecOldVdPdest_{idx}_bits", width=7),
        }
        rdata_item = {
            "bits": Field(f"i_fromVprf_rdata_{idx}_bits", width=128),
        }
        if idx < 4:
            rdata_item["valid"] = Field(f"i_fromVprf_rdata_{idx}_valid", width=1)
        schema["rdata"][f"p{idx}"] = rdata_item
    return schema


def _output_schema():
    schema = {"r": {}, "w": {}, "busy": Field("o_status_busy", width=1)}
    for idx in range(8):
        item = {
            "valid": Field(f"o_toVPRF_r_{idx}_valid", width=1),
            "addr": Field(f"o_toVPRF_r_{idx}_bits_addr", width=7),
        }
        if idx in (0, 4):
            item["is_v0"] = Field(f"o_toVPRF_r_{idx}_bits_isV0", width=1)
        schema["r"][f"p{idx}"] = item
    for idx in range(4):
        item = {
            "valid": Field(f"o_toVPRF_w_{idx}_valid", width=1),
            "addr": Field(f"o_toVPRF_w_{idx}_bits_newVdAddr", width=7),
            "data": Field(f"o_toVPRF_w_{idx}_bits_newVdData", width=128),
        }
        if idx == 0:
            item["is_v0"] = Field(f"o_toVPRF_w_{idx}_bits_isV0", width=1)
        schema["w"][f"p{idx}"] = item
    return schema


def bind_inputs(dut):
    """Bind every driven input except the backend-owned clock."""
    return Bundle.bind(dut, _input_schema(), path="inputs")


def bind_outputs(dut):
    """Bind every exported observable output without synthesizing absent fields."""
    return Bundle.bind(dut, _output_schema(), path="outputs")
