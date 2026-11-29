from pydantic import BaseModel, Field

from app.schemas.candidate_profile import CandidateProfileResponse
from app.schemas.m4 import DiscoveryRunResponse
from app.schemas.m5 import MatchingRunResponse, MatchResultSummaryResponse
from app.schemas.m6 import OutreachDraftResponse
from app.schemas.run import CandidateResponse, RunResponse


class WorkspaceSnapshotResponse(BaseModel):
    """Persistent personal workspace state loaded on startup without triggering AI or discovery."""

    candidate: CandidateResponse | None = None
    latest_run: RunResponse | None = None
    profile: CandidateProfileResponse | None = None
    discovery_runs: list[DiscoveryRunResponse] = Field(default_factory=list)
    latest_discovery_run: DiscoveryRunResponse | None = None
    matching_runs: list[MatchingRunResponse] = Field(default_factory=list)
    latest_matching_run: MatchingRunResponse | None = None
    latest_matches: list[MatchResultSummaryResponse] = Field(default_factory=list)
    outreach_drafts: list[OutreachDraftResponse] = Field(default_factory=list)
    configured_ai_provider: str
    configured_data_mode: str
    demo_mode: bool
