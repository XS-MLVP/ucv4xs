def check_rejected_fault(hit: int, touch: int, multi_hit: int) -> None:
    assert not hit, "a prefetched page fault must not satisfy a demand lookup"
    assert not touch, "a rejected lookup must not update replacement state"
    assert not multi_hit, "a single fault entry is not a multi-hit"
