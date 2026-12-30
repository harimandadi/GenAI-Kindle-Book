# file: tests/conftest.py  (offline fakes, no API key)
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel)

SEEN = []  # every prompt the fake model receives

class FakeLLM(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        SEEN.extend(str(m.content) for m in messages)
        return super()._generate(messages, *args, **kwargs)
