"""pytest json-report → subtask별 결과 매핑."""

import logging

from eightton_pitcrew.models.schemas import (
    SubtaskInfo,
    SubtaskResult,
    TestFailure,
    TestRunResponse,
    UnmarkedResults,
)

logger = logging.getLogger(__name__)


def _extract_subtask_marker(test: dict) -> str | None:
    """테스트에서 subtask ID를 추출. pitcrew 플러그인이 주입한 metadata를 우선 사용."""
    # 1) pitcrew 플러그인이 주입한 metadata (pytest_json_runtest_metadata 훅)
    metadata = test.get("metadata", {})
    if isinstance(metadata, dict) and metadata.get("subtask_id"):
        return metadata["subtask_id"]
    # 2) fallback: json-report markers 필드 (향후 버전 호환)
    for marker in test.get("markers", []):
        if marker.get("name") == "subtask" and marker.get("args"):
            return marker["args"][0]
    return None


def map_results(
    report: dict,
    subtasks: list[SubtaskInfo],
    run_id: str,
    branch: str,
    duration: float,
) -> TestRunResponse:
    """json-report를 파싱하여 subtask별 결과로 매핑."""
    tests = report.get("tests", [])
    summary = report.get("summary", {})

    # subtask_id → 테스트 목록 분류
    subtask_tests: dict[str, list[dict]] = {st.id: [] for st in subtasks}
    unmarked: list[dict] = []

    for test in tests:
        subtask_id = _extract_subtask_marker(test)
        if subtask_id and subtask_id in subtask_tests:
            subtask_tests[subtask_id].append(test)
        else:
            unmarked.append(test)

    # subtask별 결과 생성
    subtask_results: list[SubtaskResult] = []
    for st in subtasks:
        st_tests = subtask_tests[st.id]
        if not st_tests:
            subtask_results.append(
                SubtaskResult(subtask_id=st.id, verdict="NO_TESTS")
            )
            continue

        passed = sum(1 for t in st_tests if t.get("outcome") == "passed")
        failures = []
        for t in st_tests:
            if t.get("outcome") in ("failed", "error"):
                call_info = t.get("call", {})
                message = call_info.get("longrepr", "") or call_info.get("crash", {}).get(
                    "message", "Unknown error"
                )
                # message가 너무 길면 잘라냄
                if isinstance(message, str) and len(message) > 500:
                    message = message[:500] + "..."
                failures.append(
                    TestFailure(test=t.get("nodeid", "unknown"), message=str(message))
                )

        verdict = "PASS" if len(failures) == 0 else "FAIL"
        subtask_results.append(
            SubtaskResult(
                subtask_id=st.id,
                verdict=verdict,
                tests=len(st_tests),
                passed=passed,
                failures=failures,
            )
        )

    # unmarked 테스트 결과
    unmarked_passed = sum(1 for t in unmarked if t.get("outcome") == "passed")
    unmarked_results = UnmarkedResults(tests=len(unmarked), passed=unmarked_passed)

    # 전체 결과
    total = summary.get("total", len(tests))
    total_passed = summary.get("passed", 0)
    total_failed = summary.get("failed", 0)
    total_errors = summary.get("error", 0)

    has_failures = total_failed > 0 or total_errors > 0
    status = "failed" if has_failures else "completed"

    return TestRunResponse(
        run_id=run_id,
        status=status,
        branch=branch,
        total=total,
        passed=total_passed,
        failed=total_failed,
        errors=total_errors,
        subtask_results=subtask_results,
        unmarked_results=unmarked_results,
        duration_seconds=round(duration, 2),
    )
