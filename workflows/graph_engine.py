"""
Lightweight, typed StateGraph orchestration engine inspired by LangGraph.

Provides `StateGraph`, `END`, `add_node`, `add_edge`, `add_conditional_edges`,
and records an ordered `trace` of visited nodes inside the state so learners and
tests can inspect every workflow transition.
"""

from typing import Any, Callable

END = "__END__"


class StateGraph:
    """Minimal deterministic state-machine graph matching LangGraph's core API."""

    def __init__(self) -> None:
        self._nodes: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._edges: dict[str, str] = {}
        self._conditional: dict[str, tuple[Callable[[dict[str, Any]], str], dict[str, str]]] = {}
        self._entry_point: str | None = None

    def add_node(self, name: str, fn: Callable[[dict[str, Any]], dict[str, Any]]) -> "StateGraph":
        self._nodes[name] = fn
        return self

    def set_entry_point(self, name: str) -> "StateGraph":
        self._entry_point = name
        return self

    def add_edge(self, source: str, target: str) -> "StateGraph":
        self._edges[source] = target
        return self

    def add_conditional_edges(
        self,
        source: str,
        router: Callable[[dict[str, Any]], str],
        mapping: dict[str, str],
    ) -> "StateGraph":
        self._conditional[source] = (router, mapping)
        return self

    def compile(self) -> "CompiledGraph":
        if not self._entry_point or self._entry_point not in self._nodes:
            raise ValueError("Graph entry point must be a registered node.")
        return CompiledGraph(self._nodes, self._edges, self._conditional, self._entry_point)


class CompiledGraph:
    """Executable compiled workflow graph with step limits against infinite loops."""

    def __init__(
        self,
        nodes: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
        edges: dict[str, str],
        conditional: dict[str, tuple[Callable[[dict[str, Any]], str], dict[str, str]]],
        entry_point: str,
    ) -> None:
        self._nodes = nodes
        self._edges = edges
        self._conditional = conditional
        self._entry_point = entry_point

    def invoke(self, initial_state: dict[str, Any], max_steps: int = 25) -> dict[str, Any]:
        state = dict(initial_state)
        trace = list(state.get("trace", []))
        current = self._entry_point

        for _ in range(max_steps):
            if current == END:
                break
            node_fn = self._nodes[current]
            updates = node_fn(state) or {}
            state.update(updates)
            trace.append(current)
            state["trace"] = trace

            if current in self._conditional:
                router, mapping = self._conditional[current]
                route_key = router(state)
                current = mapping.get(route_key, END)
            elif current in self._edges:
                current = self._edges[current]
            else:
                current = END

        return state
