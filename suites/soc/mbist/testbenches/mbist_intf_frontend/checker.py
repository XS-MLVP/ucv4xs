"""One immediate observation per offered vector."""
from .transactions import WIDTHS


class Checker:
    def __init__(self, check):
        self.check = check
        self.completed = 0

    def compare(self, uid, expected, actual):
        assert uid == self.completed, (uid, self.completed)
        assert actual.keys() == expected.keys() == WIDTHS.keys()
        self.check("M-ARRAY-CMD", expected=expected["array"], actual=actual["array"])
        self.check("M-ALL-CMD", expected=expected["all"], actual=actual["all"])
        self.check("M-REQ-CMD", expected=expected["req"], actual=actual["req"])
        self.check("M-WRITEEN-CMD", expected=expected["writeen"], actual=actual["writeen"])
        self.check("M-READEN-CMD", expected=expected["readen"], actual=actual["readen"])
        self.check("M-BE-DATA", expected=expected["be"], actual=actual["be"])
        self.check("M-ADDR-DATA", expected=expected["addr"], actual=actual["addr"])
        self.check("M-ADDR_RD-DATA", expected=expected["addr_rd"], actual=actual["addr_rd"])
        self.check("M-INDATA-DATA", expected=expected["indata"], actual=actual["indata"])
        self.check("M-ACK-RETURN", expected=expected["ack"], actual=actual["ack"])
        self.check("M-OUTDATA-RETURN", expected=expected["outdata"], actual=actual["outdata"])
        self.completed += 1
