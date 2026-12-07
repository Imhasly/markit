# MarkIt build log

## 2026-12-04 · Windows desktop build

The **New part** menu starts a review from an STL, an Onshape tab, a set of images, or a pasted image. **Paste image** and **Ctrl+V** add screenshots or copied image files to the current part. Each view keeps its own numbered marks and matching notes. The export includes annotated PNGs, a written change request and a ZIP.

**Snip** draws a translucent selection panel on each monitor. MarkIt reads the selected physical pixels after the panels close. This supports monitors above or to the left of the primary screen and selections that cross a display boundary.

| Verified | Result |
| --- | --- |
| Mixed-scale displays | Selection panels matched the two attached 1920 × 1080 displays at 125% and 100% scaling. A 100 × 70 test patch captured at its original size and color on each. |
| Region selection | Reverse drags, negative screen coordinates, cross-display selection and Escape cancellation passed. |
| Image paste | Clipboard PNG and bitmap formats, multiple copied image files, starting a separate named part, reopening it and exporting its images passed. |
| Markup and export | Numbered highlights and notes, color matching, undo and redo, saved drafts and the exported PNG legends and ZIP passed. |
| CAD deliveries | The editor opened incoming views when idle and preserved work in progress when another revision arrived. |
| Desktop launch | The installed MarkIt shortcut opened a responding native editor window. The C# publisher source compiled successfully. |

The automated checks use generated images. The Windows editor check runs with `python tests/desktop_check.py`. The optional browser compatibility check uses Edge and the Python `websockets` package and runs with `python tests/studio_check.py`.

## 2026-12-04 · Productivity interface and one-step handover

The editor has a new interface in the same Tk and Pillow stack. A toolbar of icon buttons shows every tool, the color choices, three stroke weights and undo. Each control has a tooltip with its shortcut. A note box opens beside a new mark on the drawing in place of a separate dialog. **Enter** saves it and **Esc** discards the new mark. Snips and pasted images are named automatically and renamed later. Views can be removed, and a MarkIt renamed. Marks and legend badges draw with smooth edges on screen and in exports.

**New MarkIt** starts an empty MarkIt. **Add content** replaces **New part** and brings a snip, a pasted image, image files, an STL or an Onshape tab into the open MarkIt as views. A MarkIt can hold no views, so removing its last view is allowed. The pen sits with the main marking tools.

**Copy content** copies the annotated views and **Change request.txt** in one step. The current view can also be copied as an image and the change request as text. The change request names the PNG file for each view.

The interface scales with the display. It was previously a fixed pixel size, which drew at 80% of its intended size on a 125% display. A review whose **review.json** cannot be read is now skipped. It previously stopped the library from loading.

| Verified | Result |
| --- | --- |
| Editor check | `tests/desktop_check.py` passed twelve groups: tools and notes, the note box, Copy content payloads, menus and dialogs, pointer events on the controls, the cases from the independent review, removed views and rescaling, CAD deliveries, an empty MarkIt with pasted and published views joining it, snip geometry on the two attached displays, the physical pixel capture on each, and a first run with an empty library. |
| Independent review | A second reviewer read the change and drove the editor through about 20,000 random steps. It found twelve defects, the most serious being a highlight that hid any mark beneath it and a cancelled note edit that could still reach the saved draft. All twelve were reproduced, fixed and given a check. |
| Add content | **New MarkIt** followed by **Add content** with an STL ran the real publisher. Its seven views joined the same MarkIt and no second MarkIt was left behind. |
| Clipboard | Text, an image as PNG and bitmap, and a file list were each written to the real clipboard and read back unchanged. |
| Display scaling | The window was captured at 100%, 125% and 150% scaling. Moved from the 125% display to the 100% one, the running editor rebuilt itself at the new scale on its next check. |
| On screen | The title bar, a tooltip, the four menus and the snip overlay with its size readout were captured from the screen and looked as intended. |
| Narrow windows | At 960 units wide the toolbar kept its tools and undo. The color and stroke choices returned at wider sizes. |
| Repaint | A repaint with smooth marks took 17 ms on a 1193 × 800 canvas, and 20 ms per step while dragging. |
| Desktop launch | `pythonw MarkIt.pyw` opened the most recent review and closed with exit code 0. |
| Browser client | `tests/studio_check.py` passed all 17 checks against the changed storage code. |
| Publisher | `Build.ps1` compiled the unchanged C# source, but Windows Smart App Control, which is on for this PC, blocked the new **Draftmark.exe** from running, as it does the earlier build in **build**. The 09:39 build still runs and turned a test STL into seven views, so the editor keeps using that build. |

One thing was not exercised and needs a manual pass: pasting a **Copy content** result into Claude or another agent. The editor check now reports a skip for the physical pixel capture while Windows is locked, because a locked PC returns the lock screen to any capture.

## 2026-12-06 · The look of the Productivity Tools

The editor takes the dark look of the launcher, the hours clock and the recorder, so the four tools read as one family. The window is blue-black with panels a shade lighter. The words are warm off-white in Bahnschrift and the small headings are spaced capitals in the dim grey. One amber marks **Copy content** and whatever is active: the chosen tool and stroke weight, the open view and the caret. The title bars of the window and its dialogs are dark, and the snip overlay is tinted to match. The values are MarkIt's own constants in **studio/kit.py**. Nothing is imported from the other tools.

The marks, their colors and badges and the exported sheets are unchanged. On the dark panels the name beside a badge is written in a lighter tint of the mark's color, so it stays readable.

| Verified | Result |
| --- | --- |
| Editor check | `tests/desktop_check.py` passed its twelve groups before and after the change. |
| Browser client | `tests/studio_check.py` passed all 17 checks before and after. The browser client keeps its own style sheet. |
| On screen | The window, the hover and selected looks, the note box, a toast, the rename question, the shortcut sheet, three menus, the snip overlay, an empty MarkIt and a picture with a dark background were captured at 125% scaling, and the window at 100% and 150%. At 960 units wide the toolbar kept its tools and undo. |

Windows still draws some parts its own way: the thin light frame and the separator of the pop-up menus, the message boxes and the file dialogs. The icons stay on Segoe Fluent Icons, because several of the code points MarkIt uses draw a different picture in Segoe MDL2 Assets. The app icon in **src** is unchanged.

## 2026-12-06 · An example on first open, and a prompt for agents

Opened with nothing in its library, MarkIt now writes an example and shows it: a bracket drawn by **studio/example.py** in three views, with four changes marked and an overall note. It is an ordinary MarkIt in **Reviews**, apart from one thing. Content added while it is open (a snip, a pasted or opened image, an STL or an Onshape tab) starts a MarkIt of its own, even once the example has been emptied, so **Copy content** never mixes a first drawing with the example's changes. The example's own marks and note do not count as work in progress either, so views delivered while it is open open by themselves. A library that already holds a MarkIt is left as it is. A folder that cannot be written to still opens, empty and with nothing left behind.

**Add content** has a new last choice, **Get an agent to add images**. It copies a prompt to paste into an agent that can run PowerShell commands on the PC. The prompt gives this copy's folder and the publisher command for image files, an STL or an Onshape tab, with every path in single quotes so that PowerShell expands nothing in it. While **Draftmark.exe** is missing it adds the build command, and says what to do if Windows will not run the new build.

A MarkIt started with **New MarkIt**, or by adding content with nothing open, is no longer taken for a delivery, so a delivery already waiting in the status bar stays there. The editor and the browser client no longer look for one example by name when choosing what to open first. The editor opens a delivery not yet seen, then the MarkIt last used, then the one most recently edited, then the newest. The browser client does the same without the most-recently-edited step. The picture in the README is now the editor with the example open.

| Verified | Result |
| --- | --- |
| Editor check | `tests/desktop_check.py` passed thirteen groups: the twelve from before and a first run where the example cannot be written. The first-run group covers the example's views, marks and change request, the prompt for a folder whose name holds both kinds of apostrophe and for one with the publisher built, and a pasted image, a snip, published views (through absorb with a prepared folder) and a delivery, each kept out of the example, also once it has been emptied. |
| Independent review | Four reviewers each read the change from one angle, and others checked their serious findings. The six that held up are fixed and covered by the editor check, as are most of the smaller ones. |
| On screen | The first-open window with the example and its hint, the Front and Top views, **Add content** with the new choice and the message after copying were captured at 125% scaling. |
| Prompt | The command in the prompt, with its placeholders filled in and one file name holding a space, was run as written against a copy of the publisher build that Smart App Control allows (see 2026-12-04). It printed the folder, returned exit code 0 and wrote a MarkIt with the given title and one view per image, named after its file. The prompt's two command lines, made for five awkward folder names, parsed to the intended paths. |

Not exercised: `tests/studio_check.py` (the browser client's change is one name removed from a list and the example kept out of its captures); the prompt's build command on a PC with Smart App Control on; an STL or Onshape import started from the example; and an agent acting on the prompt from start to finish. Left as it was: a picture that cannot be read, added from the example or with nothing open, still leaves an empty MarkIt behind.

## 2026-12-07 · Image files keep their size in the publisher

The publisher drew each image file at its physical size, worked out from the resolution tag in the file, onto a picture that takes the display's resolution. On a 125% display (120 dpi) a picture tagged 72, 96 or 100 dpi was enlarged and cropped, so a 96 dpi picture kept only its top-left 80%, and one tagged 144 dpi was shrunk with white along the right and bottom. **Library.ReadImage** in **src/Review.cs** and **FrameImage** in **src/Onshape.cs** now draw the picture at its pixel size, whatever its tag. The README now says what happens when Windows or an antivirus blocks a new **Draftmark.exe**, in place of advice to keep an older build, which only a PC that already had one could follow. The prompt copied by **Get an agent to add images** now always tells the agent what to do in that case (change no setting, and hand over the folder of pictures), not only while the program is missing.

| Verified | Result |
| --- | --- |
| The fault and the fix | In PowerShell with System.Drawing, the same calls on a 400 × 300 picture with a different color in each corner, tagged 72, 96, 100, 120 and 144 dpi, drawn onto a 400 × 300 target at 120 dpi. The old call kept all four corners only at 120 dpi: at 72, 96 and 100 the other three corners showed the middle of the picture, and at 144 they were white. The new call kept all four corners at every resolution, both at the origin and at FrameImage's margins. |
| Build | `Build.ps1` compiled the changed source with no errors. |
| Publisher | The new **Draftmark.exe** ran. `--publish` with eight pictures, PNG and JPEG tagged 72, 96, 100 and 144 dpi, returned exit code 0 and wrote eight views, each 400 × 300 with its four corner colors (the JPEG ones within one step). Whatever the display's resolution, it differs from at least three of these tags. |
| Old build | The unchanged source, built the same way for comparison, was blocked by Smart App Control (*An Application Control policy has blocked this file*), so the old publisher was not run on these pictures. The System.Drawing check above stands in for it. |
| Editor check | `tests/desktop_check.py` passed its thirteen groups with the changed prompt. Its first-run group now also checks that the prompt gives that advice both with and without the publisher built. |

Not exercised: an Onshape import through the program (FrameImage was checked only with the same calls in PowerShell); and an STL import, whose views the publisher draws itself and which this change does not touch.

## 2026-12-07 · A new icon

MarkIt has a new icon: a snip frame of three green corner brackets whose fourth corner, top right, is an amber badge carrying a dark 1, on a near-black disc. **studio/logo.py** draws it, and run as a script it writes **src/Draftmark.ico** with frames at 16, 20, 24, 30, 32, 40, 48, 64, 128 and 256 pixels, each drawn for its own size. The 20, 30 and 40 pixel frames are the sizes Windows asks for at 125% scaling, which it would otherwise reduce from a larger frame and blur. Below 64 pixels the brackets are fitted to whole pixels so that they stay sharp, with at least one whole dark pixel between arms that face each other and between an arm and the badge. A badge under 10 pixels across, as at 32 pixels and below, is too small to keep its 1 open and is plain. The window, the taskbar and **Draftmark.exe** take the icon from that file. The editor's top bar shows the mark alone, because the disc is the bar's own color and would vanish against it. The mark is drawn at the bar's size for the display's scaling, and drawn again when the window moves to a display with different scaling. The publisher's own window shows the program's icon beside its name, and the browser client shows the icon file in the same place. The picture in the README was taken again with the new icon.

| Verified | Result |
| --- | --- |
| Editor check | `tests/desktop_check.py` passed fourteen groups: the thirteen from before and a new one. It checks that the icon file holds its ten sizes exactly as **studio/logo.py** draws them, and that the top bar shows the mark drawn at the bar's size at the display's scale, after a rebuild at another scale and after the rebuild back. |
| Icon file | Running **studio/logo.py** twice wrote the same file byte for byte. In each frame from 16 to 48 pixels, the gap between arms that face each other, and between the top arm and the badge, holds a whole pixel no more than 4% green or amber. |
| Frames | Every frame was looked at at its own size and enlarged eight times, on a dark and on a light background. The 1 reads from 40 pixels up; at 32 pixels and below it closed up into a ring, so the badge there is plain. Each of 20, 30 and 40 pixels was compared with the next larger frame reduced to its size, and the frame drawn for its own size was the sharper. Windows' own icon loader, asked for each of those sizes, returns that frame. |
| Top bar | The mark was looked at as drawn for 100%, 125% and 150% scaling (24, 30 and 36 pixels): the badge is plain at 24 and carries its 1 at 30 and 36. In a capture of the editor at 125%, only the title bar's icon and the top bar's mark differ from the previous picture. |
| Publisher | `Build.ps1` compiled with the new icon. The new **Draftmark.exe** ran: given an unknown option it printed its usage line and returned exit code 1. The icon read back from it equals the 32-pixel frame. Its header, drawn off screen, shows the icon beside the name. |
| Browser client | `tests/studio_check.py` passed all 17 checks, and the page showed the icon beside the name. After the small frames were redrawn, the local service was checked again: it returns the new icon file unchanged. |

Not exercised: the taskbar, Alt+Tab and the desktop shortcut showing the new icon on screen (the windows were kept off screen); the publisher's window opened for real (its header was drawn off screen); Windows' icon cache, which can go on showing the earlier icon for a shortcut until it refreshes; and the editor's own title bar at 125%, where Tk shows the 16-pixel frame enlarged to 20 pixels rather than the 20-pixel frame (seen in the capture; left as it is).

## 2026-12-07 · The publisher builds where the editor looks

**Build.ps1** run with no options wrote **Draftmark.exe** into **build**, but the editor and the browser client run the **Draftmark.exe** in the MarkIt folder itself, so a build made that way left STL and Onshape imports unavailable. Its default is now the MarkIt folder. `-OutputPath` still writes the program anywhere else. The README says so, and its build command now goes through `powershell -ExecutionPolicy Bypass -File`, because Windows does not run a `.ps1` file directly by default. The README also opens with how to start MarkIt from a plain clone, in place of a desktop shortcut that nothing in this repository makes, and says that **Reviews**, **StudioData** and **Exports** are kept in the MarkIt folder, so deleting the folder deletes them.

| Verified | Result |
| --- | --- |
| Parser | PowerShell's parser read the changed **Build.ps1** with no errors. |
| Default build | In a copy of the repository's files, `powershell -ExecutionPolicy Bypass -File` with the full path of **Build.ps1** and no options returned exit code 0 and wrote **Draftmark.exe** in the copy's own folder, with no **build** folder. The README's command, run as written from the copy's folder, did the same. |
| Publisher | The new **Draftmark.exe** ran: given an unknown option it printed its usage line, beginning `MarkIt:`, and returned exit code 1. |
| Another place | `-OutputPath` naming a file in another folder whose name holds a space wrote **Draftmark.exe** there, and that program printed the same usage line and returned exit code 1. |

Not exercised: the editor itself, whose code is unchanged, and an STL or Onshape import through the new build.
