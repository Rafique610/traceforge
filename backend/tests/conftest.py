import pytest

from traceforge.agent import axforge, beatapi


@pytest.fixture(autouse=True)
def _providers_start_open(monkeypatch, tmp_path_factory):
    """The first-failure halts are per process: every test starts with both providers open, and the
    real AxForge request spacing is switched off (tests that check it set it themselves)."""
    monkeypatch.setattr(axforge, "MIN_START_INTERVAL_S", 0.0)
    monkeypatch.setattr(  # never the real shared pacing state of the machine
        axforge, "PACING_FILE", tmp_path_factory.mktemp("pacing") / "axforge_pacing.json"
    )
    axforge.reset_halt()
    beatapi.reset_halt()
    yield
    axforge.reset_halt()
    beatapi.reset_halt()


@pytest.fixture(autouse=True)
def _slot2_marker_isolated(tmp_path, monkeypatch):
    """Tests never read the real runs/axforge_keys_verified.json (it enables key slot 2 and its
    pacing jitter in the real repository). Tests that need slot 2 set their own marker."""
    from traceforge.agent import axforge

    monkeypatch.setattr(axforge, "ENABLE_MARKER", tmp_path / "no_keys_verified.json")


@pytest.fixture(autouse=True)
def _beatapi_stop_files_isolated(tmp_path_factory, monkeypatch):
    """Tests never read or write the real BeatAPI pause / hard-stop files (a test 402 once wrote a
    hard stop for worker_1 into the real .cache). Tests that patch ROOT themselves still win."""
    d = tmp_path_factory.mktemp("beatapi_root")
    monkeypatch.setattr(beatapi, "PAUSE_FILE", d / ".cache" / "beatapi_PAUSE")
    monkeypatch.setattr(beatapi, "ERROR_LEDGER", d / "beatapi_errors.jsonl")
    monkeypatch.setattr(beatapi, "AUTH_FILE", d / ".cache" / "beatapi_AUTHORIZED.json")
    # Fake-client tests use several labels; the single-account gate has its own tests.
    monkeypatch.setattr(beatapi, "is_authorized", lambda account: True)
    real = beatapi.hard_stop_file

    def isolated(account):
        return d / real(account).name if beatapi.ROOT == ROOT_REAL else real(account)

    monkeypatch.setattr(beatapi, "hard_stop_file", isolated)


ROOT_REAL = beatapi.ROOT
