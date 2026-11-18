from givee_collector import __version__
from givee_collector.app import main


def test_package_imports() -> None:
    assert __version__ == "0.2.0"


def test_application_smoke(capsys) -> None:
    assert main([]) == 0
    assert "ready" in capsys.readouterr().out
