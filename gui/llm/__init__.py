"""LLM 适配层与 agent 循环（T15 Task 7）。零新依赖：stdlib urllib + 手写 SSE。"""

from gui.llm.loop import estimate_ctx, run_agent_turn, build_system_prompt  # noqa: F401
