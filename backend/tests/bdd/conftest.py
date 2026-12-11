import pytest
from mundo import Mundo


def pytest_configure(config):
    # Tags do Gherkin viram marcadores do pytest.
    for tag in (
        "mvp",
        *(f"D{n}" for n in range(1, 10)),
        *(f"R{n}" for n in range(1, 21)),
    ):
        config.addinivalue_line("markers", f"{tag}: tag do Gherkin")


@pytest.fixture
def mundo(api, db):
    return Mundo(api, db)


@pytest.fixture
def ctx():
    """Estado passado entre os steps de um cenário."""
    return {}
