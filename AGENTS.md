# Setting up MarkIt: instructions for an AI agent

You are helping someone install MarkIt on their own Windows 11 PC. MarkIt turns a snip of a
CAD window into a numbered change request that pastes into an agent. Work through the
sections in order, in PowerShell. Each step says what you should see. If a step fails twice,
stop and tell the person what happened; do not improvise around it.

MarkIt runs on its own. It is also one of the Productivity Tools suite. If the person wants
the whole suite, go by https://github.com/Imhasly/productivity-tools (its `AGENTS.md`)
instead of this file.

## 1. Ask the person first

Get a clear yes to each of these before you run anything:

1. **Where it goes.** The default is `Productivity Tools Suite\MarkIt` in their user folder;
   the rest of the suite goes beside it there if they ever add it. Below, `<suite>` is the
   folder that holds the `MarkIt` folder. It must be a folder they can write to without
   administrator rights (not `Program Files`). Keep the folder name `MarkIt`.
2. **What will be installed.** Say it plainly:
   - Git and Python 3.12, if missing (installed with winget; Windows may show a prompt that
     only they can approve).
   - Pillow, a Python package MarkIt draws with.
   - MarkIt's CAD capture program, `Draftmark.exe` (the README calls it the publisher), built
     on their PC from the source in this repository with the compiler that is part of Windows.
   - A **MarkIt** icon on their desktop.

   All of it is small: MarkIt is under 1 MB and uses no AI models.

## 2a. Install with one command

    irm https://raw.githubusercontent.com/Imhasly/markit/main/install.ps1 | iex

To use a different folder, set it first: `$env:PRODUCTIVITY_TOOLS = "D:\Tools"`. MarkIt then
goes in `D:\Tools\MarkIt`.

You should see `fetching MarkIt`, `building MarkIt's CAD capture program`, then
`icon     MarkIt, in` the desktop's folder, and finally (followed by MarkIt's folder):

    MarkIt is installed.  Open it with the MarkIt icon on the desktop.

If it stops before that, or ends with `Still to do:`, go to section 4.

## 2b. Or install step by step

1. Check what is there:

       git --version
       py -3.12 --version

   Install whichever is missing:

       winget install --id Git.Git -e --source winget --accept-source-agreements --accept-package-agreements
       winget install --id Python.Python.3.12 -e --source winget --accept-source-agreements --accept-package-agreements

   A program installed now is not found by a shell that was already open. A person would
   open a new PowerShell window; you load the new PATH into your shell instead (in front of
   each of the next commands, joined with `;`, if your shell does not keep it from one
   command to the next). `install.ps1` does this for itself.

       $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

2. Fetch MarkIt (replace `<suite>`):

       New-Item -ItemType Directory -Force "<suite>"
       git clone https://github.com/Imhasly/markit.git "<suite>\MarkIt"

3. Run its installer from that copy. Run from a copy of MarkIt, it fetches nothing and sets
   that copy up where it is: Pillow, the capture program and the icon.

       powershell -ExecutionPolicy Bypass -File "<suite>\MarkIt\install.ps1"

   It should end with `MarkIt is installed.`, as in section 2a.

## 3. Check that it worked

1. `Draftmark.exe` is in `<suite>\MarkIt`, and there is a **MarkIt** icon on the desktop.
2. Ask the person to double-click the icon. A window titled `MarkIt` opens. The first time,
   it shows an example: a drawn bracket with four changes marked on it. To start it yourself
   instead: `pyw -3.12 "<suite>\MarkIt\MarkIt.pyw"`.

## 4. If it stopped, or something is still to do

- **It stops with `Git is still not found` or `Python 3.12 is still not found`.** Windows
  asked the person to approve the install and it was turned down, or the install has not
  finished. Run the installer again; it reads the PATH afresh each time. Python is looked for
  with the `py` launcher and in the folder a per-user install goes to.
- **It stops with `is missing and winget is not available to install it`.** winget is
  Windows' own installer (App Installer, from the Microsoft Store). Without it, ask the
  person to install the program it names themselves, Git from git-scm.com or Python 3.12
  from python.org, then run the installer again.
- **It stops with `MarkIt could not be fetched`.** Check the network and that `git` works,
  then run it again.
- **It stops with `is there already, but it is not a copy of MarkIt`.** A folder of that name
  is in the way. Ask the person before you move anything.
- **It ends with `Still to do:` and names Pillow.** Run the command it gives, then the
  installer again.
- **It ends with `Still to do:` and names the capture program, or `Draftmark.exe` is blocked
  or has gone**, for example with "An Application Control policy has blocked this file".
  Smart App Control, a Defender attack-surface-reduction rule (common on work PCs) or another
  antivirus can block or remove the freshly built, unsigned program. MarkIt still works from
  snips, the clipboard and image files; STL and Onshape views and **Get an agent to add
  images** need it. Tell the person, and do not change any security setting. Do not build it
  again and again either: the installer builds it on every run while it is missing, so once
  this has happened, leave the installer alone.

## 5. Things to tell the person, and things not to do

- **Where their files go:** what MarkIt saves is in `Documents\Productivity Tools\MarkIt`,
  not in MarkIt's own folder: the MarkIts in `Reviews`, editable notes in `StudioData` and
  the packets it exports in `Exports`.
- **Sending pictures to MarkIt yourself:** under **Add content**, **Get an agent to add
  images** copies a prompt for an agent that can run commands on the PC, such as you. It says
  how to send views of a design to their copy of MarkIt.
- **That data is theirs and stays on the PC.** Never commit, upload or paste it anywhere.
- **Nothing here needs administrator rights**, apart from what winget itself asks for. Do not
  run the scripts as administrator.
- **To update later:** ask the person to close MarkIt, then `git pull` in `<suite>\MarkIt`
  and run its `install.ps1` again (step 3 of section 2b). It builds the capture program
  again when its source has changed: that program and the editor must come from the same
  version of MarkIt to save in the same place.
- **To add the rest of the suite later:** go by the suite's `AGENTS.md`. Its installer uses
  the same suite folder and skips the tools that are already there.
- **To remove it:** delete `<suite>\MarkIt` and the **MarkIt** icon. Leave
  `Documents\Productivity Tools\MarkIt` alone unless the person asks: it holds their MarkIts.

MarkIt's `README.md` says how to use it.
