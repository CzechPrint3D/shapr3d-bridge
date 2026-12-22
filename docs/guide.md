# Guide

How to get good results, with things to copy.

## How it works

```mermaid
flowchart LR
  A[Your AI agent] <-->|MCP| B[shapr3d-bridge]
  B <-->|"reads, changes dimensions"| C[".shapr file"]
  B <-->|"builds and measures (build123d)"| D[STEP file]
  D <-->|"open and export, through the helper app"| E[Shapr3D]
```

Shapr3D has no programming interface. So the bridge reads its files, changes dimensions in copies of them, models with its own CAD kernel and
exchanges STEP files with the app.

## Read a design

> Read the project I have open in Shapr3D and list all holes and fillets with their sizes.

> In ~/Downloads/bracket.shapr, what are the dimensions of the sketch "Base"?

The agent sees the history steps and sketches with exact dimensions. It does not see which face a step belongs to, so for "which hole is that" ask it to export and measure.

## Change a dimension and keep the history

> Make the extrusion "Base" 60 mm long and Fillet 01 12 mm.

> The wall is too thick. Set the shell to 2 mm and tell me how much volume that saves.

![Two dimensions change and the part is rebuilt](images/dimension.png)

The agent writes the new values into a copy of your design and opens it as a new project. Shapr3D then rebuilds everything from the changed step on, and all steps stay
editable. You get the size and volume before and after, and the names of steps that did not work out.

This works for every length and angle of a step: extrusions, fillets, chamfers, shells, offsets. If a value is calculated from a variable, the agent sees the formula and changes
the variable. It does not work yet for dimensions inside sketches, and for adding or removing steps.

Two things can happen, just as when you change a value by hand. The agent tells you about both:

- **A red triangle in the History panel.** A step failed, or a sketch lost the face it was drawn on. Try another value, or place the sketch again.
- **Another number of bodies.** Shapr3D does not always rebuild a *Split Body* step the same way. Compare the parts before you go on.

## Add or remove geometry

> Export the open project. Add four 4.5 mm through holes to the base plate, centres 8 mm from the edges, and open the result as a new project.

![Before and after: a plate gets four holes](images/change.png)

Your project stays as it is, the result opens as a new one. If you want the part in the open project, say so: *"add it to the current project"*. You can always undo it in Shapr3D.

## Make a new part

> Design a wall bracket for a 40 mm pipe: 4 mm walls, two countersunk holes for 4 mm screws, printable without supports. Show me the preview before you open it.

The more of these you give, the better the first version:

- the dimensions that matter, and what may be chosen freely,
- what it is for and how it is made (print, mill, cut),
- which hardware it has to fit.

The agent gets a picture like this of every part it makes, so it can check itself:

<img src="images/preview.png" alt="A part from four sides" width="480">

## Good habits

- **Look at the preview** and the measured numbers before you use a part. The agent gets both for everything it makes.
- **Say "centre" or "edge"** when you give a distance for a hole.
- **Name your bodies** in Shapr3D. The names survive the export, and "the lid" is clearer than "body 7".
- **Finish your sketch or tool first.** While one is unfinished, the agent does not export or open anything, so it cannot spoil your work. It tells you what it waits for.
- **Keep the Mac unlocked** while the agent works with Shapr3D. Reading files and modelling also work when it is locked.
- **A short break from typing helps.** For an export on the Mac Shapr3D comes forward for about a second and would catch your keys. The bridge waits up to 30 seconds for a
  pause in your typing, then it says so and changes nothing.

## On Windows

The same tools work, with these differences:

- **A new project from a file is made on the dashboard.** If a project is open, the bridge closes it first (Shapr3D saves it by itself, and
  nothing is chosen for you if it asks something). With an unfinished line or tool it closes nothing and asks you to finish it.
- **Import and export go through the Windows file dialog**, which the bridge fills in by itself. Shapr3D stays in the background.
- **Do not minimize Shapr3D** while the agent works with it: Windows pauses minimized Store apps. Covered, narrow (the menus fold away) or
  partly off the screen is fine.
- **Keep the History panel open** when you change dimensions. On Windows the red triangles are shown only there; with the panel closed, or
  with a window too small on the screen to tell, the agent says that it could not check them. The same in a long history, where not all
  changed steps fit into the panel.
- **Large projects take time.** Changing a dimension in an open project with 187 steps and 50 bodies took about two minutes (126 seconds), most of
  it for measuring the bodies before and after. If your agent gives up earlier, allow its tools more time.

## What it cannot do

- Create new history steps or change sketches. New geometry comes in as a solid without history.
- Delete, rename, share or publish anything.
- Tell from a `.shapr` file how many bodies there are. A STEP export does.
- Export JT, that needs the Enterprise plan.

## Tested with

Shapr3D 26.231 (Pro plan) on an Apple silicon Mac with macOS 27, in English, German and Japanese, with projects of up to 300 bodies and 188 history steps. Opened: STEP, STL, 3MF, IGES, Parasolid,
DXF and `.shapr`. Also in full screen, in dark mode, with projects in inches, and with variables, suppressed steps, mirrors and patterns. Reading and modelling are also tested on
Intel Macs with macOS 15 and 26 and on Linux.

On Windows: Shapr3D 26.231 from the Microsoft Store on Windows 11, in English, at 150 % display scale, with the window maximized, narrow,
wide and low, and partly off the screen, with a project in inches and one with 187 history steps. Other languages and display scales are not tested in the app yet.

Not tested anywhere: the free Shapr3D plan, working offline, Windows 10.

Something missing? [Tell us](https://github.com/CzechPrint3D/shapr3d-bridge/issues), above all if you have an Intel Mac or the free plan.
