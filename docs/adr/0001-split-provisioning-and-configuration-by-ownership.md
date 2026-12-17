# Split Provisioning and Configuration by object ownership

OpenTofu creates and destroys Proxmox objects (Guests, networks, storage, pools, users, tokens). Ansible configures what is inside Nodes and Guests. Neither tool manages the other's objects. Ansible finds Guests through the `community.proxmox` dynamic inventory, grouped by tags that OpenTofu sets, so there is no generated inventory file to keep in sync.

**Alternatives considered:** Ansible creating Guests through the Proxmox modules, or OpenTofu generating a static inventory. Both blur ownership and leave two tools able to change the same object.

**Consequence:** a new Guest needs its tags set in OpenTofu before Ansible can target it.

**Exception:** [ADR 0003](0003-let-ansible-create-and-join-the-cluster.md) lets Ansible join Nodes to the Cluster.
