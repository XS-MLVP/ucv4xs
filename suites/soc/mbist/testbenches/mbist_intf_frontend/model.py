from .transactions import Transfer


def expected_outputs(transfer: Transfer) -> dict[str, int]:
    return vars(transfer).copy()
