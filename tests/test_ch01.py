# file: tests/test_ch01.py
import runpy
from types import SimpleNamespace as NS
import httpx
import openai
from conftest import ROOT

SCRIPT = str(ROOT / "part1_foundations" / "ch01_openai_ollama_starter.py")

def run(monkeypatch, create):
    client = NS(chat=NS(completions=NS(create=create)))
    monkeypatch.setattr(openai, "OpenAI", lambda **kw: client)
    runpy.run_path(SCRIPT)

def test_streams_answer(monkeypatch, capsys):
    chunk = NS(choices=[NS(delta=NS(content="EMI is fixed."))])
    run(monkeypatch, lambda **kw: iter([chunk]))
    assert "EMI is fixed." in capsys.readouterr().out

def test_connection_failure_is_reported(monkeypatch, capsys):
    def down(**kw):
        raise openai.APIConnectionError(
            request=httpx.Request("POST", "http://test"))
    run(monkeypatch, down)
    assert "[ERROR] APP-2026-001" in capsys.readouterr().out
