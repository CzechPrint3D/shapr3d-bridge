# Help

First let the bridge check itself. It changes nothing and says what to do:

```sh
shapr3d-bridge doctor
```

| What you see | What to do |
|---|---|
| The helper is on in System Settings, but still refused | macOS ties the permission to one version of the helper. Remove it from the list with **-** and add it again. |
| The helper is not in the list | Drag it in from Finder, or click **+**, press Shift+Cmd+G, enter `~/Applications` and pick *Bridge Helper for Shapr3D*. It is the Applications folder in your **home folder**, not the main one. |
| `shapr3d-bridge`: command not found | Run `uv tool update-shell` and open a new terminal. |
| The agent does not know the tools, or misses a new one after an update | Start a new session. In Claude Desktop quit the app completely first. For OpenCode run `opencode service restart`. |
| "the file was not found" after an export | Allow your agent or terminal to read Downloads, Desktop and Documents in Privacy & Security > Files and Folders. |
| "a dialog is open in Shapr3D" | Close the dialog in the app. The bridge leaves your dialogs alone. |
| "the import could not be verified" | Look into Shapr3D before you try again, the part may already be there. |
| "Shapr3D does not offer this export now" | Do not click or type for a few seconds and try again: Shapr3D needs to be in front for a moment. |
| "a sketch or tool is still in use" | Finish the line or tool in Shapr3D with Return, or cancel it with Esc. The agent touches nothing until then, so your work is safe. |
| "a tool is switched on there and waits for a selection" | Press Esc in Shapr3D. A single key can switch a tool on, for example S for Scale. Nothing in your project was changed. |
| "the Mac is locked" | Unlock it and try again. While the screen is locked, macOS gives no pictures and Shapr3D switches its menus off. |
| "another agent is working with Shapr3D" | Agents take turns in the one Shapr3D window. Wait a moment, or stop the other one. |
| "the Shapr3D window is minimized" (Windows) | Restore the window. It may be covered by others, but not minimized. |
| An STL has the wrong size elsewhere | The bridge saves STL in mm. An STL you export in Shapr3D yourself is in the unit of the project, and the file does not say so. |
| A format cannot be exported | Some formats depend on your Shapr3D plan. SVG needs a visible sketch, PDF a drawing. |

Still stuck? [Open an issue](https://github.com/CzechPrint3D/shapr3d-bridge/issues/new/choose) with the output of `shapr3d-bridge doctor`. Issues are public, so leave out private
names and designs.
