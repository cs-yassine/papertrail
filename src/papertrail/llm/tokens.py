"""Cheap input-token estimate, used to admit a call before it is made.

Deliberately crude (characters ÷ chars-per-token). It only has to be good enough for the
budget and the rate limiter to say "no" ahead of time; real usage replaces it afterwards,
and ``llm/budget.py`` logs when the estimate was low.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from langchain_core.messages import BaseMessage


def estimate_input_tokens(messages: Sequence[BaseMessage], chars_per_token: float) -> int:
    chars = sum(len(m.text) for m in messages)
    return math.ceil(chars / chars_per_token)
