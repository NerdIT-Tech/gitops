#!/usr/bin/env python3
"""Throwaway test for "Prove OpenZiti CI reach end to end" (issue 35).

Logs in to an OpenZiti network with only the job's GitHub OIDC token and forwards
127.0.0.1 ports to Ziti services. Subcommands:

  claims   print the job token's claims (never the token)
  login    log in and exit: 0 when the controller accepts the token, 1 when it refuses
  forward  log in, then forward LOCAL_PORT=SERVICE pairs until killed
  probe    talk to a local TCP echo port, once or for a while, and log each result

Only `login` and `forward` need the openziti package (1.8.0 or later).
"""

import argparse
import base64
import json
import os
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fetch_token(audience):
    """The job's OIDC token for `audience`, masked in the job log."""
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=" + urllib.parse.quote(audience)
    req = urllib.request.Request(
        url, headers={"Authorization": "bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as resp:
        token = json.load(resp)["value"]
    print(f"::add-mask::{token}", flush=True)
    return token


def claims_of(token):
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def cmd_claims(args):
    claims = claims_of(fetch_token(args.audience))
    keep = ("iss", "aud", "sub", "environment", "ref", "repository", "repository_id",
            "repository_owner_id", "job_workflow_ref", "iat", "nbf", "exp")
    for key in keep:
        if key in claims:
            print(f"{key}: {claims[key]}")
    print(f"lifetime (exp - iat): {claims['exp'] - claims['iat']} s")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(f"### Token claims (aud `{args.audience}`)\n\n")
            out.write(f"- `sub`: `{claims['sub']}`\n")
            out.write(f"- lifetime: {claims['exp'] - claims['iat']} s\n")


LOGIN = {}


def login(identity, audience, timeout):
    """Load the token-only identity and log in with a fresh job token. Returns (context, rc)."""
    import openziti  # pylint: disable=import-outside-toplevel
    from openziti import ZitiContext  # pylint: disable=import-outside-toplevel

    ztx, err = openziti.load(identity)
    if err not in (0, ZitiContext.EXTERNAL_LOGIN_REQUIRED):
        log(f"load failed: {openziti.strerror(err)}")
        return ztx, err
    token = fetch_token(audience)
    exp = claims_of(token)["exp"]
    LOGIN["exp"] = exp
    log(f"token exp in {exp - int(time.time())} s; logging in")
    start = time.monotonic()
    ztx.login_with_token(token)

    # wait_for_auth can outlast its own timeout (the SDK's tests guard it too)
    result = {}
    waiter = threading.Thread(target=lambda: result.update(rc=ztx.wait_for_auth(timeout)), daemon=True)
    waiter.start()
    waiter.join(timeout + 10)
    rc = result.get("rc", "hang")
    took = time.monotonic() - start
    if rc == 0:
        log(f"login accepted in {took:.1f} s")
    else:
        reason = "wait_for_auth hung" if rc == "hang" else openziti.strerror(rc)
        log(f"login refused after {took:.1f} s: {rc} ({reason})")
    return ztx, rc


def cmd_login(args):
    _, rc = login(args.identity, args.audience, args.timeout)
    sys.exit(0 if rc == 0 else 1)


def pipe(src, dst):
    try:
        while data := src.recv(65536):
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def serve(ztx, port, service):
    listener = socket.create_server(("127.0.0.1", port))
    log(f"forwarding 127.0.0.1:{port} -> {service}")
    while True:
        local, _ = listener.accept()
        try:
            remote = ztx.connect(service)
        except Exception as e:  # pylint: disable=broad-except
            log(f"dial {service} failed: {e}")
            local.close()
            continue
        log(f"dial {service} ok")
        threading.Thread(target=pipe, args=(local, remote), daemon=True).start()
        threading.Thread(target=pipe, args=(remote, local), daemon=True).start()


def cmd_forward(args):
    ztx, rc = login(args.identity, args.audience, args.timeout)
    if rc != 0:
        sys.exit(1)
    for pair in args.forward:
        port, service = pair.split("=", 1)
        threading.Thread(target=serve, args=(ztx, int(port), service), daemon=True).start()
    if args.ready_file:
        time.sleep(1)
        with open(args.ready_file, "w", encoding="utf-8") as ready:
            ready.write(str(LOGIN["exp"]))
    while True:
        time.sleep(3600)


def echo_once(sock, n):
    nonce = f"ping {n} {time.time()}\n".encode()
    sock.sendall(nonce)
    got = b""
    while len(got) < len(nonce):
        chunk = sock.recv(len(nonce) - len(got))
        if not chunk:
            raise ConnectionError("closed by peer")
        got += chunk
    if got != nonce:
        raise ValueError(f"echo mismatch: {got!r}")


def cmd_probe(args):
    """Check an echo service through the forwarder: one held connection plus a new one per round."""
    exp = int(args.token_exp) if args.token_exp else None
    start = time.time()
    held = socket.create_connection(("127.0.0.1", args.port), timeout=15)
    failures = 0
    n = 0
    while True:
        n += 1
        now = time.time()
        rel = f"t+{now - start:.0f}s" + (f", exp{now - exp:+.0f}s" if exp else "")
        for name, make in (("held", lambda: held), ("new", lambda: socket.create_connection(
                ("127.0.0.1", args.port), timeout=15))):
            try:
                s = make()
                echo_once(s, n)
                if name == "new":
                    s.close()
                log(f"{rel} {name} connection: ok")
            except Exception as e:  # pylint: disable=broad-except
                failures += 1
                log(f"{rel} {name} connection: FAILED ({e})")
                if name == "held":
                    try:
                        held = socket.create_connection(("127.0.0.1", args.port), timeout=15)
                    except OSError:
                        pass
        if now - start >= args.duration:
            break
        time.sleep(args.interval)
    log(f"{n} rounds, {failures} failures")
    sys.exit(1 if failures and args.strict else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("claims")
    p.add_argument("--audience", required=True)
    p.set_defaults(func=cmd_claims)

    for name, func in (("login", cmd_login), ("forward", cmd_forward)):
        p = sub.add_parser(name)
        p.add_argument("--identity", required=True, help="bootstrap identity from `enroll --mode none`")
        p.add_argument("--audience", required=True)
        p.add_argument("--timeout", type=int, default=60, help="seconds to wait for the login")
        if name == "forward":
            p.add_argument("--forward", action="append", required=True, metavar="LOCAL_PORT=SERVICE")
            p.add_argument("--ready-file", help="written with the token's exp once the listeners are up")
        p.set_defaults(func=func)

    p = sub.add_parser("probe")
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--duration", type=int, default=0, help="seconds to keep probing; 0 is one round")
    p.add_argument("--interval", type=int, default=60)
    p.add_argument("--token-exp", help="the login token's exp, to log times against it")
    p.add_argument("--strict", action="store_true", help="exit 1 on any failure")
    p.set_defaults(func=cmd_probe)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
