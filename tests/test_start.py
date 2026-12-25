"""Starting the app must never open it to the network by accident."""
import re
from pathlib import Path

import app

ROOT = Path(__file__).resolve().parents[1]


def test_a_port_setting_alone_does_not_open_the_network(monkeypatch):
    monkeypatch.setenv("PORT", "8080")
    args = app.settings([])
    assert (args.host, args.port) == ("127.0.0.1", 8080)
    monkeypatch.delenv("PORT")
    assert app.settings([]).host == "127.0.0.1"


def test_the_hosted_version_asks_for_the_network(monkeypatch):
    monkeypatch.setenv("PORT", "8080")
    command = re.search(r"^CMD (\[.*\])", (ROOT / "Dockerfile").read_text(encoding="utf-8"), re.M)[1]
    argv = re.findall(r'"([^"]+)"', command)
    assert argv[:2] == ["python", "app.py"] and app.settings(argv[2:]).host == "0.0.0.0"
