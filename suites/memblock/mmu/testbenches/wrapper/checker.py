from .transactions import PayloadFlags


def check_flags(expected: PayloadFlags, observed: PayloadFlags, multi_hit: int, note: str) -> None:
    assert not multi_hit, f"{note}: unexpected conflict in single-match workload"
    assert observed == expected, f"{note}: expected {expected}, got {observed}"
