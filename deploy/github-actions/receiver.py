"""Handle one request from a systemd socket. Never execute code supplied by a runner."""

import io
import json
import re
import socket
import sys
import traceback
import zipfile
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler
from urllib.request import HTTPRedirectHandler, Request, build_opener

from deploy import CONFIG, REPO, STATE, check, deploy, validate

API = f"https://api.github.com/repos/{REPO}"


class GitHub:
    def __init__(self, token):
        self.token = token

    def get(self, path, binary=False):
        request = Request(API + path, headers={"User-Agent": "campus-delivery"})
        # A release artifact redirects to blob storage. Never forward credentials.
        request.add_unredirected_header("Authorization", "Bearer " + self.token)
        with build_opener(HTTPRedirectHandler()).open(request, timeout=40) as response:
            data = response.read(2_000_001)
        check(len(data) <= 2_000_000, "Oversized API response")
        return data if binary else json.loads(data)

    def test(self, run_id):
        run = self.get(f"/actions/runs/{run_id}")
        check(
            run["path"] == ".github/workflows/ci.yml"
            and run["event"] == "push"
            and run["head_branch"] == "main"
            and run["conclusion"] == "success"
            and run["head_repository"]["full_name"].lower() == REPO.lower(),
            "Only a successful main CI run can deploy",
        )
        check(
            self.get("/git/ref/heads/main")["object"]["sha"] == run["head_sha"],
            "A newer commit is already on main",
        )
        artifacts = self.get(f"/actions/runs/{run_id}/artifacts")["artifacts"]
        matches = [
            a
            for a in artifacts
            if a["name"] == f"campus-release-{run['run_attempt']}" and not a["expired"]
        ]
        check(len(matches) == 1, "Missing or ambiguous CI artifact")
        artifact = matches[0]
        data = self.get(f"/actions/artifacts/{artifact['id']}/zip", binary=True)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            check(archive.getinfo("release.json").file_size < 8192, "Oversized release")
            release = json.loads(archive.read("release.json"))
        validate(release)
        check(release["sha"] == run["head_sha"], "Manifest SHA mismatch")
        release.update(run=int(run_id), version=release["sha"], artifact=artifact["id"])
        deploy(release, "test", self.token)
        return f"Tested {release['sha']} (CI {run_id}, artifact {artifact['id']})"

    def production(self, comment_id):
        comment = self.get(f"/issues/comments/{comment_id}")
        actor = comment["user"]["login"]
        check(
            actor.lower() in (CONFIG / "approvers").read_text().lower().split(),
            "Approver is not authorized",
        )
        age = datetime.now(UTC) - datetime.fromisoformat(comment["created_at"])
        check(
            0 <= age.total_seconds() < 1800
            and comment["updated_at"] == comment["created_at"],
            "Approval expired or edited",
        )
        match = re.fullmatch(
            r"/approve (release|rollback) (v\d+\.\d+\.\d+) (\d+) (\d+) ([0-9a-f]{40})",
            comment["body"].strip(),
        )
        check(match, "Malformed approval")
        op, tag, run, artifact, sha = match.groups()
        issue_id = comment["issue_url"].rsplit("/", 1)[1]
        check(issue_id.isdecimal(), "Bad issue reference")
        issue = self.get(f"/issues/{issue_id}")
        check(
            issue["state"] == "open"
            and "pull_request" not in issue
            and issue["user"]["login"] == "github-actions[bot]"
            and issue["title"] == f"Campus {op} {tag} from CI {run}"
            and comment["body"].strip() in issue["body"],
            "Mismatched approval request",
        )
        requester = re.search(
            r"^Requested by: ([-\w]+)$", issue["body"], flags=re.MULTILINE
        )
        check(
            requester and actor.lower() != requester[1].lower(),
            "Self approval prohibited",
        )
        ref = self.get(f"/git/ref/tags/{tag}")["object"]
        if ref["type"] == "tag":
            ref = self.get(f"/git/tags/{ref['sha']}")["object"]
        check(ref["type"] == "commit" and ref["sha"] == sha, "Tag mismatch")
        path = STATE / (
            f"tested-{int(run)}.json" if op == "release" else f"released-{tag}.json"
        )
        release = json.loads(path.read_text())
        validate(release)
        check(
            release["sha"] == sha
            and release["run"] == int(run)
            and release["artifact"] == int(artifact),
            "Not the tested image set",
        )
        check(
            all(ref in issue["body"] for ref in release["images"].values()),
            "Approval must display every digest",
        )
        previous = re.search(
            r"^Previous: ([0-9a-f]{40})$", issue["body"], flags=re.MULTILINE
        )
        check(previous, "Missing previous production commit")
        release.update(
            version=tag,
            approved_by=actor,
            issue=issue_id,
            comment=comment_id,
            previous=previous[1],
        )
        deploy(release, op, self.token, comment_id)
        return f"Production {op} {tag} at {sha}, approval #{issue_id}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            size = int(self.headers["Content-Length"])
            check(0 < size <= 4096 and self.path == "/deploy", "Invalid request")
            token, ci, comment = self.rfile.read(size).decode("ascii").splitlines()
            check(
                bool(ci) != bool(comment) and (ci or comment).isdigit(),
                "Invalid event ID",
            )
            gh = GitHub(token)
            message = gh.test(ci) if ci else gh.production(comment)
            self.send_response(200)
        except Exception as exc:  # noqa: BLE001 - fail closed at the socket boundary
            # Keep credentials, URLs and deployment logs out of responses.
            traceback.print_tb(exc.__traceback__, file=sys.stderr)
            message = str(exc) if type(exc) is ValueError else type(exc).__name__
            self.send_response(400)
        self.end_headers()
        self.wfile.write((message + "\n").encode())


if __name__ == "__main__":
    conn = socket.socket(fileno=0)
    conn.settimeout(15)
    Handler(conn, ("local", 0), None)
