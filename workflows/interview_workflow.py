"""
AI Interviewer Stateful Workflow (PRD Section 13.2).

Evaluates a candidate's answer, decides whether an adaptive follow-up question
should be queued or whether the interview proceeds to the next planned question
or final report compilation.
"""

from typing import Any

from backend.agents.evaluator_agent import evaluate_answer
from backend.agents.interviewer_agent import decide_followup
from workflows.graph_engine import END, StateGraph


def _node_evaluate_answer(state: dict[str, Any]) -> dict[str, Any]:
    feedback = evaluate_answer(
        target_role=state["target_role"],
        difficulty=state.get("difficulty", "medium"),
        question_text=state["question_text"],
        topic=state["topic"],
        answer_text=state["answer_text"],
        actor_type=state.get("actor_type", "user"),
        actor_id=state.get("actor_id", "system"),
    )
    return {"feedback": feedback.model_dump()}


def _route_after_evaluation(state: dict[str, Any]) -> str:
    if state.get("allow_followup", True) and not state.get("is_followup", False):
        avg = state["feedback"]["average_score"]
        if avg < 3.6 and state.get("remaining_planned", 0) > 0:
            return "followup"
    return "done"


def _node_followup(state: dict[str, Any]) -> dict[str, Any]:
    fu = decide_followup(
        target_role=state["target_role"],
        original_question=state["question_text"],
        candidate_answer=state["answer_text"],
        avg_score=state["feedback"]["average_score"],
        suggested_topic=state["feedback"]["suggested_followup_topic"],
        actor_type=state.get("actor_type", "user"),
        actor_id=state.get("actor_id", "system"),
    )
    return {"followup": fu.model_dump()}


def build_interview_turn_workflow():
    graph = StateGraph()
    graph.add_node("evaluate_answer", _node_evaluate_answer)
    graph.add_node("followup_decision", _node_followup)

    graph.set_entry_point("evaluate_answer")
    graph.add_conditional_edges(
        "evaluate_answer",
        _route_after_evaluation,
        {"followup": "followup_decision", "done": END},
    )
    graph.add_edge("followup_decision", END)
    return graph.compile()


interview_turn_workflow = build_interview_turn_workflow()
