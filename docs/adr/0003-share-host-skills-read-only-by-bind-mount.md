# Share the Host skills read-only by bind mount

The Skills feature bind-mounts the host's `~/.claude/skills` into the devcontainer with `readonly`. The container sees edits you make on the host immediately, and nothing in the container can change them. It shares only `skills/`: `settings.json`, `CLAUDE.md`, commands, and agents stay out, because they hold host-specific paths and permissions.

**Alternatives considered:** copying the skills in at create time (goes stale until you rebuild) and a read-write mount (anything in the container, including Claude Code, could plant instructions that later run on the host).

**Consequence:** you author and edit skills on the host, not in the container. The feature creates the host directory if it is missing, so the container still starts on a machine without Claude Code.
