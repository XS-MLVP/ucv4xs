from dataclasses import dataclass


@dataclass(frozen=True)
class ResetLevels:
    system: bool = False
    logic: bool = False
    use_logic: bool = False
    scan: bool = False

    def __post_init__(self):
        if any(type(value) is not bool for value in vars(self).values()):
            raise TypeError("reset controls require boolean levels")


@dataclass(frozen=True)
class ResetObservation:
    before_edge: int
    after_edge: int
