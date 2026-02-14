"""pytest 실행 및 json-report 파싱."""

import asyncio
import json
import logging
import os
import tempfile
from pathlib import Path

from eightton_pitcrew.config import settings
from eightton_pitcrew.runner.git_ops import get_pyproject_hash

logger = logging.getLogger(__name__)

# pyproject.toml 해시 캐시 (repo_path -> hash)
_dep_cache: dict[str, str] = {}


def _clean_env() -> dict[str, str]:
    """subprocess용 환경변수 — pitcrew 자체 venv가 간섭하지 않도록 VIRTUAL_ENV 제거."""
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env.pop("CONDA_PREFIX", None)
    return env


async def _run_cmd(args: list[str], cwd: Path, env: dict[str, str] | None = None) -> tuple[str, str]:
    """명령어 실행 후 stdout, stderr 반환. 실패 시 RuntimeError."""
    proc = await asyncio.create_subprocess_exec(
        *args,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env or _clean_env(),
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:3])}... failed: {stderr.decode().strip()}")
    return stdout.decode(), stderr.decode()


async def _install_deps(repo_path: Path) -> None:
    """uv sync --extra dev + pytest-json-report 보장."""
    current_hash = await get_pyproject_hash(repo_path)

    cache_key = str(repo_path)
    if _dep_cache.get(cache_key) == current_hash and current_hash:
        logger.info("Dependencies unchanged, skipping uv sync")
        return

    logger.info("Installing dependencies with uv sync")
    await _run_cmd(
        ["uv", "sync", "--extra", "dev", "--no-install-project"],
        cwd=repo_path,
    )

    # pytest-json-report가 프로젝트 deps에 없을 수 있으므로 명시적으로 설치
    logger.info("Ensuring pytest-json-report is installed")
    await _run_cmd(
        ["uv", "pip", "install", "pytest-json-report>=1.5.0", "--quiet"],
        cwd=repo_path,
    )

    _dep_cache[cache_key] = current_hash
    logger.info("Dependencies installed")


_PITCREW_PLUGIN = '''\
"""Pitcrew plugin — injects subtask marker metadata into json-report."""

def pytest_json_runtest_metadata(item, call):
    if call.when != "call":
        return {}
    for marker in item.iter_markers("subtask"):
        if marker.args:
            return {"subtask_id": marker.args[0]}
    return {}
'''


def _inject_plugin(repo_path: Path) -> Path:
    """pitcrew 플러그인 conftest를 repo에 주입."""
    plugin_path = repo_path / "_pitcrew_plugin.py"
    plugin_path.write_text(_PITCREW_PLUGIN)
    return plugin_path


def _cleanup_plugin(repo_path: Path) -> None:
    """주입한 플러그인 파일 제거."""
    plugin_path = repo_path / "_pitcrew_plugin.py"
    plugin_path.unlink(missing_ok=True)


async def run_pytest(repo_path: Path, test_path: str, run_id: str) -> dict:
    """pytest를 subprocess로 실행하고 json-report를 반환."""
    await _install_deps(repo_path)

    report_file = Path(tempfile.gettempdir()) / f"{run_id}.json"

    # subtask marker 메타데이터를 주입하는 플러그인 삽입
    _inject_plugin(repo_path)

    # venv의 pytest를 직접 실행 (uv run은 implicit sync로 빌드 에러 발생 가능)
    venv_python = repo_path / ".venv" / "bin" / "python"
    cmd = [
        str(venv_python),
        "-m", "pytest",
        test_path,
        "-p", "_pitcrew_plugin",
        "--json-report",
        f"--json-report-file={report_file}",
        "-v",
        "--tb=short",
    ]

    logger.info("Running: %s (cwd: %s)", " ".join(cmd), repo_path)

    env = _clean_env()
    # _pitcrew_plugin.py를 import할 수 있도록 repo root를 PYTHONPATH에 추가
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{repo_path}:{existing}" if existing else str(repo_path)

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=repo_path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=settings.pytest_timeout
        )
    except asyncio.TimeoutError:
        proc.kill()
        _cleanup_plugin(repo_path)
        raise RuntimeError(f"pytest timed out after {settings.pytest_timeout}s")

    _cleanup_plugin(repo_path)

    logger.info("pytest exit code: %d", proc.returncode)

    if not report_file.exists():
        raise RuntimeError(
            f"pytest failed to produce report. "
            f"stdout: {stdout.decode()[:500]} "
            f"stderr: {stderr.decode()[:500]}"
        )

    with open(report_file) as f:
        report = json.load(f)

    # 임시 파일 정리
    report_file.unlink(missing_ok=True)

    return report
