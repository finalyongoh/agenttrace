"""State annotations for retired nodes, separate from the active graph channels."""

from agenttrace.agents.analysis.state import AnalysisState


class LegacyAnalysisState(AnalysisState, total=False):
    analysis_plan: dict
    evidence_tasks: list[dict]
    content_index_result: dict
    content_chunks: list[dict]
    chunk_index: dict
    content_index_request: dict
    embedding_candidates: list[dict]
    chunk_embedding_result: dict
    chunk_embedding_rows: list[dict]
    claims: list[dict]
    task_part_results: list[dict]
    selected_chunks: list[dict]
    search_attempt: dict
    task_results: list[dict]
    task_traces: list[dict]
    current_task_id: str | None
    next_task_id: str | None
    harness_relevance: dict
    harness_capabilities: dict
    negative_evidence: list[dict]
    followup_questions: list[str]
    task_parts: list[dict]
    pending_task_result: dict
    pending_evidence_signals: list[dict]
    snapshot: dict
    tech_stack_summary: dict | None
