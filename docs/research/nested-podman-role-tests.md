# Research: can nested Podman run Role tests inside the devcontainer

Research for [#93](https://github.com/NerdIT-Tech/gitops/issues/93) (map [#45](https://github.com/NerdIT-Tech/gitops/issues/45)). Sources were read on 2026-12-29. Local facts come from the devcontainer on `main` at `7c932bd`, running under the maintainer's Podman on Linux (kernel 7.0).

## Question

Can a Molecule Role test, using the Podman driver and booting systemd in a Debian trixie container, run inside this repo's devcontainer? The devcontainer itself runs under Podman, so the Role test container is nested. Which settings does it need, how do you set them, what breaks, and does the outer engine change the answer?

The devcontainer today is `mcr.microsoft.com/devcontainers/base:debian` (trixie) with `runArgs: ["--userns=keep-id"]`, `remoteUser` and `containerUser` set to `vscode`, and no Dockerfile.

## Short answer

Yes, with conditions, and not with today's `devcontainer.json`. On rootless Podman on Linux, which is how the devcontainer runs now, the path with the least privilege is **rootless Podman inside the rootless devcontainer, run as `vscode`, without `--privileged`**. It needs five changes:

1. Install `podman`, `uidmap`, `passt`, and `crun` in the devcontainer (Debian trixie ships Podman 5.4.2).
2. Move `vscode`'s subordinate IDs inside the 65,537 IDs that the outer container has: `vscode:1:999` and `vscode:1001:64535`, as `quay.io/podman/stable` does. Today's range, `vscode:100000:65536`, lies outside the outer map, so `newuidmap` can't use it.
3. Put the inner storage on a named volume at `/home/vscode/.local/share/containers`. Native overlay works there and fails on the container's own overlay root file system, so `/dev/fuse` becomes optional.
4. Make `/sys/fs/cgroup` writable with `--security-opt unmask=/sys/fs/cgroup`. Systemd as PID 1 in the Role test container needs it.
5. Give the inner network a device, `--device /dev/net/tun`, or run the Role test container with `network: host`.

The main risk is cgroup v2: the devcontainer's processes sit at the root of its cgroup namespace, and a Podman maintainer says nested systemd needs them in a leaf cgroup. Nobody has shown that systemd boots in a trixie container three levels deep in this setup, so a spike must prove it before anyone relies on it. On Podman Desktop for Windows, the WSL machine may use cgroup v1, which trixie's systemd does not support well. That makes Linux the only outer engine with a likely yes.

## Facts about the current devcontainer

These come from commands run inside the devcontainer on 2026-12-29. Podman is not installed in it, so `podman info` can't run.

| Fact | Command | Value | What it means |
|---|---|---|---|
| Outer engine | `findmnt /` | `overlay` with `userxattr`, layers under `/home/<user>/.local/share/containers/storage` | The outer Podman is rootless, on Linux |
| User namespace map | `cat /proc/self/uid_map` | `0→1 (1000)`, `1000→0 (1)`, `1001→1001 (64536)` | `--userns=keep-id` maps 65,537 IDs: 0-65536. `vscode` (1000) is the host user |
| Subordinate IDs | `grep vscode /etc/subuid` | `vscode:100000:65536` | Outside the outer map, so unusable for nested rootless Podman |
| Capabilities | `grep CapBnd /proc/self/status` | `0x800405fb` | Podman's default set; no `CAP_SYS_ADMIN`. `CAP_SETUID` and `CAP_SETGID` are present, so setuid `newuidmap` works |
| Seccomp, no-new-privileges | `/proc/self/status` | `Seccomp: 2`, `NoNewPrivs: 0` | Default seccomp profile; setuid binaries still work |
| Cgroups | `cat /proc/self/cgroup`, `findmnt /sys/fs/cgroup` | `0::/`, `cgroup2` mounted `ro`, controllers `cpu memory pids` | Cgroup v2 with a private namespace; `mkdir /sys/fs/cgroup/probe` fails with "Read-only file system" |
| Devices | `ls /dev/fuse /dev/net/tun` | Neither exists | No FUSE and no TUN device |
| Nested user namespace | `unshare --user --map-root-user id` | Works | The kernel and seccomp profile allow a new user namespace |
| Native overlay on root file system | `mount -t overlay` in a new user namespace, upper dir in `/tmp` | `overlay: filesystem on /tmp/o/u not supported as upperdir` | The inner storage can't live on the container's overlay root |
| Native overlay on a volume | Same, upper dir on the `homelab-iac-ansible` volume (ext4) | Works | The inner storage works on a named volume without `/dev/fuse` |
| `sudo` | `sudo -n true` | Works | Rootful inner Podman is possible, but see [Rootless or rootful](#rootless-or-rootful) |

## Rootless or rootful

Choose rootless Podman inside, run as `vscode`.

- **Rootless in rootless needs no added capabilities.** Red Hat's guide runs it with only `--security-opt label=disable --user podman --device /dev/fuse` on the outer container ([Walsh and Mohnani, "How to use Podman inside of a container", Red Hat, 2021-07-01](https://www.redhat.com/en/blog/podman-inside-container)). The `label=disable` part matters only on SELinux hosts, and `/dev/fuse` only for fuse-overlayfs.
- **Rootful inside needs mount privileges that the devcontainer lacks.** The same guide's rootful-in-rootful example adds `--cap-add=sys_admin,mknod --device=/dev/fuse --security-opt label=disable`, or `--privileged`. The devcontainer's bounding set has no `CAP_SYS_ADMIN` (see the preceding table).
- **`--privileged` is less dangerous under rootless Podman, but still broad.** Podman's docs say a privileged container turns off dropped capabilities, device limits, read-only mount points, SELinux or AppArmor, and seccomp, and "should almost never be set". They also say "Containers running in a user namespace (e.g., rootless containers) cannot have more privileges than the user that launched them" ([`--privileged` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/privileged.md)). It is a fallback, not the plan.

## Settings in detail

### Subordinate IDs and `--userns=keep-id`

- `--userns=keep-id` "creates a user namespace where the current user's UID:GID are mapped to the same values in the container", and "uses all the subuids and subgids of the user unless limited with `size`" ([`--userns` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/userns.container.md)). On this host that is 65,536 subordinate IDs plus the host user, so the devcontainer sees IDs 0-65536.
- Rootless Podman uses `newuidmap` and `newgidmap` to map the ranges in `/etc/subuid` and `/etc/subgid` ([rootless tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md)). Podman's troubleshooting guide says the ranges must cover every UID the container uses (entry "rootless setup user: invalid argument") ([troubleshooting](https://github.com/containers/podman/blob/main/troubleshooting.md)).
- The upstream nested image fits its ranges inside a 65,536-ID parent: `root:1:65535`, `podman:1:999`, and `podman:1001:64535` ([`quay.io/podman/stable` Containerfile](https://github.com/containers/image_build/blob/main/podman/Containerfile)). Copy the `vscode` lines.
- With those ranges, the Role test container gets 65,535 IDs (0-65534). That covers `nobody` (65534). Systemd's `DynamicUser=` range (61184-65519) also fits. *Not checked against a running trixie container.*
- You can keep `--userns=keep-id`. It is what makes `vscode` own the bind-mounted workspace. The alternative, a bigger subordinate range for the host user, is a change on the host, not in the repo.

### Storage driver

- Storage options for rootless are `overlay` (optionally with fuse-overlayfs) and `vfs`. Native overlay for an unprivileged user needs Podman 3.1 or later and Linux 5.12 or later; otherwise fuse-overlayfs is used ([`rootless.md`](https://github.com/containers/podman/blob/main/rootless.md)).
- `mount_program`, such as `/usr/bin/fuse-overlayfs`, is for kernels that block overlay mounts without `CAP_SYS_ADMIN` ([containers-storage.conf(5)](https://github.com/containers/storage/blob/main/docs/containers-storage.conf.5.md)).
- The local probe shows native overlay fails with the upper dir on the devcontainer's overlay root and works on an ext4 named volume. So mount a named volume at `/home/vscode/.local/share/containers`. The upstream image does the same with `VOLUME /home/$UUSER/.local/share/containers` ([Containerfile](https://github.com/containers/image_build/blob/main/podman/Containerfile)), and Podman's troubleshooting guide recommends a volume for nested storage (entry "Running Podman inside a container causes container crashes and inconsistent states") ([troubleshooting](https://github.com/containers/podman/blob/main/troubleshooting.md)).
- With the volume, `/dev/fuse` is optional. Keep `--device /dev/fuse` only if you want fuse-overlayfs as a fallback. In rootless mode Podman bind mounts the host device rather than creating it ([`--device` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/device.md)). The troubleshooting guide warns that fuse-overlayfs makes nested builds slow (entry "podman-in-podman builds that are file I/O intensive are very slow").
- `vfs` works without either, but Red Hat's guide calls it "not that efficient". It copies each layer in full.

### Cgroup v2 and systemd as PID 1

This is the part that can break.

- In systemd mode, Podman mounts tmpfs on `/run`, `/run/lock`, `/tmp`, and `/var/lib/journal`, sets the stop signal to `SIGRTMIN+3`, and "On cgroup v2, `/sys/fs/cgroup` is mounted writable" ([`--systemd` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/systemd.md)). Issue #47 confirmed this boots trixie systemd without `--privileged` one level deep.
- In the devcontainer, `/sys/fs/cgroup` is read-only. Podman's docs list `/sys/fs/cgroup` among the paths that are read-only by default, and `--security-opt unmask=...` unmasks "all the paths that are masked or made read-only by default" ([`--security-opt` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/security-opt.md)). So the devcontainer needs `--security-opt unmask=/sys/fs/cgroup`.
- In a three-level nested setup, a Podman maintainer said each level needs a writable cgroup mount, "either via privileged mode or `--security-opt=unmask=/sys/fs/cgroup`", and that "all the processes are in a leaf node cgroup", so a sub-cgroup must be created. He named crun's `run.oci.delegate-cgroup` annotation as a "crun only feature" for this ([containers/podman#26182](https://github.com/containers/podman/issues/26182), closed as not planned, June 2025). crun documents the annotation as cgroup v2 only ([crun(1)](https://github.com/containers/crun/blob/main/crun.1.md)).
- The devcontainer's processes sit at `0::/`, the root of its cgroup namespace. Cgroup v2 forbids enabling controllers for children of a cgroup that still holds processes. *Not verified in this setup:* whether inner Podman with crun moves itself into a leaf, or whether the devcontainer needs a `postStartCommand` that creates `/sys/fs/cgroup/init` and moves its processes there.
- Inside the devcontainer there is no systemd user session, so inner Podman falls back to the `cgroupfs` manager. The upstream nested image sets `cgroup_manager = "cgroupfs"` for this reason, and its rootful config even sets `cgroups="disabled"` ([`containers.conf`](https://github.com/containers/image_build/blob/main/podman/containers.conf)). Disabling cgroups conflicts with `--cgroupns` ([`--cgroups` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/cgroups.md)), and systemd needs its own cgroup tree, so don't copy that setting for Role tests.
- The common failure, when the cgroup mount stays read-only, is systemd exiting with `Failed to create /init.scope control group: Read-only file system` ([moby/moby#42275](https://github.com/moby/moby/issues/42275); a Docker report, cited for the error text only).
- On SELinux hosts, systemd in a container also needs `container_manage_cgroup` ([`--systemd` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/systemd.md)), or `label=disable` on the devcontainer.

### Network

- Pasta is the default rootless network tool ([podman-network(1)](https://github.com/containers/podman/blob/main/docs/source/markdown/podman-network.1.md)), and it creates a tap device in the container's network namespace ([passt(1)](https://passt.top/builds/latest/web/passt.1.html)). The devcontainer has no `/dev/net/tun`. *Inferred, not tested:* pasta fails without it.
- Either add `--device /dev/net/tun` to the devcontainer, or set `network: host` on the Molecule platform. The Molecule Podman driver supports `network` ([driver source](https://github.com/ansible-community/molecule-plugins/blob/main/src/molecule_plugins/podman/driver.py)). `network: host` changes no Role test result in #47's table, because no Role test there depends on the network namespace.

### Molecule platform

The Podman driver exposes the options a nested run might need: `systemd` (`true`, `false`, or `always`), `command`, `privileged`, `capabilities`, `security_opts`, `cgroup_manager`, `storage_driver`, `storage_opt`, `devices`, `volumes`, `tmpfs`, and `network`. It runs `podman`, or the binary in `MOLECULE_PODMAN_EXECUTABLE`, such as `podman-remote` ([driver source](https://github.com/ansible-community/molecule-plugins/blob/main/src/molecule_plugins/podman/driver.py)). The platform from #47 and #52 (`command: /sbin/init`, an image with `systemd` and `python3`) needs no change beyond, at most, `network: host` and `cgroup_manager: cgroupfs`.

## How to set it in `devcontainer.json`

The spec has properties for most of these, so `runArgs` carries only the devices. The following sketch is untested, and this research does not change the devcontainer.

```jsonc
{
  "runArgs": [
    "--userns=keep-id",
    "--device=/dev/net/tun"
  ],
  "securityOpt": ["unmask=/sys/fs/cgroup", "label=disable"],
  "mounts": [
    "type=volume,source=homelab-iac-podman,target=/home/vscode/.local/share/containers"
  ]
}
```

- `runArgs` is "An array of Docker CLI arguments that should be used when running the container". `privileged`, `capAdd`, and `securityOpt` are the "Cross-orchestrator" ways to set the same things ([devcontainer.json reference](https://containers.dev/implementors/json_reference/)).
- A Feature can set `privileged`, `capAdd`, `securityOpt`, `init`, `mounts`, `entrypoint`, and `containerEnv`. `capAdd` and `securityOpt` from each Feature are concatenated; `privileged` and `init` apply if one Feature needs them ([Features spec](https://containers.dev/implementors/features/)). The spec lists no `runArgs` or device property for Features, so `--device` stays in `devcontainer.json`. *Absence is from the spec page; not checked against the CLI source.*
- A local Feature could carry the packages, the `/etc/subuid` and `/etc/subgid` lines, `securityOpt`, and the volume. Put it next to the Skills feature rather than inside it: the Skills feature prepares `~/.claude` (ADR 0003) and should keep one job.
- No official Podman-in-Podman Feature exists. The `docker-in-docker` Feature installs Docker or Moby and "has not been tested" with other engines ([docker-in-docker README](https://github.com/devcontainers/features/blob/main/src/docker-in-docker/README.md)). Podman Desktop's devcontainer guide says "there is no existing feature for Podman" and lists `--cap-add=sys_admin`, `seccomp=unconfined`, `--device /dev/fuse`, `label=disable`, and `apparmor=unconfined` in its own `runArgs` ([Benoit, Podman Desktop blog, 2022-11-17](https://podman-desktop.io/blog/develop-using-devcontainer)). The Ansible dev tools container takes the same broad approach ([Ansible dev tools container](https://docs.ansible.com/projects/dev-tools/container/)). Both grant more than rootless-in-rootless needs.

## What breaks

- **Today, everything.** Without Podman, `uidmap`, a usable subordinate range, a storage volume, a writable cgroup, and a TUN device, inner Podman can't map IDs, mount layers, boot systemd, or start the network.
- **Systemd's cgroup tree.** See [Cgroup v2 and systemd as PID 1](#cgroup-v2-and-systemd-as-pid-1). This is the open risk.
- **Role tests that need `PrivateNetwork=` or more capabilities.** `rootless.md` says some systemd unit options, such as `PrivateNetwork`, fail in rootless containers unless you add `CAP_SYS_ADMIN` ([`rootless.md`](https://github.com/containers/podman/blob/main/rootless.md)). This already applies one level deep, so it changes none of #47's verdicts.
- **Speed.** Fuse-overlayfs or `vfs` slows image builds. Native overlay on a volume avoids both.
- **Results that drift from CI.** CI runs Podman 4.9 on `ubuntu-24.04` (#47). The devcontainer would run Podman 5.4 on trixie, nested. A local pass is evidence, not the gate.
- **Wider devcontainer privileges.** A writable `/sys/fs/cgroup` and `label=disable` apply to everything in the devcontainer, including the tools that hold the age key in `/run/age`. Under rootless Podman they stay inside the host user's own rights.

## Does the outer engine change the answer

- **Podman on Linux (rootless).** The case this research measured. Yes, with the conditions in [Short answer](#short-answer).
- **Podman on Linux (rootful).** `--userns=keep-id` "For containers created by root" maps the current mapping into a new user namespace ([`--userns` option source](https://github.com/containers/podman/blob/main/docs/source/markdown/options/userns.container.md)). Red Hat's guide runs rootless-in-rootful with `--user podman --security-opt label=disable --security-opt unmask=ALL --device /dev/fuse` and no added capabilities. *Not measured here.*
- **Podman Desktop on macOS or Windows.** Containers run in a Linux VM (`podman machine`), rootless by default ([podman-machine-init(1)](https://github.com/containers/podman/blob/main/docs/source/markdown/podman-machine-init.1.md.in); [Podman for Windows tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/podman-for-windows.md)). The nested containers run on the VM's kernel, so the Linux requirements apply inside the VM, with the VM's own subordinate range. *Not verified:* that the macOS machine image (Fedora CoreOS) uses cgroup v2 by default.
- **Windows with WSL.** A WSL machine report from WSL 2.4.9 (kernel 5.15) printed "Using cgroups-v1 which is deprecated in favor of cgroups-v2 with Podman v5" ([containers/podman#25201](https://github.com/containers/podman/issues/25201)). On cgroup v1, `--systemd` mounts a tmpfs on `/sys/fs/cgroup/systemd` instead, and systemd has deprecated cgroup v1. *Not verified:* how far trixie's systemd 257 still supports v1, whether current WSL uses cgroup v2 by default, and whether trixie's systemd boots on v1 in a nested container. Check with `podman info --format '{{.Host.CgroupsVersion}}'` in the machine.
- **Alternative for any engine: no nesting.** Mount the outer Podman socket into the devcontainer and set `MOLECULE_PODMAN_EXECUTABLE=podman-remote`. Role test containers then run as siblings of the devcontainer, one level deep, as in CI. *Not verified:* whether the `containers.podman` connection plugin and `podman cp` work through `podman-remote` with the workspace bind mount.

## Open checks

1. In a throwaway devcontainer with the sketch from [How to set it in `devcontainer.json`](#how-to-set-it-in-devcontainerjson), run `podman run --rm -it <trixie-systemd-image> /sbin/init` as `vscode`. Confirm that systemd reaches `multi-user.target`, and note whether a leaf cgroup is needed.
2. Run the `ssh` scenario from #52 the same way.
3. Check `podman info` in Podman Desktop's machine on macOS and on WSL for the cgroup version.
4. Decide whether a local Role test is worth the wider devcontainer privileges. #52 chose CI only for now, with `BRANCH_TEST` (ADR 0009) as the local way to try a role.

## Sources

- [Podman `--systemd`](https://github.com/containers/podman/blob/main/docs/source/markdown/options/systemd.md), [`--privileged`](https://github.com/containers/podman/blob/main/docs/source/markdown/options/privileged.md), [`--userns`](https://github.com/containers/podman/blob/main/docs/source/markdown/options/userns.container.md), [`--security-opt`](https://github.com/containers/podman/blob/main/docs/source/markdown/options/security-opt.md), [`--cgroups`](https://github.com/containers/podman/blob/main/docs/source/markdown/options/cgroups.md), and [`--device`](https://github.com/containers/podman/blob/main/docs/source/markdown/options/device.md) option sources
- [Podman `rootless.md`](https://github.com/containers/podman/blob/main/rootless.md), [troubleshooting guide](https://github.com/containers/podman/blob/main/troubleshooting.md), [rootless tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md), and [Podman for Windows tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/podman-for-windows.md)
- [podman-network(1)](https://github.com/containers/podman/blob/main/docs/source/markdown/podman-network.1.md) and [podman-machine-init(1)](https://github.com/containers/podman/blob/main/docs/source/markdown/podman-machine-init.1.md.in)
- [`quay.io/podman/stable` Containerfile and configs](https://github.com/containers/image_build/tree/main/podman)
- [containers-storage.conf(5)](https://github.com/containers/storage/blob/main/docs/containers-storage.conf.5.md) and [containers.conf(5)](https://github.com/containers/common/blob/main/docs/containers.conf.5.md)
- [crun(1)](https://github.com/containers/crun/blob/main/crun.1.md) and [passt(1)](https://passt.top/builds/latest/web/passt.1.html)
- [containers/podman#26182](https://github.com/containers/podman/issues/26182) and [containers/podman#25201](https://github.com/containers/podman/issues/25201)
- [Walsh and Mohnani, "How to use Podman inside of a container"](https://www.redhat.com/en/blog/podman-inside-container)
- [Molecule Podman driver source](https://github.com/ansible-community/molecule-plugins/blob/main/src/molecule_plugins/podman/driver.py)
- [devcontainer.json reference](https://containers.dev/implementors/json_reference/), [Features spec](https://containers.dev/implementors/features/), and [docker-in-docker Feature README](https://github.com/devcontainers/features/blob/main/src/docker-in-docker/README.md)
- [Podman Desktop devcontainer guide](https://podman-desktop.io/blog/develop-using-devcontainer) and [Ansible dev tools container](https://docs.ansible.com/projects/dev-tools/container/)
- [Debian trixie `podman` package](https://packages.debian.org/trixie/podman)
