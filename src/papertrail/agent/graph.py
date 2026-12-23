"""The state machine. Control flow is the edges below; the bounds are in ``Guard`` and rules.py.

    rewrite → retrieve → grade ⇄ expand (at most once)
    grade → synthesize | refuse;  synthesize → critique | refuse
    critique → END | revise (at most once) | degrade

The graph is built per question, because its guard holds that question's deadline and listener.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from papertrail.agent.nodes import evidence, writing
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.rules import (
    fingerprint,
    route_after_critique,
    route_after_grade,
    route_after_revise,
    route_after_synthesize,
)
from papertrail.agent.state import AgentState
from papertrail.domain.failures import DeadlineExceeded, NoProgressError, StepCapExceeded
from papertrail.llm.clock import Clock


class Step(Protocol):
    """LangGraph's node shape; it requires the parameter to be called ``state``."""

    def __call__(self, state: AgentState) -> Awaitable[Any]: ...


Node = Callable[[AgentState, AgentDeps], Awaitable[dict[str, Any]]]

NODES: dict[str, Node] = {
    "rewrite": evidence.rewrite,
    "retrieve": evidence.retrieve,
    "grade": evidence.grade,
    "expand": evidence.expand,
    "synthesize": writing.synthesize,
    "critique": writing.critique,
    "revise": writing.revise,
    "refuse": writing.refuse,
    "degrade": writing.degrade,
}


@dataclass(frozen=True)
class Guard:
    """Checked on every node entry, before the node can spend anything."""

    clock: Clock
    deadline_at: float
    max_steps: int
    on_enter: Callable[[str], None]

    async def run(self, name: str, node: Node, state: AgentState, deps: AgentDeps) -> Any:
        if state.steps >= self.max_steps:
            raise StepCapExceeded(f"{name} would be step {state.steps + 1} > {self.max_steps}")
        entry = fingerprint(name, state)
        if entry in state.entries:
            raise NoProgressError(f"{name} entered again with the same evidence and draft")
        left = self.deadline_at - self.clock.now()
        if left <= 0:
            raise DeadlineExceeded(f"no time left before {name}")
        self.on_enter(name)
        try:
            async with asyncio.timeout(left) as timer:
                update = await node(state, deps)
        except TimeoutError as exc:
            if not timer.expired():
                raise  # a timeout from inside the node, not our deadline
            raise DeadlineExceeded(f"deadline passed during {name}") from exc
        return {**update, "steps": state.steps + 1, "entries": (*state.entries, entry)}


def build_graph(
    deps: AgentDeps, guard: Guard, checkpointer: BaseCheckpointSaver[Any] | None = None
) -> CompiledStateGraph[AgentState, None, AgentState, AgentState]:
    s = deps.settings
    g = StateGraph(AgentState)

    def bind(name: str, node: Node) -> Step:
        async def step(state: AgentState) -> Any:
            return await guard.run(name, node, state, deps)

        return step

    for name, node in NODES.items():
        g.add_node(name, bind(name, node))
    g.add_edge(START, "rewrite")
    g.add_edge("rewrite", "retrieve")
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges(
        "grade",
        lambda state: route_after_grade(state, s.gate_min_relevant, s.max_expansions),
        {
            "sufficient": "synthesize",
            "hedge": "synthesize",
            "expand": "expand",
            "refuse": "refuse",
        },
    )
    g.add_edge("expand", "grade")
    g.add_conditional_edges(
        "synthesize",
        lambda state: route_after_synthesize(state, s.agent_critique),
        {"critique": "critique", "accept": END, "refuse": "refuse"},
    )
    g.add_conditional_edges(
        "critique",
        lambda state: route_after_critique(state, s.max_revisions),
        {"pass": END, "revise": "revise", "give_up": "degrade"},
    )
    g.add_conditional_edges(
        "revise", route_after_revise, {"critique": "critique", "give_up": "degrade"}
    )
    g.add_edge("refuse", END)
    g.add_edge("degrade", END)
    return g.compile(checkpointer=checkpointer)
