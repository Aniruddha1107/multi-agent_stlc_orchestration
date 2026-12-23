"""End-to-end orchestration package for Agentify.

The orchestrator connects independent agents in sequence while keeping
each agent independently callable. It uses LangGraph for state management
and checkpointing, pausing at human approval gates.
"""