# AGENTS.md

Infrastructure as code for one Proxmox homelab. Read `CONTEXT.md` for the vocabulary and `docs/adr/` for the decisions behind the layout.

## Layout

- `.devcontainer/` – Podman-friendly devcontainer. It has no Dockerfile. `mise` installs every tool except the Python ones: `uv` installs Ansible, ansible-lint and yamllint from `pyproject.toml` and `uv.lock` (`mise run setup`).
- `.devcontainer/local-features/claude-skills/` – the Skills feature. It prepares `~/.claude`; `devcontainer.json` mounts the Host skills read-only (ADR 0003). Test it with `mise run test-feature`.
- `mise.toml` – pinned tool versions and all tasks.
- `pyproject.toml`, `uv.lock` – pinned Python tools (Ansible, ansible-lint, yamllint). `uv sync --locked` builds `.venv`, which `mise.toml` puts on `PATH`.
- `tofu/` – Provisioning (OpenTofu, `bpg/proxmox`).
- `ansible/` – Configuration (Ansible, dynamic Proxmox inventory).
- `secrets/` – the Secrets file, encrypted with SOPS and age.
- `scripts/` – helpers that tasks call.
- `docs/` – ADRs and the one-time bootstrap steps.
- `.claude/skills/` – Project skills. For any Ansible work, start at `ansible-good-practices`. For any prose (docs, ADRs, comments, commit messages), use `google-style`.

## Tasks

Run `mise tasks` for the full list. The main ones: `unlock`, `lock`, `init`, `plan`, `apply`, `check`, `configure`, `lint`.

## Rules for agents

- Run only `mise run lint`, `plan`, and `check` (Ansible `--check --diff`) without being asked.
- Never run `apply`, `configure`, `tofu destroy`, or a real `ansible-playbook` run unless the user asks for it in that turn.
- Never read, decrypt to disk, or print the Secrets file or the age key. Use `sops exec-env` through the tasks.
- Use the terms in `CONTEXT.md`. Keep Provisioning (OpenTofu) and Configuration (Ansible) separate: neither tool manages the other's objects.
- Pin every version. Never write `latest` in `mise.toml` or provider constraints.
