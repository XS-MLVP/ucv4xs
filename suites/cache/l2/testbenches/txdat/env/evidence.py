"""Read-only transaction evidence independent of checker ownership and methods."""

from types import MappingProxyType


class TxdatEvidence:
    __slots__ = ("_checker",)

    def __init__(self, checker):
        self._checker = checker

    @property
    def edges(self):
        return tuple(self._checker.edges)

    @property
    def observations(self):
        return MappingProxyType(self._checker.observations)

    @property
    def terminals(self):
        return MappingProxyType(self._checker.terminals)

    @property
    def comparisons(self):
        return tuple(self._checker.comparisons)

    @property
    def links(self):
        return tuple(self._checker.links)

    @property
    def outstanding(self):
        return tuple(self._checker.outstanding)

    @property
    def history(self):
        return self._checker.history

    @property
    def epoch(self):
        return self._checker.epoch
