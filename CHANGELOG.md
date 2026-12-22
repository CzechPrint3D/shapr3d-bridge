# Changelog

## 0.4.0 (2026-12-22)

New:

- **Your agent tells you about new versions.** Once a day the bridge asks GitHub for the number of the newest version. Your agent says what is new and installs it if you agree
  (`shapr3d_update`). The question contains nothing about you or your designs, and `shapr3d-bridge update off` stops it.
- `shapr3d_status` shows the version of the bridge.

Fixed:

- Keys you typed while Shapr3D came forward for an export could start a tool there. The bridge now waits for a pause in your typing.
  If a key gets there anyway, your agent says so.
- When a tool was only switched on in Shapr3D, opening a file waited 90 seconds and failed without a reason. Now it is refused in 3 seconds and you are asked to press Esc.
- When an agent was closed in the middle of an export, the save panel stayed open in Shapr3D and blocked every other export. The next one now closes it.
- An empty or damaged STEP file is an error, not a "valid" part without bodies.
- Bodies without a name have a readable one ("Body 02") instead of a code.
- A second project of the same name is reported as Shapr3D shows it, for example "lid.shapr (1)".
- If several history steps have the same name, the message lists their ids and values. Mistakes in the request are found before the slow measuring.
- Clearer messages for a wrong kind of argument, a folder without write access and scripts that end themselves.
- Damaged requests no longer end the server. Temporary folders of an interrupted bridge are removed after a day.

The macOS helper app is the same, so its permissions stay valid.

## 0.3.1 (2026-12-16)

- When the Mac is locked, the agent says so at once instead of waiting 25 seconds and naming a wrong reason.

The macOS helper app is the same, so its permissions stay valid.

## 0.3.0 (2026-12-16)

**Windows.** The agent can control Shapr3D on Windows 11 too: open, export, screenshot, menus and changed dimensions. No permissions and no administrator rights are needed.
See [On Windows](docs/guide.md#on-windows).

New:

- `shapr3d-bridge doctor` checks everything and says what to do, `shapr3d-bridge update` installs the newest version.
- Variables and calculated values are shown, and a variable can get another value.
- Several agents can use the bridge at the same time, they take turns in the Shapr3D window.
- The agent gets a list of the projects it made, so it can tell you which ones are no longer needed.
- A note when Shapr3D or its file format is newer than the tested one.
- A clear message on Windows computers that forbid PowerShell scripts.

Fixed:

- STL and 3MF from projects in inches, centimetres or other units had the wrong size (an inch project came out 25.4 times too small). STL is now always saved in mm.
- Sketches that lost their plane were not reported in windows wider than about 2000 points. Now they are, and if the picture cannot tell, the agent says so.
- Names with a dot were cut off in the changed copy ("part 1.2" became "part 1"), very long names failed.
- An unfinished tool in Shapr3D, such as an extrusion with a new length that is not confirmed yet, was confirmed or thrown away when the agent opened a file. Now the agent
  touches nothing and asks you to finish it. The same with an unfinished sketch line, where it waited up to 90 seconds for nothing.
- Values of more than 100 m or 360° are refused. The agent is told when the sign changed, or when the step is suppressed.

The macOS helper app is the same as before, so its permissions stay valid.

## 0.2.1 (2026-12-16)

- New page about [local AI and local agents](docs/local-ai.md), with a tested setup and results.
- An export no longer fails when you click into another app at the moment Shapr3D comes forward. The bridge waits and tries again.

The helper app is still the same, so its permissions stay valid.

## 0.2.0 (2026-12-16)

- New tool `shapr3d_change_dimensions`: other values for existing history steps, and the history stays editable. Shapr3D rebuilds a copy of the design, the agent gets
  size and volume before and after and the names of steps that failed.
- `shapr3d-bridge add` puts the bridge into Claude Code, Codex or OpenCode in one step.
- Agents are told to always export the open project instead of using a file of the same name.
- New documentation, also in Czech. It names the privacy pages the way macOS 27 does.
- An export that Shapr3D ignored is repeated once. A rare false "the helper cannot be started" is gone.

The helper app is the same as in 0.1.0, so its permissions stay valid.

## 0.1.0 (2026-12-16)

- First public version.
