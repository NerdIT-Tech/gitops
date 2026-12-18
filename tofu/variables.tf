variable "node_addresses" {
  description = "Reserved IP address of each Node (docs/reservations.md). Keep in step with ansible/inventory/group_vars/all.yml."
  type        = map(string)
  default = {
    pve01 = "192.168.1.214"
    pve02 = "192.168.1.154"
  }
}

variable "management_network" {
  description = "The LAN that the Nodes and the devcontainer use. Keep in step with management_network in ansible/vars/shared.yml."
  type        = string
  default     = "192.168.1.0/24"
}

variable "lan_dns_servers" {
  description = "DNS servers that the Runner's DHCP lease hands out. The Runner firewall lets DNS through to these and to no other LAN address."
  type        = list(string)
  default     = ["192.168.1.1"]
}

variable "ssh_public_keys" {
  description = "Public keys that may log in to the Runner's admin user. Keep in step with ssh_public_keys in ansible/vars/shared.yml."
  type        = list(string)
  default = [
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOg1zP9wgGmfTZV4mz7cxWsF4jY6mRpU9n41MF/cnqLJ homelab-iac",
  ]
}

variable "runner_node" {
  description = "The Node that hosts the Runner. ADR 0006 places it on pve02; it is on pve01 until the Nodes form the Cluster, because pve01's API can't manage pve02 before that."
  type        = string
  default     = "pve01"
}

variable "runner_vm_id" {
  description = "VM ID of the Runner."
  type        = number
  default     = 200
}

variable "runner_mac_address" {
  description = "Fixed MAC address of the Runner, so the router can reserve its address (docs/reservations.md)."
  type        = string
  default     = "BC:24:11:5A:3E:71"
}

variable "runner_disk_datastore" {
  description = "Datastore on runner_node for the Runner's disk and cloud-init drive. It must allow disk images."
  type        = string
  default     = "local-lvm"
}

variable "runner_image_datastore" {
  description = "Datastore on runner_node that holds the downloaded cloud image. It must allow ISO images."
  type        = string
  default     = "local"
}

variable "runner_bridge" {
  description = "Network bridge on runner_node for the Runner's interface."
  type        = string
  default     = "vmbr0"
}
