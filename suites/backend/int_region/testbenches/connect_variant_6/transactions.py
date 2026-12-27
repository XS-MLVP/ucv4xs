from dataclasses import dataclass


@dataclass(frozen=True)
class Cycle:
    payload: tuple = ()
    fire: int = 0
    flush: int = 0
    reset: int = 0
    noise: tuple = ()

    def __post_init__(self):
        for bit in (self.fire, self.flush, self.reset):
            if not isinstance(bit, int) or bit not in (0, 1):
                raise ValueError("controls must be binary")
        if self.payload and self.noise:
            raise ValueError("noise only allowed during idle")
        for data in (self.payload, self.noise):
            if not isinstance(data, tuple) or len(data) not in (0, 13):
                raise ValueError("expected a complete immutable payload")
            if any(type(x) is not int or x < 0 for x in data):
                raise ValueError("unsigned integers required")


def transfer(payload, *, replace=False):
    """Offer one item for an empty slot or simultaneous retirement."""
    if not payload:
        raise ValueError("missing payload")
    return Cycle(payload, fire=replace)


def drain():
    """Consume one outstanding item then observe two silent cycles."""
    return (Cycle(fire=1), Cycle(), Cycle())
