# Changes

## 0.2.1

- New page about [local AI and local agents](docs/local-ai.md), with a tested setup and results.
- An export no longer fails when you click into another app at the moment Shapr3D comes forward. The bridge waits and tries again.

The helper app is still the same, so its permissions stay valid.

## 0.2.0

- New tool `shapr3d_change_dimensions`: other values for existing history steps, and the history stays editable. Shapr3D rebuilds a copy of the design, the agent gets
  size and volume before and after and the names of steps that failed.
- `shapr3d-bridge add` puts the bridge into Claude Code, Codex or OpenCode in one step.
- Agents are told to always export the open project instead of using a file of the same name.
- New documentation, also in Czech. It names the privacy pages the way macOS 27 does.
- An export that Shapr3D ignored is repeated once. A rare false "the helper cannot be started" is gone.

The helper app is the same as in 0.1.0, so its permissions stay valid.

## 0.1.0

- First public version.
