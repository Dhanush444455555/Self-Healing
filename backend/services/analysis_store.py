"""
Aegis-Agent Analysis Store.
Persists analysis results, issues, approvals, patches in SQLite.
Works alongside existing DB without duplicating tables.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

DB_PATH = Path(__file__).parent.parent / "aegis_analysis.db"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_analysis_db():
    """Create all analysis tables if they don't exist."""
    conn = _conn()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS project_analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        run_id TEXT,
        language TEXT,
        frameworks TEXT,
        source_files INTEGER DEFAULT 0,
        test_files INTEGER DEFAULT 0,
        lines_of_code INTEGER DEFAULT 0,
        total_issues INTEGER DEFAULT 0,
        static_findings INTEGER DEFAULT 0,
        dependency_findings INTEGER DEFAULT 0,
        llm_findings INTEGER DEFAULT 0,
        analysis_summary TEXT,
        llm_reasoning TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT,
        completed_at TEXT
    );

    CREATE TABLE IF NOT EXISTS detected_issues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        analysis_id INTEGER REFERENCES project_analyses(id),
        issue_id TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        category TEXT,
        severity TEXT,
        confidence TEXT,
        file_path TEXT,
        line_number INTEGER,
        code_snippet TEXT,
        explanation TEXT,
        root_cause TEXT,
        evidence TEXT,
        suggested_fix TEXT,
        expected_impact TEXT,
        validation_method TEXT,
        approval_status TEXT DEFAULT 'pending',
        approved_by TEXT,
        approved_at TEXT,
        rejected_reason TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS issue_solutions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        issue_id TEXT NOT NULL,
        project_id TEXT NOT NULL,
        solution_id TEXT UNIQUE NOT NULL,
        attempt_number INTEGER DEFAULT 1,
        target_file TEXT,
        original_snippet TEXT,
        patched_snippet TEXT,
        unified_diff TEXT,
        rationale TEXT,
        confidence_score REAL DEFAULT 0.5,
        status TEXT DEFAULT 'proposed',
        llm_reasoning TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS patch_applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        issue_id TEXT NOT NULL,
        solution_id TEXT NOT NULL,
        working_copy_path TEXT,
        modified_file TEXT,
        apply_status TEXT DEFAULT 'pending',
        apply_error TEXT,
        diff_output TEXT,
        applied_at TEXT,
        applied_by TEXT DEFAULT 'system'
    );

    CREATE TABLE IF NOT EXISTS validation_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        run_id TEXT,
        syntax_check TEXT,
        dependency_install TEXT,
        test_results TEXT,
        security_results TEXT,
        gatekeeper_decision TEXT DEFAULT 'PENDING',
        gatekeeper_reason TEXT,
        validated_at TEXT
    );

    CREATE TABLE IF NOT EXISTS project_exports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        export_id TEXT UNIQUE NOT NULL,
        original_filename TEXT,
        repaired_filename TEXT,
        export_path TEXT,
        export_size_bytes INTEGER,
        files_packaged INTEGER,
        modified_files TEXT,
        repaired_issues INTEGER DEFAULT 0,
        gatekeeper_decision TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    """)
    conn.commit()
    conn.close()


class AnalysisStore:
    def save_analysis(self, project_id: str, result: Any) -> int:
        """Save an AnalysisResult and return analysis_id."""
        conn = _conn()
        cur = conn.cursor()
        now = datetime.utcnow().isoformat() + "Z"
        cur.execute("""
            INSERT INTO project_analyses
              (project_id, language, frameworks, source_files, test_files, lines_of_code,
               total_issues, static_findings, dependency_findings, llm_findings,
               analysis_summary, llm_reasoning, status, created_at, completed_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            project_id,
            result.topology.language,
            json.dumps(result.topology.frameworks),
            len(result.topology.source_files),
            len(result.topology.test_files),
            result.topology.lines_of_code,
            len(result.issues),
            result.static_findings,
            result.dependency_findings,
            result.llm_findings,
            result.analysis_summary,
            result.llm_reasoning,
            "completed",
            now,
            now,
        ))
        analysis_id = cur.lastrowid

        for issue in result.issues:
            cur.execute("""
                INSERT OR IGNORE INTO detected_issues
                  (project_id, analysis_id, issue_id, title, category, severity,
                   confidence, file_path, line_number, code_snippet, explanation,
                   root_cause, evidence, suggested_fix, expected_impact, validation_method)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                project_id, analysis_id,
                issue.issue_id, issue.title, issue.category, issue.severity,
                issue.confidence, issue.file_path, issue.line_number,
                issue.code_snippet, issue.explanation, issue.root_cause,
                json.dumps(issue.evidence), issue.suggested_fix,
                issue.expected_impact, issue.validation_method,
            ))
        conn.commit()
        conn.close()
        return analysis_id

    def get_issues(self, project_id: str) -> List[Dict]:
        conn = _conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM detected_issues WHERE project_id=? ORDER BY id", (project_id,))
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        for r in rows:
            r["evidence"] = json.loads(r["evidence"] or "[]")
        return rows

    def get_issue(self, issue_id: str) -> Optional[Dict]:
        conn = _conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM detected_issues WHERE issue_id=?", (issue_id,))
        row = cur.fetchone()
        conn.close()
        if not row:
            return None
        r = dict(row)
        r["evidence"] = json.loads(r["evidence"] or "[]")
        return r

    def approve_issue(self, issue_id: str, approved_by: str = "developer") -> bool:
        conn = _conn()
        cur = conn.cursor()
        now = datetime.utcnow().isoformat() + "Z"
        cur.execute(
            "UPDATE detected_issues SET approval_status='approved', approved_by=?, approved_at=? WHERE issue_id=?",
            (approved_by, now, issue_id)
        )
        ok = cur.rowcount > 0
        conn.commit()
        conn.close()
        return ok

    def reject_issue(self, issue_id: str, reason: str = "", reviewer: str = "developer") -> bool:
        conn = _conn()
        cur = conn.cursor()
        now = datetime.utcnow().isoformat() + "Z"
        cur.execute(
            "UPDATE detected_issues SET approval_status='rejected', approved_by=?, approved_at=?, rejected_reason=? WHERE issue_id=?",
            (reviewer, now, reason, issue_id)
        )
        ok = cur.rowcount > 0
        conn.commit()
        conn.close()
        return ok

    def save_solution(self, project_id: str, issue_id: str, solution: Dict) -> str:
        conn = _conn()
        cur = conn.cursor()
        solution_id = f"sol_{__import__('uuid').uuid4().hex[:8]}"
        cur.execute("""
            INSERT INTO issue_solutions
              (issue_id, project_id, solution_id, attempt_number, target_file,
               original_snippet, patched_snippet, unified_diff, rationale,
               confidence_score, status, llm_reasoning)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            issue_id, project_id, solution_id,
            solution.get("attempt_number", 1),
            solution.get("target_file"),
            solution.get("original_snippet"),
            solution.get("patched_snippet"),
            solution.get("unified_diff"),
            solution.get("rationale"),
            solution.get("confidence_score", 0.5),
            "proposed",
            solution.get("llm_reasoning", ""),
        ))
        conn.commit()
        conn.close()
        return solution_id

    def get_solutions(self, issue_id: str) -> List[Dict]:
        conn = _conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM issue_solutions WHERE issue_id=? ORDER BY attempt_number", (issue_id,))
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows

    def save_patch_application(self, project_id: str, issue_id: str, solution_id: str, result: Dict):
        conn = _conn()
        cur = conn.cursor()
        now = datetime.utcnow().isoformat() + "Z"
        cur.execute("""
            INSERT INTO patch_applications
              (project_id, issue_id, solution_id, working_copy_path, modified_file,
               apply_status, apply_error, diff_output, applied_at)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (
            project_id, issue_id, solution_id,
            result.get("working_copy_path"),
            result.get("modified_file"),
            "applied" if result.get("success") else "failed",
            result.get("error"),
            json.dumps(result.get("diff", [])),
            now,
        ))
        conn.commit()
        conn.close()

    def save_validation(self, project_id: str, validation: Dict):
        conn = _conn()
        cur = conn.cursor()
        now = datetime.utcnow().isoformat() + "Z"
        cur.execute("""
            INSERT INTO validation_results
              (project_id, run_id, syntax_check, dependency_install, test_results,
               security_results, gatekeeper_decision, gatekeeper_reason, validated_at)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (
            project_id,
            validation.get("run_id"),
            validation.get("syntax_check"),
            validation.get("dependency_install"),
            json.dumps(validation.get("test_results", {})),
            json.dumps(validation.get("security_results", {})),
            validation.get("gatekeeper_decision", "PENDING"),
            validation.get("gatekeeper_reason"),
            now,
        ))
        conn.commit()
        conn.close()

    def get_latest_analysis(self, project_id: str) -> Optional[Dict]:
        conn = _conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM project_analyses WHERE project_id=? ORDER BY id DESC LIMIT 1",
            (project_id,)
        )
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    def save_export(self, export_meta: Dict):
        conn = _conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT OR REPLACE INTO project_exports
              (project_id, export_id, original_filename, repaired_filename, export_path,
               export_size_bytes, files_packaged, modified_files, repaired_issues,
               gatekeeper_decision, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (
            export_meta["project_id"],
            export_meta["export_id"],
            export_meta["original_filename"],
            export_meta["repaired_filename"],
            export_meta["export_path"],
            export_meta["export_size_bytes"],
            export_meta["files_packaged"],
            json.dumps(export_meta["modified_files"]),
            export_meta["repaired_issues"],
            export_meta["gatekeeper_decision"],
            export_meta["created_at"],
        ))
        conn.commit()
        conn.close()

    def get_export(self, project_id: str) -> Optional[Dict]:
        conn = _conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM project_exports WHERE project_id=? ORDER BY id DESC LIMIT 1",
            (project_id,)
        )
        row = cur.fetchone()
        conn.close()
        if not row:
            return None
        r = dict(row)
        r["modified_files"] = json.loads(r.get("modified_files") or "[]")
        return r


analysis_store = AnalysisStore()

# Initialize DB on import
init_analysis_db()
