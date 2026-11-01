import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote_plus

import httpx
import pymysql
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from stack import Stack  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

MYSQL_HOST = os.getenv("IT_MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("IT_MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("IT_MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("IT_MYSQL_PASSWORD", os.getenv("IT_MYSQL_ROOT_PASSWORD", ""))

DB_NAMES = {
    "d": "campus_it_d",
    "m1": "campus_it_m1",
    "m2": "campus_it_m2",
    "m3": "campus_it_m3",
}

SERVICE_DIRS = {
    "d": ROOT / "services" / "d-common",
    "m1": ROOT / "services" / "m1-seat-booking",
    "m2": ROOT / "services" / "m2-room-booking",
    "m3": ROOT / "services" / "m3-repair",
}


def _mysql_connection(database: str | None = None):
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=database,
        autocommit=True,
        connect_timeout=5,
    )


def _database_url(name: str) -> str:
    password = quote_plus(MYSQL_PASSWORD)
    return (
        f"mysql+pymysql://{MYSQL_USER}:{password}@{MYSQL_HOST}:{MYSQL_PORT}/"
        f"{name}?charset=utf8mb4"
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _run(command: list[str], cwd: Path, env: dict[str, str]) -> None:
    result = subprocess.run(
        command,
        cwd=cwd,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed: {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def _create_databases() -> None:
    with _mysql_connection() as connection:
        with connection.cursor() as cursor:
            for name in DB_NAMES.values():
                cursor.execute(f"DROP DATABASE IF EXISTS `{name}`")
                cursor.execute(
                    f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 "
                    "COLLATE utf8mb4_0900_ai_ci"
                )


def _drop_databases() -> None:
    with _mysql_connection() as connection:
        with connection.cursor() as cursor:
            for name in DB_NAMES.values():
                cursor.execute(f"DROP DATABASE IF EXISTS `{name}`")


def _migrate_and_seed() -> None:
    envs = {
        "d": {"D_DATABASE_URL": _database_url(DB_NAMES["d"])},
        "m1": {"M1_DATABASE_URL": _database_url(DB_NAMES["m1"])},
        "m2": {"M2_DATABASE_URL": _database_url(DB_NAMES["m2"])},
        "m3": {"M3_DATABASE_URL": _database_url(DB_NAMES["m3"])},
    }
    for service, env in envs.items():
        _run(
            [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
            SERVICE_DIRS[service],
            env,
        )
    _run(
        [sys.executable, "-m", "app.seed"],
        SERVICE_DIRS["d"],
        envs["d"],
    )


def _start_service(
    name: str,
    port: int,
    env: dict[str, str],
    log_dir: Path,
) -> subprocess.Popen:
    log_path = log_dir / f"{name}.log"
    log_file = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=SERVICE_DIRS[name],
        env={**os.environ, **env},
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    process._campus_log_file = log_file  # type: ignore[attr-defined]
    process._campus_log_path = log_path  # type: ignore[attr-defined]
    return process


def _wait_health(url: str, process: subprocess.Popen, log_path: Path) -> None:
    deadline = time.time() + 30
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                f"service exited early: {url}\n{log_path.read_text(encoding='utf-8')[-4000:]}"
            )
        try:
            response = httpx.get(f"{url}/health", timeout=1)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise RuntimeError(
        f"service not healthy: {url}\n{log_path.read_text(encoding='utf-8')[-4000:]}"
    )


def _clear_business_tables() -> None:
    statements = {
        "m1": [
            "DELETE FROM seat_mutexes",
            "DELETE FROM checkin_codes",
            "DELETE FROM seat_restrictions",
            "DELETE FROM violations",
            "DELETE FROM bookings",
        ],
        "m2": [
            "DELETE FROM approval_steps",
            "DELETE FROM room_applications",
            "DELETE FROM approval_flows",
        ],
        "m3": [
            "DELETE FROM repair_ratings",
            "DELETE FROM repair_events",
            "DELETE FROM repair_orders",
        ],
    }
    for service, queries in statements.items():
        with _mysql_connection(DB_NAMES[service]) as connection:
            with connection.cursor() as cursor:
                for query in queries:
                    cursor.execute(query)


@pytest.fixture(scope="session")
def stack():
    if not MYSQL_PASSWORD:
        pytest.skip("IT_MYSQL_PASSWORD or IT_MYSQL_ROOT_PASSWORD is required")

    log_dir = Path(tempfile.mkdtemp(prefix="campus-it-"))
    processes: list[subprocess.Popen] = []
    _create_databases()
    try:
        _migrate_and_seed()

        d_port, m1_port, m2_port, m3_port = (
            _free_port(),
            _free_port(),
            _free_port(),
            _free_port(),
        )
        d_url = f"http://127.0.0.1:{d_port}"
        m1_url = f"http://127.0.0.1:{m1_port}"
        m2_url = f"http://127.0.0.1:{m2_port}"
        m3_url = f"http://127.0.0.1:{m3_port}"

        d_process = _start_service(
            "d",
            d_port,
            {
                "D_DATABASE_URL": _database_url(DB_NAMES["d"]),
                "D_NOTIFICATION_CHANNEL": "console",
            },
            log_dir,
        )
        processes.append(d_process)
        _wait_health(d_url, d_process, d_process._campus_log_path)  # type: ignore[attr-defined]

        m1_process = _start_service(
            "m1",
            m1_port,
            {
                "M1_DATABASE_URL": _database_url(DB_NAMES["m1"]),
                "M1_D_BASE_URL": d_url,
                "M1_D_SERVICE_TOKEN": "dev-m1-token",
                "M1_ENABLE_SCHEDULER": "false",
            },
            log_dir,
        )
        processes.append(m1_process)
        _wait_health(m1_url, m1_process, m1_process._campus_log_path)  # type: ignore[attr-defined]

        m2_process = _start_service(
            "m2",
            m2_port,
            {
                "M2_DATABASE_URL": _database_url(DB_NAMES["m2"]),
                "M2_D_BASE_URL": d_url,
                "M2_D_SERVICE_TOKEN": "dev-m2-token",
                "M2_M1_BASE_URL": m1_url,
                "M2_M1_SERVICE_TOKEN": "dev-m2-token",
            },
            log_dir,
        )
        processes.append(m2_process)
        _wait_health(m2_url, m2_process, m2_process._campus_log_path)  # type: ignore[attr-defined]

        m3_process = _start_service(
            "m3",
            m3_port,
            {
                "M3_DATABASE_URL": _database_url(DB_NAMES["m3"]),
                "M3_D_BASE_URL": d_url,
                "M3_D_SERVICE_TOKEN": "dev-m3-token",
                "M3_M1_BASE_URL": m1_url,
                "M3_M1_SERVICE_TOKEN": "dev-m3-token",
            },
            log_dir,
        )
        processes.append(m3_process)
        _wait_health(m3_url, m3_process, m3_process._campus_log_path)  # type: ignore[attr-defined]

        yield Stack(d_url=d_url, m1_url=m1_url, m2_url=m2_url, m3_url=m3_url, log_dir=log_dir)
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            log_file = getattr(process, "_campus_log_file", None)
            if log_file is not None:
                log_file.close()
        _drop_databases()


@pytest.fixture(autouse=True)
def clean_business_data(stack: Stack):
    _clear_business_tables()
    yield
