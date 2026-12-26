from suites.memblock.dcache.testbenches.dcache_ecc_detect.transactions.ucagent import EccRequest


class CombinationalDriver:
    def __init__(self, inputs):
        self.inputs = inputs

    def drive(self, request):
        if not isinstance(request, EccRequest):
            raise TypeError(f"expected EccRequest, got {type(request).__name__}")
        self.inputs.drive({"encoded": request.encoded, "valid": request.valid})
