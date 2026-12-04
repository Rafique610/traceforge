# ruff: noqa: E501
"""Live check for TF-A4-v1.1 runtime controls: inject a real infrastructure fault into a running
dependency, observe the real app symptom, revert, observe recovery.

Same isolation as `live.py` (own compose project, throwaway non-root probe container). Faults are
applied with `docker compose exec` inside the dependency container or with `docker network`; any
credential is expanded inside the container from its own environment, never passed on the host argv
and never printed. Every apply has a revert, run in `finally`.
"""

from pathlib import Path

from traceforge.faultgen import live

PROBE_DB_WRITE = (
    "from sqlalchemy import text\n"
    "from app.db import get_engine\n"
    "try:\n"
    "    with get_engine().begin() as c:\n"
    "        c.execute(text('CREATE TABLE IF NOT EXISTS tf_probe (x int)'))\n"
    "    print('DB_OK')\n"
    "except Exception as e:\n"
    "    print('DB_FAILED', type(e).__name__)\n"
)
_PSQL = 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d postgres -c'
_NET = "@network"  # marker: disconnect the service's container from the project network

# name -> (service, apply, revert, probe, healthy output, failed-output prefix)
FAULTS = {
    "redis_stopped": (
        "lab_redis",
        "@stop",
        "@start",
        live.PROBE,
        "ENQUEUE_OK",
        "ENQUEUE_FAILED ConnectionError",
    ),
    "db_stopped": (
        "lab_db",
        "@stop",
        "@start",
        live.PROBE_DB,
        "DB_OK",
        "DB_FAILED OperationalError",
    ),
    "redis_auth": (
        "lab_redis",
        "redis-cli CONFIG SET requirepass tf-rotated-probe",
        "redis-cli -a tf-rotated-probe --no-auth-warning CONFIG SET requirepass ''",
        live.PROBE,
        "ENQUEUE_OK",
        "ENQUEUE_FAILED AuthenticationError",
    ),
    "redis_oom": (
        "lab_redis",
        "redis-cli CONFIG SET maxmemory-policy noeviction && redis-cli CONFIG SET maxmemory 1",
        "redis-cli CONFIG SET maxmemory 0",
        live.PROBE,
        "ENQUEUE_OK",
        "ENQUEUE_FAILED OutOfMemoryError",
    ),
    "redis_readonly": (
        "lab_redis",
        "redis-cli REPLICAOF 127.0.0.1 6390",
        "redis-cli REPLICAOF NO ONE",
        live.PROBE,
        "ENQUEUE_OK",
        "ENQUEUE_FAILED ReadOnlyError",
    ),
    "redis_unresolvable": (
        "lab_redis",
        _NET,
        _NET,
        live.PROBE,
        "ENQUEUE_OK",
        "ENQUEUE_FAILED ConnectionError",
    ),
    "db_read_only": (
        "lab_db",
        f'{_PSQL} "ALTER DATABASE \\"$POSTGRES_DB\\" SET default_transaction_read_only = on"',
        f'{_PSQL} "ALTER DATABASE \\"$POSTGRES_DB\\" SET default_transaction_read_only = off"',
        PROBE_DB_WRITE,
        "DB_OK",
        "DB_FAILED InternalError",
    ),
    "db_no_connections": (
        "lab_db",
        f'{_PSQL} "ALTER DATABASE \\"$POSTGRES_DB\\" ALLOW_CONNECTIONS false"',
        f'{_PSQL} "ALTER DATABASE \\"$POSTGRES_DB\\" ALLOW_CONNECTIONS true"',
        live.PROBE_DB,
        "DB_OK",
        "DB_FAILED OperationalError",
    ),
    "db_password_rotated": (
        "lab_db",
        f'{_PSQL} "ALTER ROLE \\"$POSTGRES_USER\\" PASSWORD \'tf-rotated-probe\'"',
        f'{_PSQL} "ALTER ROLE \\"$POSTGRES_USER\\" PASSWORD \'$POSTGRES_PASSWORD\'"',
        live.PROBE_DB,
        "DB_OK",
        "DB_FAILED OperationalError",
    ),
    "db_unresolvable": ("lab_db", _NET, _NET, live.PROBE_DB, "DB_OK", "DB_FAILED OperationalError"),
}


def _act(dc: list[str], env: dict, svc: str, cmd: str, connect: bool) -> str:
    """Run one apply/revert step; returns '' or a short problem (never command output)."""
    if cmd in ("@stop", "@start"):
        p = live._sh([*dc, cmd[1:], svc], env)
    elif cmd == _NET:
        cid = live._sh([*dc, "ps", "-q", svc], env).stdout.strip()
        net = f"{live.PROJECT}_default"
        args = (
            ["network", "connect", "--alias", svc, net, cid]
            if connect
            else ["network", "disconnect", net, cid]
        )
        p = live._sh(["docker", *args], env)
    else:
        p = live._sh([*dc, "exec", "-T", svc, "sh", "-c", cmd], env)
    return "" if p.returncode == 0 else f"{cmd.split()[0]} step failed (exit {p.returncode})"


def live_fault_check(name: str, lab: Path) -> list[str]:
    """Problems (empty = healthy before, real symptom while faulted, healthy after revert)."""
    if name not in FAULTS:
        return [f"unknown live fault {name!r}; known: {sorted(FAULTS)}"]
    svc, apply, revert, code, ok, failed = FAULTS[name]
    if live._sh(["docker", "image", "inspect", live.IMAGE]).returncode != 0:
        return [f"image {live.IMAGE} not built (task lab:build)"]
    import tempfile

    env = {"LAB_REDIS_PORT": str(live._free_port())}
    dc = [
        "docker",
        "compose",
        "-p",
        live.PROJECT,
        "-f",
        str(lab / "compose.yaml"),
        "--env-file",
        str(lab / ".env"),
    ]
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="tf-live-") as tmp:
        env_file = live._db_env_file(lab, Path(tmp)) if svc == "lab_db" else None
        try:
            up = live._sh([*dc, "up", "-d", "--wait", svc], env)
            if up.returncode != 0:
                return [f"could not start {svc}"]
            if (r := live._app_probe(code, env_file)) != ok:
                problems.append(f"healthy: expected {ok}, got {r}")
            try:
                if err := _act(dc, env, svc, apply, connect=False):
                    problems.append(f"apply: {err}")
                elif not (r := live._app_probe(code, env_file)).startswith(failed):
                    problems.append(f"faulted: expected {failed}, got {r}")
            finally:
                if err := _act(dc, env, svc, revert, connect=True):
                    problems.append(f"revert: {err}")
                live._sh([*dc, "up", "-d", "--wait", svc], env)
            if (r := live._app_probe(code, env_file)) != ok:
                problems.append(f"restored: expected {ok}, got {r}")
        finally:
            live._sh([*dc, "down", "--remove-orphans"], env)  # no -v: never touches volumes
    return problems
