"""Git operations - clone, fetch, checkout."""

import asyncio
import hashlib
import logging
from pathlib import Path

from eightton_pitcrew.config import settings

logger = logging.getLogger(__name__)


def _repo_hash(repo_url: str) -> str:
    """repo URL을 해시하여 workspace 디렉토리명 생성."""
    return hashlib.sha256(repo_url.encode()).hexdigest()[:12]


def _repo_dir(repo_url: str) -> Path:
    """repo의 로컬 workspace 경로."""
    return Path(settings.workspace_dir) / _repo_hash(repo_url)


async def _run_git(args: list[str], cwd: Path | None = None) -> str:
    """git 명령어 실행."""
    env_vars: dict[str, str] = {}
    if settings.github_token:
        env_vars["GIT_ASKPASS"] = "echo"
        env_vars["GIT_TERMINAL_PROMPT"] = "0"

    import os

    env = {**os.environ, **env_vars}

    proc = await asyncio.create_subprocess_exec(
        "git",
        *args,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        error_msg = stderr.decode().strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {error_msg}")

    return stdout.decode().strip()


def _inject_token(repo_url: str) -> str:
    """GitHub token을 repo URL에 삽입."""
    if settings.github_token and repo_url.startswith("https://"):
        return repo_url.replace("https://", f"https://x-access-token:{settings.github_token}@")
    return repo_url


async def prepare_repo(repo_url: str, branch: str) -> Path:
    """저장소를 clone(최초) 또는 fetch + checkout."""
    repo_path = _repo_dir(repo_url)
    auth_url = _inject_token(repo_url)

    if repo_path.exists() and (repo_path / ".git").exists():
        logger.info("Fetching %s", repo_url)
        await _run_git(["fetch", "--all", "--prune"], cwd=repo_path)
    else:
        logger.info("Cloning %s", repo_url)
        repo_path.mkdir(parents=True, exist_ok=True)
        await _run_git(["clone", auth_url, str(repo_path)])

    # checkout & reset
    await _run_git(["checkout", branch], cwd=repo_path)
    await _run_git(["reset", "--hard", f"origin/{branch}"], cwd=repo_path)
    await _run_git(["clean", "-fdx", "--exclude=.venv"], cwd=repo_path)

    logger.info("Repo ready at %s (branch: %s)", repo_path, branch)
    return repo_path


async def get_pyproject_hash(repo_path: Path) -> str:
    """pyproject.toml의 해시 반환 (캐시 판단용)."""
    pyproject = repo_path / "pyproject.toml"
    if not pyproject.exists():
        return ""
    content = pyproject.read_bytes()
    return hashlib.sha256(content).hexdigest()[:16]
