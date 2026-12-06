"""Showcase seed: recorded TF-A4 runs replayed through the normal lifecycle into an empty DB."""

import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from traceforge import showcase_seed
from traceforge.database import Base
from traceforge.guidance import models as _g  # noqa: F401
from traceforge.incidents import models as _i  # noqa: F401
from traceforge.incidents import repository
from traceforge.incidents.states import State
from traceforge.repair import models as _r  # noqa: F401
from traceforge.repair import repository as repair
from traceforge.reports.builder import build_report
from traceforge.reviews import models as _rv  # noqa: F401


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)  # fmt: skip
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)() as s:
        yield s


def test_fixture_is_small_and_has_nothing_hidden():
    files = sorted(showcase_seed.DATA.glob("*.json"))
    assert len(files) == 8 and sum(f.stat().st_size for f in files) < 300_000
    for f in files:
        assert "hidden" not in f.read_text("utf-8").lower(), f.name


def test_seed_replays_recorded_runs_once(db):
    assert showcase_seed.seed(db) == 8
    assert showcase_seed.seed(db) == 0  # not empty any more
    items, total = repository.list_incidents(db, None, 100, 0)
    assert total == 8 and all(i.state is State.REVIEW_PENDING for i in items)
    by_case = {i.case_id: i for i in items}
    outcomes = {}
    for case_id, inc in by_case.items():
        events = repository.list_events(db, inc.id)
        assert events[1].event_type == "recorded_run"
        assert events[1].payload["source_tag"] == f"recorded TF-A4 run {case_id}"
        to = [e.to_state for e in events if e.to_state]
        outcomes[case_id] = (
            "VERIFIED" if State.VERIFIED in to else "UNVERIFIED" if State.UNVERIFIED in to
            else "INCONCLUSIVE" if State.INCONCLUSIVE in to else "DIAGNOSED"
        )  # fmt: skip
        report = build_report(db, inc.id)
        assert report.header.case_id == case_id
    assert sorted(outcomes.values()).count("VERIFIED") == 5
    assert outcomes["tfa4-033"] == "UNVERIFIED" and outcomes["tfa4-160"] == "INCONCLUSIVE"
    assert (
        outcomes["tfa4-147"] == "DIAGNOSED"
        and by_case["tfa4-147"].cause_class == "runtime_dependency"
    )  # noqa: E501
    kinds = [e.event_type for e in repository.list_events(db, by_case["tfa4-097"].id)]
    assert kinds.count("permission_requested") == kinds.count("permission_decided") >= 1
    assert "permission_requested" not in [  # only the recorded permission case carries requests
        e.event_type for e in repository.list_events(db, by_case["tfa4-001"].id)
    ]
    assert repair.get_patch(db, by_case["tfa4-147"].id) is None
    patch = repair.get_patch(db, by_case["tfa4-001"].id)
    fx = json.loads((showcase_seed.DATA / "tfa4-001.json").read_text("utf-8"))
    assert patch.sha256 == fx["run"]["patch_sha256"]
