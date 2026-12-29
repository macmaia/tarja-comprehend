# tests/test_package.py
# The package imports and has a version. Small, but it catches a broken build early.
import tarja_comprehend


def test_version_is_declared():
    assert tarja_comprehend.__version__ == "0.1.0"
