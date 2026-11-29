from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.models.candidate import Candidate
from app.models.m4 import DiscoveryRun
from app.models.m5 import MatchingRun
from app.models.research_run import ResearchRun
from app.providers.m4_demo import resolve_effective_data_mode
from app.schemas.run import CandidateResponse
from app.schemas.workspace import WorkspaceSnapshotResponse
from app.services.candidate_profile_service import to_profile_response
from app.services.discovery_orchestrator import _to_discovery_response
from app.services.matching_service import _to_run_response as _to_matching_run_response
from app.services.matching_service import list_matching_run_results
from app.services.outreach_service import list_outreach_drafts
from app.services.run_service import to_run_response


def get_workspace_snapshot(db: Session, settings: Settings) -> WorkspaceSnapshotResponse:
    """Load persisted candidate profile, discovery runs, matches, and outreach drafts (read-only)."""
    effective_ai_provider = "demo" if settings.demo_mode or settings.ai_provider == "demo" else settings.ai_provider
    effective_data_mode = resolve_effective_data_mode(settings)

    latest_candidate = db.scalar(
        select(Candidate)
        .options(selectinload(Candidate.profile))
        .order_by(Candidate.updated_at.desc(), Candidate.created_at.desc())
        .limit(1)
    )

    if latest_candidate is None:
        return WorkspaceSnapshotResponse(
            configured_ai_provider=effective_ai_provider,
            configured_data_mode=effective_data_mode,
            demo_mode=settings.demo_mode,
        )

    latest_run = db.scalar(
        select(ResearchRun)
        .options(selectinload(ResearchRun.candidate).selectinload(Candidate.profile))
        .where(ResearchRun.candidate_id == latest_candidate.id)
        .order_by(ResearchRun.created_at.desc())
        .limit(1)
    )

    profile_resp = (
        to_profile_response(latest_candidate.profile)
        if latest_candidate.profile is not None
        else None
    )

    discovery_rows = list(
        db.scalars(
            select(DiscoveryRun)
            .where(DiscoveryRun.candidate_id == latest_candidate.id)
            .order_by(DiscoveryRun.created_at.desc())
            .limit(10)
        )
    )
    discovery_resps = [_to_discovery_response(r) for r in discovery_rows]
    latest_discovery = discovery_resps[0] if discovery_resps else None

    matching_rows = list(
        db.scalars(
            select(MatchingRun)
            .where(MatchingRun.candidate_id == latest_candidate.id)
            .order_by(MatchingRun.created_at.desc())
            .limit(10)
        )
    )
    matching_resps = [_to_matching_run_response(db, r) for r in matching_rows]
    latest_matching = matching_resps[0] if matching_resps else None

    latest_matches = []
    if latest_matching is not None and latest_matching.status in {"completed", "completed_with_warnings"}:
        latest_matches = list_matching_run_results(
            db,
            latest_matching.run_id,
            limit=50,
            offset=0,
        ).items

    drafts_res = list_outreach_drafts(
        db,
        candidate_id=latest_candidate.id,
        limit=20,
        offset=0,
    )

    return WorkspaceSnapshotResponse(
        candidate=CandidateResponse.model_validate(latest_candidate),
        latest_run=to_run_response(latest_run) if latest_run is not None else None,
        profile=profile_resp,
        discovery_runs=discovery_resps,
        latest_discovery_run=latest_discovery,
        matching_runs=matching_resps,
        latest_matching_run=latest_matching,
        latest_matches=latest_matches,
        outreach_drafts=drafts_res.items,
        configured_ai_provider=effective_ai_provider,
        configured_data_mode=effective_data_mode,
        demo_mode=settings.demo_mode,
    )
