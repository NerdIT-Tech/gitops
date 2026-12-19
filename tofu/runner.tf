# The Runner: the Guest that runs the CI jobs that touch the Cluster (ADR 0006).
#
# CI never changes the Runner. The owner applies every change to these
# resources from the devcontainer, and the CI apply job refuses a plan that
# touches any resource whose address contains "runner". The `runner` Ansible
# play configures the Guest; this file only creates it and its firewall.
#
# All firewall objects live in the Runner's own firewall file (<vmid>.fw).
# The firewall role owns cluster.fw and would overwrite anything put there.
# Proxmox enforces these rules only while the Cluster firewall is on.

locals {
  runner_name        = "runner01"
  runner_image_url   = "https://cloud.debian.org/images/cloud/trixie/20261217-2695/debian-13-genericcloud-amd64-20261217-2695.qcow2"
  runner_image_sha   = "95353a3ba8480eb3560ccbb6cff82738d9d0fb066cc30fff9ce8d6978468f8cb82d5b935b8f150d3f481f33dba62be6b2236e7a79111e33569762269867a2e42"
  runner_image_file  = "debian-13-genericcloud-amd64-20261217-2695.img"
  private_ranges     = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,100.64.0.0/10,169.254.0.0/16"
  node_address_list  = join(",", values(var.node_addresses))
  runner_datastores  = { for d in data.proxmox_datastores.runner_node.datastores : d.id => d.content_types }
  runner_dns_servers = join(",", var.lan_dns_servers)
}

data "proxmox_datastores" "runner_node" {
  node_name = var.runner_node
}

resource "proxmox_download_file" "runner_image" {
  node_name          = var.runner_node
  datastore_id       = var.runner_image_datastore
  content_type       = "iso"
  url                = local.runner_image_url
  file_name          = local.runner_image_file
  checksum           = local.runner_image_sha
  checksum_algorithm = "sha512"

  lifecycle {
    precondition {
      condition     = contains(try(local.runner_datastores[var.runner_image_datastore], []), "iso")
      error_message = "Datastore ${var.runner_image_datastore} on ${var.runner_node} does not exist or does not allow ISO images. Set runner_image_datastore."
    }
  }
}

# Cloud-init vendor data: install the QEMU guest agent so that the Runner's
# DHCP address shows in the Proxmox API. It holds no secret.
resource "proxmox_virtual_environment_file" "runner_vendor_data" {
  node_name    = var.runner_node
  datastore_id = var.runner_image_datastore
  content_type = "snippets"

  source_raw {
    file_name = "runner-vendor-data.yaml"
    data      = <<-EOT
      #cloud-config
      packages:
        - qemu-guest-agent
      runcmd:
        - systemctl enable --now qemu-guest-agent
    EOT
  }

  lifecycle {
    precondition {
      condition     = contains(try(local.runner_datastores[var.runner_image_datastore], []), "snippets")
      error_message = "Datastore ${var.runner_image_datastore} on ${var.runner_node} does not exist or does not allow snippets. Set runner_image_datastore."
    }
  }
}

resource "proxmox_virtual_environment_vm" "runner" {
  name        = local.runner_name
  description = "CI Runner (ADR 0006). OpenTofu creates it; ansible/runner.yml configures it. Apply changes from the devcontainer only."
  node_name   = var.runner_node
  vm_id       = var.runner_vm_id
  tags        = ["runner"]
  on_boot     = true
  started     = true

  # The vendor data installs the agent on first boot. Proxmox then reports
  # the DHCP address, which the Ansible inventory uses as ansible_host.
  agent {
    enabled = true
  }

  cpu {
    cores = 2
    type  = "x86-64-v2-AES"
  }

  memory {
    dedicated = 4096
  }

  operating_system {
    type = "l26"
  }

  # Debian cloud images log to the serial console.
  serial_device {}

  disk {
    datastore_id = var.runner_disk_datastore
    file_id      = proxmox_download_file.runner_image.id
    interface    = "virtio0"
    size         = 32
    discard      = "on"
    iothread     = true
  }

  network_device {
    bridge   = var.runner_bridge
    firewall = true
  }

  # Only public keys go into cloud-init. The GitHub App key reaches the
  # Runner through the hand-run play, never through OpenTofu.
  initialization {
    datastore_id        = var.runner_disk_datastore
    vendor_data_file_id = proxmox_virtual_environment_file.runner_vendor_data.id

    ip_config {
      ipv4 {
        address = "dhcp"
      }
    }

    user_account {
      username = "ansible"
      keys     = var.ssh_public_keys
    }
  }

  lifecycle {
    prevent_destroy = true
    # A newer image applies only when the Runner is rebuilt on purpose.
    ignore_changes = [disk[0].file_id]

    precondition {
      condition     = contains(try(local.runner_datastores[var.runner_disk_datastore], []), "images")
      error_message = "Datastore ${var.runner_disk_datastore} on ${var.runner_node} does not exist or does not allow disk images. Set runner_disk_datastore."
    }
  }
}

resource "proxmox_virtual_environment_firewall_options" "runner" {
  node_name = var.runner_node
  vm_id     = proxmox_virtual_environment_vm.runner.vm_id

  enabled       = true
  input_policy  = "DROP"
  output_policy = "ACCEPT"
  dhcp          = true
  macfilter     = true
  ndp           = false
  radv          = false

  lifecycle {
    prevent_destroy = true
  }
}

# First match wins. Outbound internet stays open for GitHub, AWS, and package
# mirrors; every private range is closed except the Node ports and DNS.
resource "proxmox_virtual_environment_firewall_rules" "runner" {
  node_name = var.runner_node
  vm_id     = proxmox_virtual_environment_vm.runner.vm_id

  rule {
    type    = "in"
    action  = "ACCEPT"
    macro   = "SSH"
    source  = var.management_network
    comment = "Hand-run runner play from the devcontainer"
  }

  rule {
    type    = "out"
    action  = "ACCEPT"
    proto   = "tcp"
    dest    = local.node_address_list
    dport   = "22,8006"
    comment = "Nodes: SSH and the Proxmox API"
  }

  rule {
    type    = "out"
    action  = "ACCEPT"
    macro   = "DNS"
    dest    = local.runner_dns_servers
    comment = "LAN DNS from the DHCP lease"
  }

  rule {
    type    = "out"
    action  = "REJECT"
    dest    = local.private_ranges
    comment = "Everything else on the LAN and other private ranges"
  }

  lifecycle {
    prevent_destroy = true
  }
}

output "runner_vm_id" {
  description = "VM ID of the Runner."
  value       = proxmox_virtual_environment_vm.runner.vm_id
}
