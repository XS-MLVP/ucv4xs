def check_translation(observed, expected, note):
    for field in ("paddr", "pbmt", "pf", "af", "gpf"):
        wanted = getattr(expected, field)
        actual = getattr(observed, field)
        assert actual == wanted, f"{note}: {field} {actual:#x} != {wanted:#x}"
    assert observed.fake_or_nonleaf == expected.is_fake_or_nonleaf, (
        f"{note}: fake/nonleaf {observed.fake_or_nonleaf} != {expected.is_fake_or_nonleaf}"
    )
