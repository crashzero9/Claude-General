import pytest

import gridiron_intel.app as appmod


@pytest.fixture(autouse=True)
def reset_gridiron_service():
    appmod._service = None
    yield
    appmod._service = None
