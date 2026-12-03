"""No model name is hardcoded in src/ (CLAUDE.md rule 9): model IDs come from env via config.

Would not catch a name assembled by string concatenation; it catches the realistic mistake of
pasting a model ID into code.
"""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
MODEL_NAME = re.compile(r"gpt-oss|qwen|llama|gemini-|mixtral", re.IGNORECASE)


def test_no_model_name_literals_in_src() -> None:
    hits = [
        f"{path.relative_to(SRC)}:{lineno}: {line.strip()}"
        for path in sorted(SRC.rglob("*.py"))
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if MODEL_NAME.search(line)
    ]
    assert hits == [], "model names belong in .env, not code:\n" + "\n".join(hits)


def test_the_pattern_itself_catches_a_planted_name() -> None:
    # Guards against the test going vacuously green if the regex breaks.
    assert MODEL_NAME.search('model = "openai/gpt-oss-120b"')
    assert MODEL_NAME.search("QWEN/qwen3.8-27b")
