"""Bundle port mapping, width/direction and ownership self-checks."""

import pytest

from env import (
    CHANNEL_SPECS,
    ChannelSpec,
    PortClaimError,
    PortField,
    PortOwnership,
    BundleDirectionError,
    BundleFieldError,
    BundleWidthError,
    UndeclaredPortError,
    bind_dut_channels,
    declared_fields,
    exported_pins,
    validate_exported_port_set,
)


@pytest.mark.selftest
def test_bundle_binding_covers_all_real_exported_ports(native_dut):
    """Every exported pin is mapped exactly once with matching width/direction."""
    channels = bind_dut_channels(native_dut)
    assert set(channels.channels) == set(CHANNEL_SPECS)

    actual = exported_pins(native_dut)
    assert len(actual) == 158
    declared = declared_fields()
    assert set(declared) == set(actual)
    assert len(declared) == 158

    all_port_names = [
        port
        for channel in channels.channels.values()
        for port in channel.port_names
    ]
    assert len(all_port_names) == 158
    assert len(set(all_port_names)) == 158

    assert channels.s1_meta.direction == "in"
    assert channels.s2_response.direction == "in"
    assert channels.clock.direction == "in"
    assert channels.reset.direction == "in"
    assert channels.s3_output.direction == "out"
    assert channels.s1_meta.leaves["bits.bank_offset"] is native_dut.io_s1Meta_bits_bankOffset
    assert (
        channels.s2_response.leaves["forward.sq.mask[15]"]
        is native_dut.io_s2SqForwardResp_bits_forwardMask_15
    )
    assert (
        channels.s2_response.leaves["forward.mshr.data[0]"]
        is native_dut.io_s2MSHRForwardResp_bits_forwardData_0
    )
    assert channels.s3_output.leaves["shift_data"] is native_dut.io_s3ShiftData
    assert channels.s3_output.leaves["shift_and_ext_data"] is native_dut.io_s3ShiftAndExtData

    # Real widths are checked against the declaration (1-bit pins report W()==0).
    assert channels.s1_meta.leaves["bits.bank_offset"].W() == 4
    assert channels.s1_meta.leaves["bits.fu_op_type"].W() == 12
    assert channels.s2_response.leaves["raw_data.dcache"].W() == 128
    assert channels.s3_output.leaves["shift_data"].W() == 128
    assert channels.s1_meta.leaves["valid"].W() == 0


@pytest.mark.selftest
def test_bundle_drive_is_strict_and_direction_checked(native_dut):
    """Driving requires exact full shape; no missing field is silently zeroed."""
    channels = bind_dut_channels(native_dut)
    valid_s1 = {
        "valid": 1,
        "bits": {
            "bank_offset": 0xA,
            "fu_op_type": 0x06,
            "fp_wen": 1,
            "is_nc_replay": 0,
            "is_mmio_replay": 1,
            "is_unalign_head": 0,
        },
    }
    channels.s1_meta.drive(valid_s1)
    snapshot = channels.s1_meta.sample()
    assert snapshot["valid"].as_int() == 1
    assert snapshot["bits"]["bank_offset"].as_int() == 0xA
    assert snapshot["bits"]["fu_op_type"].as_int() == 0x06
    assert snapshot["bits"]["fp_wen"].as_int() == 1
    assert snapshot["bits"]["is_mmio_replay"].as_int() == 1
    assert snapshot["bits"]["is_unalign_head"].as_int() == 0

    missing_field = {"valid": 1, "bits": {"bank_offset": 0}}
    with pytest.raises(BundleFieldError):
        channels.s1_meta.drive(missing_field)

    extra_field = dict(valid_s1)
    extra_field["unexpected"] = 1
    with pytest.raises(BundleFieldError):
        channels.s1_meta.drive(extra_field)

    with pytest.raises(BundleDirectionError):
        channels.s3_output.drive({"shift_data": 0, "shift_and_ext_data": 0})

    # The output channel can still be sampled passively.
    out_snapshot = channels.s3_output.sample()
    assert set(out_snapshot.keys()) == {"shift_data", "shift_and_ext_data"}


@pytest.mark.selftest
def test_port_ownership_rejects_duplicate_and_wrong_role_claims(native_dut):
    """Claims are exclusive and role-checked; release allows re-claim."""
    channels = bind_dut_channels(native_dut)
    ownership = PortOwnership()
    claims = channels.claim_driver(ownership, "s1-and-s2-driver", "s1_meta", "s2_response")
    assert len(claims) == 2
    channels.claim_driver(ownership, "reset-driver", "reset")
    channels.claim_clock(ownership, "clock-backend")
    monitor_claim = channels.claim_monitor(ownership, "output-monitor")
    assert monitor_claim[0].channel == "s3_output"
    assert len(ownership.claims) == 1 + 7 + 147 + 2 + 1  # reset + s1 + s2 + out + clock
    assert ownership.owner_of("io_s1Meta_valid").owner == "s1-and-s2-driver"
    assert ownership.owner_of("io_s3ShiftData").role == "monitor"
    assert ownership.owner_of("clock").role == "clock"

    # Second driver claiming an already claimed channel must fail.
    with pytest.raises(PortClaimError):
        ownership.claim(channels.s1_meta, "second-driver", role="driver")
    # Same owner cannot double-claim either.
    with pytest.raises(PortClaimError):
        ownership.claim(channels.s1_meta, "s1-and-s2-driver", role="driver")
    # Role/direction mismatch must fail before claiming.
    with pytest.raises(BundleDirectionError):
        ownership.claim(channels.s1_meta, "bad-monitor", role="monitor")
    with pytest.raises(BundleDirectionError):
        ownership.claim(channels.s3_output, "bad-driver", role="driver")
    with pytest.raises(BundleDirectionError):
        ownership.claim(channels.s1_meta, "bad-clock", role="clock")

    ownership.release(channels.s1_meta, "s1-and-s2-driver")
    assert ownership.owner_of("io_s1Meta_valid") is None
    ownership.claim(channels.s1_meta, "replacement-driver", role="driver")
    assert ownership.owner_of("io_s1Meta_valid").owner == "replacement-driver"


@pytest.mark.selftest
def test_port_set_validation_rejects_missing_extra_width_and_direction(native_dut):
    """Declaration drift is rejected explicitly; nothing is silently filled."""
    # Missing declaration for one real exported port.
    trimmed = dict(CHANNEL_SPECS)
    s1 = trimmed["s1_meta"]
    trimmed["s1_meta"] = ChannelSpec(
        name=s1.name,
        direction=s1.direction,
        fields={"valid": s1.fields["valid"]},
    )
    with pytest.raises(UndeclaredPortError) as undeclared:
        validate_exported_port_set(native_dut, trimmed)
    assert "io_s1Meta_bits_bankOffset" in str(undeclared.value)

    # Declared port that the wrapper does not export.
    bogus = dict(CHANNEL_SPECS)
    bogus["s3_output"] = ChannelSpec(
        name="s3_output",
        direction="out",
        fields={
            "shift_data": PortField("io_s3ShiftData", 128, "out"),
            "shift_and_ext_data": PortField("io_s3ShiftAndExtData", 128, "out"),
            "bogus": PortField("io_not_exported", 1, "out"),
        },
    )
    with pytest.raises(BundleFieldError) as missing:
        validate_exported_port_set(native_dut, bogus)
    assert "io_not_exported" in str(missing.value)

    # Width mismatch.
    wrong_width = dict(CHANNEL_SPECS)
    wrong_width["s1_meta"] = ChannelSpec(
        name="s1_meta",
        direction="in",
        fields={
            "valid": PortField("io_s1Meta_valid", 1, "in"),
            "bits": {
                **S1_BITS,
                "bank_offset": PortField("io_s1Meta_bits_bankOffset", 5, "in"),
            },
        },
    )
    with pytest.raises(BundleWidthError) as width_error:
        validate_exported_port_set(native_dut, wrong_width)
    assert "io_s1Meta_bits_bankOffset" in str(width_error.value)

    # Direction mismatch (mark an output as input).
    wrong_dir = dict(CHANNEL_SPECS)
    wrong_dir["s3_output"] = ChannelSpec(
        name="s3_output",
        direction="out",
        fields={
            "shift_data": PortField("io_s3ShiftData", 128, "in"),
            "shift_and_ext_data": PortField("io_s3ShiftAndExtData", 128, "out"),
        },
    )
    with pytest.raises(BundleDirectionError) as dir_error:
        validate_exported_port_set(native_dut, wrong_dir)
    assert "io_s3ShiftData" in str(dir_error.value)

    # Duplicate declaration across channels.
    duplicate = dict(CHANNEL_SPECS)
    duplicate["reset"] = ChannelSpec(
        name="reset",
        direction="in",
        fields={
            "reset": PortField("reset", 1, "in"),
            "dup": PortField("io_s1Meta_valid", 1, "in"),
        },
    )
    with pytest.raises(BundleFieldError) as dup_error:
        declared_fields(duplicate)
    assert "io_s1Meta_valid" in str(dup_error.value)


S1_BITS = {
    "fu_op_type": PortField("io_s1Meta_bits_fuOpType", 12, "in"),
    "fp_wen": PortField("io_s1Meta_bits_fpWen", 1, "in"),
    "is_nc_replay": PortField("io_s1Meta_bits_isNCReplay", 1, "in"),
    "is_mmio_replay": PortField("io_s1Meta_bits_isMMIOReplay", 1, "in"),
    "is_unalign_head": PortField("io_s1Meta_bits_isUnalignHead", 1, "in"),
}
