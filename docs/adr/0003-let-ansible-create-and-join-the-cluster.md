# Let Ansible create and join the Cluster

[ADR 0001](0001-split-provisioning-and-configuration-by-ownership.md) says OpenTofu owns Proxmox objects and Ansible owns what is inside Nodes. Cluster membership is a Proxmox object, but this repo lets Ansible change it: Configuration creates the Cluster on the Seed, joins every other Node to it, and registers the QDevice. This is the one exception to ADR 0001.

**Why:** the `bpg/proxmox` provider cannot form or extend a Cluster. Without the exception, every new Node would need manual Cluster steps before Configuration could manage it. The goal is to take a vanilla Proxmox install to a working Cluster with the playbooks.

**Limits:**

- Ansible creates a Cluster only on the Seed, and only when the Seed is in no Cluster. It never creates a second Cluster or replaces an existing one.
- Ansible joins a Node only to the existing Cluster. The join refuses a Node that has Guests, and it refuses while a QDevice is registered.
- Ansible never removes a Node, and it changes no other Proxmox object.
- The create and join call the Proxmox API as root, because those endpoints need the root password of the Node and of the Seed. The Secrets file holds one root password, `PROXMOX_ROOT_PASSWORD`, which must be the same on every Node. Only the `cluster` and `reboot` roles use it, and only on Nodes that do not know the API token yet.

**Alternatives considered:** creating and joining by hand, which leaves steps that nothing records and nothing re-checks; calling the Proxmox API from OpenTofu with a local-exec step, which hides a shell command inside the wrong tool; and joining with `pvecm add --use_ssh` and a temporary SSH key, which stored no password but ran a command instead of a module (see [ADR 0004](0004-use-the-collection-then-custom-modules.md)).

**Consequence:** the `cluster` and `qdevice` roles are the only Ansible code that changes Proxmox objects. If the provider gains Cluster support, move this work to OpenTofu and delete this exception.

**History:** the first version of this ADR allowed only joins to an existing Cluster. It was amended to allow creation on the Seed. A later amendment replaced the temporary SSH key with the `community.proxmox.proxmox_cluster` module and a root password in the Secrets file, so that the repo uses the collection ([ADR 0004](0004-use-the-collection-then-custom-modules.md)).
