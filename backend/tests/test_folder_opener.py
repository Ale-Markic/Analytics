from __future__ import annotations

from pathlib import Path
import pytest

from app.services.ingestion.folder_opener import (
    StoragePathSecurityError,
    build_reveal_command,
    validate_storage_path,
)


def test_validate_storage_path_accepts_file_inside_storage(tmp_path: Path) -> None:
    storage_dir = tmp_path / "storage"
    seg_file = storage_dir / "segments" / "match_1" / "segment_01.mp4"
    seg_file.parent.mkdir(parents=True, exist_ok=True)
    seg_file.write_bytes(b"fake-mp4")

    resolved = validate_storage_path(seg_file, storage_dir, must_exist=True)
    assert resolved == seg_file.resolve()


def test_validate_storage_path_rejects_traversal_and_outside_paths(tmp_path: Path) -> None:
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    # Sibling folder sharing prefix ("storage_evil")
    sibling_file = tmp_path / "storage_evil" / "secret.mp4"
    sibling_file.parent.mkdir(parents=True, exist_ok=True)
    sibling_file.write_bytes(b"nope")

    # Traversal attempt using ..
    traversal_path = storage_dir / "segments" / ".." / ".." / "storage_evil" / "secret.mp4"

    with pytest.raises(StoragePathSecurityError):
        validate_storage_path(sibling_file, storage_dir, must_exist=True)

    with pytest.raises(StoragePathSecurityError):
        validate_storage_path(traversal_path, storage_dir, must_exist=True)

    # Storage root itself is not allowed
    with pytest.raises(StoragePathSecurityError):
        validate_storage_path(storage_dir, storage_dir, must_exist=True)

    # Dangerous quotes rejected
    with pytest.raises(StoragePathSecurityError):
        validate_storage_path(f'{storage_dir}\\bad"file.mp4', storage_dir, must_exist=False)


def test_validate_storage_path_raises_not_found_for_missing_file(tmp_path: Path) -> None:
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    missing = storage_dir / "segments" / "missing.mp4"

    with pytest.raises(FileNotFoundError):
        validate_storage_path(missing, storage_dir, must_exist=True)


def test_build_reveal_command_for_all_platforms(tmp_path: Path) -> None:
    target = (tmp_path / "storage" / "segments" / "seg 01.mp4").resolve()

    win_cmd = build_reveal_command(target, platform_name="win32")
    assert win_cmd == f'explorer /select,"{target}"'

    mac_cmd = build_reveal_command(target, platform_name="darwin")
    assert mac_cmd == ["open", "-R", str(target)]

    linux_cmd = build_reveal_command(target, platform_name="linux")
    assert linux_cmd == ["xdg-open", str(target.parent)]
