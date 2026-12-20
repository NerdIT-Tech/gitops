# KVM guests and nested Proxmox on GitHub-hosted runners

This note answers issue
[#48](https://github.com/NerdIT-Tech/gitops/issues/48): can the secret-free PR
gate run KVM guests on standard GitHub-hosted runners, and can it boot a
throwaway Proxmox VE 9 Cluster? Researched December 20, 2026.

## Answer

Yes, on x64 only. Standard `ubuntu-latest` and `ubuntu-24.04` runners in a
public repository expose `/dev/kvm`. The runner user can't open it until a
one-line udev rule makes it world-writable. With 4 vCPUs, 16 GB of RAM, and a
6-hour job limit, one job can run a Debian trixie VM per role. It can also boot
two Proxmox VE 9 Nodes plus a small QDevice VM. A public project already boots
a real Proxmox VE 9.2 Node on `ubuntu-latest` every night, in under two minutes
from a cached image.

GitHub documents KVM only for Android emulator acceleration. It doesn't promise
general nested virtualization, so treat it as a working default that can change
without notice.

## Runner facts

### `/dev/kvm` on standard runners

- In February 2023, GitHub enabled hardware acceleration on larger Linux
  runners. The step it gave writes a udev rule that opens up the KVM device
  ([changelog, 2023-02-23](https://github.blog/changelog/2023-02-23-hardware-accelerated-android-virtualization-on-actions-windows-and-linux-larger-hosted-runners/)).
- In April 2024, GitHub extended it to the 2-vCPU standard Linux runners. It
  says this was "previously limited to runners with 4 or more vCPUs"
  ([changelog, 2024-04-02](https://github.blog/changelog/2024-04-02-github-actions-hardware-accelerated-android-virtualization-now-available/)).
- On April 5, 2024, a GitHub staff member wrote: "All Linux runners are now on
  a SKU that supports nested virtualization"
  ([community discussion](https://github.com/orgs/community/discussions/160591)).
- The runner reference says "GitHub-hosted Linux runners support hardware
  acceleration for Android SDK tools". The page doesn't mention KVM or nested
  virtualization for general use
  ([supported runners and hardware resources](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)).
- On `ubuntu-latest`, the device is `crw-rw---- root kvm`. The runner user isn't
  in the `kvm` group, so it can't open the device without a fix
  ([3dl-dev/vms#1314](https://github.com/3dl-dev/vms/pull/1314)).
- `ubuntu-24.04-arm` has no `/dev/kvm`. The same PR skips KVM on that label.

The fix is the step from GitHub's changelog. Run it before any step that starts
a VM:

```yaml
- name: Enable KVM for the runner user
  run: |
    echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' \
      | sudo tee /etc/udev/rules.d/99-kvm4all.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --name-match=kvm
```

The [proxbase action](https://github.com/virtbase/proxbase/blob/main/action.yml)
uses the same rule. It also runs `udevadm settle` and falls back to
`chmod 0666`, because `trigger` only queues the event. It fails with a clear
error when `/dev/kvm` is missing.

### Limits and cost

The following limits apply to a public repository on standard runners:

| Item | Value | Source |
| --- | --- | --- |
| Linux x64 runner | 4 vCPUs, 16 GB RAM, 14 GB SSD | [Runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) |
| Linux arm64 runner | 4 vCPUs, 16 GB RAM, 14 GB SSD, no `/dev/kvm` | [Runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) |
| `ubuntu-slim` | 1 vCPU, 5 GB RAM, 15-minute job limit | [Runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) |
| Job time | 6 hours per job | [Actions limits](https://docs.github.com/en/actions/reference/limits) |
| Concurrent jobs (Free plan) | 20 | [Actions limits](https://docs.github.com/en/actions/reference/limits) |
| Cost, standard runners | Free for public repositories | [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) |
| Cost, larger runners | Billed per minute, even for public repositories | [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) |

The 14 GB disk is the documented floor. VM disks in `qcow2` format are sparse,
but an ISO, a Vagrant box, and two installed Nodes add up. Measure free space
with `df -h` in the first workflow run.

## Molecule with a VM per role

A Debian trixie VM per role is practical. Pick the driver with care, because
the VM drivers are less maintained than the container drivers.

- **`molecule-plugins[vagrant]`** is maintained. The repository is active and
  released v26.11.0 on November 2, 2026
  ([molecule-plugins](https://github.com/ansible-community/molecule-plugins)).
  Its own CI installs libvirt and `vagrant-libvirt` on Ubuntu 24.04, but it
  skips Vagrant tests when the setup fails
  ([`tools/test-setup.sh`](https://github.com/ansible-community/molecule-plugins/blob/main/tools/test-setup.sh)).
  The job must install libvirt, Vagrant, and the `vagrant-libvirt` plugin, which
  compiles native gems.
- **The `debian/trixie64` box** has a `libvirt` provider. Version
  `13.20260519.1` is current
  ([Vagrant Cloud API](https://vagrantcloud.com/api/v2/box/debian/trixie64)).
- **`molecule-libvirt`** is archived
  ([ansible-community/molecule-libvirt](https://github.com/ansible-community/molecule-libvirt)).
  Its fork, `molecule-libvirt-ng` 1.0.3 from February 2026, is a one-person
  project ([PyPI](https://pypi.org/project/molecule-libvirt-ng/)).
- **`molecule-qemu`** has had no release since v0.5.12 in October 2024
  ([andreygubarev/molecule-qemu](https://github.com/andreygubarev/molecule-qemu)).
  Treat it as unmaintained.
- **Molecule's default (delegated) driver** needs no plugin. You write the
  `create` and `destroy` playbooks, for example with `qemu-system-x86_64`, the
  Debian `genericcloud` image, and a cloud-init seed. This choice has the
  fewest moving parts but the most code to own.

### Rough timings

No public source measures Molecule with a Debian trixie VM on a hosted runner.
The following figures are estimates from related data. Measure them in a spike
before you commit to the design.

- A guest boot under KVM on `ubuntu-latest` took 17 seconds, against 44 seconds
  under software emulation
  ([3dl-dev/vms#1314](https://github.com/3dl-dev/vms/pull/1314)).
- Installing libvirt, Vagrant, and `vagrant-libvirt`, then fetching the box,
  likely takes 2-5 minutes on a cold cache. Cache the box and the gems with
  `actions/cache`.
- A role's converge and idempotence run cost the same as on any Debian host.

On that basis, one role scenario likely takes 3-8 minutes end to end. Run roles
in a matrix: up to 20 jobs run at once on the Free plan.

## A Proxmox VE 9 Cluster in one job

Two Nodes plus a QDevice fit in one standard runner. The proof is
[proxbase](https://github.com/virtbase/proxbase), a public tool and GitHub
Action. It installs Proxmox VE from the stock ISO with the automated installer,
then joins the Nodes into a Cluster
([proxbase README](https://github.com/virtbase/proxbase#readme)).

- Its nightly [E2E workflow](https://github.com/virtbase/proxbase/blob/main/.github/workflows/e2e.yml)
  boots one Proxmox VE 9.2 Node on `ubuntu-latest`. On December 19, 2026, the
  create step took 1 minute 49 seconds from a cached base image, and the whole
  job took about 3 minutes. Of the last 72 runs, 67 passed. All 5 failures date
  from October 2026, before v0.4.0.
- Its [CI guide](https://github.com/virtbase/proxbase/blob/main/docs/ci.md)
  says "GitHub-hosted Linux runners expose `/dev/kvm`". It can also cache a
  ready Cluster as a live snapshot and resume it in seconds.
- It needs about 4 GiB of RAM per Node. Its minimum is 2 GiB
  ([configuration](https://github.com/virtbase/proxbase/blob/main/docs/configuration.md)).
- It has no QDevice support yet. Its own research rates a QDevice as a medium
  task that needs a small Debian guest
  ([product variations](https://github.com/virtbase/proxbase/blob/main/docs/research/product-variations.md)).
- It is young: v0.4.2, file format not stable before v1.0, and its action
  defaults to `version: latest`. Pin a release and a commit SHA.

### Memory budget

The following budget fits the 16 GB runner:

| Part | RAM |
| --- | --- |
| Node 1 (Proxmox VE 9) | 4 GiB, or 3 GiB if tight |
| Node 2 (Proxmox VE 9) | 4 GiB, or 3 GiB if tight |
| QDevice (Debian trixie with `corosync-qnetd`) | 512 MiB to 1 GiB |
| Runner OS, QEMU overhead, Ansible | about 3 GiB |
| Total | about 12 GiB |

Configuration tests don't start Guests inside the Nodes, so they don't need KVM
inside the Proxmox Guests. Two vCPUs per Node overcommit the 4 vCPUs, which is
fine for Configuration tests.

### Install path

The Proxmox VE automated installer reads `answer.toml` from the ISO, a
partition, or HTTP. `proxmox-auto-install-assistant prepare-iso` builds the ISO.
A `[post-installation-webhook]` or a `[first-boot]` hook can tell the job that
the install finished
([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation)).
Proxmox VE 9.0 renamed the answer keys from `snake_case` to `kebab-case`.

The QDevice needs these items
([Cluster Manager, QDevice](https://pve.proxmox.com/pve-docs/chapter-pvecm.html)):

- `corosync-qnetd` on the external host.
- `corosync-qdevice` on every Node.
- TCP port 5403 open on the external host.
- Root SSH key access from the Nodes to the external host.
- `pvecm qdevice setup QDEVICE_IP` run on one Node.

A cold install from the ISO on a runner isn't measured anywhere public. On a
desktop, proxbase creates three Nodes in 2 minutes 56 seconds, and it says
runners are slower. Budget 10-20 minutes for two Nodes plus a QDevice on a cold
cache, and a few minutes with a cached base image.

## Risks

- **No documented guarantee.** The docs cover KVM for Android emulators only.
  On April 5, 2024, a GitHub staff member wrote in the community discussion that
  "All Linux runners are now on a SKU that supports nested virtualization"
  ([Enable nested virtualization](https://github.com/orgs/community/discussions/160591)).
  That post isn't documentation or a support promise. Before April 2024, users
  saw KVM on some standard runners and not on others. A change in the runner
  fleet can break the gate without warning.
- **x64 only.** Keep the VM jobs off `ubuntu-24.04-arm` and `ubuntu-slim`.
- **Host variance.** Runners land on different CPU models. Live snapshots and
  cached templates load only on the same CPU model, so proxbase keys its cache
  by CPU model ([CI guide](https://github.com/virtbase/proxbase/blob/main/docs/ci.md)).
- **Disk.** 14 GB is tight for an ISO, a base image, and two Nodes. Free space
  first, or use small root disks.
- **Fidelity.** Nested Nodes use virtual disks and user-mode or socket
  networks. Tests of ZFS on real disks, NIC names, or the physical network
  still need the real Nodes.
- **Cache contents.** A cached Cluster holds its root password, SSH key, and
  API token. Anyone who can read the repository's caches can read them. Use
  throwaway credentials only.
- **Flaky installs.** Installers and `vagrant-libvirt` setup fail more often
  than containers. Add timeouts, print VM logs on failure, and allow one retry.

## Open checks

1. Run a spike job on `ubuntu-24.04` that enables KVM, then records `nproc`,
   `free -g`, `df -h`, and `ls -l /dev/kvm`.
2. Time one role with `molecule-plugins[vagrant]` and the `debian/trixie64`
   box against the delegated driver with the Debian cloud image.
3. Time a cold and a cached two-Node Proxmox VE 9 install, with proxbase or
   with our own `answer.toml`, and confirm disk headroom.
4. Add a QDevice VM, run `pvecm qdevice setup`, and confirm three votes in
   `pvecm status`.
