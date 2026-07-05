"""Integration key CRUD, status derivation and connection testing.

Security invariants enforced here:
  * plaintext secrets exist only inside the request scope;
  * responses contain only ``has_key`` + masked suffix;
  * every stored secret value is registered with the SecretRedactor;
  * deleting a key is a hard row delete.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import APIError
from app.core.redactor import redactor
from app.core.secrets import SecretCipherError, get_cipher, mask_secret
from app.integrations import factory
from app.integrations.base import IntegrationStatus, IntegrationTestResult, derive_status
from app.integrations.registry import ProviderDefinition, all_definitions, get_definition
from app.models.integration import Integration
from app.models.integration_secret import IntegrationSecret
from app.schemas.integration import IntegrationOut


def _requires_secret(definition: ProviderDefinition) -> bool:
    return bool(definition.secret_fields) and not definition.secret_optional


def _provider_or_404(provider: str) -> ProviderDefinition:
    definition = get_definition(provider)
    if definition is None:
        raise APIError(
            code="provider_not_found",
            message=f"Unknown provider '{provider}'.",
            status_code=404,
        )
    return definition


async def _get_or_create_row(session: AsyncSession, definition: ProviderDefinition) -> Integration:
    result = await session.execute(
        select(Integration).where(Integration.provider == definition.name)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = Integration(
            provider=definition.name,
            enabled=definition.enabled_by_default,
            status=derive_status(
                enabled=definition.enabled_by_default,
                requires_secret=_requires_secret(definition),
                has_secret=False,
                last_status=None,
            ).value,
            has_secret=False,
        )
        session.add(row)
        await session.flush()
    return row


def _to_out(definition: ProviderDefinition, row: Integration) -> IntegrationOut:
    return IntegrationOut(
        provider=definition.name,
        display_name=definition.display_name,
        why_needed=definition.why_needed,
        required_for_mvp=definition.required_for_mvp,
        deferred=definition.deferred,
        tier=definition.tier,
        secret_fields=definition.secret_fields,
        enabled=row.enabled,
        status=IntegrationStatus(row.status),
        has_key=row.has_secret,
        masked_key=row.masked_secret,
        last_successful_sync=row.last_successful_sync,
        last_error=row.last_error,
    )


async def list_integrations(session: AsyncSession) -> list[IntegrationOut]:
    out: list[IntegrationOut] = []
    for definition in all_definitions():
        row = await _get_or_create_row(session, definition)
        out.append(_to_out(definition, row))
    await session.commit()
    return out


def _resolve_values(
    definition: ProviderDefinition, key: str | None, values: dict[str, str] | None
) -> dict[str, str]:
    if not definition.secret_fields:
        raise APIError(
            code="provider_has_no_key",
            message=f"{definition.display_name} does not use an API key.",
            status_code=400,
        )
    if key is not None and values is not None:
        raise APIError(
            code="invalid_key_payload",
            message="Provide either 'key' or 'values', not both.",
            status_code=400,
        )
    if key is not None:
        if len(definition.secret_fields) != 1:
            raise APIError(
                code="invalid_key_payload",
                message=(
                    f"{definition.display_name} requires multiple fields "
                    f"({', '.join(definition.secret_fields)}). Use 'values'."
                ),
                status_code=400,
            )
        return {definition.secret_fields[0]: key}
    if values is None:
        raise APIError(
            code="invalid_key_payload",
            message="Provide 'key' or 'values'.",
            status_code=400,
        )
    expected = set(definition.secret_fields)
    provided = set(values)
    if provided != expected:
        missing = sorted(expected - provided)
        unknown = sorted(provided - expected)
        raise APIError(
            code="invalid_key_payload",
            message="Secret fields do not match this provider.",
            status_code=400,
            details={"missing_fields": missing, "unknown_fields": unknown},
        )
    for field, value in values.items():
        if not value or not value.strip():
            raise APIError(
                code="invalid_key_payload",
                message=f"Field '{field}' must not be empty.",
                status_code=400,
            )
        if len(value) > 4096:
            raise APIError(
                code="invalid_key_payload",
                message=f"Field '{field}' exceeds the maximum length.",
                status_code=400,
            )
    return values


async def save_key(
    session: AsyncSession,
    settings: Settings,
    provider: str,
    *,
    key: str | None,
    values: dict[str, str] | None,
) -> tuple[str, str]:
    """Encrypt and store credentials. Returns (provider, masked_key)."""
    definition = _provider_or_404(provider)
    resolved = _resolve_values(definition, key, values)

    cipher = get_cipher(settings)
    ciphertext = cipher.encrypt_mapping(resolved)

    result = await session.execute(
        select(IntegrationSecret).where(IntegrationSecret.provider == provider)
    )
    secret_row = result.scalar_one_or_none()
    if secret_row is None:
        secret_row = IntegrationSecret(
            provider=provider, encrypted_secret={"ciphertext": ciphertext}
        )
        session.add(secret_row)
    else:
        secret_row.encrypted_secret = {"ciphertext": ciphertext}

    primary_value = resolved[definition.secret_fields[0]]
    masked = mask_secret(primary_value)

    row = await _get_or_create_row(session, definition)
    row.has_secret = True
    row.masked_secret = masked
    row.status = derive_status(
        enabled=row.enabled,
        requires_secret=True,
        has_secret=True,
        last_status=None,
    ).value
    await session.commit()

    # Register every stored value so the redactor catches exact matches
    # anywhere (logs, future AI prompts).
    for value in resolved.values():
        redactor.register_secret(value)

    return provider, masked


async def delete_key(session: AsyncSession, provider: str) -> None:
    definition = _provider_or_404(provider)
    await session.execute(
        delete(IntegrationSecret).where(IntegrationSecret.provider == provider)
    )
    row = await _get_or_create_row(session, definition)
    row.has_secret = False
    row.masked_secret = None
    row.status = derive_status(
        enabled=row.enabled,
        requires_secret=_requires_secret(definition),
        has_secret=False,
        last_status=None,
    ).value
    await session.commit()


async def update_provider(
    session: AsyncSession,
    provider: str,
    *,
    enabled: bool | None,
    config: dict[str, object] | None,
) -> IntegrationOut:
    definition = _provider_or_404(provider)
    row = await _get_or_create_row(session, definition)
    if enabled is not None:
        row.enabled = enabled
    if config is not None:
        row.non_secret_config = {**(row.non_secret_config or {}), **config}
    try:
        last_status: IntegrationStatus | None = IntegrationStatus(row.status)
    except ValueError:
        last_status = None
    row.status = derive_status(
        enabled=row.enabled,
        requires_secret=_requires_secret(definition),
        has_secret=row.has_secret,
        last_status=last_status,
    ).value
    await session.commit()
    return _to_out(definition, row)


async def get_decrypted_secret(
    session: AsyncSession, settings: Settings, provider: str
) -> dict[str, str] | None:
    """Decrypt stored credentials for server-side adapter use only.
    Never expose the returned values through any API response or log."""
    result = await session.execute(
        select(IntegrationSecret).where(IntegrationSecret.provider == provider)
    )
    secret_row = result.scalar_one_or_none()
    if secret_row is None:
        return None
    ciphertext = secret_row.encrypted_secret.get("ciphertext", "")
    try:
        return get_cipher(settings).decrypt_mapping(ciphertext)
    except SecretCipherError:
        return None


async def test_provider(
    session: AsyncSession, settings: Settings, provider: str
) -> IntegrationTestResult:
    definition = _provider_or_404(provider)
    row = await _get_or_create_row(session, definition)

    secret_values = await get_decrypted_secret(session, settings, provider)
    provider_impl = factory.build_provider(
        definition,
        has_secret=row.has_secret,
        enabled=row.enabled,
        secret_values=secret_values,
    )
    result = await provider_impl.test_connection()

    row.status = derive_status(
        enabled=row.enabled,
        requires_secret=_requires_secret(definition),
        has_secret=row.has_secret,
        last_status=result.status,
    ).value
    row.last_error = None if result.ok else result.message
    if result.ok and result.status == IntegrationStatus.CONNECTED:
        row.last_successful_sync = datetime.now(UTC)
    await session.commit()
    return result
