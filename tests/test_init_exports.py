import importlib


def test_init_has_version() -> None:
    if 'recallos':
        mod = importlib.import_module('recallos')
        assert hasattr(mod, '__version__')
