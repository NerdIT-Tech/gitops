# Task: prove OpenZiti CI reach end to end

Checklist for [Prove OpenZiti CI reach end to end](https://github.com/NerdIT-Tech/gitops/issues/35). This branch, `task/openziti-ci-reach`, is throwaway and is never merged. The test never touches the Cluster: the target is an echo service on the VPS.

The workflow is `.github/workflows/ziti-reach-test.yml`, and the login and forwarder script is `scripts/ziti_reach.py`.

## Facts already known

- This repo emits GitHub's **immutable** subject. Its prefix is `repo:NerdIT-Tech@194043185/gitops@1317707257` (from `GET /repos/NerdIT-Tech/gitops/actions/oidc/customization/sub`). The `ziti-test` job's `sub` is therefore `repo:NerdIT-Tech@194043185/gitops@1317707257:environment:ziti-test`, and the real `homelab` one ends in `:environment:homelab`. The `claims` job confirms this on every push.
- `openziti` 1.8.0 is tagged but **not on PyPI**: macOS was cancelled in the tag's wheel build, so `publish` was skipped. PyPI stops at 1.7.1, which has no `login_with_token`. The workflow installs the v1.8.0 commit from Git; `setup.py` downloads the prebuilt `ziti-sdk-c` 1.23.0, so nothing compiles.
- A controller URL works only if the OS trusts its TLS certificate. The workflow passes the controller's **network JWT** instead, which carries its own trust anchor. The network JWT is not a credential.

- Measured on 2026-12-17 by the `claims` job: `sub` is `repo:NerdIT-Tech@194043185/gitops@1317707257:ref:refs/heads/task/openziti-ci-reach` (immutable form confirmed), and the token lives **300 s** (`exp - iat`). The SDK install from Git works on `ubuntu-24.04`.

## Your steps

Replace `ctrl.example.net` with the VPS's DNS name.

1. **EC2 host** (decided 2026-12-17: EC2, Linux packages, no Docker). Install the controller and router as in [section 8 of the VPS research](https://github.com/NerdIT-Tech/gitops/blob/research/openziti-vps/docs/research/openziti-vps.md#8-recommended-setup). Only the host differs:
   1. **Instance:** Debian 13 from Debian's own AMIs (owner `136693071363`; check the ID on [wiki.debian.org/Cloud/AmazonEC2Image](https://wiki.debian.org/Cloud/AmazonEC2Image)). Use `t4g.micro` (arm64, 1 GiB) for the test or `t4g.small` (2 GiB) if it may become the real network. The OpenZiti packages are built for arm64. Use an 8 GiB encrypted `gp3` root volume and require IMDSv2 (`HttpTokens=required`). The instance needs no IAM role.
   2. **Address:** Allocate an Elastic IP and associate it. GitHub runners have no IPv6, so IPv4 is required.
   3. **Security group:** Allow `1280/tcp` and `3022/tcp` from `0.0.0.0/0`, and `22/tcp` from your own address only. Leave outbound open.
   4. **Name:** Create an `A` record for `ctrl.example.net` pointing at the Elastic IP. The name goes into the PKI and every enrollment, so use the permanent one if the host may stay. For a throwaway, the Elastic IP's own `ec2-…compute.amazonaws.com` name works too.
   5. **Baseline:** Debian AMIs log in as `admin` with key-only SSH. Check that `unattended-upgrades` is on. The security group is the firewall; nftables on the host is optional.
   6. **Install and bootstrap:** Follow research section 8, steps 4–10: the repo, pinned and held 2.0.9 packages, controller bootstrap (save the admin password in the Vault), and the router created with `--tunneler-enabled`.
   7. **Backups (only if it stays):** Add an EBS snapshot policy (Data Lifecycle Manager) on top of `ziti fabric db snapshot`. Restore from the database snapshot, not from a copy of the live file.

2. **Echo target** on the VPS, loopback only:

   ```sh
   sudo systemd-run --unit ziti-test-echo socat TCP-LISTEN:7007,bind=127.0.0.1,fork,reuseaddr EXEC:cat
   ```

3. **Network objects.** After `ziti edge login ctrl.example.net:1280`, run:

   ```sh
   ziti edge create ext-jwt-signer github-actions https://token.actions.githubusercontent.com \
     --jwks-endpoint https://token.actions.githubusercontent.com/.well-known/jwks \
     --audience ziti-gitops --claims-property sub --external-id
   SIGNER_ID=$(ziti edge list ext-jwt-signers 'name="github-actions"' -j | jq -r '.data[0].id')
   ziti edge create auth-policy ci-github --primary-ext-jwt-allowed --primary-ext-jwt-allowed-signers "$SIGNER_ID"

   ziti edge create identity ci-ziti-test -a ci-test --auth-policy ci-github \
     --external-id 'repo:NerdIT-Tech@194043185/gitops@1317707257:environment:ziti-test'
   ziti edge create identity ziti-test-host -a ziti-test-host -o ziti-test-host.jwt

   ziti edge create config ziti-test-echo-host host.v1 '{"protocol":"tcp","address":"127.0.0.1","port":7007}'
   ziti edge create service ziti-test-echo --configs ziti-test-echo-host
   ziti edge create service-policy ziti-test-echo-bind Bind --service-roles '@ziti-test-echo' --identity-roles '#ziti-test-host'
   ziti edge create service-policy ziti-test-echo-dial Dial --service-roles '@ziti-test-echo' --identity-roles '#ci-test'
   ziti edge create edge-router-policy ziti-test --edge-router-roles '#all' --identity-roles '#ci-test,#ziti-test-host'
   ziti edge create service-edge-router-policy ziti-test --edge-router-roles '#all' --service-roles '@ziti-test-echo'
   ```

   Both enroll flags stay off (the CLI default), so no job can create an identity.

4. **Host the service in `run-host` mode**, as the Nodes would. Install `ziti-edge-tunnel=1.22.1` from the `jammy` suite. This step also shows whether it installs on Debian 13 (on arm64 here), the base of current Proxmox, which is an open check for the Nodes. If it doesn't, the router can host the echo service through its built-in tunneler instead. Record which way you went.

   ```sh
   sudo ziti-edge-tunnel enroll -j ziti-test-host.jwt -i /opt/openziti/etc/identities/ziti-test-host.json
   sudo ziti-edge-tunnel run-host -i /opt/openziti/etc/identities/ziti-test-host.json
   ```

5. **Network JWT:** Save it to this branch as `.github/ziti-test/network.jwt`, or paste it to the agent:

   ```sh
   curl -sk https://ctrl.example.net:1280/network-jwts | jq -r '.data[0].token'
   ```

   `-k` is safe here only because you run it on the VPS against itself.

6. **`ziti-test` environment**, limited to this branch, with no secrets. A first run on 2026-12-17 already created it with no branch rule, so apply the rule. This needs repo admin:

   ```sh
   gh api -X PUT repos/NerdIT-Tech/gitops/environments/ziti-test --input - <<<'{"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}'
   gh api -X POST repos/NerdIT-Tech/gitops/environments/ziti-test/deployment-branch-policies -f name=task/openziti-ci-reach -f type=branch
   ```

7. **Run:** Push a commit whose message contains `[ziti-run]`. The agent can do this for you.

8. **Clean up:** Delete the `ziti-test` environment and the `ci-ziti-test` identity. Then either tear down the VPS or keep it as the real network.

## What each job proves

| Job | Environment | Expect |
| --- | --- | --- |
| `claims` | none | Prints `sub` and `exp - iat`; runs on every push |
| `positive` | `ziti-test` | Login accepted; an echo through `127.0.0.1:7007` works |
| `negative-sub` | none | Login refused (`sub` is `…:ref:refs/heads/task/openziti-ci-reach`) |
| `negative-aud` | `ziti-test` | Login refused (`aud` is `wrong-audience`) |
| `long-run` | `ziti-test` | Logs a held connection and a new dial each minute until 10 minutes past the token's `exp` |
