"""POST /incidents/{id}/investigate: run the agent pipeline + repair loop in a background task.

The route answers 202 at once; the frontend polls GET /incidents/{id} for the state changes the
pipeline writes (SNAPSHOT_LOCKED ... DIAGNOSED -> PATCH_PROPOSED -> VALIDATING ->
VERIFIED/UNVERIFIED -> REVIEW_PENDING, or INCONCLUSIVE -> REVIEW_PENDING), and GET
/incidents/{id}/events for those transitions plus the progress events written here
(`investigation_started`, one `sandbox_run` per finished sandbox test run); see
docs/API_ENGINEER_ACTIONS.md. Unconsumed engineer guidance is handed to the model as labelled
`engineer_note` evidence (`_EngineerGuidanceContext`). Gateway, case source
and sandbox come from an injectable `InvestigationFactory` (override `get_factory` in tests);
the default one builds them from Settings and answers 503 when no provider/manifest is
configured. Hidden tests, max attempts and isolation are those of agent/repair_run.py and are
not changed here."""

import hashlib
import json
import logging
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session, sessionmaker

from traceforge import database
from traceforge.agent.persist import RunLog, record_missing_evidence, save_outcome
from traceforge.agent.pipeline import Sources
from traceforge.agent.repair_run import run_case_with_repair
from traceforge.config import Settings, get_settings
from traceforge.contracts.case_manifest import REPAIRABLE
from traceforge.database import get_db
from traceforge.incidents import repository
from traceforge.incidents.models import AuditEvent, Incident
from traceforge.incidents.states import State

log = logging.getLogger(__name__)
router = APIRouter(prefix="/incidents", tags=["investigation"])
lab_cases_router = APIRouter(prefix="/lab-cases", tags=["investigation"])

NOT_A_LAB_BUG = (
    "this incident is not linked to a lab bug, and only lab bugs can be investigated for now "
    "(the sandbox needs the bug's repository and tests); create one from New incident > Lab bug"
)


def _has_bundle(settings: Settings, case_id: str) -> bool:
    return (settings.evidence_dir / f"{case_id}.json").is_file()


@lab_cases_router.get("")
def list_lab_cases(settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    """Lab bugs Investigate can run on this server: in the configured manifest and with a saved
    evidence bundle. Only id and service are returned: cause and fault family are the answer."""
    if not settings.manifest:
        return {"configured": False, "cases": []}
    try:
        raw = json.loads(Path(settings.manifest).read_text("utf-8"))
    except (OSError, ValueError):
        return {"configured": False, "cases": []}
    cases = [
        {"case_id": c["case_id"], "service": c["service"]}
        for c in raw
        if _has_bundle(settings, c["case_id"])
    ]
    return {"configured": True, "cases": sorted(cases, key=lambda c: c["case_id"])}


_running: set[uuid.UUID] = set()
_lock = threading.Lock()


@dataclass
class Plan:
    """Everything one investigation needs; built per incident by the factory."""

    sources: Sources
    chat_fn: Callable[..., Any]
    run_tests: Callable[..., Any]
    repo_path: str
    base_sha: str
    allowlist: list[str]
    visible_test_sources: list[str] = field(default_factory=list)
    condition: str = "G1"
    pipeline: str = "v4"
    symptom: Any = None
    settings: Settings | None = None
    dataset_sha256: str | None = None
    cleanup: Callable[[], None] | None = None


class _SymptomPersistingEvidence:
    """Evidence source that stores the bundle INCLUDING the v5 symptom items before the pipeline
    runs. The pipeline stores the raw bundle and appends symptom items afterwards, so a diagnosis
    citing one of those items failed the DIAGNOSED guard ("ids not stored"). The appended items
    are deterministic (`with_symptom`), so the pipeline's own bundle matches what is stored."""

    def __init__(self, inner: Any, db: Session, symptom: Any):
        self.inner, self.db, self.symptom = inner, db, symptom

    def collect(self, incident_id: str, service: str, case: Any):
        bundle = self.inner.collect(incident_id, service, case)
        if self.symptom is not None and self.symptom.status in ("ok", "no_failure"):
            from traceforge.agent.symptom import with_symptom

            if not repository.list_evidence(self.db, uuid.UUID(incident_id)):
                repository.save_evidence_bundle(self.db, with_symptom(bundle, self.symptom))
                self.db.commit()
        return bundle

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


class _EngineerGuidanceContext:
    """Context source that, right after retrieval, appends the incident's engineer guidance to
    the evidence bundle as `engineer_note` items (origin `engineer:<kind>`, content prefixed
    "ENGINEER-SUPPLIED NOTE"), stores them and marks the guidance consumed. It wraps the context
    source, not the evidence source, because the v5 pipeline appends symptom items after
    collection: notes added here come after them, so stored and in-memory ids agree.
    Retrieval itself is unchanged (it runs on the collected evidence only). Same pattern as
    agent/config_grounding.py; the frozen pipeline is not changed."""

    def __init__(self, inner: Any, db: Session, incident_id: uuid.UUID):
        self.inner, self.db, self.incident_id = inner, db, incident_id

    def retrieve(self, evidence: Any, *a: Any, **k: Any) -> Any:
        from traceforge.guidance.service import attach_guidance

        ctx = self.inner.retrieve(evidence, *a, **k)
        attach_guidance(self.db, self.incident_id, evidence)
        return ctx

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


def _progress(sf: sessionmaker, incident_id: uuid.UUID, kind: str, payload: dict) -> None:
    """A progress audit event (no state change), in its own session; never raises."""
    try:
        with sf() as db:
            inc = repository.get_incident(db, incident_id)
            repository.add_event(
                db,
                AuditEvent(
                    incident_id=incident_id, actor="system", event_type=kind,
                    from_state=inc.state if inc else None, to_state=None, payload=payload,
                    payload_sha256=hashlib.sha256(
                        json.dumps(payload, sort_keys=True).encode()
                    ).hexdigest(),
                ),
            )  # fmt: skip
            db.commit()
    except Exception:  # pragma: no cover
        log.exception("could not record %s", kind)


def _reporting(run_tests: Callable[..., Any], sf: sessionmaker, incident_id: uuid.UUID):
    """run_tests that writes a `sandbox_run` event (counts only) after every finished run."""

    def run(req: Any) -> Any:
        res = run_tests(req)
        _progress(
            sf, incident_id, "sandbox_run",
            {"suite": req.suite, "passed": res.passed, "failed": res.failed,
             "timed_out": bool(res.timed_out), "error": bool(res.error)},
        )  # fmt: skip
        return res

    return run


def provider_ready(s: Settings) -> bool:
    """True when the configured provider can be called (a key is set; ollama needs none).
    Only presence is checked: key values are never read out or logged."""
    p = s.llm_provider
    if p == "ollama":
        return True
    if p == "axforge":
        key = s.axforge_api_key2 if s.axforge_key_slot == "2" else s.axforge_api_key
    else:
        key = getattr(s, f"{p}_api_key")
    return bool(key.get_secret_value())


class InvestigationFactory:
    """Default factory: real provider gateway, manifest case source, saved evidence, sandbox."""

    def check(self, settings: Settings, incident: Incident) -> None:
        """Raise HTTPException (503/422) when this incident cannot be investigated here."""
        if not provider_ready(settings):
            raise HTTPException(
                503,
                f"no LLM provider is configured (provider '{settings.llm_provider}' has no "
                "credentials); set TRACEFORGE_LLM_PROVIDER and its key, then retry",
            )
        if not settings.manifest:
            raise HTTPException(503, "no case source is configured (set TRACEFORGE_MANIFEST)")
        from traceforge.agent.real_sources import ManifestCaseSource

        try:
            ManifestCaseSource(settings.manifest).get(incident.case_id)
        except (KeyError, OSError, ValueError):
            raise HTTPException(
                422, f"case {incident.case_id!r} is not in the configured manifest"
            ) from None
        if not _has_bundle(settings, incident.case_id):
            raise HTTPException(
                422, f"no saved evidence for case {incident.case_id!r} on this server, so it "
                "cannot be investigated here; pick a lab bug from New incident",
            )  # fmt: skip

    def build(self, settings: Settings, incident: Incident) -> Plan:  # pragma: no cover (live)
        from functools import partial
        from pathlib import Path

        from traceforge.agent import gateway
        from traceforge.agent import symptom as symptom_mod
        from traceforge.agent.e2e import allowlist, build_repo, rm_tree, visible_sources
        from traceforge.agent.lab_collect import SCRATCH
        from traceforge.agent.real_sources import (
            HiddenLeakGuard,
            ManifestCaseSource,
            make_sandbox_run_tests,
            real_sources,
        )
        from traceforge.agent.retrieval_select import select_retrieval
        from traceforge.repair.worktree import worktree

        manifest = Path(settings.manifest)
        datasets = settings.datasets_dir or manifest.parents[1]
        case = ManifestCaseSource(manifest).get(incident.case_id)
        repo_dir = SCRATCH / "repos" / f"inv-{incident.id}"
        rm_tree(repo_dir)
        repo, head = build_repo(case, datasets, repo_dir)
        from traceforge.agent import config_grounding
        from traceforge.repair import config_scope

        config_scope.apply()  # opt-in TRACEFORGE_CONFIG_SCOPE=declared; default frozen rule
        from traceforge.agent import multi_target

        multi_target.apply()  # opt-in TRACEFORGE_MULTI_TARGET=on; default single target
        from traceforge.agent import permissions

        permissions.apply()  # opt-in TRACEFORGE_PERMISSIONS=ui: engineer approves in the UI
        from traceforge.agent import attempt_recovery

        attempt_recovery.apply()  # opt-in TRACEFORGE_ATTEMPT_RECOVERY=on
        # opt-in TRACEFORGE_CFG_GROUNDING=retrieved; default unchanged
        src = permissions.wrap_sources(
            config_grounding.apply(
                select_retrieval(real_sources(manifest, settings.evidence_dir, repo), repo)
            )
        )
        guard = HiddenLeakGuard(
            datasets / "hidden_tests",
            [case.case_id],
            [repo / "lab" / case.service / "tests", datasets / "reproducers" / case.case_id],
        )
        v5 = settings.investigate_pipeline == "v5"
        chat = guard.wrap(
            partial(gateway.chat, settings=settings, replicate_index=0, seed=0,
                    temperature=0.0, use_cache=not v5)
        )  # fmt: skip
        run_tests = make_sandbox_run_tests(repo, datasets, case.service)
        sym = None
        if v5:
            with worktree(str(repo), head) as wt:
                sym = symptom_mod.collect_symptom(run_tests, str(wt), case.case_id)
            if (why := symptom_mod.validate(sym, guard.check)) and sym.status == "ok":
                sym.status = f"blocked: {why[0]}"
        cleanup = lambda: rm_tree(repo_dir)  # noqa: E731
        if settings.investigate_regression != "off":  # opt-in; "off" leaves run_tests as is
            from contextlib import ExitStack

            from traceforge.regression.sandbox_adapter import make_sandbox_selected, wire_regression

            stack = ExitStack()
            run_tests = wire_regression(
                run_tests, layer=settings.investigate_regression, repo_path=repo, base_sha=head,
                selected=make_sandbox_selected(repo, case.service),
                condition=settings.investigate_condition, hidden_markers=sorted(guard.markers),
                extra_leak_check=guard.check, stack=stack,
            )  # fmt: skip
            cleanup = lambda: (stack.close(), rm_tree(repo_dir))  # noqa: E731
        return Plan(
            sources=src, chat_fn=chat, run_tests=run_tests, repo_path=str(repo), base_sha=head,
            allowlist=allowlist(repo, case.service),
            visible_test_sources=visible_sources(repo, datasets, case),
            condition=settings.investigate_condition, pipeline=settings.investigate_pipeline,
            symptom=sym, settings=settings, dataset_sha256=src.cases.sha256,
            cleanup=cleanup,
        )  # fmt: skip


def get_factory() -> InvestigationFactory:
    return InvestigationFactory()


def get_session_factory() -> sessionmaker:
    return database.SessionLocal


def _fail(sf: sessionmaker, incident_id: uuid.UUID, exc: Exception) -> None:
    payload = {"error": type(exc).__name__, "message": str(exc)[:300]}
    try:
        with sf() as db:
            inc = repository.get_incident(db, incident_id)
            repository.add_event(
                db,
                AuditEvent(
                    incident_id=incident_id, actor="system", event_type="investigation_failed",
                    from_state=inc.state if inc else None, to_state=None, payload=payload,
                    payload_sha256=hashlib.sha256(json.dumps(payload).encode()).hexdigest(),
                ),
            )  # fmt: skip
            db.commit()
    except Exception:  # pragma: no cover
        log.exception("could not record investigation failure")


def _begin_permissions(sf: sessionmaker, incident_id: uuid.UUID) -> None:
    """With TRACEFORGE_PERMISSIONS=ui, requests go to the engineer through the audit trail and
    the UI (permission_api.DbBroker); otherwise nothing changes (strict rules, no requests)."""
    from traceforge.agent import permissions

    if permissions.mode() == "ui":
        from traceforge.permission_api import DbBroker

        permissions.begin(DbBroker(sf, incident_id))
    elif (pb := permissions.policy_broker()) is not None:
        permissions.begin(pb)


def investigate(
    sf: sessionmaker, factory: InvestigationFactory, settings: Settings, incident_id: uuid.UUID
) -> None:
    """The background job: never raises; a failure becomes an `investigation_failed` event."""
    plan: Plan | None = None
    try:
        with sf() as db:
            from traceforge.guidance.repository import list_guidance

            pending = len(list_guidance(db, incident_id, unconsumed=True))
        _progress(sf, incident_id, "investigation_started", {"engineer_guidance_pending": pending})
        with sf() as db:
            inc = repository.get_incident(db, incident_id)
            plan = factory.build(settings, inc)
            case = plan.sources.cases.get(inc.case_id)
            if plan.pipeline == "v5":
                plan.sources.evidence = _SymptomPersistingEvidence(
                    plan.sources.evidence, db, plan.symptom
                )
            plan.sources.context = _EngineerGuidanceContext(plan.sources.context, db, incident_id)
            runlog, artifacts = RunLog(_reporting(plan.run_tests, sf, incident_id)), {}
            _begin_permissions(sf, incident_id)
            rec = run_case_with_repair(
                inc, plan.condition, plan.sources, repo_path=plan.repo_path,
                base_sha=plan.base_sha, run_tests=runlog, allowlist=plan.allowlist,
                visible_test_sources=plan.visible_test_sources, db=db,
                settings=plan.settings or settings, chat_fn=plan.chat_fn,
                dataset_sha256=plan.dataset_sha256, artifacts=artifacts,
                pipeline=plan.pipeline, symptom=plan.symptom,
            )  # fmt: skip
            graph = getattr(plan.sources.context, "graph", None)
            save_outcome(
                db, inc, cause_class=rec.diagnosis.cause_class, base_sha=case.base_sha,
                rr=artifacts.get("repair"), runlog=runlog,
                graph=graph if case.cause_class in REPAIRABLE else None,
            )  # fmt: skip
            db.refresh(inc)
            if (
                inc.state is State.REVIEW_PENDING
                and rec.diagnosis.cause_class == "insufficient_evidence"
            ):
                record_missing_evidence(db, inc, artifacts.get("evidence"), rec.failure_reason)
    except Exception as exc:
        log.exception("investigation of %s failed", incident_id)
        _fail(sf, incident_id, exc)
    finally:
        from traceforge.agent import permissions

        permissions.end()
        keep = False
        try:
            from traceforge.executions import keep_workspace

            keep = keep_workspace(sf, incident_id)  # a reinvestigation keeps its copy to inspect
        except Exception:  # pragma: no cover
            log.exception("could not check the execution marker")
        if plan is not None and plan.cleanup and not keep:
            try:
                plan.cleanup()
            except Exception:  # pragma: no cover
                log.exception("investigation cleanup failed")
        with _lock:
            _running.discard(incident_id)


@router.post("/{incident_id}/investigate", status_code=202)
def start_investigation(
    incident_id: uuid.UUID,
    background: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    factory: Annotated[InvestigationFactory, Depends(get_factory)],
    sf: Annotated[sessionmaker, Depends(get_session_factory)],
):
    inc = repository.get_incident(db, incident_id)
    if inc is None:
        raise HTTPException(404, "incident not found")
    if not inc.case_id:
        raise HTTPException(422, NOT_A_LAB_BUG)
    if inc.state is not State.CREATED:
        raise HTTPException(409, f"incident is {inc.state}; only CREATED incidents can start")
    factory.check(settings, inc)  # 503 / 422 before anything starts
    db.rollback()  # end the read transaction: the background job uses its own session
    with _lock:
        if incident_id in _running:
            raise HTTPException(409, "investigation already running for this incident")
        _running.add(incident_id)
    background.add_task(investigate, sf, factory, settings, incident_id)
    return {"status": "started", "incident_id": str(incident_id)}
