from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.candidate import Candidate
from app.models.research_run import ResearchRun
from app.repositories.run_repository import RunRepository
from app.schemas.run import CandidateResponse, RunErrorResponse, RunResponse
from app.services.file_storage import delete_stored_file, save_validated_pdf


class InputValidationError(Exception):
    """Raised when candidate input violates validation rules."""

    status_code: int = 422

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class RunNotFoundError(Exception):
    """Raised when a research run cannot be found."""

    status_code: int = 404
    code: str = "RUN_NOT_FOUND"
    detail: str = "Research run not found."


async def create_research_run(
    db: Session,
    settings: Settings,
    *,
    resume_file: UploadFile | None,
    candidate_id: str | None = None,
) -> ResearchRun:
    """Validate PDF resume upload and persist Candidate + ResearchRun (or replace resume on existing Candidate)."""
    if resume_file is None:
        raise InputValidationError(
            "MISSING_CANDIDATE_INPUT",
            "Upload a PDF resume to initialize a research run.",
        )

    existing_candidate: Candidate | None = None
    if candidate_id and candidate_id.strip():
        existing_candidate = db.get(Candidate, candidate_id.strip())
        if existing_candidate is None:
            raise InputValidationError(
                "CANDIDATE_NOT_FOUND",
                "Specified candidate record was not found for resume replacement.",
            )

    stored = await save_validated_pdf(
        resume_file,
        upload_dir=settings.upload_dir,
        max_size_bytes=settings.max_resume_size_bytes,
    )

    try:
        if existing_candidate is not None:
            return RunRepository.replace_candidate_resume_and_create_run(
                db,
                existing_candidate,
                resume_filename=stored.original_filename,
                resume_content_type=stored.content_type,
                resume_size_bytes=stored.size_bytes,
                resume_storage_key=stored.storage_key,
            )
        return RunRepository.create_resume_candidate_and_run(
            db,
            resume_filename=stored.original_filename,
            resume_content_type=stored.content_type,
            resume_size_bytes=stored.size_bytes,
            resume_storage_key=stored.storage_key,
        )
    except Exception:
        delete_stored_file(settings.upload_dir, stored.storage_key)
        raise


def get_research_run(db: Session, run_id: str) -> ResearchRun:
    """Fetch a ResearchRun by ID or raise RunNotFoundError."""
    run = RunRepository.get_run_by_id(db, run_id)
    if run is None:
        raise RunNotFoundError()
    return run


def to_run_response(run: ResearchRun) -> RunResponse:
    """Map ORM ResearchRun + Candidate to the public RunResponse schema."""
    error: RunErrorResponse | None = None
    if run.error_code is not None or run.error_message is not None:
        error = RunErrorResponse(code=run.error_code, message=run.error_message)

    profile = run.candidate.profile
    return RunResponse(
        run_id=run.id,
        status=run.status,  # type: ignore[arg-type]
        candidate=CandidateResponse.model_validate(run.candidate),
        profile_extraction_status=profile.extraction_status if profile is not None else None,
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
        error=error,
    )
