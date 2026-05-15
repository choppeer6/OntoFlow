from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from pathlib import Path
from typing import Any


@dataclass
class ErrorDetail:
    code: str
    stage: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class CommandResult:
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    errors: list[ErrorDetail] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "data": self._normalize(self.data),
            "errors": [self._normalize(error) for error in self.errors],
        }

    def _normalize(self, value: Any) -> Any:
        if isinstance(value, Path):
            return str(value.resolve())
        if is_dataclass(value):
            return {key: self._normalize(item) for key, item in asdict(value).items()}
        if isinstance(value, dict):
            return {key: self._normalize(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._normalize(item) for item in value]
        return value
