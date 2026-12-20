from __future__ import annotations

import logging
from pathlib import Path
import subprocess
import sys

logger = logging.getLogger(__name__)


class StoragePathSecurityError(PermissionError):
    """Raised when a requested path resolves outside the allowed /storage directory."""


def validate_storage_path(
    target_path: str | Path,
    storage_dir: Path,
    *,
    must_exist: bool = True,
) -> Path:
    """Strictly verify that target_path resolves inside storage_dir."""
    raw = str(target_path)
    if not raw or any(ch in raw for ch in ('"', "\n", "\r", "\x00")):
        raise StoragePathSecurityError("La ruta contiene caracteres no permitidos.")

    resolved_storage = storage_dir.resolve()
    resolved_target = Path(raw).resolve()

    if resolved_target == resolved_storage or not resolved_target.is_relative_to(resolved_storage):
        raise StoragePathSecurityError(
            "Acceso denegado: la ruta solicitada no pertenece estrictamente a /storage."
        )

    if must_exist and not resolved_target.exists():
        raise FileNotFoundError(f"El archivo no existe en disco: {resolved_target.name}")

    return resolved_target


def build_reveal_command(
    resolved_path: Path,
    platform_name: str | None = None,
) -> str | list[str]:
    """Build the OS-specific command to open the folder with the file selected."""
    plat = platform_name or sys.platform
    if plat.startswith("win"):
        # Pass exact command string to CreateProcess so explorer.exe receives /select,"<path>"
        # without Python's list2cmdline wrapping the /select, prefix inside quotes.
        return f'explorer /select,"{resolved_path}"'
    if plat == "darwin":
        return ["open", "-R", str(resolved_path)]
    return ["xdg-open", str(resolved_path.parent)]


def open_folder_selecting_file(
    target_path: str | Path,
    storage_dir: Path,
    platform_name: str | None = None,
) -> Path:
    """Validate path inside /storage and open the OS file manager selecting the file."""
    resolved = validate_storage_path(target_path, storage_dir, must_exist=True)
    cmd = build_reveal_command(resolved, platform_name=platform_name)
    logger.info("Opening OS file explorer for validated storage file: %s", resolved)
    subprocess.Popen(cmd, shell=False)
    return resolved
