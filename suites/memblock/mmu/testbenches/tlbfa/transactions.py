from dataclasses import dataclass


@dataclass(frozen=True)
class FaultRefresh:
    enabled: bool
    redirect: bool

    def __post_init__(self):
        if type(self.enabled) is not bool or type(self.redirect) is not bool:
            raise TypeError("refresh controls require boolean levels")
