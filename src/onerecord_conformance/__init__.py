import pytest

__version__ = '0.2.0'


def requirement(*requirement_ids: str):
    """Mark a test with the catalog ids of the requirements it checks."""
    if not requirement_ids:
        raise ValueError('requirement() needs at least one requirement id')
    return pytest.mark.requirement(*requirement_ids)


def shape(name: str):
    """Mark a test with the packaged SHACL shape file it validates against, for checks outside the API catalog."""
    return pytest.mark.shape(name)
