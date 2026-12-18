# Endpoint and token come from PROXMOX_VE_ENDPOINT and PROXMOX_VE_API_TOKEN
# in the Secrets file (the OpenTofu token, not the Ansible one).
provider "proxmox" {
  # Proxmox serves a self-signed certificate. Turn certificate checking back on
  # once the API has a certificate that the devcontainer trusts, as for the
  # Ansible inventory (ansible/inventory/proxmox.yml).
  insecure = true
}
