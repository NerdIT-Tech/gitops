# Hardware

Copy the template once for each Node and fill it in. Record the stable disk paths from `/dev/disk/by-id/`, because the ZFS pool step in the [Cluster runbook](runbook-cluster.md) uses them.

The figures for pve01 and pve02 date from December 20, 2026.

## Template for NODE_NAME

| Item | Value |
|---|---|
| Model | |
| CPU | |
| RAM | |
| Boot disk | |
| ZFS disks | |
| Network interface and MAC address | |
| iGPU (model, and whether you pass it through) | |
| Notes | |

## pve01

| Item | Value |
|---|---|
| Model | ASUS desktop board (the board reports no product name) |
| CPU | AMD Ryzen 5 5600X: 1 socket, 6 cores, 12 threads, AMD-V. Nested virtualization is on (`kvm_amd nested=1`). |
| RAM | 62 GiB |
| Boot disk | Seagate FireCuda 530, 500 GB NVMe: `nvme-Seagate_FireCuda_530_ZP500GM30023_7VP00KLA`. It holds the `pve` volume group (`local` and `local-lvm`). |
| ZFS disks | None yet, and no pool exists. The only other disk is a WD 2 TB SATA SSD, `ata-WDC_WDS200T2B0A-00SM50_21290X800658`, and it holds an NTFS partition. Don't wipe it before you decide what it holds. |
| Network interface and MAC address | `enp6s0`, `7c:10:c9:42:ad:29`, bridged as `vmbr0` |
| iGPU | None: the CPU has no iGPU. A discrete NVIDIA GeForce RTX 3050 (`07:00.0`) runs on the host `nouveau` driver and isn't passed through. |
| Notes | `local` is 80% full (14 GiB free). `local-lvm` has 125 GiB free. |

## pve02

| Item | Value |
|---|---|
| Model | Dell PowerEdge T430 |
| CPU | 2 × Intel Xeon E5-2660 v3 at 2.60 GHz: 20 cores, 40 threads, VT-x. Nested virtualization is on (`kvm_intel nested=Y`). |
| RAM | 62 GiB |
| Boot disk | 900 GB SAS HDD `sda`: `scsi-35000cca05726b2ec`. It holds the `pve` volume group (`local` and `local-lvm`). |
| ZFS disks | None yet, and no pool exists. Eleven unused SAS HDDs: five 900 GB (`scsi-35000cca0224c59c8`, `scsi-35000cca02222dca0`, `scsi-35000cca0435ebcf0`, `scsi-35000cca0168bf53c`, `scsi-35000cca05726602c`) and six 1.2 TB (`scsi-350000396f8135881`, `scsi-35000c500889a9213`, `scsi-35000c50088a269eb`, `scsi-3500003981850484d`, `scsi-35000cca0720f52d8`, `scsi-350000396f81357d1`). |
| Network interface and MAC address | `nic1`, `b0:83:fe:e8:a6:cd`, bridged as `vmbr0`. `nic0` (`b0:83:fe:e8:a6:cc`) has no link. |
| iGPU | None. The Matrox G200eR2 is the server's management VGA. |
| Notes | `local` has 85 GiB free. `local-lvm` (703 GiB) is empty. |
