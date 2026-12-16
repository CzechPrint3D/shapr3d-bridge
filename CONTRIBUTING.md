# Contributing

Bug reports and tests on other setups are the most useful help, above all from Intel Macs, older macOS versions and the free Shapr3D plan.

## Develop

```sh
git config core.hooksPath tools/hooks
```

```sh
uv run python tests/test_bridge.py
```

The test talks to the server like an agent does. With `--live` it also opens, exports and photographs parts in Shapr3D; that creates projects called `bridge-test-...` in your
account. The hook keeps secrets and personal data out of commits.

| Where | What |
|---|---|
| `src/shapr3d_bridge/server.py` | MCP server, tools, command line |
| `src/shapr3d_bridge/shapr_file.py` | reads `.shapr` files |
| `src/shapr3d_bridge/modeling.py` | builds, measures and draws parts |
| `src/shapr3d_bridge/app.py` | import and export step by step |
| `helper/main.swift` | helper app with the macOS permissions |
| `src/shapr3d_bridge/helper/windows_helper.ps1` | the same steps for Windows, in PowerShell |

Change the helper only when there is no other way: after every new build all users have to allow it again. `helper/build.sh` builds it.
