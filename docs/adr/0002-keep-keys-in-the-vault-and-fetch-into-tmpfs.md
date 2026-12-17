# Keep the age and SSH keys in the Vault, fetch them into tmpfs

The age private key lives in Bitwarden (the Vault). `mise run unlock` fetches it with the `bw` CLI into a tmpfs mount at `/run/age`, so it never reaches disk, the image, or the repo. SSH keys stay in Bitwarden too: the container gets the desktop app's SSH agent socket and no private keys.

**Alternatives considered:** mounting the key from the host read-only, Bitwarden Secrets Manager with a machine token (the token would need its own home on the host), and generating keys inside the container.

**Consequence:** you must run `mise run unlock` and enter your master password after each container start. The Bitwarden desktop app must run on the host with its SSH agent turned on.
