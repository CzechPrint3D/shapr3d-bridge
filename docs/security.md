# Security and privacy

**The bridge sends nothing about you or your designs.** It has no telemetry. It opens one kind of network connection: at most once a day (after a failure again in an
hour), and when you run `shapr3d-bridge update` or `shapr3d-bridge doctor`, it asks GitHub for the number of the newest version and what is new in it. The question contains nothing
about you, your computer or your designs; like every web server, GitHub sees the internet address it comes from. `shapr3d-bridge update off` stops the daily question,
`shapr3d-bridge update on` allows it again. Where the bridge cannot write down that it asked, for example in a sandbox, it does not ask by itself.
A new version is installed only after you agree.

What your agent reads through it (designs, screenshots, names) goes to the AI model you
use. With a [local AI](local-ai.md) it stays on your own hardware.

**Your agent can run code.** `shapr3d_create_part` runs Python written by the agent, with your rights and without a sandbox. Treat it like a terminal: keep your agent asking before
it runs, above all when it works with files from strangers. Texts in a design can try to talk an agent into something.

**Only the helper app has the macOS permissions**, not your agent. It talks to Shapr3D only, has a fixed list of actions (top of [`main.swift`](../helper/main.swift)) and cannot
delete, share, publish or rename. It is signed with the hardened runtime, so other programs cannot load code into it and borrow its permissions.

**On Windows** no permission is needed, because UI Automation is open to every program you run. The helper is a [PowerShell script](../src/shapr3d_bridge/helper/windows_helper.ps1)
you can read. It touches only the Shapr3D window and the file dialog Shapr3D opened, has the same fixed list of actions, and runs without administrator rights. `-ExecutionPolicy
Bypass` applies to this one script run and changes no setting.

**What remains:**

- On a Mac any program that already runs under your account can start the helper, and so see the Shapr3D window or export the open project. If that is too much for you, leave Screen
  Recording off, or run `shapr3d-bridge uninstall` when you do not need it.
- On a Mac an export passes through the folder Shapr3D used last. For a moment a copy can be in Downloads, iCloud Drive or a shared folder before the bridge moves it. This also applies to
  reading the open project. If something fails, the error names the file that stayed.

**You do not have to trust the binary.** The Mac helper comes prebuilt, because macOS asks for the permissions again after every new build. `helper/build.sh` builds it from source and
prints its SHA-256; with the same Swift compiler (6.4.4 for this version) the result is identical to the file in the repository.

Found a problem? Please [report it privately](../SECURITY.md).
