from .transactions import Snapshot, Transfer


def check_step(edge: int, transfer: Transfer, expected: Snapshot, observed: Snapshot):
    assert expected == observed, f"edge {edge}: {transfer}, expected {expected}, observed {observed}"
