from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
import shutil


@dataclass
class VerificationResult:
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str
    success: bool


class VerificationService:
    def verify_compile(self, project_dir: Path) -> VerificationResult:
        mvn_executable = self._resolve_maven_executable()
        command = [mvn_executable, "clean", "compile"]
        completed = subprocess.run(
            command,
            cwd=project_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
        return VerificationResult(
            command=command,
            exit_code=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
            success=completed.returncode == 0,
        )

    def _resolve_maven_executable(self) -> str:
        for candidate in ["mvn.cmd", "mvn"]:
            resolved = shutil.which(candidate)
            if resolved:
                return resolved
        raise FileNotFoundError("Unable to locate Maven executable (mvn.cmd or mvn)")
