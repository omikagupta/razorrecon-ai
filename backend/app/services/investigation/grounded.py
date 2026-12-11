"""Bounded browser investigation workflow with durable evidence provenance."""

from hashlib import sha256
from time import perf_counter

from fastapi import HTTPException
from sqlalchemy import select, text

from app.ai.investigation.evidence_package import VERSION, deterministic_facts, evidence_package
from app.ai.providers.provider import BoundedGeminiProvider, ProviderFailure
from app.ai.schemas.grounded import grounded_prompt, validate_grounded
from app.core.config import settings
from app.db.workspace import workspace_session
from app.models.reconciliation import Investigation
from app.services.investigation.persistence import persist_investigation

REASONS = {
    "UNAVAILABLE": "External investigation is disabled or unavailable.",
    "CONSENT_REQUIRED": "External investigation requires explicit permission for this request.",
    "EVIDENCE_INCOMPLETE": "The evidence is missing, contradictory or exceeds the package limit.",
    "RATE_LIMITED": "The external investigation usage limit was reached.",
    "BUSY": "The external investigation capacity is busy.",
    "TIMEOUT": "The external provider exceeded its request deadline.",
    "INVALID_RESPONSE": "The external provider returned unsupported claims, citations or structure.",
}


def external_enabled(db):
    return bool(db.info.get("verified_actor_id") and settings.llm_provider == "gemini"
                and settings.investigation_external_organization == str(db.info["organization_id"])
                and settings.gemini_api_key and settings.llm_model)


def reserve_external_call(db):
    # Charge the quota before attempting external work. A rollback of the
    # investigation cannot refund a request that may have reached the provider.
    with workspace_session(db.info["organization_id"], db.info["verified_session_digest"]) as budget:
        reserved = budget.execute(text("""
            INSERT INTO investigation_provider_windows (organization_id,hour,attempts)
            VALUES (:org, floor(extract(epoch FROM clock_timestamp())/3600)::bigint, 1)
            ON CONFLICT (organization_id,hour) DO UPDATE
              SET attempts=investigation_provider_windows.attempts+1
              WHERE investigation_provider_windows.attempts<5
            RETURNING attempts
        """), {"org": db.info["organization_id"]}).scalar_one_or_none()
        budget.commit()
        return reserved is not None


def try_provider(db, package, facts, consent):
    if not external_enabled(db):
        return "UNAVAILABLE", None, {}
    if not consent:
        return "CONSENT_REQUIRED", None, {}
    if facts["missing_information"]:
        return "EVIDENCE_INCOMPLETE", None, {}
    if not any(db.scalar(text("SELECT pg_try_advisory_xact_lock(907401,:slot)"), {"slot": slot}) for slot in (1, 2)):
        return "BUSY", None, {}
    try:
        provider = BoundedGeminiProvider(settings.gemini_api_key.get_secret_value(), settings.llm_model)
    except RuntimeError:
        return "UNAVAILABLE", None, {}
    if not reserve_external_call(db):
        return "RATE_LIMITED", None, {}
    metadata = {"provider": provider.name, "model": provider.model}
    started = perf_counter()
    try:
        raw, usage = provider.complete(grounded_prompt(package, facts))
        metadata["usage"] = usage
        return "SUCCESS", validate_grounded(raw, package, facts), metadata
    except ProviderFailure as error:
        return error.status, None, metadata
    except ValueError:
        return "INVALID_RESPONSE", None, metadata
    finally:
        metadata["duration_ms"] = round((perf_counter() - started) * 1000, 2)


def serialize(item):
    return {
        "exception_id": item.exception_id, "investigation_id": item.investigation_id,
        "investigation_mode": item.investigation_mode, "ai_provider_status": item.ai_provider_status,
        "evidence_count": item.evidence_count, "deterministic_analysis": item.deterministic_analysis,
        "ai_analysis": item.ai_analysis,
        "fallback_reason": item.fallback_reason if item.context else ("Legacy fallback." if item.fallback_reason else None),
        "created_at": item.created_at, "context": item.context,
        "verified_actor_id": item.verified_actor_id,
    }


def investigate_exception(db, exception, allow_external=False, idempotency_key=None):
    package = evidence_package(db, exception)
    actor = db.info.get("verified_actor_id")
    flavor = "external" if allow_external else "deterministic"
    identity = f"{package['organization_id']}:{actor}:{exception.exception_id}:{VERSION}:{flavor}:{idempotency_key or package['fingerprint']}"
    dedupe = sha256(identity.encode()).hexdigest()
    lock = int.from_bytes(bytes.fromhex(dedupe[:16]), "big", signed=True)
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:lock)"), {"lock": lock}):
        raise HTTPException(409, "An investigation for this request is already running. Check the saved history.")
    prior = db.scalar(select(Investigation).where(Investigation.dedupe_key == dedupe))
    if prior:
        return serialize(prior)
    facts = deterministic_facts(package)
    status, report, metadata = try_provider(db, package, facts, allow_external)
    if actor and not db.scalar(text("SELECT public.investigation_actor_matches(:org,:actor)"),
                               {"org": db.info["organization_id"], "actor": actor}):
        raise HTTPException(401, "Your investigation session is no longer authorized.")
    db.refresh(exception, with_for_update=True)
    if evidence_package(db, exception)["fingerprint"] != package["fingerprint"]:
        raise HTTPException(409, "Evidence or exception status changed. Reload before investigating again.")
    result = {
        "exception_id": exception.exception_id, "verified_actor_id": actor, "dedupe_key": dedupe,
        "investigation_mode": "AI_ASSISTED" if report else "DETERMINISTIC_FALLBACK",
        "deterministic_analysis": facts, "ai_analysis": report, "ai_provider_status": status,
        "evidence_count": package["source_count"], "fallback_reason": REASONS.get(status),
        "context": {"analysis_version": VERSION, "evidence_package": package, "provider": metadata},
    }
    return serialize(persist_investigation(db, result))
