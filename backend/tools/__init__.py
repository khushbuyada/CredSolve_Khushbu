"""Tool registry factory."""

from __future__ import annotations

from backend.tools.knowledge_tools import register_knowledge_tools
from backend.tools.registry import ToolRegistry
from backend.tools.sandbox_tools import register_sandbox_tools
from backend.tools.workflow_tools import register_workflow_tools


def build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_sandbox_tools(registry)
    register_knowledge_tools(registry)
    register_workflow_tools(registry)
    return registry
