"""Base agent class for independent agents."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseAgent(ABC):
    """Abstract base class for independent specialist agents."""

    def __init__(self, name: str = "base_agent"):
        self.name = name
        self.logger = logging.getLogger(f"agentify.{name}")

    @abstractmethod
    def validate_input(self, input_data: Any):
        """Return None if input is valid, otherwise an error string."""

    @abstractmethod
    def run(self, input_data: Any) -> Dict[str, Any]:
        """Execute the agent independently and return a structured result."""
