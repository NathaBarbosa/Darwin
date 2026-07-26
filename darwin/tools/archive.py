"""
Darwin Project v2 — Archive Tool

Leitura e escrita avançada de arquivos, com suporte a:
  - ZIP: descompactar para leitura, compactar para escrita
  - Pastas: leitura recursiva de todos os arquivos suportados
  - Formatos suportados: .txt, .md, .json, .py, .csv, .yaml, .html, .tex

Segurança:
  - Todos os caminhos são validados para ficarem dentro do workspace
  - ZIPs com path traversal (../../) são bloqueados (zip slip attack)
  - Tamanho máximo por arquivo: 10MB
  - Tamanho máximo descompactado: 50MB

Uso:
    archive = ArchiveTool()
    
    # Lê um ZIP e retorna todos os arquivos como dict {nome: conteúdo}
    result = archive.read_zip("uploads/projeto.zip")
    
    # Lê uma pasta inteira recursivamente
    result = archive.read_folder("workspace/meu_projeto/")
    
    # Cria um ZIP com múltiplos arquivos
    result = archive.write_zip("saida.zip", {
        "relatorio.md": "# Relatório\n...",
        "dados.csv": "col1,col2\n1,2\n",
    })
"""

from __future__ import annotations

import io
import json
import logging
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger("darwin.tools.archive")

ALLOWED_EXTENSIONS = {".txt", ".md", ".json", ".py", ".csv", ".yaml", ".yml", ".html", ".tex", ".rst"}
MAX_FILE_SIZE = 10 * 1024 * 1024   # 10MB por arquivo
MAX_TOTAL_SIZE = 50 * 1024 * 1024  # 50MB total descompactado
DEFAULT_WORKSPACE = Path("workspace")


@dataclass
class FileEntry:
    name: str           # nome relativo (ex: "src/main.py")
    content: str        # conteúdo de texto
    size_bytes: int
    extension: str


@dataclass
class ArchiveReadResult:
    success: bool
    source: str                              # caminho original
    files: list[FileEntry] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)   # arquivos ignorados (extensão, tamanho)
    error: str | None = None

    def to_context(self, max_chars_per_file: int = 3000) -> str:
        """Formata o conteúdo para uso como contexto pelo agente."""
        if not self.success:
            return f"[Erro ao ler: {self.error}]"
        if not self.files:
            return f"[Nenhum arquivo suportado encontrado em: {self.source}]"

        parts = [f"Conteúdo de: {self.source} ({len(self.files)} arquivo(s))\n"]
        for entry in self.files:
            parts.append(f"=== {entry.name} ({entry.size_bytes} bytes) ===")
            parts.append(entry.content[:max_chars_per_file])
            if len(entry.content) > max_chars_per_file:
                parts.append(f"... [truncado, {len(entry.content)} chars no total]")
            parts.append("")
        if self.skipped:
            parts.append(f"Ignorados ({len(self.skipped)}): {', '.join(self.skipped[:10])}")
        return "\n".join(parts)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "source": self.source,
            "file_count": len(self.files),
            "files": [{"name": f.name, "size_bytes": f.size_bytes, "extension": f.extension} for f in self.files],
            "skipped": self.skipped,
            "error": self.error,
        }


@dataclass
class ArchiveWriteResult:
    success: bool
    path: str
    file_count: int = 0
    size_bytes: int = 0
    error: str | None = None


class ArchiveTool:
    def __init__(self, workspace: str | Path = DEFAULT_WORKSPACE):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, path: str) -> Path:
        resolved = (self.workspace / path).resolve()
        if not str(resolved).startswith(str(self.workspace)):
            raise PermissionError(f"Acesso negado: '{path}' está fora do workspace.")
        return resolved

    def _is_allowed(self, name: str) -> bool:
        return Path(name).suffix.lower() in ALLOWED_EXTENSIONS

    def _read_text(self, data: bytes, name: str) -> str:
        """Decodifica bytes para texto, tentando encodings comuns."""
        for encoding in ("utf-8", "latin-1", "cp1252"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="replace")

    # ── Leitura de ZIP ────────────────────────────────────────────────────────

    def read_zip(self, path: str) -> ArchiveReadResult:
        """
        Descompacta um ZIP e retorna o conteúdo de todos os arquivos suportados.
        Bloqueia zip slip (../../) e arquivos acima do limite de tamanho.
        """
        try:
            full_path = self._safe_path(path)
            if not full_path.exists():
                return ArchiveReadResult(success=False, source=path, error=f"Arquivo não encontrado: {path}")

            files = []
            skipped = []
            total_size = 0

            with zipfile.ZipFile(full_path, "r") as zf:
                # Verifica zip slip antes de extrair qualquer coisa
                for info in zf.infolist():
                    if ".." in info.filename or info.filename.startswith("/"):
                        logger.warning(f"[archive] Bloqueado zip slip: {info.filename}")
                        skipped.append(f"{info.filename} (zip slip bloqueado)")
                        continue

                    if not self._is_allowed(info.filename):
                        skipped.append(f"{info.filename} (extensão não suportada)")
                        continue

                    if info.file_size > MAX_FILE_SIZE:
                        skipped.append(f"{info.filename} (muito grande: {info.file_size/1024/1024:.1f}MB)")
                        continue

                    total_size += info.file_size
                    if total_size > MAX_TOTAL_SIZE:
                        skipped.append(f"{info.filename} (limite total de 50MB atingido)")
                        continue

                    data = zf.read(info.filename)
                    content = self._read_text(data, info.filename)
                    ext = Path(info.filename).suffix.lower()

                    files.append(FileEntry(
                        name=info.filename,
                        content=content,
                        size_bytes=info.file_size,
                        extension=ext,
                    ))

            logger.info(f"[archive] ZIP lido: {path} → {len(files)} arquivos, {len(skipped)} ignorados")
            return ArchiveReadResult(success=True, source=path, files=files, skipped=skipped)

        except zipfile.BadZipFile:
            return ArchiveReadResult(success=False, source=path, error="Arquivo ZIP inválido ou corrompido.")
        except Exception as e:
            logger.error(f"[archive] Erro ao ler ZIP '{path}': {e}")
            return ArchiveReadResult(success=False, source=path, error=str(e))

    # ── Leitura de pasta ──────────────────────────────────────────────────────

    def read_folder(self, folder: str = ".", recursive: bool = True, pattern: str = "**/*") -> ArchiveReadResult:
        """
        Lê todos os arquivos suportados de uma pasta (recursivamente por padrão).
        """
        try:
            full_dir = self._safe_path(folder)
            if not full_dir.exists():
                return ArchiveReadResult(success=False, source=folder, error=f"Pasta não encontrada: {folder}")
            if not full_dir.is_dir():
                return ArchiveReadResult(success=False, source=folder, error=f"Não é uma pasta: {folder}")

            files = []
            skipped = []
            total_size = 0
            glob_fn = full_dir.rglob if recursive else full_dir.glob
            pat = "**/*" if recursive else "*"

            for p in sorted(glob_fn(pat)):
                if not p.is_file():
                    continue

                rel = str(p.relative_to(self.workspace))

                if not self._is_allowed(p.name):
                    skipped.append(f"{rel} (extensão não suportada)")
                    continue

                size = p.stat().st_size
                if size > MAX_FILE_SIZE:
                    skipped.append(f"{rel} (muito grande: {size/1024/1024:.1f}MB)")
                    continue

                total_size += size
                if total_size > MAX_TOTAL_SIZE:
                    skipped.append(f"{rel} (limite total de 50MB atingido)")
                    continue

                content = self._read_text(p.read_bytes(), p.name)
                files.append(FileEntry(
                    name=rel,
                    content=content,
                    size_bytes=size,
                    extension=p.suffix.lower(),
                ))

            logger.info(f"[archive] Pasta lida: {folder} → {len(files)} arquivos")
            return ArchiveReadResult(success=True, source=folder, files=files, skipped=skipped)

        except Exception as e:
            logger.error(f"[archive] Erro ao ler pasta '{folder}': {e}")
            return ArchiveReadResult(success=False, source=folder, error=str(e))

    # ── Escrita de ZIP ────────────────────────────────────────────────────────

    def write_zip(self, output_path: str, files: dict[str, str], compression: int = zipfile.ZIP_DEFLATED) -> ArchiveWriteResult:
        """
        Cria um ZIP com os arquivos fornecidos como dict {nome: conteúdo}.
        
        Exemplo:
            write_zip("projeto.zip", {
                "README.md": "# Meu Projeto",
                "src/main.py": "print('hello')",
                "dados/config.json": '{"key": "value"}',
            })
        """
        try:
            full_path = self._safe_path(output_path)
            if not output_path.endswith(".zip"):
                full_path = Path(str(full_path) + ".zip")

            full_path.parent.mkdir(parents=True, exist_ok=True)

            skipped = []
            written = 0

            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", compression=compression) as zf:
                for name, content in files.items():
                    # Valida extensão
                    if not self._is_allowed(name):
                        skipped.append(f"{name} (extensão não suportada)")
                        continue

                    # Bloqueia path traversal
                    if ".." in name or name.startswith("/"):
                        skipped.append(f"{name} (path inválido)")
                        continue

                    encoded = content.encode("utf-8")
                    if len(encoded) > MAX_FILE_SIZE:
                        skipped.append(f"{name} (muito grande)")
                        continue

                    zf.writestr(name, encoded)
                    written += 1

            zip_bytes = buffer.getvalue()
            full_path.write_bytes(zip_bytes)

            rel_path = str(full_path.relative_to(self.workspace))
            logger.info(f"[archive] ZIP criado: {rel_path} ({written} arquivos, {len(zip_bytes)} bytes)")

            return ArchiveWriteResult(
                success=True,
                path=rel_path,
                file_count=written,
                size_bytes=len(zip_bytes),
            )

        except Exception as e:
            logger.error(f"[archive] Erro ao criar ZIP '{output_path}': {e}")
            return ArchiveWriteResult(success=False, path=output_path, error=str(e))

    def zip_folder(self, folder: str, output_path: str | None = None) -> ArchiveWriteResult:
        """
        Compacta uma pasta inteira do workspace em um ZIP.
        Se output_path não for fornecido, usa o nome da pasta + .zip.
        """
        read_result = self.read_folder(folder)
        if not read_result.success:
            return ArchiveWriteResult(success=False, path="", error=read_result.error)

        files_dict = {entry.name: entry.content for entry in read_result.files}
        out = output_path or f"{folder.rstrip('/')}.zip"
        return self.write_zip(out, files_dict)


# Instância global
_archive: ArchiveTool | None = None

def get_archive_tool(workspace: str = "workspace") -> ArchiveTool:
    global _archive
    if _archive is None:
        _archive = ArchiveTool(workspace)
    return _archive
