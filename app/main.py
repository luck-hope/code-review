"""FastAPI 入口：报告查看 / 手动触发检查 / 标准固化"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.common import gitcmd
from app.common.config import get_settings
from app.service import check_repo, load_reports
from app.standard.declaration import resolve_standard
from app.standard.finalize import finalize_standard

app = FastAPI(title="ai-commit-review", description="AI 提交检查 Agent")


class CheckRequest(BaseModel):
    repo: str
    remote: str = "origin"
    branch: str | None = None
    classification: str | None = None  # "ai" | "human" | None
    local_only: bool = False


@app.get("/api/status")
def status():
    s = get_settings()
    return {"llm_configured": bool(s.llm_base_url and s.llm_api_key and s.llm_model)}


@app.get("/api/reports")
def reports_list():
    return load_reports()


@app.get("/api/reports/{hash_prefix}")
def report_detail(hash_prefix: str):
    matches = [r for r in load_reports() if r["commit_hash"].startswith(hash_prefix)]
    if not matches:
        raise HTTPException(404, "报告不存在")
    return matches[0]


@app.post("/api/check")
def run_check(req: CheckRequest):
    repo = Path(req.repo).resolve()
    if not gitcmd.is_repo(repo):
        raise HTTPException(400, f"{repo} 不是 git 仓库")
    reports = check_repo(
        repo, remote=req.remote, branch=req.branch,
        filters={"classification": req.classification} if req.classification else None,
        local_only=req.local_only,
    )
    return {"count": len(reports),
            "reports": [r.model_dump() for r in reports]}


@app.get("/api/standard/resolve")
def standard_resolve(repo: str):
    path = Path(repo).resolve()
    if not path.exists():
        raise HTTPException(400, "路径不存在")
    checks, source, note = resolve_standard(path)
    return {"source": source, "note": note,
            "checks": [{"name": c["name"], "cmd": c["cmd"]} for c in checks]}


@app.post("/api/standard/finalize")
def standard_finalize(req: CheckRequest):
    repo = Path(req.repo).resolve()
    if not gitcmd.is_repo(repo):
        raise HTTPException(400, f"{repo} 不是 git 仓库")
    return finalize_standard(repo)


# 静态页挂载必须在 API 路由之后
app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent.parent / "web", html=True),
    name="web",
)
