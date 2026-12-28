"""Width-checked signal bindings for the Region top-level VSet path."""

from toffee import Bundle, Field


CONTROL_SCHEMA = {
    "reset": Field("reset", 1),
}

DISPATCH_SCHEMA = {
    "valid": Field("io_fromDispatch_3_0_valid", 1),
    "fu_type": Field("io_fromDispatch_3_0_bits_fuType", 32),
    "fu_op_type": Field("io_fromDispatch_3_0_bits_fuOpType", 12),
    "rf_wen": Field("io_fromDispatch_3_0_bits_rfWen", 1),
    "vl_wen": Field("io_fromDispatch_3_0_bits_vlWen", 1),
    "sel_imm": Field("io_fromDispatch_3_0_bits_selImm", 4),
    "imm": Field("io_fromDispatch_3_0_bits_imm", 32),
    "vtype_illegal": Field("io_fromDispatch_3_0_bits_vtype_illegal", 1),
    "vtype_vma": Field("io_fromDispatch_3_0_bits_vtype_vma", 1),
    "vtype_vta": Field("io_fromDispatch_3_0_bits_vtype_vta", 1),
    "vtype_vsew": Field("io_fromDispatch_3_0_bits_vtype_vsew", 3),
    "vtype_vlmul": Field("io_fromDispatch_3_0_bits_vtype_vlmul", 3),
    "rob_idx_flag": Field("io_fromDispatch_3_0_bits_robIdx_flag", 1),
    "rob_idx_value": Field("io_fromDispatch_3_0_bits_robIdx_value", 8),
    "rob_idx_is_former": Field("io_fromDispatch_3_0_bits_robIdx_isFormer", 1),
    "channel_idx": Field("io_fromDispatch_3_0_bits_chanelIdx", 3),
    "psrc_0": Field("io_fromDispatch_3_0_bits_psrc_0", 8),
    "psrc_1": Field("io_fromDispatch_3_0_bits_psrc_1", 8),
    "psrc_vl": Field("io_fromDispatch_3_0_bits_psrcVl", 5),
    "pdest": Field("io_fromDispatch_3_0_bits_pdest", 8),
    "pdest_vl": Field("io_fromDispatch_3_0_bits_pdestVl", 5),
    "src_type_0": Field("io_fromDispatch_3_0_bits_srcType_0", 4),
    "src_type_1": Field("io_fromDispatch_3_0_bits_srcType_1", 4),
    "src_state_0": Field("io_fromDispatch_3_0_bits_srcState_0", 1),
    "src_state_1": Field("io_fromDispatch_3_0_bits_srcState_1", 1),
    "src_load_dependency_0_0": Field("io_fromDispatch_3_0_bits_srcLoadDependency_0_0", 2),
    "src_load_dependency_0_1": Field("io_fromDispatch_3_0_bits_srcLoadDependency_0_1", 2),
    "src_load_dependency_0_2": Field("io_fromDispatch_3_0_bits_srcLoadDependency_0_2", 2),
    "src_load_dependency_1_0": Field("io_fromDispatch_3_0_bits_srcLoadDependency_1_0", 2),
    "src_load_dependency_1_1": Field("io_fromDispatch_3_0_bits_srcLoadDependency_1_1", 2),
    "src_load_dependency_1_2": Field("io_fromDispatch_3_0_bits_srcLoadDependency_1_2", 2),
    "use_reg_cache_0": Field("io_fromDispatch_3_0_bits_useRegCache_0", 1),
    "use_reg_cache_1": Field("io_fromDispatch_3_0_bits_useRegCache_1", 1),
    "reg_cache_idx_0": Field("io_fromDispatch_3_0_bits_regCacheIdx_0", 6),
    "reg_cache_idx_1": Field("io_fromDispatch_3_0_bits_regCacheIdx_1", 6),
    "src_state_vl": Field("io_fromDispatch_3_0_bits_srcStateVl", 1),
}

REGISTER_SEED_SCHEMA = {
    "valid": Field("io_memIntWriteback_0_0_valid", 1),
    "pdest": Field("io_memIntWriteback_0_0_bits_pdest", 8),
    "to_int_rf_valid": Field("io_memIntWriteback_0_0_bits_toIntRf_valid", 1),
    "to_int_rf_bits": Field("io_memIntWriteback_0_0_bits_toIntRf_bits", 64),
    "to_fp_rf_valid": Field("io_memIntWriteback_0_0_bits_toFpRf_valid", 1),
    "to_fp_rf_bits": Field("io_memIntWriteback_0_0_bits_toFpRf_bits", 64),
    "is_from_load_unit": Field("io_memIntWriteback_0_0_bits_isFromLoadUnit", 1),
}

VSET_OUTPUT_SCHEMA = {
    "dispatch_ready": Field("io_fromDispatch_3_0_ready", 1),
    "vtype_valid": Field("io_vtype_valid", 1),
    "vtype_illegal": Field("io_vtype_bits_illegal", 1),
    "vtype_vma": Field("io_vtype_bits_vma", 1),
    "vtype_vta": Field("io_vtype_bits_vta", 1),
    "vtype_vsew": Field("io_vtype_bits_vsew", 3),
    "vtype_vlmul": Field("io_vtype_bits_vlmul", 3),
    "exu_valid": Field("io_exuOut_3_0_valid", 1),
    "pdest": Field("io_exuOut_3_0_bits_pdest", 8),
    "pdest_vl": Field("io_exuOut_3_0_bits_pdestVl", 5),
    "to_int_rf_valid": Field("io_exuOut_3_0_bits_toIntRf_valid", 1),
    "to_vl_rf_valid": Field("io_exuOut_3_0_bits_toVlRf_valid", 1),
    "to_vl_rf_bits": Field("io_exuOut_3_0_bits_toVlRf_bits", 64),
}


class RegionBundles:
    """Own the input/output bundles connected to one native Region instance."""

    def __init__(self, dut):
        self.control = Bundle.bind(dut, CONTROL_SCHEMA, path="region.control")
        self.dispatch_inputs = Bundle.bind(dut, DISPATCH_SCHEMA, path="region.dispatch3")
        self.register_seed_inputs = Bundle.bind(
            dut, REGISTER_SEED_SCHEMA, path="region.register_seed"
        )
        self.vset_outputs = Bundle.bind(dut, VSET_OUTPUT_SCHEMA, path="region.vset_outputs")
        self.clock = dut.clock
        for bundle in (self.control, self.dispatch_inputs, self.register_seed_inputs):
            for pin in bundle.values():
                pin.AsImmWrite()
