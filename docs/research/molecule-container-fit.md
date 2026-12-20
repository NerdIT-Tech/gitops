# Research: which roles give true results in a Molecule container

Research for [#47](https://github.com/NerdIT-Tech/gitops/issues/47) (map [#45](https://github.com/NerdIT-Tech/gitops/issues/45)). Sources were read on 2026-12-20. Role behavior comes from the roles on `main` at `076cce9`.

## Question

For each of the 13 roles in `ansible/roles/`, would a Molecule scenario on the Podman driver, using a Debian trixie image with systemd, give a true result, a false result, or fail to run? The Nodes run Proxmox VE 9 on Debian trixie.

The verdicts mean:

True result
: The scenario passes when the role works on a Node or the Runner, and fails when it does not.

False result
: The scenario passes, but the pass says little or nothing about the real target. Either the container hides a failure, or the scenario needs stubs that replace what the role really touches.

Can't run
: The role stops with an error in the container, or its main work goes to an API or kernel that the container does not have.

## Short answer

A container gives a true result for three roles, `ssh`, `fail2ban`, and `repos`, and for most of two more: `runner` (all but the live service) and `hostname` (file edits and refusal logic only, with `--no-hosts` and `--no-hostname`). `upgrade` and `qdevice` are testable in part. `chrony`, `preflight`, and `firewall` give false results. `cluster`, `zfs`, and `reboot` can't run.

The split follows one line: roles that edit plain Debian files and start plain Debian services fit a container. Roles whose work goes through the Proxmox API, pmxcfs, corosync, the kernel, or a reboot do not, and no container setup changes that.

Four roles (`preflight`, `cluster`, `reboot`, and `zfs`) call the Proxmox API with `delegate_to: localhost` against `ansible_host:8006`. A Molecule container has no API at that address, so a container can never exercise those tasks. The filter logic behind them already has controller-side tests (`ansible/test-*-parsing.yml` and `ansible/tests/test_library.py`).

## Per-role verdicts

| Role | Verdict | Main reason | What a container can still test |
|---|---|---|---|
| `chrony` | False result | `ConditionCapability=CAP_SYS_TIME` | Package, config file, idempotence |
| `cluster` | Can't run | Proxmox API, corosync, pmxcfs | Nothing beyond the controller-side asserts |
| `fail2ban` | True result | Plain package and systemd service | Install, filter and jail files, service start, `fail2ban-client -t` |
| `firewall` | False result | `/etc/pve` is a plain folder, no `pve-firewall` | Template rendering and the input asserts |
| `hostname` | True result, in part | `/etc/hosts` and `/etc/hostname` are bind mounts | `/etc/hostname`, `/etc/hosts`, the rename and Cluster refusals |
| `preflight` | False result | Needs `pve-manager` 9, API for Cluster checks | The Debian 13 check, the "not in a Cluster" branch |
| `qdevice` | Testable in part | `pvecm qdevice setup` needs a quorate Cluster | Package install on both host kinds |
| `reboot` | Can't run | No `/boot/vmlinuz-*`, API, shared kernel | Nothing useful |
| `repos` | True result | Plain apt sources | Keyring check, both `.sources` files, `apt update` against the real repos |
| `runner` | True result, in part | The service needs a real GitHub App | Packages, user, files, unit installed and enabled |
| `ssh` | True result | Plain `sshd` drop-ins | Include check, key check, `sshd -t`, reload |
| `upgrade` | Testable in part | No kernel in the image | The default no-op and `apt dist-upgrade` |
| `zfs` | Can't run | Proxmox API, disks, ZFS kernel module | Nothing beyond the input assert |

## Role details

### chrony

The role installs `chrony`, writes `/etc/chrony/chrony.conf`, and starts the service. The trixie `chrony.service` unit has `ConditionCapability=CAP_SYS_TIME` ([chrony 4.6.1-3+deb13u2 unit](https://sources.debian.org/data/main/c/chrony/4.6.1-3+deb13u2/debian/chrony.service)). Podman's default capability set has no `SYS_TIME` ([containers.conf(5)](https://github.com/containers/common/blob/main/docs/containers.conf.5.md)).

- In an unprivileged container, systemd skips the unit because the condition fails. The start job still succeeds, so `ansible.builtin.service` reports success while `chronyd` never runs. That is a false result.
- In a privileged container, `chronyd` starts and can step the clock of the runner VM, because containers share the host clock. That tests the wrong machine and changes it.

A container can still check the package, the rendered file, the handler, and idempotence. The `QDevice` play reuses this role on the QDevice host, so the same verdict applies there.

### cluster

Every change goes through `community.proxmox.proxmox_cluster` on the controller against `ansible_host:8006`. The role also reads `/etc/pve/corosync.conf` and `/etc/pve/local/pve-ssl.pem`, which pmxcfs serves ([pmxcfs](https://pve.proxmox.com/wiki/Proxmox_Cluster_File_System_(pmxcfs))). Corosync needs UDP 5405-5412 between Nodes ([Cluster Manager](https://pve.proxmox.com/pve-docs/chapter-pvecm.html)). A container has none of these, so the role can't run. The `corosync_cluster_name` and `cluster_state` filters already have controller-side tests.

### fail2ban

The role installs `fail2ban` and `python3-systemd`, writes a filter and a jail file with `backend = systemd`, and starts the service. Fail2ban 1.1.0 is in trixie ([sources.debian.org](https://sources.debian.org/src/fail2ban/)). A systemd container has a journal, so the backend works. The verify step can run `fail2ban-client -t` and `fail2ban-client status sshd`.

Bans are out of scope: the role never bans, and a ban needs `NET_ADMIN`. The `proxmox` jail matches `_SYSTEMD_UNIT=pvedaemon.service`, which does not exist in the container. That only means the jail sees no lines. **Unverified:** that Fail2ban starts with a `journalmatch` for a unit that does not exist.

### firewall

The role writes `cluster.fw` and `<node>.fw` under `/etc/pve/firewall` with `unsafe_writes: true`, then runs `pve-firewall compile`. In a container, `/etc/pve` is a plain folder, so:

- The template writes pass whether or not pmxcfs would accept them. pmxcfs forbids permission changes and has non-atomic `O_EXCL` and `O_TRUNC` creates ([pmxcfs](https://pve.proxmox.com/wiki/Proxmox_Cluster_File_System_(pmxcfs))). The role sets `unsafe_writes` because pmxcfs rejects the temporary file and rename. A plain folder accepts both, so a container passes even if `unsafe_writes` is removed.
- `pve-firewall compile` needs the `pve-firewall` package, which depends on `pve-cluster` ([Proxmox trixie package index](http://download.proxmox.com/debian/pve/dists/trixie/pve-no-subscription/binary-amd64/Packages.gz)). Without it, the task fails in a real run. Check mode skips it.

The result is a false result. A container can test template rendering and the input asserts. `ansible-playbook --check --diff` against the Nodes already shows the rendered files.

**Side finding:** the Proxmox docs put the host rules in `/etc/pve/nodes/<nodename>/host.fw`, and `/etc/pve/firewall/<VMID>.fw` is for Guests ([Firewall chapter](https://pve.proxmox.com/pve-docs/chapter-pve-firewall.html), [pve-firewall(8)](https://pve.proxmox.com/pve-docs/pve-firewall.8.html)). The role writes `/etc/pve/firewall/<node>.fw`. A container can't catch this, because any path works in a plain folder. See [Open checks](#open-checks).

### hostname

The role reads `hostname -s`, `/etc/hostname`, and `/etc/pve/corosync.conf`, then rewrites `/etc/hostname` and `/etc/hosts`. It moves Guest configurations under `/etc/pve/nodes` only when the name changes, and it never reboots.

Podman creates and manages `/etc/hosts` and `/etc/hostname` in the container ([podman-run(1)](https://docs.podman.io/en/latest/markdown/podman-run.1.html)). Ansible writes a temporary file and renames it over the target. A rename over a bind mount fails with `EBUSY`, and Ansible then writes in place only when `unsafe_writes` is set ([`atomic_move` in ansible-core](https://github.com/ansible/ansible/blob/stable-2.19/lib/ansible/module_utils/basic.py)). To give a true result, start the container with `--no-hosts` and `--no-hostname`. Both options exist in Podman 4.9.3, the version on the GitHub-hosted image.

With those options, a container gives a true result for:

- The name and address asserts.
- The `/etc/hostname` write and the `/etc/hosts` line, including the loopback line removal.
- The "rename needs `hostname_rename`" refusal.
- The "Node in a Cluster" refusal, if `prepare` creates `/etc/pve/corosync.conf` as a plain file. The role only checks that the file exists.

The Guest move under `/etc/pve/nodes` is a false result, because a plain folder accepts operations that pmxcfs refuses, such as renaming a non-empty folder.

### preflight

The role checks Debian 13, then asserts that `pve-manager` 9 is installed. A plain trixie container fails that assert, which proves nothing. The Cluster checks run only when `/etc/pve/corosync.conf` exists, and then they call the Proxmox API from the controller. With `preflight_firewall_enable`, the role reads `SSH_CONNECTION`, which the Podman connection does not set.

A container can test the Debian 13 check and the "not in a Cluster yet" branch. A test that installs `pve-manager` (see [Proxmox packages in a container](#proxmox-packages-in-a-container)) or fakes a `pve-manager` package only checks a version string. That is a false result for the role's real purpose, which is to stop a run against an unhealthy Cluster.

### qdevice

On the QDevice host, the role installs `corosync-qnetd`. On a Node, it installs `corosync-qdevice`. On the Seed, it runs the `pve_qdevice` module, which wraps `pvecm qdevice setup`. Both packages are in Debian trixie ([corosync-qdevice source](https://sources.debian.org/src/corosync-qdevice/)), so a container gives a true result for the installs. `pvecm qdevice setup` needs a Cluster with all Nodes online and root SSH to the QDevice host ([Cluster Manager](https://pve.proxmox.com/pve-docs/chapter-pvecm.html)), so registration can't run. The module's "already registered" and check-mode paths already have unit tests in `ansible/tests/test_library.py`.

### reboot

The role compares `uname -r` with the newest `/boot/vmlinuz-*`. A container image has no kernel in `/boot`, so `ls` fails and `set -o pipefail` stops the task. If `prepare` installs a kernel, `uname -r` still reports the runner VM's kernel (the GitHub image runs `7.0.0-1020-azure`, per the [Ubuntu 24.04 image readme](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)), so the role always sees a pending reboot.

The guards then call the Proxmox API. The reboot itself can't work either: `ansible.builtin.reboot` waits for `/proc/sys/kernel/random/boot_id` to change ([reboot module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/reboot_module.html)). In a container, that value belongs to the shared kernel and never changes. The role can't run. The `reboot_refusals` filter already has a controller-side test.

### repos

The role asserts that `/usr/share/keyrings/proxmox-archive-keyring.gpg` exists, writes `pve-no-subscription.sources` and the two disabled enterprise files, and runs `apt update`. These are plain apt files. If `prepare` installs the keyring as the Proxmox install guide does ([Install Proxmox VE on Debian 13 Trixie](https://pve.proxmox.com/wiki/Install_Proxmox_VE_on_Debian_13_Trixie)), the scenario gives a true result, including a real `apt update` against `download.proxmox.com`. Without the keyring, the scenario tests the refusal path.

### runner

The `runner` role targets the Runner, a Debian 13 Guest, not a Node. It is the closest match to a container. A container gives a true result for the package list (the trixie names `libicu76` and `liblttng-ust1t64`), the user, `/etc/cron.allow`, the folders, the checksum-pinned download, the files, and the unit being installed and enabled.

The service itself is a false result. `actions-runner-job run` mints a just-in-time configuration with the GitHub App key. With a dummy key, the unit starts and then fails in a loop, but `state: started` already passed. The `sysctl --load` handler for `disable_ipv6` writes `net.*` keys. Those keys are per network namespace, but `/proc/sys` may be read-only in an unprivileged container. **Unverified:** whether the handler succeeds without `--privileged`.

### ssh

The role checks the `Include` line in `/etc/ssh/sshd_config`, checks that every key is in `/root/.ssh/authorized_keys`, and writes two drop-ins validated with `sshd -t`. The Debian `openssh-server` package has the `Include` line. `prepare` installs the package and seeds a test key. The `ssh` unit reloads under systemd. The scenario gives a true result for both the success path and the refusal paths.

### upgrade

With the default `upgrade_run: false`, the role only prints a message. That path is a true result, but a trivial one. With `upgrade_run: true`, `apt dist-upgrade` runs for real. The kernel comparison then fails for the same reason as in `reboot`. The role is testable in part.

### zfs

The `pve_zfs_pool` module and `community.proxmox.proxmox_storage` run on the controller against the Proxmox API. They list disks with `/nodes/<node>/disks/list` and create the pool with `/nodes/<node>/disks/zfs`. The ZFS kernel module belongs to the Proxmox kernel ([System Administration](https://pve.proxmox.com/pve-docs/chapter-sysadmin.html)). A container shares the runner VM's kernel and has no disks for the role to use. The role can't run. The `zfs_nodes_without_pool` and `zfs_storage_action` filters already have controller-side tests.

## Proxmox packages in a container

Installing Proxmox packages in a container is possible in part, but it does not change any verdict to a true result.

- `proxmox-ve` depends on `proxmox-default-kernel`. `pve-manager`, `pve-cluster`, and `pve-firewall` do not depend on a kernel package ([Proxmox trixie package index](http://download.proxmox.com/debian/pve/dists/trixie/pve-no-subscription/binary-amd64/Packages.gz)). The Proxmox guide installs and boots the Proxmox kernel before `proxmox-ve` ([Install Proxmox VE on Debian 13 Trixie](https://pve.proxmox.com/wiki/Install_Proxmox_VE_on_Debian_13_Trixie)). A container can't boot a kernel, so it never matches a supported install.
- `pve-cluster` depends on `fuse` and `corosync`. pmxcfs is a FUSE file system mounted on `/etc/pve` ([pmxcfs](https://pve.proxmox.com/wiki/Proxmox_Cluster_File_System_(pmxcfs))). FUSE in a container needs `--device /dev/fuse` and `SYS_ADMIN`, in practice a rootful `--privileged` container ([podman-run(1)](https://docs.podman.io/en/latest/markdown/podman-run.1.html)).
- pmxcfs needs the host name to resolve to a non-loopback address. Otherwise tools report `ipcc_send_rec[1] failed` ([Install Proxmox VE on Debian 13 Trixie](https://pve.proxmox.com/wiki/Install_Proxmox_VE_on_Debian_13_Trixie)).
- pmxcfs has a local mode, `pmxcfs -l`, that runs without corosync ([Cluster Manager](https://pve.proxmox.com/pve-docs/chapter-pvecm.html)). A single container could use it to give `firewall` a real `/etc/pve` and a real `pve-firewall compile`.

**Unverified:** that the `pve-cluster` and `pve-manager` maintainer scripts finish in a Podman container, and that `pveproxy` serves the API from it. Nobody ran this for this research. Even if it works, `cluster` needs two Nodes and corosync, `zfs` needs disks and the ZFS module, and `reboot` needs a kernel. Such a fixture is a large, unsupported copy of a Node, and it drifts from the Nodes it stands for.

## Podman on a GitHub-hosted runner

The `ubuntu-24.04` image fits a systemd container, with these parts:

1. **Podman.** The image ships Podman 4.9.3 and Docker 28.0.4 ([Ubuntu 24.04 image readme](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)). Each job runs on a fresh VM with 4 CPUs, 16 GB RAM, 14 GB SSD, and passwordless `sudo` ([GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)).
2. **cgroup v2.** Ubuntu uses the unified cgroup v2 hierarchy by default since 21.10 ([Ubuntu 21.10 release notes](https://documentation.ubuntu.com/release-notes/21.10/)). On cgroup v2, Podman's systemd mode mounts `/sys/fs/cgroup` writable. It also mounts tmpfs on `/run`, `/run/lock`, `/tmp`, and `/var/lib/journal`, and sets the stop signal to `SIGRTMIN+3` ([podman-run(1)](https://docs.podman.io/en/latest/markdown/podman-run.1.html)). No cgroup bind mount is needed.
3. **systemd as PID 1.** Set the command to `/sbin/init` or `/usr/lib/systemd/systemd`. Podman turns on systemd mode on its own for those commands, or you can force it with `systemd: always` in the `molecule-plugins` Podman driver ([driver.py](https://github.com/ansible-community/molecule-plugins/blob/main/src/molecule_plugins/podman/driver.py)). The driver docs also set `privileged: true` for systemd images, but systemd mode on cgroup v2 does not need it. Use `--privileged` only for a role that needs it, because it "turns off the security features that isolate the container from the host" ([podman-run(1)](https://docs.podman.io/en/latest/markdown/podman-run.1.html)).
4. **An image with systemd and Python.** The official `debian:trixie` image has neither. Build a small image in the scenario, or install `systemd`, `systemd-sysv`, and `python3` before converge. Molecule needs Python on the target for most modules ([Molecule Podman example](https://github.com/ansible/molecule/blob/main/docs/examples/podman.md)).
5. **Host files.** Use `--no-hosts` and `--no-hostname` for the `hostname` scenario.
6. **Pinned tools.** Molecule is at v26.12.0 and `molecule-plugins` at v26.11.0 (GitHub releases as of 2026-12-20). Neither is in `pyproject.toml` yet. Pin both through `uv.lock`, as `AGENTS.md` requires. Current Molecule docs also show an "ansible-native" setup that uses the `containers.podman` collection directly instead of a driver.

AppArmor runs on the Ubuntu image, not SELinux, so the `container_manage_cgroup` boolean in the Podman docs does not apply. Rootless Podman can run a systemd container on cgroup v2. Run Podman with `sudo` only for scenarios that need FUSE or `--privileged`.

## Open checks

- Run one `ssh` scenario on `ubuntu-24.04` to confirm that rootless Podman boots trixie systemd without `--privileged`.
- Confirm that Fail2ban starts with the `proxmox` jail when `pvedaemon.service` does not exist.
- Confirm whether the `runner` sysctl handler needs `--privileged`.
- Check the `firewall` role's host file path on a Node. The docs say `/etc/pve/nodes/<nodename>/host.fw`, and the role writes `/etc/pve/firewall/<node>.fw`. No container test can catch this.
- If anyone still wants a Proxmox-in-a-container fixture, test whether `pve-cluster` installs and pmxcfs runs in local mode in a privileged Podman container. This research did not run it.
