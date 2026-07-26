"""
Darwin Project v2 — File Tools

Tools para leitura, escrita e listagem de arquivos locais.
Suporta: .txt, .md, .json, .py, .csv, .yaml, .html

Uso pelo agente:
    tool_read_file(path)
    tool_write_file(path, content)
    tool_list_files(directory, pattern)
    tool_append_file(path, content)

Todas as operações são restritas ao workspace configurado (padrão: ./workspace/)
para evitar que o agente leia/escreva fora da área de trabalho.
"""

from __future__ import annotations

import csv
import json
import logging
import os
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("darwin.tools.files")

ALLOWED_EXTENSIONS = {".txt", ".md", ".json", ".py", ".csv", ".yaml", ".yml", ".html", ".tex", ".rst"}
DEFAULT_WORKSPACE = Path("workspace")


class FileTools:
    def __init__(self, workspace: str | Path = DEFAULT_WORKSPACE):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        logger.info(f"[file_tools] Workspace: {self.workspace}")

    def _safe_path(self, path: str) -> Path:
        """Resolve e valida que o caminho está dentro do workspace."""
        resolved = (self.workspace / path).resolve()
        if not str(resolved).startswith(str(self.workspace)):
            raise PermissionError(f"Acesso negado: '{path}' está fora do workspace.")
        return resolved

    def _check_extension(self, path: Path) -> None:
        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            raise ValueError(
                f"Extensão '{path.suffix}' não permitida. "
                f"Permitidas: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

    def read_file(self, path: str) -> dict:
        """Lê um arquivo e retorna seu conteúdo."""
        try:
            full_path = self._safe_path(path)
            self._check_extension(full_path)

            if not full_path.exists():
                return {"success": False, "error": f"Arquivo não encontrado: {path}"}

            content = full_path.read_text(encoding="utf-8")
            size = full_path.stat().st_size

            # Para CSV, retorna também como lista de dicts
            if full_path.suffix.lower() == ".csv":
                import io
                reader = csv.DictReader(io.StringIO(content))
                rows = list(reader)
                return {
                    "success": True,
                    "path": path,
                    "content": content,
                    "rows": rows,
                    "row_count": len(rows),
                    "size_bytes": size,
                }

            # Para JSON, valida e retorna parsed
            if full_path.suffix.lower() == ".json":
                try:
                    parsed = json.loads(content)
                    return {"success": True, "path": path, "content": content, "parsed": parsed, "size_bytes": size}
                except json.JSONDecodeError as e:
                    return {"success": True, "path": path, "content": content, "json_error": str(e), "size_bytes": size}

            logger.info(f"[file_tools] Lido: {path} ({size} bytes)")
            return {"success": True, "path": path, "content": content, "size_bytes": size}

        except Exception as e:
            logger.error(f"[file_tools] Erro ao ler '{path}': {e}")
            return {"success": False, "error": str(e)}

    def write_file(self, path: str, content: str, overwrite: bool = True) -> dict:
        """Escreve conteúdo em um arquivo, criando diretórios se necessário."""
        try:
            full_path = self._safe_path(path)
            self._check_extension(full_path)

            if full_path.exists() and not overwrite:
                return {"success": False, "error": f"Arquivo já existe: {path}. Use overwrite=True para sobrescrever."}

            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")
            size = full_path.stat().st_size

            logger.info(f"[file_tools] Escrito: {path} ({size} bytes)")
            return {"success": True, "path": path, "size_bytes": size, "created": not full_path.exists()}

        except Exception as e:
            logger.error(f"[file_tools] Erro ao escrever '{path}': {e}")
            return {"success": False, "error": str(e)}

    def append_file(self, path: str, content: str) -> dict:
        """Adiciona conteúdo ao final de um arquivo existente (ou cria se não existir)."""
        try:
            full_path = self._safe_path(path)
            self._check_extension(full_path)
            full_path.parent.mkdir(parents=True, exist_ok=True)

            with full_path.open("a", encoding="utf-8") as f:
                f.write(content)

            logger.info(f"[file_tools] Append em: {path}")
            return {"success": True, "path": path}

        except Exception as e:
            logger.error(f"[file_tools] Erro ao fazer append em '{path}': {e}")
            return {"success": False, "error": str(e)}

    def list_files(self, directory: str = ".", pattern: str = "*") -> dict:
        """Lista arquivos no workspace, opcionalmente filtrados por padrão glob."""
        try:
            full_dir = self._safe_path(directory)

            if not full_dir.exists():
                return {"success": False, "error": f"Diretório não encontrado: {directory}"}

            files = []
            for p in sorted(full_dir.glob(pattern)):
                if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS:
                    rel = p.relative_to(self.workspace)
                    stat = p.stat()
                    files.append({
                        "path": str(rel),
                        "name": p.name,
                        "extension": p.suffix,
                        "size_bytes": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    })

            logger.info(f"[file_tools] Listados {len(files)} arquivos em '{directory}'")
            return {"success": True, "directory": directory, "files": files, "count": len(files)}

        except Exception as e:
            logger.error(f"[file_tools] Erro ao listar '{directory}': {e}")
            return {"success": False, "error": str(e)}

    def delete_file(self, path: str) -> dict:
        """Remove um arquivo do workspace."""
        try:
            full_path = self._safe_path(path)
            if not full_path.exists():
                return {"success": False, "error": f"Arquivo não encontrado: {path}"}
            full_path.unlink()
            logger.info(f"[file_tools] Removido: {path}")
            return {"success": True, "path": path}
        except Exception as e:
            logger.error(f"[file_tools] Erro ao remover '{path}': {e}")
            return {"success": False, "error": str(e)}

    def tool_descriptions(self) -> list[dict]:
        """Retorna as descrições das tools no formato esperado pelo orquestrador."""
        return [
            {
                "name": "read_file",
                "description": "Lê o conteúdo de um arquivo no workspace",
                "parameters": {"path": "Caminho relativo ao workspace (ex: 'relatorio.md')"},
            },
            {
                "name": "write_file",
                "description": "Escreve conteúdo em um arquivo (cria ou sobrescreve)",
                "parameters": {
                    "path": "Caminho relativo ao workspace",
                    "content": "Conteúdo a escrever",
                    "overwrite": "Se True, sobrescreve arquivo existente (padrão: True)",
                },
            },
            {
                "name": "append_file",
                "description": "Adiciona conteúdo ao final de um arquivo",
                "parameters": {"path": "Caminho relativo ao workspace", "content": "Conteúdo a adicionar"},
            },
            {
                "name": "list_files",
                "description": "Lista arquivos no workspace",
                "parameters": {
                    "directory": "Subdiretório a listar (padrão: raiz do workspace)",
                    "pattern": "Padrão glob para filtrar (ex: '*.py', '*.md')",
                },
            },
        ]


# Instância global usada pelo orquestrador
_default_tools: FileTools | None = None


def get_file_tools(workspace: str = "workspace") -> FileTools:
    global _default_tools
    if _default_tools is None:
        _default_tools = FileTools(workspace)
    return _default_tools
