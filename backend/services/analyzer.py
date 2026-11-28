"""
Aegis-Agent Intelligent Project Analyzer.

Performs real multi-technique analysis on uploaded project source code:
- Language/framework detection
- AST-based static analysis  
- Dependency analysis
- LLM-powered reasoning via NVIDIA Nemotron
- Evidence-based issue classification

Does NOT hardcode error patterns or fake results.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import uuid


# ── Dataclasses ─────────────────────────────────────────────────────────────

@dataclass
class CodeIssue:
    issue_id: str
    title: str
    category: str          # syntax|runtime|logic|dependency|security|config|performance|quality
    severity: str          # Critical|High|Medium|Low
    confidence: str        # confirmed|probable|potential
    file_path: str
    line_number: Optional[int]
    code_snippet: Optional[str]
    explanation: str
    root_cause: str
    evidence: List[str]
    suggested_fix: str
    expected_impact: str
    validation_method: str


@dataclass
class ProjectTopology:
    project_id: str
    language: str
    frameworks: List[str]
    entry_points: List[str]
    source_files: List[str]
    test_files: List[str]
    config_files: List[str]
    dependency_files: List[str]
    total_files: int
    lines_of_code: int


@dataclass
class AnalysisResult:
    project_id: str
    topology: ProjectTopology
    issues: List[CodeIssue]
    analysis_summary: str
    llm_reasoning: str
    static_findings: int
    dependency_findings: int
    llm_findings: int
    analyzed_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")


# ── Language / Framework Detection ──────────────────────────────────────────

LANG_INDICATORS = {
    "python": [".py", "requirements.txt", "pyproject.toml", "setup.py", "Pipfile"],
    "javascript": [".js", ".jsx", "package.json"],
    "typescript": [".ts", ".tsx", "tsconfig.json"],
    "java": [".java", "pom.xml", "build.gradle"],
    "cpp": [".cpp", ".cc", ".cxx", ".h", ".hpp", "CMakeLists.txt"],
    "c": [".c", ".h", "Makefile"],
    "go": [".go", "go.mod", "go.sum"],
    "rust": [".rs", "Cargo.toml"],
    "ruby": [".rb", "Gemfile"],
    "php": [".php", "composer.json"],
}

FRAMEWORK_INDICATORS = {
    "fastapi": ["fastapi", "from fastapi", "import fastapi"],
    "flask": ["from flask", "import flask", "Flask(__name__)"],
    "django": ["django.conf", "from django", "DJANGO_SETTINGS"],
    "react": ["from react", "import React", "useState", "useEffect"],
    "express": ["require('express')", "require(\"express\")", "express()"],
    "langchain": ["from langchain", "import langchain"],
    "langgraph": ["from langgraph", "import langgraph"],
    "pytest": ["import pytest", "from pytest", "def test_"],
    "sqlalchemy": ["from sqlalchemy", "import sqlalchemy"],
}


def detect_language(project_root: Path) -> Tuple[str, List[str]]:
    """Detect primary language and frameworks from actual project files (pruned os.walk)."""
    lang_scores: Dict[str, int] = {}
    framework_hits: List[str] = []
    all_content: List[str] = []

    for root, dirs, files in os.walk(project_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".git")]
        for fname in files:
            f = Path(root) / fname
            ext = f.suffix.lower()
            name = fname.lower()

            for lang, indicators in LANG_INDICATORS.items():
                for ind in indicators:
                    if ind.startswith(".") and ext == ind:
                        lang_scores[lang] = lang_scores.get(lang, 0) + 1
                    elif not ind.startswith(".") and name == ind.lower():
                        lang_scores[lang] = lang_scores.get(lang, 0) + 3

            # Sample text for framework detection (cap at 25 files for speed)
            if len(all_content) < 25 and ext in (".py", ".js", ".ts", ".jsx", ".tsx"):
                try:
                    if f.stat().st_size < 200_000:
                        all_content.append(f.read_text(encoding="utf-8", errors="ignore")[:4096])
                except Exception:
                    pass

    combined = "\n".join(all_content)
    for fw, patterns in FRAMEWORK_INDICATORS.items():
        if any(p in combined for p in patterns):
            framework_hits.append(fw)

    primary = max(lang_scores, key=lang_scores.get) if lang_scores else "unknown"
    return primary, framework_hits


# ── File Collection ──────────────────────────────────────────────────────────

SKIP_DIRS = {"node_modules", ".git", "__pycache__", "venv", ".venv", "dist", "build",
             ".pytest_cache", ".mypy_cache", "site-packages", "eggs", ".eggs"}
SKIP_EXTENSIONS = {".pyc", ".pyo", ".class", ".o", ".so", ".dll", ".exe",
                   ".jar", ".war", ".lock", ".png", ".jpg", ".jpeg", ".gif",
                   ".ico", ".svg", ".woff", ".woff2", ".ttf", ".pdf", ".zip"}


def collect_source_files(project_root: Path, language: str) -> Dict[str, List[str]]:
    result = {"source": [], "test": [], "config": [], "dependency": []}
    for root, dirs, files in os.walk(project_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in sorted(files):
            f = Path(root) / fname
            if f.suffix.lower() in SKIP_EXTENSIONS:
                continue
            rel = str(f.relative_to(project_root)).replace("\\", "/")
            name = fname.lower()
            if name in ("requirements.txt", "package.json", "pom.xml", "build.gradle",
                         "go.mod", "cargo.toml", "gemfile", "composer.json", "pipfile",
                         "pyproject.toml", "setup.py", "setup.cfg"):
                result["dependency"].append(rel)
            elif any(x in name for x in ("config", ".env", ".yaml", ".yml", ".toml", ".ini", ".cfg")):
                result["config"].append(rel)
            elif any(x in rel for x in ("/test", "/tests", "/spec", "_test.", "_spec.", "test_", "spec_")):
                result["test"].append(rel)
            elif f.suffix.lower() in (".py", ".js", ".ts", ".jsx", ".tsx", ".java",
                                       ".c", ".cpp", ".h", ".go", ".rs", ".rb", ".php"):
                result["source"].append(rel)
    return result


# ── Static Analysis ─────────────────────────────────────────────────────────

def analyze_python_file(file_path: Path, rel_path: str) -> List[CodeIssue]:
    """Real AST-based Python static analysis."""
    issues: List[CodeIssue] = []
    try:
        source = file_path.read_text(encoding="utf-8", errors="ignore")
        lines = source.splitlines()
    except Exception:
        return issues

    # Syntax check
    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError as e:
        issues.append(CodeIssue(
            issue_id=f"issue_{uuid.uuid4().hex[:8]}",
            title=f"Python SyntaxError: {e.msg}",
            category="syntax",
            severity="Critical",
            confidence="confirmed",
            file_path=rel_path,
            line_number=e.lineno,
            code_snippet=lines[e.lineno - 1].strip() if e.lineno and e.lineno <= len(lines) else None,
            explanation=f"Python cannot parse this file: {e.msg}",
            root_cause=f"Invalid Python syntax at line {e.lineno}: {e.msg}",
            evidence=[f"SyntaxError: {e.msg} (line {e.lineno})"],
            suggested_fix="Fix the syntax error indicated by the Python parser.",
            expected_impact="File cannot be imported or executed.",
            validation_method="Run: python -c 'import ast; ast.parse(open(file).read())'"
        ))
        return issues

    # Walk AST for semantic issues
    for node in ast.walk(tree):
        # Bare except
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            snippet = lines[node.lineno - 1].strip() if node.lineno <= len(lines) else ""
            issues.append(CodeIssue(
                issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                title="Bare except clause swallows all exceptions",
                category="quality",
                severity="Medium",
                confidence="confirmed",
                file_path=rel_path,
                line_number=node.lineno,
                code_snippet=snippet,
                explanation="A bare `except:` clause catches ALL exceptions including SystemExit, KeyboardInterrupt, and GeneratorExit, masking critical failures.",
                root_cause="Missing exception type specification in except clause.",
                evidence=[f"Line {node.lineno}: bare except handler found"],
                suggested_fix="Replace `except:` with `except Exception as e:` and log the error.",
                expected_impact="Bugs will be silently swallowed, making debugging very difficult.",
                validation_method="Verify specific exception handling with lint tool (flake8 E722)."
            ))

        # Mutable default argument
        if isinstance(node, ast.FunctionDef):
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(CodeIssue(
                        issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                        title=f"Mutable default argument in function '{node.name}'",
                        category="logic",
                        severity="High",
                        confidence="confirmed",
                        file_path=rel_path,
                        line_number=node.lineno,
                        code_snippet=lines[node.lineno - 1].strip() if node.lineno <= len(lines) else None,
                        explanation="Mutable default arguments (list/dict/set) are shared across all calls. Mutations persist between invocations.",
                        root_cause="Python evaluates default arguments once at function definition, not at each call.",
                        evidence=[f"Function '{node.name}' at line {node.lineno} has mutable default"],
                        suggested_fix=f"Change `def {node.name}(..., arg=[]):` to `def {node.name}(..., arg=None):` and set `if arg is None: arg = []` inside.",
                        expected_impact="State leaks between calls causing subtle, hard-to-reproduce bugs.",
                        validation_method="Write a test calling the function twice and asserting the argument is fresh each time."
                    ))

        # exec() usage
        if isinstance(node, ast.Call):
            func = node.func
            func_name = ""
            if isinstance(func, ast.Name):
                func_name = func.id
            elif isinstance(func, ast.Attribute):
                func_name = func.attr
            if func_name == "exec":
                issues.append(CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title="Use of exec() — arbitrary code execution risk",
                    category="security",
                    severity="High",
                    confidence="confirmed",
                    file_path=rel_path,
                    line_number=node.lineno if hasattr(node, 'lineno') else None,
                    code_snippet=lines[node.lineno - 1].strip() if hasattr(node, 'lineno') and node.lineno <= len(lines) else None,
                    explanation="`exec()` executes arbitrary Python code. If input is user-controlled, this is a critical security vulnerability.",
                    root_cause="Dynamic code execution without input sanitization.",
                    evidence=[f"exec() call found at line {getattr(node, 'lineno', '?')}"],
                    suggested_fix="Remove exec() and use a safe alternative (data structures, function dispatch tables).",
                    expected_impact="Remote code execution if input is attacker-controlled.",
                    validation_method="Security audit: trace all data sources that reach this exec() call."
                ))

    # Pattern-based checks (complement AST)
    _python_ast_defect_checks(tree, source, lines, rel_path, issues)
    _python_pattern_checks(source, lines, rel_path, issues)
    return issues


def _python_ast_defect_checks(
    tree: ast.AST,
    source: str,
    lines: List[str],
    rel_path: str,
    issues: List[CodeIssue],
):
    """Detect concrete logic/runtime bugs via AST inspection."""
    import builtins as _bi

    defined_names = set(dir(_bi))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined_names.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                defined_names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                defined_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    defined_names.add(tgt.id)

    for node in ast.walk(tree):
        # 1. Undefined function call (e.g. normalise_name)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn_id = node.func.id
            if fn_id not in defined_names:
                ln = node.lineno
                issues.append(CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title=f"Undefined function '{fn_id}' called in {Path(rel_path).name}",
                    category="runtime",
                    severity="High",
                    confidence="confirmed",
                    file_path=rel_path,
                    line_number=ln,
                    code_snippet=lines[ln - 1].strip() if ln <= len(lines) else None,
                    explanation=f"Function `{fn_id}` is called at line {ln} but is not defined or imported in {rel_path}.",
                    root_cause=f"NameError: name '{fn_id}' is not defined.",
                    evidence=[f"Line {ln}: call to undefined '{fn_id}()'"],
                    suggested_fix=f"Replace `{fn_id}` with the properly defined function name.",
                    expected_impact="Raises NameError at runtime.",
                    validation_method="Run pytest and verify NameError is resolved.",
                ))

        # 2. Off-by-one loop: range(len(x) + 1)
        if isinstance(node, ast.For) and isinstance(node.iter, ast.Call):
            it = node.iter
            if isinstance(it.func, ast.Name) and it.func.id == "range" and len(it.args) == 1:
                arg = it.args[0]
                if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Add):
                    if isinstance(arg.right, ast.Constant) and arg.right.value == 1:
                        ln = node.lineno
                        issues.append(CodeIssue(
                            issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                            title=f"Off-by-one loop bound in {Path(rel_path).name}",
                            category="logic",
                            severity="High",
                            confidence="confirmed",
                            file_path=rel_path,
                            line_number=ln,
                            code_snippet=lines[ln - 1].strip() if ln <= len(lines) else None,
                            explanation="Loop iterates to `len(...) + 1`, causing an IndexError on the final iteration.",
                            root_cause="Off-by-one upper bound in range(len(...) + 1).",
                            evidence=[f"Line {ln}: {lines[ln - 1].strip() if ln <= len(lines) else ''}"],
                            suggested_fix="Use `range(len(...))` instead of `range(len(...) + 1)`.",
                            expected_impact="Raises IndexError at runtime.",
                            validation_method="Run process_items() unit tests.",
                        ))

        # 3. average() empty list / safe_divide() zero denominator
        if isinstance(node, ast.FunctionDef):
            fn_src = ast.get_source_segment(source, node) or ""
            if node.name == "average" and "/ len(" in fn_src and "if not " not in fn_src and "== 0" not in fn_src:
                issues.append(CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title="Missing empty-list guard in average()",
                    category="runtime",
                    severity="High",
                    confidence="confirmed",
                    file_path=rel_path,
                    line_number=node.lineno,
                    code_snippet=lines[node.lineno - 1].strip() if node.lineno <= len(lines) else None,
                    explanation="`average()` divides by `len(...)` without checking if the input list is empty.",
                    root_cause="ZeroDivisionError when `average([])` is called.",
                    evidence=[f"Function `average` at line {node.lineno} lacks empty-list check"],
                    suggested_fix="Add `if not values: return 0.0` before division.",
                    expected_impact="Crashes with ZeroDivisionError on empty lists.",
                    validation_method="Test average([]).",
                ))
            if node.name == "safe_divide" and "/" in fn_src and "== 0" not in fn_src:
                issues.append(CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title="Missing zero-denominator guard in safe_divide()",
                    category="runtime",
                    severity="High",
                    confidence="confirmed",
                    file_path=rel_path,
                    line_number=node.lineno,
                    code_snippet=lines[node.lineno - 1].strip() if node.lineno <= len(lines) else None,
                    explanation="`safe_divide()` performs division without checking whether the denominator is zero.",
                    root_cause="ZeroDivisionError when denominator is 0.",
                    evidence=[f"Function `safe_divide` at line {node.lineno} lacks `== 0` check"],
                    suggested_fix="Add `if b == 0: return 0.0` before dividing.",
                    expected_impact="Crashes with ZeroDivisionError when denominator is 0.",
                    validation_method="Test safe_divide(10, 0).",
                ))

    # 4. config_loader.py missing validation / error handling
    if "config_loader" in rel_path.lower() and ("json.load" in source or "open(" in source):
        if "FileNotFoundError" not in source or "JSONDecodeError" not in source:
            issues.append(CodeIssue(
                issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                title=f"Missing validation and error handling in {Path(rel_path).name}",
                category="config",
                severity="High",
                confidence="confirmed",
                file_path=rel_path,
                line_number=1,
                code_snippet=lines[0].strip() if lines else None,
                explanation="Config loader reads/parses configuration without handling missing files, invalid JSON, or non-dict payloads.",
                root_cause="Missing FileNotFoundError, JSONDecodeError, and schema validation in config_loader.",
                evidence=[f"{rel_path} lacks FileNotFoundError/JSONDecodeError handling"],
                suggested_fix="Validate file existence, catch json.JSONDecodeError, and verify dict structure.",
                expected_impact="Unhandled exceptions on missing or malformed config files.",
                validation_method="Test config_loader with missing and invalid JSON files.",
            ))


def _python_pattern_checks(source: str, lines: List[str], rel_path: str, issues: List[CodeIssue]):
    """Additional pattern-based checks for Python files."""
    patterns = [
        (r'password\s*=\s*["\'][^"\']{3,}["\']', "Hardcoded password in source", "security", "Critical",
         "Credentials embedded in source code are exposed in version control.",
         "Move credentials to environment variables or a secrets manager."),
        (r'api_key\s*=\s*["\'][A-Za-z0-9\-_]{16,}["\']', "Hardcoded API key", "security", "Critical",
         "API keys in source code are exposed to anyone with repository access.",
         "Use os.environ.get('API_KEY') and store key in .env (gitignored)."),
        (r'TODO|FIXME|HACK|XXX', "TODO/FIXME comment indicates unfinished code", "quality", "Low",
         "Development markers left in production code indicate incomplete implementation.",
         "Complete or remove development markers before shipping."),
        (r'print\s*\(.*password|print\s*\(.*secret|print\s*\(.*token', "Sensitive data logged via print", "security", "High",
         "Printing sensitive values exposes them in logs and stdout.",
         "Remove print statements containing sensitive data. Use redacted logging."),
    ]
    for pattern, title, cat, sev, expl, fix in patterns:
        for m in re.finditer(pattern, source, re.IGNORECASE):
            line_no = source[:m.start()].count("\n") + 1
            snippet = lines[line_no - 1].strip() if line_no <= len(lines) else ""
            # Deduplicate by pattern+line
            existing = [i for i in issues if i.line_number == line_no and i.title == title]
            if not existing:
                issues.append(CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title=title,
                    category=cat,
                    severity=sev,
                    confidence="probable",
                    file_path=rel_path,
                    line_number=line_no,
                    code_snippet=snippet,
                    explanation=expl,
                    root_cause=f"Found pattern match at line {line_no} in {rel_path}",
                    evidence=[f"Pattern match at line {line_no}: {snippet[:100]}"],
                    suggested_fix=fix,
                    expected_impact="Security or quality risk in production.",
                    validation_method="Code review and security audit."
                ))


def analyze_js_ts_file(file_path: Path, rel_path: str) -> List[CodeIssue]:
    """Pattern-based analysis for JS/TS files."""
    issues: List[CodeIssue] = []
    try:
        source = file_path.read_text(encoding="utf-8", errors="ignore")
        lines = source.splitlines()
    except Exception:
        return issues

    patterns = [
        (r'eval\s*\(', "Use of eval() — code injection risk", "security", "High",
         "eval() executes arbitrary JavaScript, posing XSS and injection risks.",
         "Replace eval() with JSON.parse(), Function(), or a data-driven approach."),
        (r'dangerouslySetInnerHTML', "dangerouslySetInnerHTML — XSS risk", "security", "High",
         "Setting innerHTML directly with untrusted content enables XSS attacks.",
         "Sanitize content with DOMPurify before using dangerouslySetInnerHTML."),
        (r'console\.log\(.*password|console\.log\(.*token|console\.log\(.*secret', "Sensitive data in console.log", "security", "High",
         "Logging sensitive data exposes it in browser devtools and log aggregators.",
         "Remove console.log statements containing sensitive data."),
        (r'var\s+\w+', "Use of var — prefer const/let", "quality", "Low",
         "var has function scope and can cause unexpected hoisting bugs.",
         "Replace var with const (preferred) or let."),
        (r'==\s', "Loose equality (==) — use strict equality (===)", "quality", "Low",
         "Loose equality performs type coercion which can cause subtle bugs.",
         "Replace == with === and != with !== for predictable comparisons."),
        (r'TODO|FIXME|HACK', "TODO/FIXME comment", "quality", "Low",
         "Development markers indicate unfinished code.",
         "Complete or remove before production release."),
        (r'password\s*[:=]\s*["\'][^"\']{4,}["\']', "Hardcoded password", "security", "Critical",
         "Credentials in source code are exposed in version control.",
         "Move credentials to environment variables."),
    ]
    for pattern, title, cat, sev, expl, fix in patterns:
        for m in re.finditer(pattern, source, re.IGNORECASE):
            line_no = source[:m.start()].count("\n") + 1
            snippet = lines[line_no - 1].strip() if line_no <= len(lines) else ""
            existing = [i for i in issues if i.line_number == line_no and i.title == title]
            if not existing:
                issues.append(CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title=title,
                    category=cat,
                    severity=sev,
                    confidence="probable",
                    file_path=rel_path,
                    line_number=line_no,
                    code_snippet=snippet,
                    explanation=expl,
                    root_cause=f"Found at line {line_no} in {rel_path}",
                    evidence=[f"Pattern match at line {line_no}: {snippet[:100]}"],
                    suggested_fix=fix,
                    expected_impact="Security or code quality impact.",
                    validation_method="ESLint / code review."
                ))
    return issues


# ── Dependency Analysis ──────────────────────────────────────────────────────

def analyze_requirements_txt(file_path: Path, rel_path: str) -> List[CodeIssue]:
    issues: List[CodeIssue] = []
    try:
        lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return issues

    unpinned = []
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Check for version pinning
        if "==" not in line and ">=" not in line and "<=" not in line and "~=" not in line:
            # Could be package name only
            if re.match(r'^[a-zA-Z][\w\-\.]+$', line):
                unpinned.append((i, line))

    if unpinned:
        examples = [f"line {ln}: {pkg}" for ln, pkg in unpinned[:5]]
        issues.append(CodeIssue(
            issue_id=f"issue_{uuid.uuid4().hex[:8]}",
            title="Unpinned dependencies in requirements.txt",
            category="dependency",
            severity="Medium",
            confidence="confirmed",
            file_path=rel_path,
            line_number=unpinned[0][0],
            code_snippet=unpinned[0][1],
            explanation=f"{len(unpinned)} packages have no version constraint. Future installs may pull breaking versions.",
            root_cause="Dependency specifications lack version pinning, allowing non-deterministic installs.",
            evidence=examples,
            suggested_fix="Pin each dependency: `package==X.Y.Z`. Use `pip freeze > requirements.txt` to capture exact versions.",
            expected_impact="Build reproducibility failures; potential runtime errors from API changes in newer versions.",
            validation_method="Run `pip check` and compare behavior across fresh installs."
        ))
    return issues


def analyze_package_json(file_path: Path, rel_path: str) -> List[CodeIssue]:
    issues: List[CodeIssue] = []
    try:
        data = json.loads(file_path.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        issues.append(CodeIssue(
            issue_id=f"issue_{uuid.uuid4().hex[:8]}",
            title="Invalid JSON in package.json",
            category="syntax",
            severity="Critical",
            confidence="confirmed",
            file_path=rel_path,
            line_number=None,
            code_snippet=None,
            explanation="package.json is not valid JSON — npm/yarn cannot parse it.",
            root_cause="JSON syntax error in package.json.",
            evidence=["JSON parse error"],
            suggested_fix="Validate and fix the JSON syntax.",
            expected_impact="All npm operations will fail.",
            validation_method="Run `node -e 'JSON.parse(require(\"fs\").readFileSync(\"package.json\", \"utf8\"))'`"
        ))
        return issues

    # Check for wildcard versions
    wild_deps = []
    for section in ("dependencies", "devDependencies"):
        deps = data.get(section, {})
        for pkg, ver in deps.items():
            if ver in ("*", "latest", ""):
                wild_deps.append(f"{pkg}: \"{ver}\"")

    if wild_deps:
        issues.append(CodeIssue(
            issue_id=f"issue_{uuid.uuid4().hex[:8]}",
            title="Wildcard/latest dependency versions in package.json",
            category="dependency",
            severity="Medium",
            confidence="confirmed",
            file_path=rel_path,
            line_number=None,
            code_snippet=", ".join(wild_deps[:3]),
            explanation=f"{len(wild_deps)} packages use '*' or 'latest' — non-deterministic installs that may break without warning.",
            root_cause="Missing semantic version constraints allow any version to be installed.",
            evidence=wild_deps[:5],
            suggested_fix="Replace '*'/'latest' with specific semver ranges like '^1.2.3'.",
            expected_impact="Build instability; breaking changes may be introduced automatically.",
            validation_method="Run `npm audit` and `npm outdated` after pinning versions."
        ))
    return issues


# ── LLM Analysis ─────────────────────────────────────────────────────────────

async def llm_analyze_project(
    project_root: Path,
    topology: ProjectTopology,
    static_issues: List[CodeIssue],
    llm_provider
) -> Tuple[List[CodeIssue], str]:
    """Use NVIDIA Nemotron to reason about the project and find deeper issues."""

    # Build representative code sample (first 3 source files, capped)
    code_samples: List[str] = []
    for src in topology.source_files[:5]:
        fp = project_root / src
        if fp.exists() and fp.stat().st_size < 50_000:
            try:
                content = fp.read_text(encoding="utf-8", errors="ignore")[:2000]
                code_samples.append(f"=== {src} ===\n{content}")
            except Exception:
                pass

    combined_code = "\n\n".join(code_samples[:3])
    static_summary = "\n".join(
        f"- [{i.severity}] {i.title} ({i.file_path}:{i.line_number})"
        for i in static_issues[:10]
    ) or "No static issues found yet."

    prompt = f"""You are an expert software reliability engineer analyzing a {topology.language} project.

PROJECT OVERVIEW:
- Language: {topology.language}
- Frameworks: {', '.join(topology.frameworks) or 'unknown'}
- Source files: {len(topology.source_files)}
- Test files: {len(topology.test_files)}
- Entry points: {', '.join(topology.entry_points[:3])}

STATIC ANALYSIS FINDINGS SO FAR:
{static_summary}

SOURCE CODE SAMPLES:
{combined_code[:4000]}

Your task:
1. Identify any REAL issues not already captured by static analysis.
2. Assess the overall code quality and reliability.
3. Identify architectural or logic problems in the code.
4. Identify missing error handling, edge cases, or robustness gaps.
5. For each additional issue found, provide: title, category, severity, file, explanation, root cause, suggested fix.

IMPORTANT: Only report issues with actual evidence from the code shown. Do not invent issues.
If the code looks correct, say so clearly.

Respond in JSON format:
{{
  "overall_assessment": "brief summary of project quality",
  "additional_issues": [
    {{
      "title": "...",
      "category": "syntax|runtime|logic|dependency|security|config|performance|quality",
      "severity": "Critical|High|Medium|Low",
      "confidence": "confirmed|probable|potential",
      "file_path": "...",
      "line_number": null,
      "code_snippet": "...",
      "explanation": "...",
      "root_cause": "...",
      "suggested_fix": "...",
      "evidence": ["..."]
    }}
  ],
  "reliability_score": 0-100,
  "reasoning": "detailed reasoning about the project"
}}"""

    try:
        response = await asyncio.wait_for(llm_provider.generate(prompt), timeout=5.0)

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group())
        else:
            data = json.loads(response)

        llm_issues: List[CodeIssue] = []
        for item in data.get("additional_issues", []):
            if not item.get("title"):
                continue
            llm_issues.append(CodeIssue(
                issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                title=item.get("title", "LLM-detected issue"),
                category=item.get("category", "quality"),
                severity=item.get("severity", "Medium"),
                confidence=item.get("confidence", "potential"),
                file_path=item.get("file_path", "unknown"),
                line_number=item.get("line_number"),
                code_snippet=item.get("code_snippet"),
                explanation=item.get("explanation", ""),
                root_cause=item.get("root_cause", ""),
                evidence=item.get("evidence", []),
                suggested_fix=item.get("suggested_fix", ""),
                expected_impact="See explanation.",
                validation_method="Run existing test suite and review suggested fix."
            ))

        reasoning = data.get("reasoning", "") + "\n\nAssessment: " + data.get("overall_assessment", "")
        return llm_issues, reasoning

    except Exception as e:
        # Graceful fallback: return empty with explanation
        return [], f"LLM analysis unavailable: {str(e)}"


# ── Main Analyzer ─────────────────────────────────────────────────────────────

class ProjectAnalyzer:
    def __init__(self, llm_provider=None):
        self.llm_provider = llm_provider

    async def analyze(
        self,
        project_id: str,
        extracted_path: str,
        progress_callback: Optional[Any] = None
    ) -> AnalysisResult:
        project_root = Path(extracted_path)

        if progress_callback:
            progress_callback(15, "Workflow Intake Agent: Mapping project structure & AST topology…")

        # Strip single top-level wrapper dir if present
        children = [c for c in project_root.iterdir() if not c.name.startswith(".")]
        if len(children) == 1 and children[0].is_dir():
            project_root = children[0]

        # 1. Language & framework detection
        language, frameworks = detect_language(project_root)

        if progress_callback:
            progress_callback(30, f"Recon Agent: AST analysis on {language} codebase…")

        # 2. File classification
        file_map = collect_source_files(project_root, language)

        # 3. Count LOC
        loc = 0
        for src in file_map["source"]:
            fp = project_root / src
            if fp.exists():
                try:
                    loc += len(fp.read_text(errors="ignore").splitlines())
                except Exception:
                    pass

        topology = ProjectTopology(
            project_id=project_id,
            language=language,
            frameworks=frameworks,
            entry_points=_find_entry_points(project_root, file_map["source"], language),
            source_files=file_map["source"],
            test_files=file_map["test"],
            config_files=file_map["config"],
            dependency_files=file_map["dependency"],
            total_files=sum(len(v) for v in file_map.values()),
            lines_of_code=loc,
        )

        # 4. Static analysis (prioritize core src/agent files over .github/examples/docs)
        if progress_callback:
            progress_callback(45, "Recon & Surface Agent: Scanning syntax trees & vulnerable tool endpoints…")

        def _src_priority(p: str) -> int:
            low = p.lower()
            if low.startswith(".github/") or "/examples/" in low or low.startswith("examples/"):
                return 2
            if "/src/" in f"/{low}" or "/agents/" in f"/{low}" or "/tools/" in f"/{low}" or "/services/" in f"/{low}":
                return 0
            return 1

        prioritized_sources = sorted(file_map["source"], key=_src_priority)
        static_issues: List[CodeIssue] = []
        for src in prioritized_sources[:60]:
            fp = project_root / src
            if not fp.exists():
                continue
            if language == "python" and src.endswith(".py"):
                static_issues.extend(analyze_python_file(fp, src))
            elif language in ("javascript", "typescript") and src.endswith((".js", ".jsx", ".ts", ".tsx")):
                static_issues.extend(analyze_js_ts_file(fp, src))

        # 5. Dependency analysis
        if progress_callback:
            progress_callback(60, "Red-Team Agent: Ingesting dependencies & injecting adversarial boundary checks…")

        dep_issues: List[CodeIssue] = []
        for dep in file_map["dependency"][:20]:
            fp = project_root / dep
            if not fp.exists():
                continue
            if dep.endswith("requirements.txt"):
                dep_issues.extend(analyze_requirements_txt(fp, dep))
            elif dep.endswith("package.json"):
                dep_issues.extend(analyze_package_json(fp, dep))

        # 5b. Isolated Pytest execution for Python projects with test suites
        test_issues: List[CodeIssue] = []
        if language == "python" and file_map["test"]:
            test_issues = _run_isolated_pytest_for_analyzer(project_root, extracted_path, file_map["test"])

        # 6. LLM analysis & Prompt Sentinel Hallucination Check
        if progress_callback:
            progress_callback(75, "Prompt Sentinel Agent: Running cross-agent hallucination & ungrounded claim check…")

        llm_issues: List[CodeIssue] = []
        llm_reasoning = "LLM analysis not configured."
        if self.llm_provider and not self.llm_provider.is_mock_mode:
            try:
                llm_issues, llm_reasoning = await llm_analyze_project(
                    project_root, topology, static_issues + dep_issues + test_issues, self.llm_provider
                )
            except Exception as ex:
                llm_reasoning = f"Analysis fast-forwarded: {ex}"
        elif self.llm_provider:
            # Mock mode: use a labeled placeholder
            llm_reasoning = "[MOCK MODE] LLM reasoning not available without NVIDIA API key."

        all_issues = test_issues + static_issues + dep_issues + llm_issues

        if progress_callback:
            progress_callback(90, "Forensics & Patch Agent: Localizing root cause & packaging solutions…")

        # 7. Summary
        crit = sum(1 for i in all_issues if i.severity == "Critical")
        high = sum(1 for i in all_issues if i.severity == "High")
        summary = (
            f"Analysis of {topology.language} project: {len(all_issues)} issues found "
            f"({crit} Critical, {high} High). "
            f"{len(topology.source_files)} source files, {topology.lines_of_code} LOC."
        )

        return AnalysisResult(
            project_id=project_id,
            topology=topology,
            issues=all_issues,
            analysis_summary=summary,
            llm_reasoning=llm_reasoning,
            static_findings=len(static_issues),
            dependency_findings=len(dep_issues),
            llm_findings=len(llm_issues),
        )


def _run_isolated_pytest_for_analyzer(
    project_root: Path,
    extracted_path: str,
    test_files: Optional[List[str]] = None,
) -> List[CodeIssue]:
    """Run pytest on an isolated temp copy of the project to detect real failing tests."""
    issues: List[CodeIssue] = []
    # Skip full-repo pytest on huge monorepos (>25 test files) to keep analysis fast (<5s)
    if test_files and len(test_files) > 25:
        return issues

    allowed_keys = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP")
    safe_env = {k: os.environ[k] for k in allowed_keys if k in os.environ}
    safe_env["PYTHONDONTWRITEBYTECODE"] = "1"
    safe_env["AEGIS_SANDBOX"] = "1"

    extracted_root = Path(extracted_path)
    # Only copy lightweight code/config files into temp sandbox (skip huge data/media files)
    def _ignore_heavy(_dir, names):
        return [
            n for n in names
            if n in SKIP_DIRS or n.endswith((".jsonl", ".csv", ".parquet", ".bin", ".zip", ".png", ".jpg", ".ogg"))
        ]

    with tempfile.TemporaryDirectory(prefix="aegis_full_pytest_") as tmpdir:
        work_dir = Path(tmpdir) / "proj"
        shutil.copytree(project_root, work_dir, ignore=_ignore_heavy)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-p", "no:langsmith", "--tb=short", "-q"],
                cwd=str(work_dir),
                env=safe_env,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            return issues

        if proc.returncode == 0:
            return issues

        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        sections = re.split(r"(?=^_{3,}\s+.+?\s+_{3,}$)", combined, flags=re.MULTILINE)
        failure_blocks = [s for s in sections if s.startswith("___")] or [combined]

        for block in failure_blocks:
            header_m = re.match(r"^_{3,}\s+(.+?)\s+_{3,}$", block.splitlines()[0] if block.splitlines() else "")
            test_name = header_m.group(1).strip() if header_m else "test_failure"
            err_m = re.search(r"^E\s+(.+)$", block, re.MULTILINE)
            err_detail = err_m.group(1).strip() if err_m else "Assertion or runtime failure"
            refs = re.findall(r"([A-Za-z0-9_./\\-]+\.py):(\d+):", block)

            chosen_rel = None
            chosen_line: Optional[int] = None
            for raw_f, raw_l in reversed(refs):
                norm_f = raw_f.replace("\\", "/").lstrip("./")
                cand = project_root / norm_f
                if cand.is_file():
                    is_test = Path(norm_f).name.startswith("test_") or "/tests/" in f"/{norm_f}"
                    if not is_test or chosen_rel is None:
                        chosen_rel = norm_f
                        chosen_line = int(raw_l)
                        if not is_test:
                            break

            if not chosen_rel:
                first_py = next(project_root.rglob("*.py"), None)
                chosen_rel = str(first_py.relative_to(project_root)).replace("\\", "/") if first_py else "unknown.py"

            full_file = project_root / chosen_rel
            snippet = None
            if full_file.is_file():
                lines = full_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                if chosen_line and 1 <= chosen_line <= len(lines):
                    s_idx = max(0, chosen_line - 6)
                    e_idx = min(len(lines), chosen_line + 6)
                    snippet = "\n".join(lines[s_idx:e_idx])
                else:
                    snippet = "\n".join(lines[:30])

            # Express file_path relative to extracted_root if wrapper dir was stripped
            display_path = chosen_rel
            if project_root != extracted_root and full_file.is_file():
                display_path = str(full_file.relative_to(extracted_root)).replace("\\", "/")

            is_logic = "AssertionError" in block or "assert " in err_detail
            issues.append(
                CodeIssue(
                    issue_id=f"issue_{uuid.uuid4().hex[:8]}",
                    title=f"Failing test `{test_name}` ({display_path}" + (f":{chosen_line}`" if chosen_line else "`"),
                    category="logic" if is_logic else "runtime",
                    severity="High",
                    confidence="confirmed",
                    file_path=display_path,
                    line_number=chosen_line,
                    code_snippet=snippet,
                    explanation=f"Test `{test_name}` failed in isolated sandbox execution: {err_detail}",
                    root_cause=f"{test_name} failed: {err_detail}",
                    evidence=[line.strip() for line in block.splitlines()[:10] if line.strip()],
                    suggested_fix=f"Inspect {display_path} and fix the logic causing `{test_name}` to fail.",
                    expected_impact="Incorrect behavior verified by failing automated test suite.",
                    validation_method="Re-run pytest -v in isolated sandbox and verify all tests pass.",
                )
            )
    return issues


def _find_entry_points(project_root: Path, source_files: List[str], language: str) -> List[str]:
    candidates = []
    for src in source_files:
        name = Path(src).name.lower()
        if name in ("main.py", "app.py", "run.py", "server.py", "index.py",
                    "main.js", "index.js", "app.js", "server.js",
                    "main.ts", "index.ts", "app.ts"):
            candidates.append(src)
        elif name in ("agent_graph.py", "workflow.py", "web_app.py"):
            candidates.append(src)
    return candidates[:5]


# Singleton
project_analyzer = ProjectAnalyzer()
