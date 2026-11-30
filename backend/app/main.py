from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    candidates_router,
    companies_router,
    discovery_router,
    health_router,
    matching_router,
    outreach_router,
    runs_router,
    sources_router,
    workspace_router,
)
from app.core.config import ensure_storage_directories, get_settings, resolve_sqlite_db_path
from app.core.database import create_engine_from_url, engine, ensure_sqlite_wal_mode
from app.providers.llm import LLMProviderError
from app.providers.m4_base import M4ProviderError
from app.schemas.run import ErrorResponse
from app.services.candidate_profile_service import (
    CandidateNotFoundError,
    DuplicateProcessingError,
    ProfileNotFoundError,
    UnsupportedInputSourceError,
)
from app.services.discovery_orchestrator import CompanyNotFoundError, DiscoveryRunNotFoundError
from app.services.file_storage import ResumeValidationError
from app.services.matching_service import (
    MatchingConflictError,
    MatchingExecutionError,
    MatchingRunNotFoundError,
    MatchingValidationError,
    MatchResultNotFoundError,
)
from app.services.outreach_service import (
    OutreachConflictError,
    OutreachDraftNotFoundError,
    OutreachExecutionError,
    OutreachValidationError,
)
from app.services.resume_extractor import ResumeExtractionError
from app.services.run_service import InputValidationError, RunNotFoundError


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    ensure_storage_directories(settings)

    configured_db = resolve_sqlite_db_path(settings.database_url)
    engine_db = resolve_sqlite_db_path(str(engine.url))
    if configured_db is not None and configured_db == engine_db:
        ensure_sqlite_wal_mode(engine, settings.database_url)
    elif configured_db is not None:
        startup_engine = create_engine_from_url(settings.database_url)
        try:
            ensure_sqlite_wal_mode(startup_engine, settings.database_url)
        finally:
            startup_engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(InputValidationError)
    async def _handle_input_validation(_request: Request, exc: InputValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(ResumeValidationError)
    async def _handle_resume_validation(_request: Request, exc: ResumeValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(RunNotFoundError)
    async def _handle_run_not_found(_request: Request, exc: RunNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(CandidateNotFoundError)
    async def _handle_candidate_not_found(_request: Request, exc: CandidateNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(ProfileNotFoundError)
    async def _handle_profile_not_found(_request: Request, exc: ProfileNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(UnsupportedInputSourceError)
    async def _handle_unsupported_input_source(
        _request: Request,
        exc: UnsupportedInputSourceError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(DuplicateProcessingError)
    async def _handle_duplicate_processing(
        _request: Request,
        exc: DuplicateProcessingError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(ResumeExtractionError)
    async def _handle_resume_extraction(_request: Request, exc: ResumeExtractionError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(LLMProviderError)
    async def _handle_llm_provider(_request: Request, exc: LLMProviderError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(M4ProviderError)
    async def _handle_m4_provider(_request: Request, exc: M4ProviderError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(DiscoveryRunNotFoundError)
    async def _handle_discovery_run_not_found(
        _request: Request,
        exc: DiscoveryRunNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(CompanyNotFoundError)
    async def _handle_company_not_found(
        _request: Request,
        exc: CompanyNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(MatchingRunNotFoundError)
    async def _handle_matching_run_not_found(
        _request: Request,
        exc: MatchingRunNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(MatchResultNotFoundError)
    async def _handle_match_result_not_found(
        _request: Request,
        exc: MatchResultNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(MatchingValidationError)
    async def _handle_matching_validation(
        _request: Request,
        exc: MatchingValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(MatchingConflictError)
    async def _handle_matching_conflict(
        _request: Request,
        exc: MatchingConflictError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(MatchingExecutionError)
    async def _handle_matching_execution(
        _request: Request,
        exc: MatchingExecutionError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(OutreachDraftNotFoundError)
    async def _handle_outreach_not_found(
        _request: Request,
        exc: OutreachDraftNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(OutreachValidationError)
    async def _handle_outreach_validation(
        _request: Request,
        exc: OutreachValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(OutreachConflictError)
    async def _handle_outreach_conflict(
        _request: Request,
        exc: OutreachConflictError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @app.exception_handler(OutreachExecutionError)
    async def _handle_outreach_execution(
        _request: Request,
        exc: OutreachExecutionError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    app.include_router(health_router, prefix="/api")
    app.include_router(runs_router, prefix="/api")
    app.include_router(candidates_router, prefix="/api")
    app.include_router(discovery_router, prefix="/api")
    app.include_router(companies_router, prefix="/api")
    app.include_router(matching_router, prefix="/api")
    app.include_router(outreach_router, prefix="/api")
    app.include_router(workspace_router, prefix="/api")
    app.include_router(sources_router, prefix="/api")

    return app


app = create_app()
