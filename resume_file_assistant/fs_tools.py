"""Simple file-system tools for reading and searching dummy resume files.

All paths are resolved relative to WORKSPACE_DIR (default: ./workspace).
For safety, paths outside that workspace are rejected.
"""

from datetime import datetime
import os
from pathlib import Path
from typing import Any

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx"}


def _workspace_root() -> Path:
    """Return the configured workspace folder and make sure it exists."""
    default_path = Path(__file__).resolve().parent / "workspace"
    root = Path(os.getenv("WORKSPACE_DIR", str(default_path))).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _resolve_path(filepath: str) -> Path:
    """Resolve a path and prevent access outside the configured workspace."""
    if not isinstance(filepath, str) or not filepath.strip():
        raise ValueError("filepath must be a non-empty string")

    root = _workspace_root()
    supplied_path = Path(filepath).expanduser()

    if supplied_path.is_absolute():
        resolved_path = supplied_path.resolve()
    else:
        resolved_path = (root / supplied_path).resolve()

    try:
        resolved_path.relative_to(root)
    except ValueError as exc:
        raise PermissionError("The requested path is outside the allowed workspace") from exc

    return resolved_path


def _relative_path(path: Path) -> str:
    """Return a workspace-relative path for user-friendly tool responses."""
    return str(path.relative_to(_workspace_root()))


def _file_metadata(path: Path) -> dict[str, Any]:
    """Build common metadata for a file."""
    stat = path.stat()
    return {
        "name": path.name,
        "extension": path.suffix.lower(),
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(
            timespec="seconds"
        ),
    }


def _extract_docx_text(path: Path) -> tuple[str, int, int]:
    """Extract text from DOCX paragraphs and tables."""
    document = Document(str(path))
    text_parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]

    # Resume templates sometimes place skills or experience inside tables.
    for table in document.tables:
        for row in table.rows:
            cell_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cell_text:
                text_parts.append(" | ".join(cell_text))

    return "\n".join(text_parts), len(document.paragraphs), len(document.tables)


def read_file(filepath: str) -> dict[str, Any]:
    """Read a PDF, TXT, or DOCX file and return its text and metadata.

    Example:
        read_file("resumes/riya_sharma.pdf")
    """
    try:
        path = _resolve_path(filepath)

        if not path.exists():
            return {
                "success": False,
                "filepath": filepath,
                "content": "",
                "metadata": {},
                "error": "File not found",
            }

        if not path.is_file():
            return {
                "success": False,
                "filepath": filepath,
                "content": "",
                "metadata": {},
                "error": "The requested path is not a file",
            }

        extension = path.suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            return {
                "success": False,
                "filepath": _relative_path(path),
                "content": "",
                "metadata": {},
                "error": f"Unsupported file type: {extension or 'no extension'}. Supported types: PDF, TXT, DOCX.",
            }

        metadata = _file_metadata(path)
        warnings: list[str] = []

        if extension == ".pdf":
            reader = PdfReader(str(path))
            page_text = [(page.extract_text() or "") for page in reader.pages]
            content = "\n".join(page_text).strip()
            metadata["page_count"] = len(reader.pages)
            if not content:
                warnings.append(
                    "No selectable text was found. This may be a scanned PDF; OCR is not included in this simple version."
                )
        elif extension == ".docx":
            content, paragraph_count, table_count = _extract_docx_text(path)
            metadata["paragraph_count"] = paragraph_count
            metadata["table_count"] = table_count
        else:
            content = path.read_text(encoding="utf-8", errors="replace")

        metadata["character_count"] = len(content)
        return {
            "success": True,
            "filepath": _relative_path(path),
            "content": content,
            "metadata": metadata,
            "warnings": warnings,
        }

    except Exception as exc:
        return {
            "success": False,
            "filepath": filepath,
            "content": "",
            "metadata": {},
            "error": str(exc),
        }


def list_files(directory: str, extension: str | None = None) -> list[dict[str, Any]]:
    """List files immediately inside a directory, optionally by extension.

    This is a non-recursive listing. Use an extension such as '.pdf' or '.txt'.
    On an invalid directory, a single error item is returned in the list.
    """
    try:
        path = _resolve_path(directory)

        if not path.exists():
            return [{"error": f"Directory not found: {directory}"}]
        if not path.is_dir():
            return [{"error": f"The requested path is not a directory: {directory}"}]

        selected_extension = None
        if extension:
            selected_extension = extension.strip().lower()
            if selected_extension and not selected_extension.startswith("."):
                selected_extension = "." + selected_extension

        files: list[dict[str, Any]] = []
        for item in sorted(path.iterdir(), key=lambda entry: entry.name.lower()):
            # Avoid following symlinks to files outside the workspace.
            if item.is_symlink() or not item.is_file():
                continue
            if selected_extension and item.suffix.lower() != selected_extension:
                continue
            try:
                details = _file_metadata(item)
                details["filepath"] = _relative_path(item)
                files.append(details)
            except OSError:
                continue

        return files

    except Exception as exc:
        return [{"error": str(exc)}]


def write_file(filepath: str, content: str) -> dict[str, Any]:
    """Write UTF-8 text to a file, creating parent directories when required."""
    try:
        if not isinstance(content, str):
            raise ValueError("content must be a string")

        path = _resolve_path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

        return {
            "success": True,
            "filepath": _relative_path(path),
            "message": "File written successfully",
            "metadata": _file_metadata(path),
        }
    except Exception as exc:
        return {
            "success": False,
            "filepath": filepath,
            "error": str(exc),
        }


def search_in_file(filepath: str, keyword: str) -> dict[str, Any]:
    """Search for a keyword without case sensitivity and return nearby context."""
    if not isinstance(keyword, str) or not keyword.strip():
        return {
            "success": False,
            "filepath": filepath,
            "keyword": keyword,
            "matches": [],
            "total_matches": 0,
            "error": "keyword must be a non-empty string",
        }

    file_result = read_file(filepath)
    if not file_result.get("success"):
        return {
            "success": False,
            "filepath": filepath,
            "keyword": keyword,
            "matches": [],
            "total_matches": 0,
            "error": file_result.get("error", "Could not read file"),
        }

    content = file_result["content"]
    search_text = keyword.casefold()
    source_text = content.casefold()
    matches: list[dict[str, Any]] = []
    search_from = 0
    context_size = 60

    while True:
        position = source_text.find(search_text, search_from)
        if position == -1:
            break

        start = max(0, position - context_size)
        end = min(len(content), position + len(keyword) + context_size)
        snippet = content[start:end].replace("\n", " ").strip()
        matches.append({
            "position": position,
            "context": snippet,
        })
        search_from = position + len(search_text)

    return {
        "success": True,
        "filepath": file_result["filepath"],
        "keyword": keyword,
        "total_matches": len(matches),
        "matches": matches,
        "metadata": file_result.get("metadata", {}),
    }
