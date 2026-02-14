"""Request/Response models for Pitcrew API."""

from pydantic import BaseModel, Field


class SubtaskInfo(BaseModel):
    """Subtask 정보."""

    id: str
    title: str


class TestRunRequest(BaseModel):
    """POST /tests/run 요청."""

    repo_url: str = Field(description="Git repository URL")
    branch: str = Field(description="테스트할 브랜치")
    base_branch: str = Field(default="develop", description="베이스 브랜치")
    test_path: str = Field(default="tests/", description="테스트 경로")
    subtasks: list[SubtaskInfo] = Field(default_factory=list, description="Subtask 목록")


class TestFailure(BaseModel):
    """개별 테스트 실패 정보."""

    test: str
    message: str


class SubtaskResult(BaseModel):
    """Subtask별 테스트 결과."""

    subtask_id: str
    verdict: str  # "PASS" | "FAIL" | "NO_TESTS"
    tests: int = 0
    passed: int = 0
    failures: list[TestFailure] = Field(default_factory=list)


class UnmarkedResults(BaseModel):
    """마커 없는 테스트 결과."""

    tests: int = 0
    passed: int = 0


class TestRunResponse(BaseModel):
    """POST /tests/run 응답."""

    run_id: str
    status: str  # "completed" | "failed" | "error"
    branch: str
    total: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    subtask_results: list[SubtaskResult] = Field(default_factory=list)
    unmarked_results: UnmarkedResults = Field(default_factory=UnmarkedResults)
    duration_seconds: float = 0.0
    error_message: str | None = None


class HealthResponse(BaseModel):
    """GET /health 응답."""

    status: str
    version: str
