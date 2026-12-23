"""What the nodes need besides the state."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from papertrail.config import Settings
from papertrail.domain.topics import TopicDef
from papertrail.llm.client import LLMRuntime
from papertrail.retrieval.hybrid import HybridGraphRetriever


@dataclass(frozen=True)
class AgentDeps:
    runtime: LLMRuntime
    retriever: HybridGraphRetriever
    topics: Mapping[str, TopicDef]

    @property
    def settings(self) -> Settings:
        return self.runtime.settings
