"""
Aegis-Agent Project Service:
Safe ZIP Upload, Security Validation, Isolated Extraction, and Topology Inspection.

Security Protections:
- Chunked streaming upload to prevent RAM exhaustion.
- File signature (magic bytes) verification (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08").
- ZIP integrity verification via zipfile.testzip().
- Path Traversal & ZIP Slip prevention (strict commonpath enforcement, rejecting relative traversal).
- Symlink & Device attack neutralization (rejecting S_ISLNK, FIFOs, Char/Block devices).
- ZIP Bomb prevention (max extracted size limit, max file count, compression ratio checks).
- Rejection of invalid characters or dangerous control bytes.
"""
import os
import re
import stat
import json
import uuid
import shutil
import zipfile
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from fastapi import UploadFile, HTTPException

from backend.core.config import settings

# Supported ZIP magic byte signatures
ZIP_MAGIC_SIGNATURES = [
    b"PK\x03\x04",  # Standard ZIP file
    b"PK\x05\x06",  # Empty ZIP file
    b"PK\x07\x08",  # Spanned ZIP file
]

class ProjectService:
    def __init__(self):
        self.projects_dir: Path = settings.PROJECTS_DIR
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def generate_project_id(self) -> str:
        """Generate a cryptographically unique project identifier."""
        return f"proj_{uuid.uuid4().hex[:12]}"

    def get_project_dir(self, project_id: str) -> Path:
        """Sanitize project_id and return project root directory."""
        clean_id = re.sub(r"[^a-zA-Z0-9_\-]", "", project_id)
        if not clean_id:
            raise HTTPException(status_code=400, detail="Invalid project_id format")
        return self.projects_dir / clean_id

    def get_extracted_dir(self, project_id: str) -> Path:
        """Return the directory containing extracted project source files."""
        return self.get_project_dir(project_id) / "extracted"

    async def save_and_validate_upload(self, file: UploadFile) -> Tuple[str, Path, int]:
        """
        Stream uploaded file to disk in chunks, enforcing upload size limit
        and validating magic byte signatures without loading entire file in RAM.
        """
        # 1. Validate file extension
        filename = file.filename or "project.zip"
        if not filename.lower().endswith(".zip"):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type '{filename}'. Only .zip archives are accepted."
            )

        project_id = self.generate_project_id()
        proj_dir = self.get_project_dir(project_id)
        proj_dir.mkdir(parents=True, exist_ok=True)
        zip_path = proj_dir / "archive.zip"

        # 2. Stream to disk and enforce MAX_UPLOAD_SIZE_BYTES
        chunk_size = 1024 * 1024  # 1MB chunk
        total_bytes = 0
        header_bytes = b""

        with open(zip_path, "wb") as f_out:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)

                if total_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
                    # Clean up partial file on violation
                    f_out.close()
                    shutil.rmtree(proj_dir, ignore_errors=True)
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            f"Uploaded file exceeds maximum allowed size of "
                            f"{settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB."
                        )
                    )

                if len(header_bytes) < 4:
                    header_bytes += chunk[:4 - len(header_bytes)]

                f_out.write(chunk)

        if total_bytes == 0:
            shutil.rmtree(proj_dir, ignore_errors=True)
            raise HTTPException(status_code=400, detail="Uploaded ZIP file is empty (0 bytes).")

        # 3. Validate ZIP magic byte signature
        if not any(header_bytes.startswith(sig) for sig in ZIP_MAGIC_SIGNATURES):
            shutil.rmtree(proj_dir, ignore_errors=True)
            raise HTTPException(
                status_code=400,
                detail="Invalid file signature. File is not a valid ZIP archive."
            )

        # 4. Validate ZIP archive structure and test integrity
        if not zipfile.is_zipfile(zip_path):
            shutil.rmtree(proj_dir, ignore_errors=True)
            raise HTTPException(
                status_code=400,
                detail="Archive corruption detected. Not a valid ZIP archive."
            )

        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                corrupt_file = zf.testzip()
                if corrupt_file:
                    shutil.rmtree(proj_dir, ignore_errors=True)
                    raise HTTPException(
                        status_code=400,
                        detail=f"Archive corruption detected in file entry: '{corrupt_file}'"
                    )
        except zipfile.BadZipFile as e:
            shutil.rmtree(proj_dir, ignore_errors=True)
            raise HTTPException(status_code=400, detail=f"Bad ZIP archive: {str(e)}")

        return project_id, zip_path, total_bytes

    def extract_zip_safely(self, zip_path: Path, project_id: str) -> Dict[str, Any]:
        """
        Extract ZIP archive with strict security checks:
        - Prevents ZIP Slip / path traversal
        - Neutralizes symlinks and special devices
        - Enforces max uncompressed size and max file count (ZIP Bomb defense)
        - Rejects suspicious control characters
        """
        extracted_dir = self.get_extracted_dir(project_id)
        extracted_dir.mkdir(parents=True, exist_ok=True)
        resolved_extract_root = extracted_dir.resolve()

        file_count = 0
        total_uncompressed = 0
        extracted_files: List[str] = []

        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                infolist = zf.infolist()

                if len(infolist) > settings.MAX_FILE_COUNT:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Archive contains {len(infolist)} entries, exceeding limit of {settings.MAX_FILE_COUNT} files."
                    )

                for zinfo in infolist:
                    entry_name = zinfo.filename

                    # Reject null bytes or invalid control characters
                    if "\x00" in entry_name or "\r" in entry_name:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Archive contains entry with illegal characters: {repr(entry_name)}"
                        )

                    # Symlink / Device check
                    mode = zinfo.external_attr >> 16
                    if stat.S_ISLNK(mode):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Security violation: Archive contains forbidden symlink entry '{entry_name}'."
                        )
                    if stat.S_ISCHR(mode) or stat.S_ISBLK(mode) or stat.S_ISFIFO(mode):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Security violation: Archive contains forbidden device entry '{entry_name}'."
                        )

                    # Path traversal & ZIP Slip check
                    # Reject absolute paths or paths with backslashes on POSIX / Drive letters
                    if os.path.isabs(entry_name) or entry_name.startswith("/") or entry_name.startswith("\\"):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Security violation: Absolute path traversal attempt detected in entry '{entry_name}'."
                        )

                    # Compute destination path and verify it stays inside extracted_dir
                    target_path = (extracted_dir / entry_name).resolve()
                    try:
                        common = os.path.commonpath([str(resolved_extract_root), str(target_path)])
                    except ValueError:
                        # Windows cross-drive path attempt
                        raise HTTPException(
                            status_code=400,
                            detail=f"Security violation: Path traversal detected in entry '{entry_name}'."
                        )

                    if common != str(resolved_extract_root):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Security violation: ZIP Slip path traversal detected in entry '{entry_name}'."
                        )

                    # Check ZIP bomb thresholds (file size & compression ratio)
                    uncompressed_size = zinfo.file_size
                    compressed_size = zinfo.compress_size or 1

                    if uncompressed_size > 5 * 1024 * 1024:  # > 5MB single file
                        ratio = uncompressed_size / compressed_size
                        if ratio > settings.MAX_COMPRESSION_RATIO:
                            raise HTTPException(
                                status_code=400,
                                detail=f"ZIP Bomb protection: Suspicious compression ratio ({ratio:.1f}x) in '{entry_name}'."
                            )

                    total_uncompressed += uncompressed_size
                    if total_uncompressed > settings.MAX_EXTRACTED_SIZE_BYTES:
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                f"Extracted project size exceeds limit of "
                                f"{settings.MAX_EXTRACTED_SIZE_BYTES // (1024 * 1024)} MB."
                            )
                        )

                    # If it's a directory, ensure created safely
                    if zinfo.is_dir():
                        target_path.mkdir(parents=True, exist_ok=True)
                        continue

                    # Safe file extraction
                    file_count += 1
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    with zf.open(zinfo) as source, open(target_path, "wb") as target:
                        shutil.copyfileobj(source, target)

                    rel_path = str(target_path.relative_to(resolved_extract_root)).replace("\\", "/")
                    extracted_files.append(rel_path)

        except HTTPException:
            shutil.rmtree(extracted_dir, ignore_errors=True)
            raise
        except Exception as e:
            shutil.rmtree(extracted_dir, ignore_errors=True)
            raise HTTPException(
                status_code=500,
                detail=f"Error extracting archive: {str(e)}"
            )

        # Write metadata manifest for quick access
        metadata = {
            "project_id": project_id,
            "extracted_files_count": file_count,
            "extracted_size_bytes": total_uncompressed,
            "files": extracted_files
        }
        with open(self.get_project_dir(project_id) / "manifest.json", "w", encoding="utf-8") as f_manifest:
            json.dump(metadata, f_manifest, indent=2)

        return metadata

    def inspect_project_topology(self, project_id: str) -> Dict[str, Any]:
        """
        Inspect extracted project directory:
        - Detects entrypoint files (main.py, app.py, etc.)
        - Detects test suites (test_*.py, tests/, etc.)
        - Scans python files for tool declarations, prompts, and risky patterns
        """
        extracted_dir = self.get_extracted_dir(project_id)
        if not extracted_dir.exists():
            raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found or not extracted")

        entrypoints: List[str] = []
        tests: List[str] = []
        python_files: List[str] = []
        file_tree: List[str] = []
        tools_discovered: List[Dict[str, Any]] = []
        prompts_discovered: List[Dict[str, Any]] = []

        common_entrypoint_names = {"main.py", "app.py", "service.py", "agent.py", "server.py", "index.py", "run.py"}
        skip_dirs = {".git", ".github", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".pytest_cache"}
        scanned_py_count = 0
        max_deep_scan_py = 40

        for root, dirs, files in os.walk(extracted_dir):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for file in files:
                full_path = Path(root) / file
                rel_path = str(full_path.relative_to(extracted_dir)).replace("\\", "/")
                file_tree.append(rel_path)

                if file.endswith(".py"):
                    python_files.append(rel_path)
                    if file.lower() in common_entrypoint_names:
                        entrypoints.append(rel_path)
                    if file.startswith("test_") or file.endswith("_test.py") or "tests/" in rel_path or "test/" in rel_path:
                        tests.append(rel_path)

                    # Cap deep regex scan so large monorepos (1000+ files) upload in <2s
                    if scanned_py_count >= max_deep_scan_py:
                        continue
                    scanned_py_count += 1

                    # Lightweight AST-like pattern scan for functions/prompts
                    try:
                        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                            content = f.read(50000)  # Read first 50KB

                            # Look for functions that could be agent tools
                            tool_matches = re.findall(r"def\s+([a-zA-Z0-9_]+)\s*\((.*?)\):", content)
                            for fn_name, params in tool_matches[:10]:
                                if not fn_name.startswith("_") and fn_name not in {"main", "init", "setup"}:
                                    param_list = [p.strip().split(":")[0].strip() for p in params.split(",") if p.strip()]
                                    is_write = any(w in fn_name.lower() for w in ["write", "delete", "create", "update", "transfer", "send"])
                                    tools_discovered.append({
                                        "name": fn_name,
                                        "file": rel_path,
                                        "parameters": param_list,
                                        "dangerous_write": is_write
                                    })

                            # Look for prompt strings or templates
                            prompt_matches = re.findall(r'(?:prompt|instruction|system_prompt)\s*=\s*["\']{1,3}(.*?)["\']{1,3}', content, re.DOTALL | re.IGNORECASE)
                            for pr in prompt_matches[:5]:
                                clean_pr = pr.strip()[:200]
                                if clean_pr:
                                    prompts_discovered.append({
                                        "name": f"{Path(rel_path).stem}_prompt",
                                        "content": clean_pr,
                                        "file": rel_path
                                    })
                    except Exception:
                        pass

        # If no explicit entrypoint matched standard names, pick the first python file
        if not entrypoints and python_files:
            entrypoints.append(python_files[0])

        return {
            "project_id": project_id,
            "total_files": len(file_tree),
            "python_files": python_files,
            "entrypoints": entrypoints,
            "tests": tests,
            "file_tree": file_tree[:150],  # cap for payload
            "tools_discovered": tools_discovered[:20],
            "prompts_discovered": prompts_discovered[:10],
            "has_tests": len(tests) > 0,
            "extracted_path": str(extracted_dir)
        }

    def list_projects(self) -> List[Dict[str, Any]]:
        """List all uploaded projects with metadata."""
        projects = []
        if not self.projects_dir.exists():
            return []

        for p in self.projects_dir.iterdir():
            if p.is_dir() and p.name.startswith("proj_"):
                manifest_file = p / "manifest.json"
                if manifest_file.exists():
                    try:
                        with open(manifest_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            projects.append(data)
                    except Exception:
                        projects.append({"project_id": p.name})
                else:
                    projects.append({"project_id": p.name})
        return projects

project_service = ProjectService()
