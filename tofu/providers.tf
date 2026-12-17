# Endpoint and token come from PROXMOX_VE_ENDPOINT and PROXMOX_VE_API_TOKEN
# in the Secrets file (the OpenTofu token, not the Ansible one).
provider "proxmox" {}
