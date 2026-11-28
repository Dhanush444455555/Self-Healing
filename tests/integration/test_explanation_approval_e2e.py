"""
End-to-End Acceptance Test for Intelligent Error Explanation,
Dynamic Repair Recommendations, and Explicit Developer Approval.
"""
import io
import zipfile
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.project_service import project_service


def _build_two_bug_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "calc.py",
            "def safe_divide(a: float, b: float) -> float:\n"
            "    return a / b\n",
        )
        zf.writestr(
            "greeter.py",
            "def greet(username: str) -> str:\n"
            "    return f'Hello, {usernme}'\n",
        )
        zf.writestr(
            "test_app.py",
            "from calc import safe_divide\n"
            "from greeter import greet\n\n"
            "def test_divide_by_zero():\n"
            "    assert safe_divide(10, 0) == 0.0\n\n"
            "def test_greet():\n"
            "    assert greet('Aegis') == 'Hello, Aegis'\n",
        )
    return buf.getvalue()


def test_e2e_explain_recommend_approve_reject_and_export():
    client = TestClient(app)

    # 1. Upload real ZIP with 2 intentional bugs
    zip_bytes = _build_two_bug_zip()
    up_res = client.post(
        "/api/upload-project",
        files={"file": ("two_bugs.zip", zip_bytes, "application/zip")},
    )
    assert up_res.status_code == 200, up_res.text
    project_id = up_res.json()["project_id"]

    extracted_dir = project_service.get_extracted_dir(project_id)
    orig_calc = (extracted_dir / "calc.py").read_text(encoding="utf-8")
    orig_greeter = (extracted_dir / "greeter.py").read_text(encoding="utf-8")

    # 2. Run analysis (TestClient runs BackgroundTasks synchronously before returning)
    an_res = client.post(
        f"/api/projects/{project_id}/analyze",
        json={"scenario": "recoverable_failure"},
    )
    assert an_res.status_code == 200, an_res.text
    run_id = an_res.json()["run_id"]

    # 3. Verify run paused awaiting approval
    run_res = client.get(f"/api/runs/{run_id}")
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "awaiting_approval"

    # 4. Verify issues detected, explained, and recommended
    issues_res = client.get(f"/api/projects/{project_id}/issues")
    assert issues_res.status_code == 200
    issues_data = issues_res.json()
    assert issues_data["total"] >= 2
    issues = issues_data["issues"]

    for iss in issues:
        assert iss["explanation"] is not None
        assert iss["recommendation"] is not None
        assert iss["approval_status"] == "awaiting_approval"
        assert iss["patch_applied"] is False

    # 5. Verify NO source files were modified before approval
    assert (extracted_dir / "calc.py").read_text(encoding="utf-8") == orig_calc
    assert (extracted_dir / "greeter.py").read_text(encoding="utf-8") == orig_greeter
    assert not (project_service.get_project_dir(project_id) / "working_copy").exists()

    calc_issue = next(i for i in issues if "calc.py" in i["file_path"])
    greet_issue = next(i for i in issues if "greeter.py" in i["file_path"])

    # 6. Verify diff endpoint & Ask AI endpoint
    diff_res = client.get(f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/diff")
    assert diff_res.status_code == 200
    assert "unified_diff" in diff_res.json()

    ask_res = client.post(
        f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/ask",
        json={"question": "Why did this happen?"},
    )
    assert ask_res.status_code == 200
    assert ask_res.json()["answer"]

    # 7. Verify alternative solution generation
    alt_res = client.post(
        f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/alternative",
        json={"reviewer": "Developer", "feedback": "Use a different guard"},
    )
    assert alt_res.status_code == 200
    new_patch_id = alt_res.json()["recommendation"]["patch_id"]

    # Restore primary recommendation for calc_issue so test_divide_by_zero passes (returns 0.0)
    rec_res = client.post(f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/recommend")
    assert rec_res.status_code == 200
    latest_patch_id = rec_res.json()["recommendation"]["patch_id"]
    assert latest_patch_id != new_patch_id

    # 8. Approve ONLY calc_issue
    app_res = client.post(
        f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/approve",
        json={"reviewer": "Developer", "patch_id": latest_patch_id},
    )
    assert app_res.status_code == 200, app_res.text
    assert app_res.json()["patch_applied"] is True
    assert "calc.py" in app_res.json()["modified_files"]

    # Duplicate approval must be rejected
    dup_res = client.post(
        f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/approve",
        json={"reviewer": "Developer", "patch_id": latest_patch_id},
    )
    assert dup_res.status_code == 409

    # 9. Reject greet_issue and verify it is NOT applied
    rej_res = client.post(
        f"/api/projects/{project_id}/issues/{greet_issue['issue_id']}/reject",
        json={"reviewer": "Developer", "comment": "Will fix manually"},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["patch_applied"] is False
    assert rej_res.json()["approval_status"] == "rejected"

    working_copy = project_service.get_project_dir(project_id) / "working_copy"
    assert (working_copy / "greeter.py").read_text(encoding="utf-8") == orig_greeter
    assert (extracted_dir / "calc.py").read_text(encoding="utf-8") == orig_calc

    # 10. Check approval-status endpoint
    status_res = client.get(f"/api/projects/{project_id}/approval-status")
    assert status_res.status_code == 200
    assert status_res.json()["total_issues"] >= 2


def test_e2e_approved_and_validated_export_zip():
    """Verify that when all approved repairs pass sandbox pytest validation, repaired ZIP is exported."""
    client = TestClient(app)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "calc.py",
            "def safe_divide(a: float, b: float) -> float:\n"
            "    return a / b\n",
        )
        zf.writestr(
            "test_calc.py",
            "from calc import safe_divide\n\n"
            "def test_divide_by_zero():\n"
            "    assert safe_divide(10, 0) == 0.0\n",
        )

    up_res = client.post(
        "/api/upload-project",
        files={"file": ("one_bug.zip", buf.getvalue(), "application/zip")},
    )
    assert up_res.status_code == 200
    project_id = up_res.json()["project_id"]

    an_res = client.post(
        f"/api/projects/{project_id}/analyze",
        json={"scenario": "recoverable_failure"},
    )
    assert an_res.status_code == 200

    issues = client.get(f"/api/projects/{project_id}/issues").json()["issues"]
    calc_issue = next(i for i in issues if "calc.py" in i["file_path"])

    # Export before approval must fail
    pre_export = client.get(f"/api/projects/{project_id}/export-repaired")
    assert pre_export.status_code == 400

    # Approve and validate
    app_res = client.post(
        f"/api/projects/{project_id}/issues/{calc_issue['issue_id']}/approve",
        json={"reviewer": "Developer", "patch_id": calc_issue["recommendation"]["patch_id"]},
    )
    assert app_res.status_code == 200
    assert app_res.json()["approval_status"] == "validation_passed"
    assert app_res.json()["validation_results"]["passed"] is True

    # Export repaired ZIP succeeds and original extracted/calc.py is untouched
    exp_res = client.get(f"/api/projects/{project_id}/export-repaired")
    assert exp_res.status_code == 200
    assert exp_res.headers["content-type"] == "application/zip"
    assert "return a / b" in (project_service.get_extracted_dir(project_id) / "calc.py").read_text(encoding="utf-8")
