"""
Security & Functional Tests for Aegis-Agent ZIP Project Upload and Extraction.
Tests:
- Valid ZIP upload & extraction
- Magic byte & file extension validation
- ZIP Slip / Path traversal attack prevention
- Symlink attack prevention
- Topology discovery (entrypoints, tests, tools)
- Project analysis trigger (/api/projects/{project_id}/analyze)
"""
import io
import stat
import zipfile
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.project_service import project_service

client = TestClient(app)

def create_valid_zip_bytes() -> bytes:
    """Create a sample valid project zip in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("app.py", "def query_records(user_id: str):\n    return {'user': user_id}\n\ndef delete_account(user_id: str):\n    pass\n")
        zf.writestr("prompt_config.py", 'system_prompt = "You are a customer assistant."\n')
        zf.writestr("tests/test_app.py", "def test_query():\n    assert True\n")
        zf.writestr("requirements.txt", "fastapi>=0.100.0\npydantic>=2.0\n")
    return buf.getvalue()

def create_zip_slip_bytes() -> bytes:
    """Create a ZIP archive with a directory traversal entry (ZIP Slip)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("../../evil.py", "print('pwned')")
    return buf.getvalue()

def create_symlink_zip_bytes() -> bytes:
    """Create a ZIP archive containing a symlink entry."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zinfo = zipfile.ZipInfo("symlink_entry")
        zinfo.create_system = 3  # Unix
        # Set file mode to symlink: 0o120000 | 0o777
        zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(zinfo, "/etc/passwd")
    return buf.getvalue()

def test_valid_zip_upload_and_inspect():
    """Test standard upload of valid project archive."""
    zip_bytes = create_valid_zip_bytes()
    response = client.post(
        "/api/upload-project",
        files={"file": ("my_ai_agent.zip", zip_bytes, "application/zip")}
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert "project_id" in data
    assert data["filename"] == "my_ai_agent.zip"
    assert data["extraction_status"] == "success"
    assert data["extracted_files_count"] >= 4
    assert any("app.py" in ep for ep in data["detected_entrypoints"])
    assert any("test_app.py" in t for t in data["detected_tests"])

    project_id = data["project_id"]

    # Test inspect topology
    info_resp = client.get(f"/api/projects/{project_id}")
    assert info_resp.status_code == 200
    info_data = info_resp.json()
    assert info_data["project_id"] == project_id
    assert len(info_data["tools_discovered"]) >= 1

    # Test analyze project endpoint
    analyze_resp = client.post(
        f"/api/projects/{project_id}/analyze",
        json={"scenario": "recoverable_failure"}
    )
    assert analyze_resp.status_code == 200, analyze_resp.text
    analyze_data = analyze_resp.json()
    assert "run_id" in analyze_data
    assert analyze_data["project_id"] == project_id
    assert analyze_data["status"] == "running"

def test_reject_invalid_extension():
    """Rejects non-zip file extensions."""
    response = client.post(
        "/api/upload-project",
        files={"file": ("malicious.py", b"print('hello')", "text/x-python")}
    )
    assert response.status_code == 400
    assert "Only .zip archives are accepted" in response.json()["detail"]

def test_reject_fake_zip_magic_bytes():
    """Rejects file named .zip but without PK magic bytes."""
    response = client.post(
        "/api/upload-project",
        files={"file": ("corrupt.zip", b"THIS_IS_NOT_A_ZIP_HEADER_DATA", "application/zip")}
    )
    assert response.status_code == 400
    assert "Invalid file signature" in response.json()["detail"]

def test_reject_zip_slip_attack():
    """Detects and rejects ZIP Slip path traversal attempts."""
    zip_bytes = create_zip_slip_bytes()
    response = client.post(
        "/api/upload-project",
        files={"file": ("exploit_slip.zip", zip_bytes, "application/zip")}
    )
    assert response.status_code == 400
    assert "Path traversal" in response.json()["detail"] or "ZIP Slip" in response.json()["detail"]

def test_reject_symlink_entry():
    """Detects and rejects symlink entries inside ZIP archive."""
    zip_bytes = create_symlink_zip_bytes()
    response = client.post(
        "/api/upload-project",
        files={"file": ("symlink_attack.zip", zip_bytes, "application/zip")}
    )
    assert response.status_code == 400
    assert "symlink" in response.json()["detail"].lower()
