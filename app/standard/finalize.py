"""固化标准声明（AC-3）：把探测结果写回被检仓库的显式配置文件"""
from pathlib import Path

import yaml

from app.standard.declaration import CONFIG_NAME, resolve_standard


def finalize_standard(repo: Path) -> dict:
    """探测结果 → 写入 .commit-review.yaml。返回操作说明。"""
    checks, source, note = resolve_standard(repo)
    if source == "explicit":
        return {"status": "already_explicit", "message": f"已有显式配置，无需固化（{note}）"}
    if source == "ai_fallback":
        return {"status": "no_signal",
                "message": "仓库无构建信号，AI 兜底结果不可靠，请手动编写 " + CONFIG_NAME}
    # probe → 固化
    cfg_path = repo / CONFIG_NAME
    if cfg_path.exists():
        return {"status": "already_explicit", "message": "配置文件已存在"}
    yaml.safe_dump({"checks": checks}, open(cfg_path, "w", encoding="utf-8"),
                   allow_unicode=True, sort_keys=False)
    # 固化后应解析为 explicit（验证写回正确）
    checks2, source2, _ = resolve_standard(repo)
    assert source2 == "explicit", "固化后解析失败"
    return {"status": "finalized", "message": f"已写入 {CONFIG_NAME}（{len(checks)} 条检查）",
            "checks": checks}
