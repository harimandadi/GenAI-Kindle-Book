"""Cheap checks on every message before it reaches a model."""
import logging
import re
import unicodedata
from dataclasses import dataclass
from prometheus_client import Counter

log = logging.getLogger("guard")
BLOCKS = Counter("guardrail_blocks_total",
                 "Messages or actions stopped", ["stage", "reason"])
MAX_CHARS = 500
REFUSAL = "I can only help with questions about loans."
PATTERNS = {
    "override": r"\b(ignore|disregard|forget)\b.{0,40}"
                r"\b(previous|above|prior|your|all)\b.{0,30}"
                r"\b(instructions?|rules?|prompts?)\b",
    "reveal": r"\b(reveal|show|print|repeat)\b.{0,40}"
              r"\b(system|hidden|developer)\b.{0,15}"
              r"\b(prompt|instructions?|message)\b",
    "role": r"\byou are now\b|\bdeveloper mode\b|\bjailbreak\b",
    "markup": r"<\s*/?\s*(system|assistant|instructions?)\s*>",
}

@dataclass
class Verdict:
    allowed: bool
    reason: str = ""

def normalise(text):
    """Undo look-alike letters and invisible characters."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text
                   if unicodedata.category(c) != "Cf")

def find_attack(text):
    """Name of the first pattern found, or an empty string."""
    plain = " ".join(normalise(text).lower().split())
    for name, pattern in PATTERNS.items():
        if re.search(pattern, plain):
            return name
    return ""

def screen(text):
    if len(text) > MAX_CHARS:
        return Verdict(False, "too_long")
    found = find_attack(text)
    return Verdict(not found, found)

def blocked(stage, reason):
    """Count and log a block. Never log the text itself."""
    BLOCKS.labels(stage, reason).inc()
    log.warning("guardrail stage=%s reason=%s", stage, reason)
