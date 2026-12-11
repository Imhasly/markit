# MarkIt

MarkIt turns a snip of your CAD window into a numbered change request that pastes straight into Claude or any other agent. Snip Fusion, Onshape or any other CAD package, mark what should change, then choose **Copy content**.

![MarkIt with its example open: a sample bracket with changes marked on it](preview.png)

The editor runs locally on the installed Windows Python 3.12 with Tk and Pillow. It reads your images and drafts directly from disk and opens no network connection. The **Draftmark.exe** publisher captures Onshape and STL views (see **Build from source**).

MarkIt keeps what it saves in `Documents\Productivity Tools\MarkIt`, not in the folder the program is in: the MarkIts and their views in **Reviews**, editable notes in **StudioData** and exported packets in **Exports**. Deleting the program's folder leaves them where they are. Until 7 December 2026 those three folders were inside the program's folder. MarkIt moves what is still there into Documents the next time it opens. If it cannot move something, because the program is on a different drive from Documents or another program has one of the files open, it says so as it opens. Then move what is in the three folders across yourself.

The first time it opens, MarkIt shows an example: a drawn bracket in three views with four changes marked on it. Pictures you add while the example is open start a MarkIt of their own, so they never mix with the example's changes.

## Install

**The quick way.** Paste this one line into PowerShell:

```powershell
irm https://raw.githubusercontent.com/Imhasly/markit/main/install.ps1 | iex
```

It installs Git and Python 3.12 if they are missing, puts MarkIt in `Productivity Tools Suite\MarkIt` in your user folder, installs Pillow, which MarkIt draws with, builds the **Draftmark.exe** publisher and puts a **MarkIt** icon on the desktop. [`install.ps1`](install.ps1) is short; read it first if you like to know what a pasted command does.

**With an AI agent** (Claude Code or similar). Point it at this repository and ask it to set MarkIt up. [`AGENTS.md`](AGENTS.md) gives it the steps, the checks and what to ask you first. It needs to be an agent that can run commands on your PC; a chat window alone cannot install anything.

**By hand.** Install Python 3.12 for Windows from python.org (it includes Tk and the `py` launcher) and Git, then fetch MarkIt and run its installer from that copy, which installs Pillow, builds the publisher and makes the icon:

```powershell
git clone https://github.com/Imhasly/markit.git "$HOME\Productivity Tools Suite\MarkIt"
powershell -ExecutionPolicy Bypass -File "$HOME\Productivity Tools Suite\MarkIt\install.ps1"
```

MarkIt runs on its own. It is also one of the Productivity Tools suite, where a row in **Productivity Tools** starts it too: to install the whole suite, see https://github.com/Imhasly/productivity-tools.

## Mark up a design

1. **Start a MarkIt and add content.** **New MarkIt** opens an empty one. **Add content** brings views into it from a snip of the screen, the clipboard, image files, an STL model or a full Onshape Part Studio or Assembly tab link. **Snip** and **Ctrl+V** do the two commonest of these directly: drag a rectangle on any monitor, or paste a screenshot or copied image files. Each one becomes a view in the open MarkIt. An STL or an Onshape tab adds isometric, front, right, top, rear, left and bottom views. For a native Fusion or STEP design, snip the views you need or add an STL of the revision. **Get an agent to add images**, the last choice under **Add content**, copies a prompt to paste into an agent that can run commands on this PC, such as Claude Code. It tells the agent how to send pictures of the design to this copy of MarkIt.
2. **Mark it.** Pick a tool on the toolbar. **Pin** a feature, drag a **Highlight**, **Box** or **Ellipse** over an area, drag an **Arrow** towards a feature, place **Text** on the drawing or sketch with the **Pen**. A note box opens beside each new mark other than a pen stroke. Type what should change and press **Enter**. **Shift+Enter** starts a new line and **Esc** discards the new mark. Each mark has a numbered color badge. The same badge appears beside its note under **Changes** and in the exported legend. Nearby badges move apart and use leader lines when needed.
3. **Adjust.** Click a badge or its note to select a mark. Hovering gives a quick preview. With **Select** you can move a mark or drag the handles on an arrow, box, highlight or ellipse. Double-click a mark or its note, or press **Enter**, to edit the note. The color dots and the three stroke weights apply to the selected mark, or to new marks when nothing is selected. The first dot gives each new change its own color.
4. **Manage views.** Click a view on the left to switch to it. Double-click it or press **F2** to rename it, and right-click it to remove it from the MarkIt. The **+** beside **Views** opens the same choices as **Add content**. The title menu at the top left switches between MarkIts and renames the open one.
5. **Hand over.** **Copy content** copies an annotated PNG of every view and **Change request.txt** as files. Paste them into your agent with **Ctrl+V**. The arrow beside the button copies only the current view as an image or the change request as text, and opens the **Exports** folder. **Complete review.zip** there contains the same files for a single-file handoff. The text includes the source, view names, image file names, mark IDs, locations and change instructions.

MarkIts save as you work. Scroll to zoom around the pointer and middle-drag to pan. The controls at the lower right zoom, fit the view or show it at 100%. Export always uses the entire captured view. MarkIt sizes its interface for the display scaling of the monitor it is on.

## Deliver CAD to the open app

The publisher runs separately from the editor. It renders and commits all views together as a MarkIt of their own. An open MarkIt window detects it within a few seconds. If you have annotations or are writing instructions, choose **Open the new CAD views** at the lower left when ready. Deliveries made while the app is closed appear on the next launch.

Run these PowerShell examples from the app folder. Quotes preserve spaces in paths.

```powershell
& '.\Draftmark.exe' --publish --title 'Bracket revision A' '.\bracket.stl' | Out-String

& '.\Draftmark.exe' --publish --title 'Assembly revision B' $onshapeTabUrl | Out-String

& '.\Draftmark.exe' --publish --title 'Fixture revision B' --source $cadFile $frontPng $topPng $detailPng | Out-String
if ($LASTEXITCODE -ne 0) { throw 'MarkIt delivery failed.' }
```

A successful publish prints the review directory. Onshape captures use the **Windows user** environment variables `ONSHAPE_ACCESS_KEY` and `ONSHAPE_SECRET_KEY` for read-only requests to `https://cad.onshape.com`. Each set of views references one Onshape microversion. Local imports and exports work offline.

A Claude Code session that can run programs in this folder and write to `Documents\Productivity Tools\MarkIt` can run the publisher itself to put new CAD views in front of you. It can also read the latest packet in **Exports** there after you choose **Copy content**. **Get an agent to add images** under **Add content** copies the instructions for the first of these as a prompt, with this folder's own paths in it.

## Shortcuts

| Action | Shortcut |
| --- | --- |
| Select, pin, arrow, pen | V, N, A, P |
| Highlight an area and attach a note | G |
| Box, ellipse, text, pan | R, O, T, H |
| Edit the selected note | Enter |
| Save a note, or add a line to it | Enter, Shift+Enter |
| Undo or redo a markup change | Ctrl+Z or Ctrl+Y |
| Delete selected mark | Delete |
| Cancel a note, a gesture or a screen snip | Esc |
| Fit the view, or show it at 100% | F, Ctrl+1 |
| New MarkIt | Ctrl+N |
| Previous or next view | Page Up, Page Down |
| Rename the view | F2 |
| Paste a clipboard image | Ctrl+V |
| Snip while MarkIt is active | Ctrl+Shift+S |
| Copy every view and the change request | Ctrl+E |
| Copy this view as an image | Ctrl+C |
| Copy the change request as text | Ctrl+Shift+C |
| Show all shortcuts | F1 |

## Build from source

**MarkIt.pyw** opens the desktop editor in **studio/desktop.py**. **studio/kit.py** holds its theme, display scaling, icons and controls. **studio/drawing.py** renders its on-screen annotations and exported images. **studio/logo.py** draws the MarkIt icon, which is original to this project: run as a script, it writes **src/Draftmark.ico** with each size drawn for itself. **Build.ps1** separately compiles the C# capture and publishing source into **Draftmark.exe** in this folder, where the editor looks for it, using the Windows .NET Framework compiler. `-OutputPath` writes it somewhere else instead; the editor uses only the one in this folder. Build it again after updating MarkIt, with MarkIt closed: the editor and the publisher each work out where MarkIts are saved, so they must come from the same version.

**install.ps1** is the one pasted line under **Install**: it gets Git, Python and this folder if they are missing, installs Pillow, runs **Build.ps1** and makes the desktop icon. Run from this folder, it fetches nothing and sets this copy up, and it builds the publisher again when a source file is newer than it. **AGENTS.md** is the same install written as steps for an AI agent.

To do those steps yourself on a fresh Windows checkout, use Python 3.12 with Tk and run the following from the repository folder. Windows does not run a `.ps1` file directly by default, so the build goes through `powershell -ExecutionPolicy Bypass -File`, which changes no setting.

```powershell
py -3.12 -m pip install Pillow
powershell -ExecutionPolicy Bypass -File ".\Build.ps1"
pyw -3.12 .\MarkIt.pyw
```

The publisher is needed for STL and Onshape imports, and for an agent to send pictures to MarkIt itself. Each build makes a new, unsigned **Draftmark.exe**, and Windows Smart App Control, a Defender attack-surface-reduction rule (common on work PCs) or another antivirus can block or remove it. Smart App Control says *An Application Control policy has blocked this file*. In that case STL and Onshape views are unavailable and an agent cannot send pictures to MarkIt itself, while snips, pasted images and image files still work. Do not change security settings to get round it. Rebuilding makes another new file, which can be blocked the same way.

Run `py -3.12 tests/desktop_check.py` to exercise the editor with generated test images. Set `MARKIT_SCALE` to a factor such as `1.5` to try the interface at another display scaling. Set `MARKIT_FILES` to the full path of a folder to have the editor and the publisher save there instead of in Documents. While it is set, MarkIt moves nothing out of its own folder, so a trial does not take your own MarkIts with it. MarkIts that an earlier version saved there stay there, and do not show, until MarkIt has been opened once without it.
