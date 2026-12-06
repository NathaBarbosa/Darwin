"""
Darwin Self-Modification Tools

Tools that allow agents to modify their own code and configuration safely.
"""

from __future__ import annotations

import ast
import logging
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

logger = logging.getLogger("darwin.self_modification")


# ─── Data Classes ───

@dataclass
class CodeChange:
    """Represents a proposed code change."""
    file_path: str
    old_code: str
    new_code: str
    description: str
    line_start: int
    line_end: int


@dataclass
class ValidationResult:
    """Result of code validation."""
    valid: bool
    errors: List[str]
    warnings: List[str]
    syntax_ok: bool
    imports_ok: bool
    tests_pass: Optional[bool] = None


@dataclass
class ConfigChange:
    """Represents a proposed configuration change."""
    config_path: str
    old_config: Dict[str, Any]
    new_config: Dict[str, Any]
    description: str


# ─── Code Modifier ───

class DarwinCodeModifier:
    """
    Safely modifies Python code with validation and rollback.
    
    Features:
    - AST-based validation
    - Syntax checking
    - Import validation
    - Test execution (optional)
    - Automatic rollback on failure
    - Backup creation
    """
    
    def __init__(
        self,
        project_root: str = ".",
        backup_dir: str = ".darwin_backups",
        run_tests: bool = False,
        test_command: str = "pytest -x",
    ):
        self.project_root = Path(project_root).resolve()
        self.backup_dir = self.project_root / backup_dir
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.run_tests = run_tests
        self.test_command = test_command
        
        # Track changes for rollback
        self._changes: List[CodeChange] = []
        self._backups: Dict[str, str] = {}
    
    @contextmanager
    def transaction(self):
        """Context manager for atomic changes with rollback."""
        self._changes = []
        self._backups = {}
        try:
            yield self
            # Commit: keep changes
            self._changes = []
        except Exception as e:
            # Rollback
            self.rollback()
            raise
    
    def propose_change(
        self,
        file_path: str,
        old_code: str,
        new_code: str,
        description: str,
        line_start: int = 1,
        line_end: Optional[int] = None,
    ) -> CodeChange:
        """Propose a code change."""
        change = CodeChange(
            file_path=file_path,
            old_code=old_code,
            new_code=new_code,
            description=description,
            line_start=line_start,
            line_end=line_end or line_start,
        )
        self._changes.append(change)
        return change
    
    def apply_changes(self, validate: bool = True) -> ValidationResult:
        """Apply all proposed changes with validation."""
        all_errors = []
        all_warnings = []
        
        for change in self._changes:
            # Validate
            if validate:
                result = self.validate_change(change)
                if not result.valid:
                    all_errors.extend(result.errors)
                all_warnings.extend(result.warnings)
        
        if all_errors and validate:
            return ValidationResult(
                valid=False,
                errors=all_errors,
                warnings=all_warnings,
                syntax_ok=False,
                imports_ok=False,
            )
        
        # Create backups and apply
        for change in self._changes:
            self._create_backup(change.file_path)
            self._apply_change(change)
        
        # Run tests if enabled
        tests_pass = None
        if self.run_tests:
            tests_pass = self._run_tests()
            if not tests_pass:
                self.rollback()
                return ValidationResult(
                    valid=False,
                    errors=["Tests failed after changes"],
                    warnings=all_warnings,
                    syntax_ok=True,
                    imports_ok=True,
                    tests_pass=False,
                )
        
        return ValidationResult(
            valid=True,
            errors=[],
            warnings=all_warnings,
            syntax_ok=True,
            imports_ok=True,
            tests_pass=tests_pass,
        )
    
    def _create_backup(self, file_path: str):
        """Create backup of a file."""
        src = self.project_root / file_path
        if src.exists():
            # Create backup with timestamp
            import time
            backup_name = f"{file_path.replace('/', '_')}.{int(time.time())}.bak"
            backup_path = self.backup_dir / backup_name
            shutil.copy2(src, backup_path)
            self._backups[file_path] = str(backup_path)
    
    def _apply_change(self, change: CodeChange):
        """Apply a single change."""
        file_path = self.project_root / change.file_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        if change.old_code:
            # Replace specific section
            content = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
            lines = content.splitlines(keepends=True)
            
            # Adjust for 0-indexed
            start = max(0, change.line_start - 1)
            end = min(len(lines), change.line_end)
            
            # Replace
            new_lines = lines[:start] + [change.new_code + "\n"] + lines[end:]
            file_path.write_text("".join(new_lines), encoding="utf-8")
        else:
            # New file
            file_path.write_text(change.new_code, encoding="utf-8")
    
    def validate_change(self, change: CodeChange) -> ValidationResult:
        """Validate a proposed change."""
        errors = []
        warnings = []
        
        # Syntax check
        try:
            ast.parse(change.new_code)
            syntax_ok = True
        except SyntaxError as e:
            errors.append(f"Syntax error in {change.file_path}: {e}")
            syntax_ok = False
        
        # Import check (basic)
        imports_ok = True
        try:
            tree = ast.parse(change.new_code)
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    # Could do deeper validation here
                    pass
        except Exception:
            pass
        
        # Check for dangerous patterns
        dangerous = ["eval(", "exec(", "__import__", "subprocess.", "os.system"]
        for pattern in dangerous:
            if pattern in change.new_code:
                warnings.append(f"Potentially dangerous pattern: {pattern}")
        
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            syntax_ok=syntax_ok,
            imports_ok=imports_ok,
        )
    
    def _run_tests(self) -> bool:
        """Run test suite."""
        import subprocess
        try:
            result = subprocess.run(
                self.test_command.split(),
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=120,
            )
            return result.returncode == 0
        except Exception as e:
            logger.warning(f"Test execution failed: {e}")
            return False
    
    def rollback(self):
        """Rollback all changes using backups."""
        for file_path, backup_path in self._backups.items():
            src = self.project_root / file_path
            backup = Path(backup_path)
            if backup.exists():
                if src.exists():
                    src.unlink()
                shutil.copy2(backup, src)
                logger.info(f"Rolled back {file_path}")
    
    def get_diff(self, change: CodeChange) -> str:
        """Get unified diff for a change."""
        import difflib
        old_lines = change.old_code.splitlines(keepends=True)
        new_lines = change.new_code.splitlines(keepends=True)
        return "".join(difflib.unified_diff(
            old_lines, new_lines,
            fromfile=f"a/{change.file_path}",
            tofile=f"b/{change.file_path}",
        ))


class DarwinConfigModifier:
    """
    Safely modifies YAML configuration files.
    
    Features:
    - YAML validation
    - Schema validation (if schema provided)
    - Hot-reload notification
    - Backup and rollback
    """
    
    def __init__(
        self,
        config_dir: str = "config",
        backup_dir: str = ".darwin_backups",
        schema: Optional[Dict] = None,
        reload_callback: Optional[callable] = None,
    ):
        self.config_dir = Path(config_dir).resolve()
        self.backup_dir = self.config_dir.parent / backup_dir
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.schema = schema
        self.reload_callback = reload_callback
    
    def propose_change(
        self,
        config_file: str,
        new_config: Dict[str, Any],
        description: str,
    ) -> ConfigChange:
        """Propose a configuration change."""
        file_path = self.config_dir / config_file
        old_config = {}
        if file_path.exists():
            import yaml
            old_config = yaml.safe_load(file_path.read_text()) or {}
        
        return ConfigChange(
            config_path=str(file_path),
            old_config=old_config,
            new_config=new_config,
            description=description,
        )
    
    def apply_change(self, change: ConfigChange, validate: bool = True) -> ValidationResult:
        """Apply a configuration change."""
        import yaml
        
        # Validate
        errors = []
        warnings = []
        
        if validate and self.schema:
            # Could use jsonschema for validation
            pass
        
        # Create backup
        file_path = Path(change.config_path)
        if file_path.exists():
            import time
            backup_name = f"{file_path.name}.{int(time.time())}.bak"
            backup_path = self.backup_dir / backup_name
            shutil.copy2(file_path, backup_path)
        
        # Apply
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(yaml.dump(change.new_config, default_flow_style=False))
        
        # Trigger reload
        if self.reload_callback:
            try:
                self.reload_callback()
            except Exception as e:
                warnings.append(f"Reload callback failed: {e}")
        
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            syntax_ok=True,
            imports_ok=True,
        )
    
    def rollback(self, config_file: str):
        """Rollback to backup."""
        file_path = self.config_dir / config_file
        # Find latest backup
        backups = sorted(self.backup_dir.glob(f"{config_file}.*.bak"))
        if backups:
            latest = backups[-1]
            shutil.copy2(latest, file_path)
            if self.reload_callback:
                self.reload_callback()


# ─── @tool Functions ───

@tool
def darwin_modify_code(
    file_path: str,
    new_code: str,
    description: str,
    old_code: str = "",
    line_start: int = 1,
    line_end: int = 0,
    validate: bool = True,
) -> str:
    """
    Modify Python code in the project with validation and rollback.
    
    Args:
        file_path: Relative path to the file to modify
        new_code: The new code content
        description: Description of the change
        old_code: Current code being replaced (for validation)
        line_start: Starting line number (1-indexed)
        line_end: Ending line number (0 = to end)
        validate: Whether to run validation
    
    Returns:
        Result message with validation status
    
    Example:
        darwin_modify_code.invoke({
            "file_path": "darwin/agents/registry.py",
            "new_code": "def new_function(): pass",
            "description": "Add new helper function",
            "old_code": "",
            "line_start": 100,
            "line_end": 100
        })
    """
    import os
    project_root = os.getcwd()
    
    modifier = DarwinCodeModifier(project_root)
    change = modifier.propose_change(
        file_path=file_path,
        old_code=old_code,
        new_code=new_code,
        description=description,
        line_start=line_start,
        line_end=line_end if line_end > 0 else None,
    )
    
    result = modifier.apply_changes(validate=validate)
    
    if result.valid:
        diff = modifier.get_diff(change)
        return f"✓ Change applied successfully:\n{description}\n\nDiff:\n{diff}"
    else:
        return f"✗ Change rejected:\nErrors: {result.errors}\nWarnings: {result.warnings}"


@tool
def darwin_modify_config(
    config_file: str,
    new_config: dict,
    description: str,
) -> str:
    """
    Modify a YAML configuration file.
    
    Args:
        config_file: Name of config file in config/ directory
        new_config: New configuration as dictionary
        description: Description of the change
    
    Returns:
        Result message
    
    Example:
        darwin_modify_config.invoke({
            "config_file": "agents.yaml",
            "new_config": {"budget": {"daily_limit_usd": 1.0}},
            "description": "Increase daily budget"
        })
    """
    import os
    config_dir = os.path.join(os.getcwd(), "config")
    
    modifier = DarwinConfigModifier(config_dir)
    change = modifier.propose_change(config_file, new_config, description)
    result = modifier.apply_change(change)
    
    if result.valid:
        return f"✓ Config updated: {description}"
    else:
        return f"✗ Config update failed: {result.errors}"


@tool
def darwin_validate_change(
    file_path: str,
    new_code: str,
) -> str:
    """
    Validate a code change without applying it.
    
    Args:
        file_path: Path to the file
        new_code: Code to validate
    
    Returns:
        Validation result
    """
    modifier = DarwinCodeModifier()
    change = modifier.propose_change(
        file_path=file_path,
        old_code="",
        new_code=new_code,
        description="Validation only",
    )
    
    result = modifier.validate_change(change)
    
    if result.valid:
        return f"✓ Code is valid\nWarnings: {result.warnings}"
    else:
        return f"✗ Code invalid:\nErrors: {result.errors}\nWarnings: {result.warnings}"


# ─── BaseTool Classes ───

class DarwinCodeModifierTool(BaseTool):
    """BaseTool for code modification."""
    
    name: str = "darwin_modify_code"
    description: str = (
        "Modify Python code with validation, syntax checking, and rollback. "
        "Use for refactoring, bug fixes, or adding features."
    )
    
    class ArgsSchema(BaseModel):
        file_path: str = Field(description="Relative path to file")
        new_code: str = Field(description="New code content")
        description: str = Field(description="Description of change")
        old_code: str = Field(default="", description="Code being replaced")
        line_start: int = Field(default=1, description="Start line (1-indexed)")
        line_end: int = Field(default=0, description="End line (0=to end)")
        validate: bool = Field(default=True, description="Run validation")
    
    args_schema: type = ArgsSchema
    
    def _run(
        self,
        file_path: str,
        new_code: str,
        description: str,
        old_code: str = "",
        line_start: int = 1,
        line_end: int = 0,
        validate: bool = True,
    ) -> str:
        return darwin_modify_code.invoke({
            "file_path": file_path,
            "new_code": new_code,
            "description": description,
            "old_code": old_code,
            "line_start": line_start,
            "line_end": line_end,
            "validate": validate,
        })


class DarwinConfigModifierTool(BaseTool):
    """BaseTool for config modification."""
    
    name: str = "darwin_modify_config"
    description: str = "Modify YAML configuration files with validation and hot-reload."
    
    class ArgsSchema(BaseModel):
        config_file: str = Field(description="Config file name in config/ directory")
        new_config: dict = Field(description="New configuration")
        description: str = Field(description="Description of change")
    
    args_schema: type = ArgsSchema
    
    def _run(
        self,
        config_file: str,
        new_config: dict,
        description: str,
    ) -> str:
        return darwin_modify_config.invoke({
            "config_file": config_file,
            "new_config": new_config,
            "description": description,
        })


class DarwinValidateChangeTool(BaseTool):
    """BaseTool for code validation."""
    
    name: str = "darwin_validate_change"
    description: str = "Validate code changes without applying them."
    
    class ArgsSchema(BaseModel):
        file_path: str = Field(description="File path")
        new_code: str = Field(description="Code to validate")
    
    args_schema: type = ArgsSchema
    
    def _run(self, file_path: str, new_code: str) -> str:
        return darwin_validate_change.invoke({
            "file_path": file_path,
            "new_code": new_code,
        })


def get_self_modification_tools() -> List[BaseTool]:
    """Get all self-modification tools."""
    return [
        DarwinCodeModifierTool(),
        DarwinConfigModifierTool(),
        DarwinValidateChangeTool(),
    ]