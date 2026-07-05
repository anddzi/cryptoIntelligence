"""Phase 1 stub providers.

``test_connection`` returns honest results without any external call:
  * key required + no key stored  -> missing_key
  * otherwise                     -> not_configured, with a message stating
                                     the real connectivity test arrives with
                                     the provider adapter in its own phase.

Real HTTP test logic replaces the internals in each provider's phase without
touching the interface, routes, or tests.
"""

from __future__ import annotations

from app.integrations.base import (
    IntegrationProvider,
    IntegrationStatus,
    IntegrationTestResult,
)
from app.integrations.registry import ProviderDefinition


class StubProvider(IntegrationProvider):
    def __init__(self, definition: ProviderDefinition, *, has_secret: bool, enabled: bool) -> None:
        self.provider_name = definition.name
        self.required_for_mvp = definition.required_for_mvp
        self.secret_fields = list(definition.secret_fields)
        self._display_name = definition.display_name
        self._has_secret = has_secret
        self._enabled = enabled

    async def is_enabled(self) -> bool:
        return self._enabled

    async def test_connection(self) -> IntegrationTestResult:
        if self.secret_fields and not self._has_secret:
            return IntegrationTestResult(
                ok=False,
                status=IntegrationStatus.MISSING_KEY,
                message=(
                    f"{self._display_name} requires credentials "
                    f"({', '.join(self.secret_fields)}). Add them in Settings."
                ),
            )
        if not self.secret_fields:
            return IntegrationTestResult(
                ok=True,
                status=IntegrationStatus.NOT_CONFIGURED,
                message=(
                    f"{self._display_name} needs no key. The real connectivity "
                    "test will be added with the provider adapter in a later phase."
                ),
            )
        return IntegrationTestResult(
            ok=True,
            status=IntegrationStatus.NOT_CONFIGURED,
            message=(
                "Credentials are stored. The real connectivity test will be "
                "added with the provider adapter in a later phase."
            ),
        )


def build_provider(
    definition: ProviderDefinition, *, has_secret: bool, enabled: bool
) -> IntegrationProvider:
    return StubProvider(definition, has_secret=has_secret, enabled=enabled)
