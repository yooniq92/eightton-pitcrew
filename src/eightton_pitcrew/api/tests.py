"""Test run endpoints."""

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from eightton_pitcrew.models.schemas import TestRunRequest, TestRunResponse
from eightton_pitcrew.runner.git_ops import prepare_repo
from eightton_pitcrew.runner.pytest_runner import run_pytest
from eightton_pitcrew.runner.result_mapper import map_results

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tests", tags=["tests"])

# 실행 결과 저장 (인메모리)
_results: dict[str, TestRunResponse] = {}

# 동시 실행 방지를 위한 큐 (git workspace 충돌 방지)
_run_queue: asyncio.Queue[None] = asyncio.Queue(maxsize=1)
_queue_initialized = False


def _generate_run_id() -> str:
    """run_id 생성."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d")
    short = uuid.uuid4().hex[:6]
    return f"pc-{ts}-{short}"


@router.post("/run", response_model=TestRunResponse)
async def run_tests(request: TestRunRequest):
    """브랜치의 pytest를 실행하고 결과 반환."""
    global _queue_initialized
    if not _queue_initialized:
        _run_queue.put_nowait(None)
        _queue_initialized = True

    run_id = _generate_run_id()
    logger.info("[%s] Test run requested: %s @ %s", run_id, request.repo_url, request.branch)

    # 순차 실행 보장
    token = await _run_queue.get()
    try:
        start = time.monotonic()

        # 1. git clone/fetch + checkout
        try:
            repo_path = await prepare_repo(request.repo_url, request.branch)
        except RuntimeError as e:
            logger.error("[%s] Git operation failed: %s", run_id, e)
            raise HTTPException(status_code=400, detail=f"Git operation failed: {e}")

        # 2. pytest 실행
        try:
            report = await run_pytest(repo_path, request.test_path, run_id)
        except RuntimeError as e:
            logger.error("[%s] Pytest failed: %s", run_id, e)
            result = TestRunResponse(
                run_id=run_id,
                status="error",
                branch=request.branch,
                error_message=str(e),
                duration_seconds=round(time.monotonic() - start, 2),
            )
            _results[run_id] = result
            return result

        # 3. 결과 매핑
        duration = time.monotonic() - start
        result = map_results(report, request.subtasks, run_id, request.branch, duration)
        _results[run_id] = result

        logger.info(
            "[%s] Completed: %d/%d passed (%.1fs)",
            run_id,
            result.passed,
            result.total,
            result.duration_seconds,
        )
        return result

    finally:
        _run_queue.put_nowait(token)


@router.get("/{run_id}", response_model=TestRunResponse)
async def get_test_result(run_id: str):
    """이전 실행 결과 조회."""
    result = _results.get(run_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return result
