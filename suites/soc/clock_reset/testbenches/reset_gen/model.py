"""Candidate timing model counting elapsed reset-free edges."""
class ResetModel:
    def __init__(self):
        self.age = None

    def predict(self, levels, edge):
        active = (levels.reset, 1 - levels.dft_lgc_rst_n)[levels.dft_mode]
        if active:
            self.age = 0
        elif self.age is None:
            raise ValueError("initialize reset first")
        elif edge:
            self.age += 1
        if levels.dft_scan_mode:
            return 1 - levels.dft_lgc_rst_n
        return int(self.age < 3)
