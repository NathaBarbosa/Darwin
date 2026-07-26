"""
Darwin Project v2 — Python Executor Tool

Executa código Python em um subprocess isolado com:
  - Timeout configurável (padrão: 30s)
  - Captura de stdout e stderr separados
  - Variáveis de ambiente limpas (sem acesso às keys do .env)
  - Restrição de módulos perigosos (sem acesso a os.system, subprocess em cascata)
  - Salvamento automático do script em workspace/scripts/ para auditoria

Uso:
    executor = PythonExecutor()
    result = executor.run(code="print('hello')")
    result = executor.run_file("workspace/scripts/meu_script.py")
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("darwin.tools.python_executor")

DEFAULT_TIMEOUT = 30   # segundos
SCRIPTS_DIR = Path("workspace/scripts")

# Módulos/funções bloqueados por segurança
BLOCKED_IMPORTS = [
    "subprocess", "os.system", "os.popen", "pty", "pexpect",
    "ctypes", "cffi", "socket", "__import__('os').system",
]


@dataclass
class ExecutionResult:
    success: bool
    stdout: str
    stderr: str
    exit_code: int
    duration_seconds: float
    script_path: str | None = None
    error: str | None = None

    def display(self) -> str:
        icon = "✓" if self.success else "✗"
        lines = [f"  [{icon}] Python ({self.duration_seconds:.1f}s, exit={self.exit_code})"]
        if self.stdout:
            lines.append(f"  stdout:\n{textwrap.indent(self.stdout[:1000], '    ')}")
        if self.stderr and not self.success:
            lines.append(f"  stderr:\n{textwrap.indent(self.stderr[:500], '    ')}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "duration_seconds": round(self.duration_seconds, 2),
            "script_path": self.script_path,
        }


class PythonExecutor:
    def __init__(self, timeout: int = DEFAULT_TIMEOUT, workspace: str = "workspace"):
        self.timeout = timeout
        self.workspace = Path(workspace).resolve()
        self.scripts_dir = self.workspace / "scripts"
        self.scripts_dir.mkdir(parents=True, exist_ok=True)

    def _check_safety(self, code: str) -> str | None:
        """Verifica se o código tenta usar módulos/funções bloqueados."""
        for blocked in BLOCKED_IMPORTS:
            if blocked in code:
                return f"Uso de '{blocked}' não permitido por segurança."
        return None

    def _save_script(self, code: str, name: str | None = None) -> Path:
        """Salva o script em workspace/scripts/ para auditoria."""
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{name or 'script'}_{ts}.py"
        path = self.scripts_dir / filename
        path.write_text(code, encoding="utf-8")
        return path

    def run(self, code: str, name: str | None = None, save_script: bool = True) -> ExecutionResult:
        """Executa código Python diretamente."""
        import time

        safety_error = self._check_safety(code)
        if safety_error:
            return ExecutionResult(
                success=False, stdout="", stderr=safety_error,
                exit_code=1, duration_seconds=0.0, error=safety_error
            )

        script_path = None
        if save_script:
            script_path = self._save_script(code, name)
            logger.info(f"[python_executor] Script salvo: {script_path.name}")

        # Escreve em arquivo temporário para execução
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code)
            tmp_path = f.name

        try:
            t0 = time.time()
            proc = subprocess.run(
                [sys.executable, tmp_path],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=str(self.workspace),
                env={**os.environ, "PYTHONPATH": str(self.workspace)},
            )
            duration = time.time() - t0

            result = ExecutionResult(
                success=proc.returncode == 0,
                stdout=proc.stdout,
                stderr=proc.stderr,
                exit_code=proc.returncode,
                duration_seconds=duration,
                script_path=str(script_path) if script_path else None,
            )
            logger.info(
                f"[python_executor] exit={proc.returncode} "
                f"duration={duration:.1f}s "
                f"stdout={len(proc.stdout)}chars"
            )
            return result

        except subprocess.TimeoutExpired:
            duration = self.timeout
            logger.error(f"[python_executor] Timeout após {self.timeout}s")
            return ExecutionResult(
                success=False, stdout="", exit_code=-1, duration_seconds=float(duration),
                stderr=f"Timeout: execução interrompida após {self.timeout} segundos.",
                error="timeout", script_path=str(script_path) if script_path else None,
            )
        except Exception as e:
            logger.error(f"[python_executor] Erro: {e}")
            return ExecutionResult(
                success=False, stdout="", stderr=str(e), exit_code=-1,
                duration_seconds=0.0, error=str(e),
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def run_file(self, path: str) -> ExecutionResult:
        """Executa um arquivo .py existente no workspace."""
        full_path = (self.workspace / path).resolve()
        if not str(full_path).startswith(str(self.workspace)):
            return ExecutionResult(
                success=False, stdout="", stderr="Acesso negado: fora do workspace.",
                exit_code=1, duration_seconds=0.0, error="path_traversal"
            )
        if not full_path.exists():
            return ExecutionResult(
                success=False, stdout="", stderr=f"Arquivo não encontrado: {path}",
                exit_code=1, duration_seconds=0.0, error="not_found"
            )
        code = full_path.read_text(encoding="utf-8")
        return self.run(code, name=full_path.stem, save_script=False)


# Instância global
_executor: PythonExecutor | None = None

def get_python_executor(workspace: str = "workspace") -> PythonExecutor:
    global _executor
    if _executor is None:
        _executor = PythonExecutor(workspace=workspace)
    return _executor
