# file: tests/conftest.py  (offline fakes, no API key)
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from setup_paths import FOLDERS    # noqa: E402

PATHS = [str(ROOT / name) for name in FOLDERS]
sys.path[:0] = PATHS
os.environ["PYTHONPATH"] = os.pathsep.join(PATHS + [str(ROOT)])

from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel)

SEEN = []  # every prompt the fake model receives

class FakeLLM(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        SEEN.extend(str(m.content) for m in messages)
        return super()._generate(messages, *args, **kwargs)
