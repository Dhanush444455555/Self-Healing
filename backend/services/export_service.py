"""
Aegis-Agent Project Export Service.
Packages approved, validated working copy into a downloadable ZIP.
Never modifies or replaces the original uploaded ZIP.
"""
import io
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import uuid

EXCLUDE_PATTERNS = {
    "__pycache__", ".git", "node_modules", "venv", ".venv",
    ".pytest_cache", ".mypy_cache", "dist", "build", ".eggs",
    "*.pyc", "*.pyo", "*.class", "*.aegis_backup",
    ".env", ".env.local",  # never export secrets
}


class ExportService:
    def __init__(self, projects_dir: Path):
        self.projects_dir = projects_dir
        self.exports_dir = projects_dir.parent / "exports"
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    def _should_exclude(self, path: str) -> bool:
        parts = Path(path).parts
        for part in parts:
            if part in EXCLUDE_PATTERNS:
                return True
        name = Path(path).name
        if name.endswith(".aegis_backup"):
            return True
        if name in (".env", ".env.local", ".env.production"):
            return True
        return False

    def create_repaired_zip(
        self,
        project_id: str,
        working_copy_path: str,
        original_filename: str,
        modified_files: List[str],
        repaired_issues: int,
        gatekeeper_decision: str,
        validation_summary: Optional[Dict] = None,
    ) -> Dict:
        """
        Package the working copy into a repaired ZIP.
        Returns metadata about the export.
        """
        working_root = Path(working_copy_path)
        if not working_root.exists():
            raise FileNotFoundError(f"Working copy not found: {working_copy_path}")

        # Build output filename
        stem = Path(original_filename).stem
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        export_filename = f"{stem}_repaired_{timestamp}.zip"
        export_path = self.exports_dir / project_id / export_filename
        export_path.parent.mkdir(parents=True, exist_ok=True)

        # Create manifest
        manifest = {
            "project_id": project_id,
            "original_filename": original_filename,
            "repaired_filename": export_filename,
            "exported_at": datetime.utcnow().isoformat() + "Z",
            "modified_files": modified_files,
            "repaired_issues": repaired_issues,
            "gatekeeper_decision": gatekeeper_decision,
            "validation_summary": validation_summary or {},
            "aegis_version": "1.0.0"
        }

        # Count files and size — package ALL project files dynamically
        import os as _os
        file_count = 0
        total_size = 0

        with zipfile.ZipFile(export_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Write manifest
            zf.writestr("AEGIS_REPAIR_MANIFEST.json", json.dumps(manifest, indent=2))

            # Walk all project files dynamically
            for root, dirs, files in _os.walk(working_root):
                dirs[:] = [d for d in dirs if d not in EXCLUDE_PATTERNS]
                for fname in sorted(files):
                    f = Path(root) / fname
                    rel = str(f.relative_to(working_root)).replace("\\", "/")
                    if self._should_exclude(rel) or fname.endswith((".pyc", ".pyo", ".class")):
                        continue
                    try:
                        zf.write(f, arcname=rel)
                        file_count += 1
                        total_size += f.stat().st_size
                    except Exception:
                        pass  # skip unreadable files

        export_size = export_path.stat().st_size

        result = {
            "export_id": f"export_{uuid.uuid4().hex[:8]}",
            "project_id": project_id,
            "original_filename": original_filename,
            "repaired_filename": export_filename,
            "export_path": str(export_path),
            "export_size_bytes": export_size,
            "files_packaged": file_count,
            "modified_files": modified_files,
            "repaired_issues": repaired_issues,
            "gatekeeper_decision": gatekeeper_decision,
            "created_at": manifest["exported_at"],
        }

        # Save export metadata
        meta_path = export_path.parent / f"{export_filename}.meta.json"
        meta_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

        return result

    def get_export_path(self, project_id: str, export_filename: str) -> Optional[Path]:
        """Return path to export file if it exists."""
        path = self.exports_dir / project_id / export_filename
        return path if path.exists() else None

    def list_exports(self, project_id: str) -> List[Dict]:
        """List all exports for a project."""
        export_dir = self.exports_dir / project_id
        if not export_dir.exists():
            return []
        exports = []
        for meta in sorted(export_dir.glob("*.meta.json")):
            try:
                exports.append(json.loads(meta.read_text(encoding="utf-8")))
            except Exception:
                pass
        return exports


def make_export_service(projects_dir: Path) -> ExportService:
    return ExportService(projects_dir)
