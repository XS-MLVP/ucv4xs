from .transactions import Observation


def check_outputs(expected: Observation, actual: Observation, phase: str):
    assert actual.ack == expected.ack, f"{phase}: ack expected {expected.ack}, got {actual.ack}"
    if expected.data is not None:
        assert actual.data == expected.data, f"{phase}: data expected {expected.data:#x}, got {actual.data:#x}"
    for index, (wanted, observed) in enumerate(zip(expected.children, actual.children, strict=True)):
        assert wanted == observed, f"{phase}: child {index} expected {wanted}, got {observed}"
