"""T4 标准声明三级优先级（AC-3）+ T5 证据提取"""
from app.standard.declaration import resolve_standard


def test_level1_explicit_config_wins(tmp_path):
    (tmp_path / ".commit-review.yaml").write_text(
        "checks:\n  - name: custom\n    cmd: echo explicit\n", encoding="utf-8"
    )
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    checks, source, _ = resolve_standard(tmp_path)
    assert source == "explicit"
    assert checks[0]["cmd"] == "echo explicit"


def test_level2_probe_python(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    checks, source, _ = resolve_standard(tmp_path)
    assert source == "probe"
    assert any(c["cmd"].startswith("ruff") for c in checks)


def test_level2_probe_node(tmp_path):
    (tmp_path / "package.json").write_text("{}", encoding="utf-8")
    checks, source, _ = resolve_standard(tmp_path)
    assert source == "probe"
    assert any("npm" in c["cmd"] for c in checks)


def test_level3_ai_fallback_when_no_signals(tmp_path):
    checks, source, _ = resolve_standard(tmp_path)
    assert source == "ai_fallback"
    assert checks  # 兜底也必须产出可执行检查


def test_evidence_extraction():
    from app.evaluators.l1_tools import extract_evidence

    output = (
        "ai_module.py:4:8: F841 local variable 'unused_var' is assigned but never used\n"
        "Found 1 error.\n"
    )
    ev = extract_evidence(output, tool="ruff")
    assert len(ev) == 1
    assert ev[0].file == "ai_module.py"
    assert ev[0].line == 4
    assert "F841" in ev[0].message


def test_evidence_extraction_ruff_new_format():
    """ruff 新版输出：消息行在前， --> 定位行在后"""
    from app.evaluators.l1_tools import extract_evidence

    output = (
        "F841 Local variable `unused_var` is assigned to but never used\n"
        "  --> ai_module.py:5:8\n"
        "   |\n"
        " 5 |     unused_var = 42\n"
        "   |     ^^^^^^^^^^^\n"
        "\n"
        "Found 1 error.\n"
    )
    ev = extract_evidence(output, tool="ruff")
    assert len(ev) == 1
    assert ev[0].file == "ai_module.py"
    assert ev[0].line == 5
    assert "F841" in ev[0].message


def test_evidence_extraction_ruff_new_format():
    """ruff 新版：消息行在前， --> 定位行在后（真实输出格式）"""
    from app.evaluators.l1_tools import extract_evidence

    output = (
        "F841 Local variable  is assigned to but never used
"
        "  --> ai_module.py:5:8
"
        "   |
 5 |     unused_var = 42
"
        "   |     ^^^^^^^^^^^
"
        "
"
        "Found 1 error.
"
    )
    ev = extract_evidence(output, tool="ruff")
    assert len(ev) == 1
    assert ev[0].file == "ai_module.py"
    assert ev[0].line == 5
    assert "F841" in ev[0].message
