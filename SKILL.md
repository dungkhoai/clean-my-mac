---
name: clean-my-mac
description: Free up disk space on a developer's Mac - project build folders (Swift, Rust, Flutter, Android, Next.js), node_modules, venv, Xcode DerivedData, iOS Simulators, XCTestDevices, Android Emulator, unused Docker images. Use whenever the user says "clean my mac", "free up disk space", "disk is full", "running out of storage", "delete build folders", "clear cache", "reset simulators", "clean up docker", or in Vietnamese "clean máy", "dọn máy", "máy đầy", "hết dung lượng", "xóa folder build", "xóa cache", "clean project", "dọn docker", even if they don't name this skill. Not for clean code, refactoring, or fixing one project's build error.
---

# Clean my Mac

The places that use the most space are already known and built into the script, so there is no need to search the disk again. Don't read project code: the script recognizes each language from its config files.

Talk to the user in their own language. The script's output is in English.

## Workflow

1. **Scan** (read-only):
   ```bash
   python3 -I ~/.claude/skills/clean-my-mac/scripts/clean.py scan
   ```
   The script looks in the common project folders under home. If some are missing, add `--roots ~/path,~/other`. If `~/.config/clean-my-mac/notes.md` exists, read it: it holds notes about this machine.
2. **Ask the user once, before deleting**, about two things:
   - Which groups to delete? Give the size and what is lost.
   - **Which projects to keep?** Use the project list at the end of the scan. Put the ones marked `may be in progress` first and suggest keeping them. Ask on every run and don't reuse an earlier answer, because the projects people are working on change over time.

   If the user already settled one of these in the current request, don't ask about it again.
3. **Delete** the groups or items the user chose:
   ```bash
   python3 -I ~/.claude/skills/clean-my-mac/scripts/clean.py clean --group build,xctest --keep app-a,app-b
   python3 -I ~/.claude/skills/clean-my-mac/scripts/clean.py clean --ids 3,7 --keep none
   ```
   `--keep` is required and matches part of a project or simulator name. Use `none` only when the user says there is nothing to keep. If a name matches nothing, the script stops without deleting.

   The script verifies each item again right before deleting it, so no extra check is needed. Add `--dry-run` to preview. Deleting can be slow: set the timeout to 600000.
4. **Report** free space before and after from the script's output, plus any `SKIP` items and their reasons. Don't delete a skipped item some other way; let the user decide.

## Groups

| Group | Contents | Cost of deleting it |
|---|---|---|
| `build` | `.build`, `target`, `.next`, Xcode/Flutter/Gradle output inside `build` | Slower next build. Flutter needs `flutter pub get` |
| `deps` | `node_modules`, `.venv`, `venv` | Packages must be reinstalled |
| `derived` | Xcode DerivedData. Shared by all projects, so `--keep` can't protect one project in it: say so if the user wants to keep any | Slower next build. Xcode must be quit first |
| `xctest` | Simulator clones created by parallel UI tests | Nothing significant, Xcode recreates them |
| `sim` | Simulators that are shut down | Apps and test data in them |
| `avd` | Android Emulator (`sdcard.img` is kept) | Apps and test data in it |
| `docker-images` | Images no container uses | Pull again; images marked `local build` must be rebuilt |
| `blocked` | Items that failed a safety check | Not deleted by the script |
| `report` | Large places shown for information | Not deleted by the script |

## Take care with

- **Docker volumes**: don't run `docker volume prune` or `docker system prune --volumes`. A volume with no container may still be a project's database. The script uses the current Docker context, which may be Docker Desktop, Kiri, OrbStack or another engine, so check `docker context ls` before concluding where the data lives.
- **Folders with files committed to git** are skipped. To delete one, ask the user and explain that git will show the files as deleted. For a venv, save the list of package versions first.
- **Release builds** (`.xcarchive`, `.ipa`, `.aab`), `release-*`, `debug-info`, and videos or screenshots inside Xcode build folders are kept. dSYMs are needed to read crash logs and can't be reproduced exactly.
- **Simulator sizes are double counted**, because APFS shares disk blocks between clones. Treat scanned sizes as an upper limit, don't promise them, and report the measured free space. It may keep rising for a few minutes.
- `pgrep -f` easily matches the very command that runs it. The script compares program names instead.

## Updating

Add newly found places to `scripts/clean.py`. Write details about this machine only in `~/.config/clean-my-mac/notes.md`, never in the skill.
