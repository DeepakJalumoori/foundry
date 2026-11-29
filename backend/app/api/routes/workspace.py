from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.workspace import WorkspaceSnapshotResponse
from app.services.workspace_service import get_workspace_snapshot

router = APIRouter(prefix="/workspace", tags=["workspace"])


@router.get("", response_model=WorkspaceSnapshotResponse)
def retrieve_workspace_snapshot(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkspaceSnapshotResponse:
    """Return persisted personal workspace state without triggering LLM extraction or discovery."""
    return get_workspace_snapshot(db, settings)
