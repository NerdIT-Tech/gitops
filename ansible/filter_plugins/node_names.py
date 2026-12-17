"""Decisions for the hostname and cluster roles.

Each filter is a pure function, so the roles assert on values and the unit test
in ansible/test-node-names.yml covers them with canned input.
"""

from __future__ import annotations

import ipaddress
import re

_CLUSTER_NAME = re.compile(r"^\s*cluster_name:\s*(\S+)\s*$", re.MULTILINE)


def short_name(name: str) -> str:
    """Return the lowercase first label of a host name (`PVE01.lan` gives `pve01`)."""
    return name.strip().split(".", 1)[0].lower()


def hostname_same(current: str, target: str) -> bool:
    """Return whether two host names are the same Node name.

    The comparison ignores case and any domain suffix, so a running name of
    `PVE01.example.lan` does not count as a rename of `pve01`.
    """
    return short_name(current) == short_name(target)


def hosts_entry_regexp(*names: str) -> str:
    """Return the regexp for the /etc/hosts line that names one of `names`.

    The first field must look like an address (hex digits, dots and colons), so
    a comment such as `# pve01 old entry` never matches. Loopback lines are
    excluded.
    """
    alternatives = "|".join(re.escape(n) for n in names)
    return rf"^(?!127\.|::1)[0-9A-Fa-f:.]+\s+(\S+\s+)*({alternatives})(\s|$)"


def address_is_ipv4(value: object) -> bool:
    """Return whether `value` is a dotted-quad IPv4 address."""
    try:
        ipaddress.IPv4Address(str(value))
    except ValueError:
        return False
    return True


def corosync_cluster_name(text: str) -> str:
    """Return the `cluster_name` from corosync.conf, or an empty string if absent."""
    match = _CLUSTER_NAME.search(text)
    return match.group(1) if match else ""


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "hostname_same": hostname_same,
            "hosts_entry_regexp": hosts_entry_regexp,
            "address_is_ipv4": address_is_ipv4,
            "corosync_cluster_name": corosync_cluster_name,
        }
