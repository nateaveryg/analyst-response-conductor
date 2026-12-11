import logging
import uuid
from collections.abc import Callable
from typing import Any
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import get_db
from app.schemas.core_schemas import (
    WorkspaceCreate,
    WorkspaceRead,
    WorkspaceUpdate,
)
from app.services.workspace_service import WorkspaceService

logger = logging.getLogger("conductor.api.workspaces")
router = APIRouter(prefix="/workspaces", tags=["Enterprise Multi-Tenant Workspaces"])

IAP_CERTS_URL = "https://www.gstatic.com/iap/verify/public_key-jwk"

# Injectable verifier hook for hermetic offline testing of cryptographic IAP JWT checks
_IAP_JWT_VERIFIER: Callable[[str, str | None], dict[str, Any]] | None = None


def set_iap_jwt_verifier(verifier: Callable[[str, str | None], dict[str, Any]] | None) -> None:
    """Overrides IAP JWT verification in unit tests."""
    global _IAP_JWT_VERIFIER
    _IAP_JWT_VERIFIER = verifier


def verify_iap_jwt_assertion(token: str, audience: str | None = None) -> dict[str, Any]:
    """Cryptographically verifies a Google Cloud IAP JWT assertion."""
    if _IAP_JWT_VERIFIER is not None:
        return _IAP_JWT_VERIFIER(token, audience)
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    expected_aud = audience or settings.IAP_AUDIENCE
    if not expected_aud:
        raise ValueError("IAP_AUDIENCE must be configured to verify IAP JWT assertions.")
    return id_token.verify_token(
        token,
        google_requests.Request(),
        audience=expected_aud,
        certs_url=IAP_CERTS_URL,
    )


def _is_strict_auth_mode() -> bool:
    return bool(settings.IAP_ENFORCE_VERIFICATION) or settings.ENVIRONMENT.strip().lower() in {"prod", "production"}


def get_current_user_email(
    request: Request,
    x_goog_authenticated_user_email: str | None = Header(default=None, alias="X-Goog-Authenticated-User-Email"),
    x_user_email: str | None = Header(default=None, alias="X-User-Email"),
    x_goog_iap_jwt_assertion: str | None = Header(default=None, alias="x-goog-iap-jwt-assertion"),
) -> str:
    """
    Extracts calling identity from Google Cloud IAP / BeyondCorp Zero Trust.

    In production or when IAP_ENFORCE_VERIFICATION=True:
    - Requires a cryptographically verified `x-goog-iap-jwt-assertion` JWT.
    - Rejects unverified `X-User-Email` headers and anonymous fallbacks with HTTP 401.

    In local development/testing mode (`ENVIRONMENT=development` and `IAP_ENFORCE_VERIFICATION=False`):
    - Verifies IAP JWT when supplied and configured, or falls back to local developer headers.
    """
    strict_mode = _is_strict_auth_mode()

    # 1. Cryptographically verify IAP JWT assertion if provided (mandatory in strict mode)
    if x_goog_iap_jwt_assertion and x_goog_iap_jwt_assertion.strip():
        try:
            claims = verify_iap_jwt_assertion(x_goog_iap_jwt_assertion.strip(), settings.IAP_AUDIENCE)
            jwt_email = claims.get("email")
            if isinstance(jwt_email, str) and jwt_email.strip():
                return jwt_email.strip()
            raise ValueError("Verified IAP JWT assertion is missing an email claim.")
        except Exception as exc:
            logger.warning("Rejected invalid IAP JWT assertion: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or unverified Cloud IAP JWT assertion.",
            ) from exc

    if strict_mode:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing verified Cloud IAP JWT assertion (x-goog-iap-jwt-assertion) in production mode.",
        )

    # 2. Local / non-production developer header extraction
    if x_goog_authenticated_user_email and x_goog_authenticated_user_email.strip():
        email = x_goog_authenticated_user_email.replace("accounts.google.com:", "").strip()
        if email:
            return email

    if x_user_email and x_user_email.strip():
        return x_user_email.strip()

    # 3. Fallback default strictly for local developer/test execution
    return settings.DEFAULT_ENTERPRISE_USER_EMAIL


@router.get(
    "/",
    response_model=list[WorkspaceRead],
    status_code=status.HTTP_200_OK,
    summary="List all enterprise analyst workspaces with dynamic read-only/edit visibility flags",
)
async def list_workspaces(
    db: AsyncSession = Depends(get_db),
    current_user: str = Depends(get_current_user_email),
) -> list[WorkspaceRead]:
    service = WorkspaceService(db_session=db)
    return await service.list_workspaces(current_user_email=current_user)


@router.post(
    "/",
    response_model=WorkspaceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new isolated analyst workspace",
)
async def create_workspace(
    payload: WorkspaceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: str = Depends(get_current_user_email),
) -> WorkspaceRead:
    service = WorkspaceService(db_session=db)
    return await service.create_workspace(payload, owner_email=current_user)


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceRead,
    status_code=status.HTTP_200_OK,
    summary="Get details of a specific analyst workspace",
)
async def get_workspace(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: str = Depends(get_current_user_email),
) -> WorkspaceRead:
    service = WorkspaceService(db_session=db)
    ws = await service.get_workspace(workspace_id, current_user_email=current_user)
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workspace [{workspace_id}] not found")
    return ws


@router.put(
    "/{workspace_id}",
    response_model=WorkspaceRead,
    status_code=status.HTTP_200_OK,
    summary="Update workspace details (protected by owner and co-editor access check)",
)
async def update_workspace(
    workspace_id: uuid.UUID,
    payload: WorkspaceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: str = Depends(get_current_user_email),
) -> WorkspaceRead:
    service = WorkspaceService(db_session=db)
    try:
        ws = await service.update_workspace(workspace_id, payload, current_user_email=current_user)
        if not ws:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workspace [{workspace_id}] not found")
        return ws
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.delete(
    "/{workspace_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an enterprise workspace",
)
async def delete_workspace(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: str = Depends(get_current_user_email),
) -> None:
    service = WorkspaceService(db_session=db)
    try:
        success = await service.delete_workspace(workspace_id, current_user_email=current_user)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workspace [{workspace_id}] not found")
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
