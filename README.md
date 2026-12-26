# 🧹 clean-my-mac

**Your Mac is full. It's probably your build folders.**

A [Claude Code](https://claude.com/claude-code) skill that finds and clears the disk space developers lose to build output, dependencies, simulators and unused Docker images. It asks which projects you're still working on before it deletes anything.

<p align="center">
  <img src="assets/before-after.svg" alt="Bar chart of a 995 GB disk: about 122 GB free before, 425 GB free after" width="640">
</p>

<p align="center">
  <img src="assets/storage-after.png" alt="macOS Storage settings showing 424.96 GB available of 994.66 GB" width="640">
</p>

<p align="center">
  <img src="assets/storage-breakdown.png" alt="macOS storage breakdown: 574.2 GB of 994.66 GB used, 420.46 GB free" width="640">
</p>

<p align="center"><em>From about 122 GB free to 425 GB on a 1 TB Mac.</em></p>

> The chart uses free space measured before and after; the screenshots were taken afterwards, a couple of minutes apart, so their numbers differ slightly. They are all from the hands-on cleanup session that this skill was built from. That session also removed things the script won't touch, such as an old 88 GB Docker Desktop disk. Your result depends on what's on your Mac.

## Install

```bash
git clone https://github.com/dungkhoai/clean-my-mac.git ~/.claude/skills/clean-my-mac
```

Then tell Claude Code "clean my mac", or type `/clean-my-mac`.

## How it works

1. **Scan.** Looks in the known places and lists what it finds by group. This step is read-only.
2. **Ask.** Claude asks what to delete and **which projects to keep**. Projects active in the last 7 days are flagged for you.
3. **Verify and delete.** Each item is checked again right before it is removed.
4. **Report.** Shows free space before and after, plus anything skipped and why.

## What it cleans

| Group | What's in it | Cost of deleting it |
|---|---|---|
| `build` | Swift `.build`, Rust `target`, Next.js `.next`, Xcode, Flutter and Gradle build output | Slower next build |
| `deps` | `node_modules`, `.venv`, `venv` | Reinstall packages |
| `derived` | Xcode DerivedData, shared by all projects | Slower next build; quit Xcode first |
| `xctest` | Simulator clones left behind by parallel UI tests | Xcode recreates them |
| `sim` | iOS Simulators that are shut down | Apps and test data in them |
| `avd` | Android Emulator data | Apps and test data in it |
| `docker-images` | Images no container uses | Pull or rebuild them |

## What it leaves alone

- Folders with files committed to git, or not covered by `.gitignore`
- Release builds: `.xcarchive`, `.ipa`, `.aab`
- Projects and simulators that are in use
- Docker volumes, because they may hold your databases

## Use it without Claude

```bash
cd ~/.claude/skills/clean-my-mac
python3 scripts/clean.py scan                                        # read-only
python3 scripts/clean.py clean --group build --keep my-app --dry-run # preview
python3 scripts/clean.py clean --group build --keep my-app           # delete
```

- `--keep` is required. Pass project names separated by commas, or `none`. If a name matches nothing, the script stops without deleting.
- `--ids 3,7` deletes single items from the last scan.
- `scan --roots ~/path,~/other` scans project folders in other places. By default it looks in common ones such as `~/Projects`, `~/Developer` and `~/Workspace`.

**Deleted files can't be recovered**, so start with `--dry-run`.

## Requirements

macOS and Python 3.9 or later. Xcode, the Android SDK and Docker are optional. The script's output is currently in Vietnamese.
