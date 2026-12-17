"""Unit tests for the custom modules in ansible/library, run by `mise run lint`.

They need no Node: the Proxmox API is replaced by a mock. Run them with
`python -m unittest discover -s ansible/tests`.
"""

from __future__ import annotations

import importlib.util
import pathlib
import unittest
from unittest import mock

LIBRARY = pathlib.Path(__file__).resolve().parents[1] / "library"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, LIBRARY / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


zfs = load("pve_zfs_pool")
qdevice = load("pve_qdevice")
storage = load("pve_node_storage_info")

BY_ID = ["/dev/disk/by-id/ata-A", "/dev/disk/by-id/ata-B"]
RESOLVED = {BY_ID[0]: "/dev/sda", BY_ID[1]: "/dev/sdb"}


def leaf(name):
    return {"name": name, "leaf": 1}


def detail(*children):
    return {"children": [{"name": "tank", "children": list(children)}]}


class RequestTests(unittest.TestCase):
    def test_fitting_requests(self):
        self.assertEqual(zfs.request_problems("mirror", BY_ID), [])
        self.assertEqual(zfs.request_problems("single", BY_ID[:1]), [])

    def test_too_few_disks(self):
        self.assertTrue(zfs.request_problems("raidz1", BY_ID))

    def test_single_with_two_disks(self):
        self.assertTrue(zfs.request_problems("single", BY_ID))

    def test_duplicates_and_paths(self):
        self.assertTrue(zfs.request_problems("mirror", [BY_ID[0], BY_ID[0]]))
        self.assertTrue(zfs.request_problems("mirror", ["/dev/sda", "/dev/sdb"]))


class LayoutTests(unittest.TestCase):
    def test_disk_names(self):
        self.assertEqual(zfs.disk_name("/dev/sda1"), "sda")
        self.assertEqual(zfs.disk_name("sdb"), "sdb")
        self.assertEqual(zfs.disk_name("/dev/nvme0n1p1"), "nvme0n1")
        self.assertEqual(zfs.disk_name("nvme0n1"), "nvme0n1")

    def test_single(self):
        self.assertEqual(zfs.pool_layout(detail(leaf("sda3"))), {"layout": "single", "disks": ["sda"]})

    def test_mirror_and_raidz(self):
        mirror = {"name": "mirror-0", "children": [leaf("sdb1"), leaf("sda1")]}
        self.assertEqual(zfs.pool_layout(detail(mirror)), {"layout": "mirror", "disks": ["sda", "sdb"]})
        raidz = {"name": "raidz1-0", "children": [leaf("sda"), leaf("sdb"), leaf("sdc")]}
        self.assertEqual(zfs.pool_layout(detail(raidz))["layout"], "raidz1")

    def test_other_layouts(self):
        two = [{"name": "mirror-0", "children": [leaf("sda"), leaf("sdb")]}, {"name": "mirror-1", "children": [leaf("sdc"), leaf("sdd")]}]
        self.assertEqual(zfs.pool_layout(detail(*two))["layout"], "other")
        self.assertEqual(zfs.pool_layout({})["layout"], "other")
        self.assertEqual(zfs.pool_layout(detail(leaf("sda"), leaf("sdb")))["layout"], "other")


class DiskTests(unittest.TestCase):
    CLEAN = [{"devpath": "/dev/sda", "used": None, "gpt": 0}]

    def test_empty_disk(self):
        self.assertEqual(zfs.disk_problems(BY_ID[0], "/dev/sda", self.CLEAN), [])

    def test_unresolved_or_unlisted(self):
        self.assertTrue(zfs.disk_problems(BY_ID[0], None, self.CLEAN))
        self.assertTrue(zfs.disk_problems(BY_ID[0], "/dev/sdz", self.CLEAN))

    def test_used_gpt_mounted_and_partitions(self):
        listing = [{"devpath": "/dev/sda", "used": "LVM", "gpt": 1, "mounted": 1}, {"devpath": "/dev/sda1", "parent": "/dev/sda"}]
        self.assertEqual(len(zfs.disk_problems(BY_ID[0], "/dev/sda", listing)), 4)


def fake_api(pools=None, detail_data=None, listing=None):
    api = mock.MagicMock()
    node = api.nodes.return_value
    node.disks.zfs.get.return_value = [{"name": n} for n in (pools or [])]
    node.disks.zfs.return_value.get.return_value = detail_data or {}
    node.disks.list.get.return_value = listing if listing is not None else [
        {"devpath": "/dev/sda"}, {"devpath": "/dev/sdb"}]
    node.disks.zfs.post.return_value = "UPID:pve01:1"
    return api


def params(**extra):
    base = {"node": "pve01", "name": "tank", "layout": "mirror", "devices": BY_ID,
            "resolved": RESOLVED, "allow_create": True, "ashift": 0, "compression": "", "timeout": 5}
    base.update(extra)
    return base


class EnsurePoolTests(unittest.TestCase):
    MIRROR = detail({"name": "mirror-0", "children": [leaf("sda1"), leaf("sdb1")]})

    def test_existing_pool_as_requested(self):
        api = fake_api(["tank"], self.MIRROR)
        result = zfs.ensure_pool(api, params(), False)
        self.assertEqual((result["changed"], result["exists"]), (False, True))
        api.nodes.return_value.disks.zfs.post.assert_not_called()

    def test_existing_pool_that_differs_is_refused_and_untouched(self):
        api = fake_api(["tank"], detail(leaf("sda1")))
        with self.assertRaises(zfs.PoolError):
            zfs.ensure_pool(api, params(), False)
        api.nodes.return_value.disks.zfs.post.assert_not_called()

    def test_missing_pool_without_permission(self):
        api = fake_api()
        result = zfs.ensure_pool(api, params(allow_create=False), False)
        self.assertEqual((result["changed"], result["exists"]), (False, False))
        api.nodes.return_value.disks.zfs.post.assert_not_called()

    def test_used_disk_is_refused(self):
        api = fake_api(listing=[{"devpath": "/dev/sda"}, {"devpath": "/dev/sdb", "used": "LVM"}])
        with self.assertRaises(zfs.PoolError):
            zfs.ensure_pool(api, params(), False)
        api.nodes.return_value.disks.zfs.post.assert_not_called()

    def test_check_mode_creates_nothing(self):
        api = fake_api()
        result = zfs.ensure_pool(api, params(), True)
        self.assertTrue(result["changed"])
        api.nodes.return_value.disks.zfs.post.assert_not_called()

    def test_no_disks_only_reports_presence(self):
        api = fake_api(["tank"])
        result = zfs.ensure_pool(api, params(devices=[], resolved={}, allow_create=False), False)
        self.assertEqual((result["changed"], result["exists"]), (False, True))
        absent = zfs.ensure_pool(fake_api(), params(devices=[], resolved={}, allow_create=False), False)
        self.assertFalse(absent["exists"])
        with self.assertRaises(zfs.PoolError):
            zfs.ensure_pool(fake_api(), params(devices=[], resolved={}), False)

    def test_creation_payload(self):
        api = fake_api()
        wait = mock.Mock(return_value=(True, None))
        result = zfs.ensure_pool(api, params(layout="mirror", ashift=12, compression="lz4"), False, wait)
        self.assertTrue(result["changed"])
        api.nodes.return_value.disks.zfs.post.assert_called_once_with(
            name="tank", raidlevel="mirror", devices="/dev/sda,/dev/sdb", add_storage=0, ashift=12, compression="lz4")
        wait.assert_called_once()

    def test_raidz1_maps_to_raidz(self):
        api = fake_api(listing=[{"devpath": f"/dev/sd{c}"} for c in "abc"])
        ids = [f"/dev/disk/by-id/ata-{c}" for c in "ABC"]
        res = dict(zip(ids, (f"/dev/sd{c}" for c in "abc")))
        zfs.ensure_pool(api, params(layout="raidz1", devices=ids, resolved=res), False)
        self.assertEqual(api.nodes.return_value.disks.zfs.post.call_args.kwargs["raidlevel"], "raidz")

    def test_failed_task_is_reported(self):
        api = fake_api()
        with self.assertRaises(zfs.PoolError):
            zfs.ensure_pool(api, params(), False, mock.Mock(return_value=(False, "boom")))


class QdeviceTests(unittest.TestCase):
    def test_addresses(self):
        for good in ("192.168.1.20", "qdevice01", "qdevice01.lan", "fe80::1"):
            self.assertTrue(qdevice.valid_address(good), good)
        for bad in ("-o ProxyCommand=x", "a b", "", "-1.2.3.4", "host;rm"):
            self.assertFalse(qdevice.valid_address(bad), bad)

    def test_command(self):
        self.assertEqual(qdevice.setup_command("192.168.1.20"), ["pvecm", "qdevice", "setup", "192.168.1.20"])


class StorageTests(unittest.TestCase):
    def test_status(self):
        found = storage.storage_status([
            {"storage": "tank", "type": "zfspool", "active": 1},
            {"storage": "backup", "type": "pbs", "active": 0},
            {"type": "dir"},
        ])
        self.assertEqual(found["tank"], {"type": "zfspool", "status": "active"})
        self.assertEqual(found["backup"]["status"], "inactive")
        self.assertEqual(len(found), 2)
        self.assertEqual(storage.storage_status([]), {})


if __name__ == "__main__":
    unittest.main()
