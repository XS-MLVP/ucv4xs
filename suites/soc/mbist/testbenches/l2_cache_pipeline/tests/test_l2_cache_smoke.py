"""Check a real local read through the public agent and fixed expectations."""
from .test_api_single_request import test_sample_single_request_native as check_single_read


async def test_smoke(env, reference_model):
    await check_single_read(env, reference_model)
