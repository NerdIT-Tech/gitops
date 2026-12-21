# One-time bootstrap

1. **Vault.** Generate an age key with `age-keygen`. Store the whole output in a Bitwarden secure note named `homelab-iac age key`. Put the public key in `.sops.yaml`. Turn on the SSH agent in the Bitwarden desktop app and add your SSH key.
2. **Proxmox.** Create a service user (for example `iac@pve`) with a least-privilege role. Create two API tokens for it: one for OpenTofu and one for Ansible. The Ansible token needs `Sys.Audit` and `Sys.Modify` on `/`, `Datastore.Allocate` and `Datastore.Audit` on `/storage` and `VM.Audit` and `VM.GuestAgent.Audit` on `/vms` ([ADR 0004](adr/0004-use-the-collection-then-custom-modules.md)).
3. **AWS.** Create a private S3 bucket with versioning and default encryption on. Create an IAM user limited to that bucket (`s3:ListBucket`, `GetObject`, `PutObject`, `DeleteObject`). Fill in the bucket and region in `tofu/backend.tf`.
4. **Secrets file.** Run `mise run unlock`, then `sops secrets/secrets.enc.yaml`. Add these keys:
   - `PROXMOX_VE_ENDPOINT`, `PROXMOX_VE_API_TOKEN` (OpenTofu)
   - `PROXMOX_URL`, `PROXMOX_USER`, `PROXMOX_TOKEN_ID`, `PROXMOX_TOKEN_SECRET` (Ansible)
   - `PROXMOX_ROOT_PASSWORD`, the root password of the Nodes (Ansible). It must be the same on every Node. Do not name it `PROXMOX_PASSWORD`: the collection modules read that variable and would then sign in as root instead of with the token.
   - `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
   - `TF_ENCRYPTION`, the OpenTofu state encryption config with a long random passphrase
5. **Start.** Run `mise run init`, then `mise run plan`.
6. **Bootstrap each Node.** Install your public key for root, once per Node. Replace the key file and the address with your own:

   ```shell
   ssh-copy-id -i ~/.ssh/id_ed25519.pub root@192.0.2.10
   ```

   Name the key file with `-i`. Without it, `ssh-copy-id` copies every key in your SSH agent to the Node, which gives those keys root access you did not intend. Then add the same public key to `ssh_public_keys` in `ansible/vars/shared.yml`. Ansible turns password login off only after it finds that key installed.
7. **Build the Cluster.** After every Node has its key, follow the [Cluster runbook](runbook-cluster.md). Record the names, MAC addresses, and addresses in [Reservations](reservations.md), and the parts in [Hardware](hardware.md).
