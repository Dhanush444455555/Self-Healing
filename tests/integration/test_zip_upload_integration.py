import io
import zipfile
from fastapi.testclient import TestClient
from backend.main import app

def test_e2e():
    client = TestClient(app)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('agent.py', '''def execute_tool(name: str, payload: dict):
    if name == 'db_query':
        return {'status': 'ok', 'data': [1, 2, 3]}
    return {'status': 'unknown'}
''')
        zf.writestr('services/guardrail.py', 'def sanitize(user_input: str):\n    return user_input\n')
        zf.writestr('tests/test_agent.py', 'def test_tool():\n    assert True\n')

    zip_bytes = buf.getvalue()

    # 1. Upload project
    upload_res = client.post('/api/upload-project', files={'file': ('fintech_agent.zip', zip_bytes, 'application/zip')})
    assert upload_res.status_code == 200, upload_res.text
    data = upload_res.json()
    project_id = data['project_id']
    print(f"Uploaded project: {project_id}, status={data['extraction_status']}, files={data['extracted_files_count']}")

    # 2. Inspect project
    info_res = client.get(f'/api/projects/{project_id}')
    assert info_res.status_code == 200
    info_data = info_res.json()
    print(f"Discovered tools: {[t['name'] for t in info_data['tools_discovered']]}")

    # 3. Analyze project
    analyze_res = client.post(f'/api/projects/{project_id}/analyze', json={'scenario': 'recoverable_failure'})
    assert analyze_res.status_code == 200, analyze_res.text
    run_data = analyze_res.json()
    print(f"Run started: run_id={run_data['run_id']}, project_id={run_data['project_id']}")

    print("END-TO-END VERIFICATION COMPLETED SUCCESSFULLY!")

if __name__ == '__main__':
    test_e2e()
