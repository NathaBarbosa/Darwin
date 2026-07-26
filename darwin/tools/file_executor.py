"""
Darwin Project v2 — File Tool Executor

Detecta intenção de leitura/escrita de arquivo na resposta de um agente
e executa a operação usando FileTools, sem depender de que o agente
saiba chamar a tool diretamente.

Lógica:
  1. Verifica se a subtarefa menciona salvar/criar/ler arquivo
  2. Se sim, extrai nome do arquivo e conteúdo da resposta do agente
  3. Executa a operação com FileTools
  4. Retorna resultado enriquecido com confirmação do que foi feito
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from darwin.tools.files import FileTools

logger = logging.getLogger("darwin.tools.file_executor")

# Padrões que indicam intenção de salvar arquivo
SAVE_SIGNALS = [
    r"salv[ae]", r"salvar", r"criar? (?:o |um )?arquivo", r"escrever? (?:o |um )?arquivo",
    r"grav[ae]", r"exportar?", r"save", r"write to file", r"criar? (?:o |um )?documento",
]

# Padrões que indicam intenção de ler arquivo
READ_SIGNALS = [
    r"l[eê]r? (?:o |um )?arquivo", r"abrir? (?:o |um )?arquivo", r"carregar? (?:o |um )?arquivo",
    r"read file", r"open file",
]

# Extensões suportadas pelo FileTools
FILE_EXTENSIONS = r"\.(md|txt|json|py|csv|yaml|yml|html|tex|rst)"


def detect_file_intent(subtask_description: str) -> dict | None:
    """
    Detecta se uma subtarefa tem intenção de operação em arquivo.
    Retorna {'action': 'write'|'read', 'filename': str} ou None.
    """
    desc_lower = subtask_description.lower()

    # Procura nome de arquivo explícito na descrição (ex: 'agentes.md', 'relatorio.txt')
    file_match = re.search(r"['\"]?(\w[\w\-\.]*" + FILE_EXTENSIONS + r")['\"]?", subtask_description, re.IGNORECASE)
    filename = file_match.group(1) if file_match else None

    # Detecta ação de escrita
    for pattern in SAVE_SIGNALS:
        if re.search(pattern, desc_lower):
            return {"action": "write", "filename": filename}

    # Detecta ação de leitura
    for pattern in READ_SIGNALS:
        if re.search(pattern, desc_lower):
            return {"action": "read", "filename": filename}

    return None


def extract_content_to_save(agent_response: str, filename: str) -> str:
    """
    Extrai o conteúdo a salvar da resposta do agente.
    Prioridade:
      1. Bloco de código com a extensão do arquivo (ex: ```markdown ... ```)
      2. Bloco de código genérico (``` ... ```)
      3. Resposta inteira (removendo instruções meta do agente)
    """
    ext = Path(filename).suffix.lstrip(".").lower() if filename else ""

    # Tenta extrair bloco de código específico da extensão
    if ext:
        lang_aliases = {
            "md": ["markdown", "md"],
            "py": ["python", "py"],
            "json": ["json"],
            "csv": ["csv"],
            "yaml": ["yaml", "yml"],
            "html": ["html"],
            "tex": ["latex", "tex"],
        }
        aliases = lang_aliases.get(ext, [ext])
        for alias in aliases:
            pattern = rf"```{alias}\s*\n(.*?)```"
            match = re.search(pattern, agent_response, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()

    # Bloco de código genérico
    match = re.search(r"```(?:\w+)?\s*\n(.*?)```", agent_response, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Remove linhas que são claramente instruções meta do agente
    meta_patterns = [
        r"^(cole|copie|salve|abra|use|siga|veja|nota|instruç)",
        r"^(aqui está|aqui estão|segue|abaixo)",
        r"^(exemplo de comando|windows|linux|macos|powershell|terminal)",
        r"^```",
    ]
    lines = []
    skip_block = False
    for line in agent_response.splitlines():
        line_lower = line.strip().lower()
        if any(re.match(p, line_lower) for p in meta_patterns):
            skip_block = True
            continue
        if skip_block and line.strip() == "":
            skip_block = False
            continue
        if not skip_block:
            lines.append(line)

    return "\n".join(lines).strip() or agent_response.strip()


def try_execute_file_op(
    subtask_description: str,
    agent_response: str,
    file_tools: FileTools,
) -> dict | None:
    """
    Tenta executar operação de arquivo detectada na subtarefa.
    Retorna dict com resultado da operação, ou None se não havia intenção de arquivo.
    """
    intent = detect_file_intent(subtask_description)
    if not intent:
        return None

    action = intent["action"]
    filename = intent["filename"]

    if not filename:
        # Tenta extrair nome de arquivo da resposta do agente
        match = re.search(r"['\"]?(\w[\w\-\.]*" + FILE_EXTENSIONS + r")['\"]?", agent_response, re.IGNORECASE)
        filename = match.group(1) if match else None

    if not filename:
        logger.warning("[file_executor] Intenção de arquivo detectada mas nome não encontrado.")
        return None

    if action == "write":
        content = extract_content_to_save(agent_response, filename)
        result = file_tools.write_file(filename, content)
        if result["success"]:
            workspace_path = file_tools.workspace / filename
            logger.info(f"[file_executor] Arquivo salvo: {workspace_path}")
            return {
                "file_op": "write",
                "filename": filename,
                "path": str(workspace_path),
                "size_bytes": result["size_bytes"],
                "success": True,
                "message": f"✓ Arquivo salvo em: workspace/{filename} ({result['size_bytes']} bytes)",
            }
        else:
            logger.error(f"[file_executor] Falha ao salvar '{filename}': {result['error']}")
            return {"file_op": "write", "filename": filename, "success": False, "error": result["error"]}

    elif action == "read":
        result = file_tools.read_file(filename)
        if result["success"]:
            logger.info(f"[file_executor] Arquivo lido: {filename}")
            return {
                "file_op": "read",
                "filename": filename,
                "content": result["content"],
                "success": True,
            }
        else:
            return {"file_op": "read", "filename": filename, "success": False, "error": result["error"]}

    return None


# ── Funções auxiliares para ZIP e pastas ────────────────────────────────────

def try_execute_archive_op(
    subtask_description: str,
    agent_response: str,
    file_tools,
) -> dict | None:
    """
    Detecta e executa operações de ZIP e pasta.
    Complementa o try_execute_file_op para operações mais avançadas.
    """
    import re
    from darwin.tools.archive import get_archive_tool

    archive = get_archive_tool(str(file_tools.workspace))
    desc_lower = subtask_description.lower()

    # Leitura de ZIP
    if re.search(r"descompact[ae]|extrair?|unzip|ler? (?:o |um )?zip", desc_lower):
        zip_pattern = re.compile(r"[\w\-\.]+\.zip", re.IGNORECASE)
        match = zip_pattern.search(subtask_description) or zip_pattern.search(agent_response)
        if match:
            result = archive.read_zip(match.group())
            if result.success:
                logger.info(f"[file_executor] ZIP lido: {match.group()} → {len(result.files)} arquivos")
                return {
                    "file_op": "read_zip",
                    "success": True,
                    "filename": match.group(),
                    "files": result.to_dict()["files"],
                    "context": result.to_context(),
                    "message": f"✓ ZIP lido: {match.group()} ({len(result.files)} arquivos)",
                }

    # Criação de ZIP
    if re.search(r"compactar?|zipar?|criar? (?:um )?zip|gerar? (?:um )?zip", desc_lower):
        zip_pattern = re.compile(r"[\w\-\.]+\.zip", re.IGNORECASE)
        match = zip_pattern.search(subtask_description) or zip_pattern.search(agent_response)
        zip_name = match.group() if match else "output.zip"

        # Coleta arquivos já salvos no workspace para compactar
        folder_result = archive.read_folder(".")
        if folder_result.success and folder_result.files:
            files_dict = {f.name: f.content for f in folder_result.files}
            write_result = archive.write_zip(zip_name, files_dict)
            if write_result.success:
                print(f"      ✓ ZIP criado: workspace/{write_result.path} ({write_result.file_count} arquivos, {write_result.size_bytes} bytes)")
                return {
                    "file_op": "write_zip",
                    "success": True,
                    "filename": write_result.path,
                    "file_count": write_result.file_count,
                    "size_bytes": write_result.size_bytes,
                    "message": f"✓ ZIP criado: workspace/{write_result.path}",
                }

    # Leitura de pasta
    if re.search(r"ler? (?:a |uma )?pasta|listar? (?:a |uma )?pasta|ler? (?:o |um )?diret", desc_lower):
        folder_pattern = re.compile(r"['\"]?([\w/][\w/\-\.]*/?)['\"]?")
        match = folder_pattern.search(subtask_description)
        folder = match.group(1).strip() if match else "."
        result = archive.read_folder(folder)
        if result.success:
            return {
                "file_op": "read_folder",
                "success": True,
                "folder": folder,
                "files": result.to_dict()["files"],
                "context": result.to_context(),
                "message": f"✓ Pasta lida: {folder} ({len(result.files)} arquivos)",
            }

    return None
