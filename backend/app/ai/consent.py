"""Privacy and consent.

A cloud provider may only receive project content after the user has granted a
recorded consent for that provider, that project and that scope. Local providers
never need consent because nothing leaves the machine.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.errors import ConsentRequiredError, NotFoundError
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import (
    AIProvider,
    ConsentRecord,
    ConsentRequest,
)

CONSENT_SCOPE = "cloud_generation"
DEFAULT_VALIDITY_DAYS = 30


class ConsentManager:
    def __init__(self, repo: AIRepository) -> None:
        self.repo = repo

    def list(self, provider_id: str | None = None) -> list[ConsentRecord]:
        return self.repo.list_consent(provider_id)

    def grant(self, request: ConsentRequest) -> ConsentRecord:
        provider = self.repo.find_provider(request.provider_id)
        if provider is None:
            raise NotFoundError(
                "AI provider not found.", details={"provider_id": request.provider_id}
            )
        if provider.is_local:
            raise ValueError("Local providers do not require cloud consent.")
        expires_at = (datetime.now(UTC) + timedelta(days=DEFAULT_VALIDITY_DAYS)).isoformat(
            timespec="microseconds"
        )
        return self.repo.create_consent(
            provider_id=request.provider_id,
            project_id=request.project_id,
            scope=request.scope,
            purpose=request.purpose,
            data_summary=request.data_summary,
            granted=request.granted,
            expires_at=expires_at,
        )

    def revoke(self, consent_id: str) -> ConsentRecord:
        return self.repo.revoke_consent(consent_id)

    def active(self, provider_id: str, project_id: str | None) -> ConsentRecord | None:
        return self.repo.active_consent(provider_id, project_id, CONSENT_SCOPE)

    def require(
        self,
        provider: AIProvider,
        *,
        project_id: str | None,
        purpose: str,
        data_summary: str,
    ) -> ConsentRecord | None:
        if provider.is_local:
            return None
        record = self.active(provider.id, project_id)
        if record is None:
            raise ConsentRequiredError(
                details={
                    "provider_id": provider.id,
                    "provider_label": provider.label,
                    "project_id": project_id,
                    "scope": CONSENT_SCOPE,
                    "purpose": purpose,
                    "data_summary": data_summary,
                }
            )
        return record
