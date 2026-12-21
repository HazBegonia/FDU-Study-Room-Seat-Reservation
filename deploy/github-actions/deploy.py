"""Root-owned, fixed deployment operations. The Actions runner has no Docker access."""

import fcntl
import gzip
import json
import os
import re
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path("/etc/campus-delivery")
STATE = Path("/var/lib/campus-delivery")
STACK = ROOT / "deploy/docker/cloud/docker-compose.yml"
REPO = "HazBegonia/FDU-Study-Room-Seat-Reservation"
PREFIX = "ghcr.io/" + REPO.lower()
MODULES = {
    "d-common": "D",
    "m1-seat-booking": "M1",
    "m2-room-booking": "M2",
    "m3-repair": "M3",
    "web": "WEB",
}
LOCAL = build_opener(ProxyHandler({}))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def validate(release):
    for name in ("sha", "schema"):
        check(re.fullmatch("[0-9a-f]{40}", release[name]), "Invalid Git revision")
    check(set(release["images"]) == set(MODULES), "Incomplete image set")
    for service, image in release["images"].items():
        check(
            re.fullmatch(
                re.escape(f"{PREFIX}/{service}@sha256:") + "[a-f0-9]{64}", image
            ),
            "Unexpected image repository or digest",
        )


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, timeout=900, **kwargs)


def verify(port, version):
    for module in ("d", "m1", "m2", "m3"):
        for endpoint in ("health", "version"):
            with LOCAL.open(
                f"http://127.0.0.1:{port}/svc/{module}/{endpoint}", timeout=8
            ) as r:
                data = json.load(r)
            check(data.get("version") == version, f"{module} version mismatch")
            if endpoint == "health":
                check(data.get("status") == "ok", f"{module} health check failed")


def smoke():
    values = dict(
        line.split("=", 1)
        for line in (CONFIG / "test.env").read_text().splitlines()
        if line.startswith(("D_SEED_ADMIN_PASSWORD=", "M2_TOKEN="))
    )
    # The trusted probe image already includes httpx. Only join the test network.
    run(
        "docker",
        "run",
        "--rm",
        "--read-only",
        "--network",
        "campus-test_default",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "-v",
        f"{ROOT}/tests/integration/compose_smoke.py:/smoke.py:ro",
        "-e",
        "CAMPUS_SMOKE=test",
        "-e",
        "D_SEED_ADMIN_PASSWORD",
        "-e",
        "M2_TOKEN",
        "campus-probe:local",
        "python",
        "/smoke.py",
        env={**os.environ, **values},
    )


def backup(compose):
    target = STATE / datetime.now(UTC).strftime("production-%Y%m%dT%H%M%SZ.sql.gz")
    with tempfile.TemporaryFile(dir=STATE) as raw:
        compose(
            "exec",
            "-T",
            "mysql",
            "sh",
            "-ec",
            'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysqldump --single-transaction '
            "--no-tablespaces --set-gtid-purged=OFF --databases campus_d campus_m1 campus_m2 campus_m3",
            stdout=raw,
        )
        check(raw.tell() > 0, "Empty backup")
        raw.seek(0)
        with gzip.open(target, "xb") as output:
            while chunk := raw.read(1024 * 1024):
                output.write(chunk)


def apply(release, production, token, *, cached=False, switching=None):
    project = "campus-demo" if production else "campus-test"
    port = 80 if production else 8080
    env_file = Path("/root/campus-secrets.env") if production else CONFIG / "test.env"
    version = release["version"]
    env = dict(
        os.environ,
        CAMPUS_VERSION=version,
        CAMPUS_BIND="80" if production else "127.0.0.1:8080",
    )
    env.update({f"{MODULES[s]}_IMAGE": image for s, image in release["images"].items()})

    def compose(*args, **kwargs):
        return run(
            "docker",
            "compose",
            "-p",
            project,
            "--env-file",
            env_file,
            "-f",
            STACK,
            *args,
            env=env,
            **kwargs,
        )

    compose("config", "--quiet")
    if not cached:
        with tempfile.TemporaryDirectory() as directory:
            env["DOCKER_CONFIG"] = directory
            run(
                "docker",
                "login",
                "ghcr.io",
                "-u",
                REPO.split("/")[0],
                "--password-stdin",
                input=token.encode(),
                env=env,
            )
            compose("pull", *MODULES)
            del env["DOCKER_CONFIG"]
    for image in release["images"].values():
        run("docker", "image", "inspect", image, stdout=subprocess.DEVNULL)
    if production:
        # Never let a spelling or project-name error create a blank production database.
        volume = run(
            "docker",
            "inspect",
            "campus-demo-mysql-1",
            "--format",
            '{{range .Mounts}}{{if eq .Destination "/var/lib/mysql"}}{{.Name}}{{end}}{{end}}',
            capture_output=True,
            text=True,
        ).stdout.strip()
        check(
            volume == "campus-demo_mysql_data", "Unexpected production database volume"
        )
        backup(compose)
    else:
        compose("up", "-d", "--wait", "--no-build", "mysql")
    for name in MODULES:
        if name == "web":
            continue
        compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            name,
            "alembic",
            "-c",
            f"services/{name}/alembic.ini",
            "upgrade",
            "head",
        )
    compose("run", "--rm", "--no-deps", "-T", "d-common", "python", "-m", "app.seed")
    if switching:
        switching()
    compose(
        "up",
        "-d",
        "--no-build",
        "--pull",
        "never",
        "--no-deps",
        "--force-recreate",
        "--wait",
        "--wait-timeout",
        "240",
        *MODULES,
    )
    for name, image in release["images"].items():
        container = compose(
            "ps", "-q", name, capture_output=True, text=True
        ).stdout.strip()
        actual = run(
            "docker",
            "inspect",
            "-f",
            "{{.Image}}",
            container,
            capture_output=True,
            text=True,
        ).stdout.strip()
        expected = run(
            "docker",
            "image",
            "inspect",
            "-f",
            "{{.Id}}",
            image,
            capture_output=True,
            text=True,
        ).stdout.strip()
        check(actual == expected, f"{name} digest mismatch")
    verify(port, version)
    if not production:
        smoke()


def deploy(release, operation, token, comment=None):
    production = operation != "test"
    target = "production" if production else "test"
    current = STATE / f"{target}.json"
    with (STATE / "deployment.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = json.loads(current.read_text()) if current.exists() else None
        if production:
            check(old is not None, "Missing production baseline")
            check(old["sha"] == release["previous"], "Production changed since review")
            check(not (STATE / f"used-{comment}").exists(), "Approval already used")
            if operation == "rollback":
                check(
                    release["schema"] == old["schema"],
                    "Schema rollback needs manual review",
                )
            (STATE / f"used-{comment}").touch(exist_ok=False)
        elif old and old.get("run", 0) > release["run"]:
            raise ValueError("Superseded CI run")
        switched = False

        def switching():
            nonlocal switched
            switched = True

        try:
            apply(release, production, token, cached=production, switching=switching)
        except Exception:
            if switched and old and old["schema"] == release["schema"]:
                # Never execute alembic downgrade against a persistent database.
                apply(old, production, token, cached=True)
            raise
        write_json(current, release)
        if production:
            write_json(STATE / f"released-{release['version']}.json", release)
        else:
            write_json(STATE / f"tested-{release['run']}.json", release)
