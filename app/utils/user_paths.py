"""Shared ownership checks for per-user upload and output paths."""

from __future__ import annotations

import os
from typing import Optional


class UserPathError(Exception):
    """Raised when a path is missing or not owned by the user."""

    def __init__(self, message: str, *, status_code: int = 403):
        super().__init__(message)
        self.status_code = status_code


def user_upload_dir(user_id: int) -> str:
    return os.path.abspath(os.path.join("uploads", f"user_{user_id}"))


def user_output_dir(user_id: int) -> str:
    return os.path.abspath(os.path.join("output", f"user_{user_id}"))


def resolve_user_upload(user_id: int, file_path: str, *, must_exist: bool = True) -> str:
    """Return absolute path under uploads/user_{id}/. Raises UserPathError on failure."""
    if not file_path or not isinstance(file_path, str):
        raise UserPathError("file_path is required", status_code=400)
    norm = os.path.normpath(file_path.strip())
    allowed = user_upload_dir(user_id)
    abs_path = os.path.abspath(norm)
    if abs_path != allowed and not abs_path.startswith(allowed + os.sep):
        raise UserPathError("File not in your uploads folder", status_code=403)
    if must_exist and not os.path.isfile(abs_path):
        raise UserPathError(f"File not found: {file_path}", status_code=404)
    return abs_path


def resolve_user_output(user_id: int, file_path: str, *, must_exist: bool = False) -> str:
    """Return absolute path under output/user_{id}/."""
    if not file_path or not isinstance(file_path, str):
        raise UserPathError("file_path is required", status_code=400)
    norm = os.path.normpath(file_path.strip())
    allowed = user_output_dir(user_id)
    abs_path = os.path.abspath(norm)
    if abs_path != allowed and not abs_path.startswith(allowed + os.sep):
        raise UserPathError("Path not in your output folder", status_code=403)
    if must_exist and not os.path.isfile(abs_path):
        raise UserPathError(f"File not found: {file_path}", status_code=404)
    return abs_path


def resolve_user_data_file(user_id: int, file_path: str) -> str:
    """Absolute path to a file the user owns: an upload or a generated output.

    Raises UserPathError (403 outside both folders, 404 if missing).
    """
    if not file_path or not isinstance(file_path, str):
        raise UserPathError("file_path is required", status_code=400)
    abs_path = os.path.abspath(os.path.normpath(file_path.strip()))
    for allowed in (user_upload_dir(user_id), user_output_dir(user_id)):
        if abs_path.startswith(allowed + os.sep):
            if not os.path.isfile(abs_path):
                raise UserPathError(f"File not found: {file_path}", status_code=404)
            return abs_path
    raise UserPathError("Access denied: File does not belong to user", status_code=403)


def ensure_user_upload_dir(user_id: int) -> str:
    path = user_upload_dir(user_id)
    os.makedirs(path, exist_ok=True)
    return path


def ensure_user_output_subdir(user_id: int, *parts: str) -> str:
    path = os.path.join(user_output_dir(user_id), *parts)
    os.makedirs(path, exist_ok=True)
    return path


def relative_to_cwd(abs_path: str) -> str:
    """Prefer a stable relative path for storage when under the process cwd."""
    try:
        rel = os.path.relpath(abs_path, os.getcwd())
        if not rel.startswith(".."):
            return rel.replace("\\", "/")
    except ValueError:
        pass
    return abs_path


def optional_resolve_user_upload(user_id: int, file_path: Optional[str]) -> Optional[str]:
    if not file_path:
        return None
    return resolve_user_upload(user_id, file_path)
