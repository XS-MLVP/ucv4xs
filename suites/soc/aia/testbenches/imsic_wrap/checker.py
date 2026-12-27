def machine_topei(enabled, pending):
    eligible = [i for i in range(1, 64) if (enabled & pending) & (1 << i)]
    identity = min(eligible, default=0)
    return (identity << 16) | identity


def check_readback(selector, expected, observed):
    assert observed == expected, f"selector {selector:#x}: {observed:#x} != {expected:#x}"
