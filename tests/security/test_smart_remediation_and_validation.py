"""
Tests for real AST defect detection, non-comment code remediation,
comment-only patch rejection, and pytest-backed validation gate.
"""
import asyncio
import json
from pathlib import Path

from backend.services.analyzer import analyze_python_file
from backend.services.smart_remediator import is_comment_only_patch, synthesize_deterministic_fix


def test_comment_only_patch_is_rejected():
    orig = "def add(a, b):\n    return a + b\n"
    comment_only = "# Fix: handle edge cases\ndef add(a, b):\n    return a + b\n"
    real_fix = "def add(a, b):\n    if a is None or b is None:\n        return 0\n    return a + b\n"

    assert is_comment_only_patch(orig, comment_only) is True
    assert is_comment_only_patch(orig, real_fix) is False


def test_detect_and_fix_all_five_real_defects(tmp_path: Path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    app_py = src_dir / "app.py"
    app_py.write_text(
        "def normalize_name(name: str) -> str:\n"
        "    return name.strip().lower()\n\n"
        "def greet(name: str) -> str:\n"
        "    return normalise_name(name)\n\n"
        "def process_items(items: list) -> list:\n"
        "    out = []\n"
        "    for i in range(len(items) + 1):\n"
        "        out.append(items[i])\n"
        "    return out\n\n"
        "def average(values: list) -> float:\n"
        "    return sum(values) / len(values)\n\n"
        "def safe_divide(a: float, b: float) -> float:\n"
        "    return a / b\n",
        encoding="utf-8",
    )

    cfg_py = src_dir / "config_loader.py"
    cfg_py.write_text(
        "import json\n\n"
        "def load_config(path: str):\n"
        "    with open(path) as f:\n"
        "        return json.load(f)\n",
        encoding="utf-8",
    )

    app_issues = analyze_python_file(app_py, "src/app.py")
    cfg_issues = analyze_python_file(cfg_py, "src/config_loader.py")
    assert len(app_issues) >= 4
    assert len(cfg_issues) >= 1

    # Apply synthesized fixes sequentially to app.py and config_loader.py
    app_text = app_py.read_text(encoding="utf-8")
    for iss in app_issues:
        sol = synthesize_deterministic_fix(iss.__dict__, app_text)
        assert sol["can_fix"] is True
        assert is_comment_only_patch(sol["original_snippet"], sol["patched_snippet"]) is False
        app_text = app_text.replace(sol["original_snippet"], sol["patched_snippet"], 1)
    app_py.write_text(app_text, encoding="utf-8")

    cfg_text = cfg_py.read_text(encoding="utf-8")
    for iss in cfg_issues:
        sol = synthesize_deterministic_fix(iss.__dict__, cfg_text)
        assert sol["can_fix"] is True
        assert is_comment_only_patch(sol["original_snippet"], sol["patched_snippet"]) is False
        cfg_text = cfg_text.replace(sol["original_snippet"], sol["patched_snippet"], 1)
    cfg_py.write_text(cfg_text, encoding="utf-8")

    # Re-analyze and verify 0 remaining issues and actual behavior works!
    assert analyze_python_file(app_py, "src/app.py") == []
    assert analyze_python_file(cfg_py, "src/config_loader.py") == []

    ns = {}
    exec(app_py.read_text(encoding="utf-8"), ns)
    assert ns["greet"](" Alice ") == "alice"
    assert ns["process_items"]([1, 2, 3]) == [1, 2, 3]
    assert ns["average"]([]) == 0.0
    assert ns["safe_divide"](10, 0) == 0.0

    cfg_ns = {}
    exec(cfg_py.read_text(encoding="utf-8"), cfg_ns)
    try:
        cfg_ns["load_config"](str(tmp_path / "missing.json"))
        assert False, "Expected FileNotFoundError"
    except FileNotFoundError:
        pass
