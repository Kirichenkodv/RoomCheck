"""Verify the RoomCheck installation or publish an explicitly requested review."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = "Kirichenkodv/RoomCheck"
INSTALLATION = 191655772
CLIENT_ID = "Iv23liNzMtfAloFjDWMR"
DEFAULT_KEY = Path.home() / ".config/roomcheck-reviewer.2026-12-12.private-key.pem"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api(path, token, body=None):
    request = Request(
        "https://api.github.com" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2026-03-10",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"GitHub API {path}: HTTP {error.code}") from None
    except URLError as error:
        raise RuntimeError(f"GitHub API {path}: {error.reason}") from None


def base64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def installation_token():
    key = Path(os.environ.get("ROOMCHECK_APP_KEY", str(DEFAULT_KEY))).expanduser()
    now = int(time.time())
    header = base64url(b'{"alg":"RS256","typ":"JWT"}')
    claims = base64url(json.dumps({"iss": CLIENT_ID, "iat": now - 60, "exp": now + 540}).encode())
    unsigned = header + b"." + claims
    signature = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(key)],
        input=unsigned, capture_output=True, check=True,
    ).stdout
    jwt = (unsigned + b"." + base64url(signature)).decode()
    response = api(
        f"/app/installations/{INSTALLATION}/access_tokens",
        jwt,
        {"repositories": ["RoomCheck"], "permissions": {"pull_requests": "write"}},
    )
    if response["permissions"].get("pull_requests") != "write":
        raise RuntimeError("The installation token lacks pull_requests: write")
    return response["token"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check")
    for command in ("review", "reply"):
        action = commands.add_parser(command)
        action.add_argument("pr", type=int)
        if command == "reply":
            action.add_argument("comment", type=int)
        action.add_argument("payload", type=Path)
    args = parser.parse_args()
    if args.command == "check":
        token = installation_token()
        access = api("/installation/repositories", token)
        names = [repo["full_name"] for repo in access["repositories"]]
        if access["total_count"] != 1 or names != [REPO]:
            raise RuntimeError("Unexpected repository scope for installation token")
        print(f"{REPO}: installation token verified, pull_requests: write")
        return

    payload = json.loads(args.payload.read_text())
    path = f"/repos/{REPO}/pulls/{args.pr}"
    token = installation_token()
    if args.command == "review":
        head = api(path, token)["head"]["sha"]
        if payload.get("commit_id") != head:
            raise RuntimeError("PR head changed or payload commit_id is missing")
        payload.setdefault("event", "COMMENT")
        result = api(path + "/reviews", token, payload)
    else:
        result = api(path + f"/comments/{args.comment}/replies", token, {"body": payload["body"]})
    print(json.dumps({"author": result["user"]["login"], "url": result["html_url"]}))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("OpenSSL could not sign the JWT. Check the PEM path and format.")
    except (RuntimeError, ValueError, OSError, KeyError) as error:
        sys.exit(str(error))
