"""Typed LLM boundaries: every structured call returns a Pydantic model (CLAUDE.md rule 3).

The schema is sent as an instruction and the reply is validated with Pydantic — no ad-hoc
JSON parsing anywhere else. A reply that fails validation gets exactly **one** repair call
with the error fed back; a second failure raises ``StructuredParseError``.

The schema instruction is ours, so it goes in a system message. Retrieved text supplied
through ``inputs`` is untrusted data and must stay in the prompt's human messages.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ValidationError

from papertrail.domain.failures import StructuredParseError
from papertrail.domain.tasks import Task
from papertrail.llm.client import LLMRuntime
from papertrail.llm.router import get_model

SCHEMA_INSTRUCTION = (
    "Respond with only a JSON object that validates against this JSON Schema. "
    "No prose, no code fences.\nJSON Schema:\n{schema}"
)
REPAIR_INSTRUCTION = (
    "Your previous reply did not validate against the JSON Schema:\n{error}\n"
    "Reply with only the corrected JSON object."
)
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def _parse[T: BaseModel](text: str, schema: type[T]) -> T:
    stripped = text.strip()
    if fenced := _FENCE.match(stripped):
        stripped = fenced.group(1)
    return schema.model_validate_json(stripped)


async def call_structured[T: BaseModel](
    task: Task,
    prompt: ChatPromptTemplate,
    inputs: Mapping[str, Any],
    schema: type[T],
    *,
    prompt_version: str,
    runtime: LLMRuntime | None = None,
) -> T:
    model = get_model(task, runtime)
    instruction = SCHEMA_INSTRUCTION.format(schema=json.dumps(schema.model_json_schema()))
    messages = [SystemMessage(instruction), *prompt.format_messages(**inputs)]

    first = await model.ainvoke(messages, config={"metadata": {"prompt_version": prompt_version}})
    try:
        return _parse(first.text, schema)
    except ValidationError as err:
        repair = [
            *messages,
            AIMessage(first.text),
            HumanMessage(REPAIR_INSTRUCTION.format(error=err)),
        ]
    second = await model.ainvoke(
        repair, config={"metadata": {"prompt_version": f"{prompt_version}+repair"}}
    )
    try:
        return _parse(second.text, schema)
    except ValidationError as err:
        raise StructuredParseError(
            f"{task.value}: reply failed {schema.__name__} validation after one repair: {err}"
        ) from err
