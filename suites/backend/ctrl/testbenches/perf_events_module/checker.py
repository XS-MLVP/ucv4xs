from .transactions import Access, Readback


def check_readback(access: Access, expected: Readback, actual: Readback):
    for phase in ("before", "after"):
        wanted, observed = getattr(expected, phase), getattr(actual, phase)
        assert wanted == observed, (
            f"{phase} edge {access}: expected {wanted:#018x}, observed {observed:#018x}, "
            f"difference {wanted ^ observed:#018x}"
        )
