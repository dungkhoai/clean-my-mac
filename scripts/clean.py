#!/usr/bin/env python3
"""Disk cleanup for this Mac. `scan` only reads; `clean` re-verifies each item right before deleting it."""
import argparse, glob, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

H = os.path.expanduser("~")
GUESS = ("Workspace", "SourceCode", "Projects", "Developer", "Code", "code", "dev", "src", "repos", "GitHub", "Documents/GitHub")
ROOTS = []  # set by set_roots()
PLAN = os.environ.get("CLEAN_PLAN", f"{H}/Library/Caches/clean-my-mac/plan.json")
DD = f"{H}/Library/Developer/Xcode/DerivedData"
XCT = f"{H}/Library/Developer/XCTestDevices"
MIN_MB = float(os.environ.get("CLEAN_MIN_MB", 20))
XCODE = {"Build", "Index.noindex", "ModuleCache.noindex", "SourcePackages", "SDKExplicitPrecompiledModules",
         "SDKStatCaches.noindex", "CompilationCache.noindex"}
GRADLE = ("intermediates", "kotlin", "kspCaches", "generated", "tmp")
RELEASE = (".xcarchive", ".ipa", ".aab")
BUILDERS = {"cargo", "rustc", "xcodebuild", "swift-build", "swift-frontend", "dart", "flutter", "gradle"}
RUNTIMES = {"node", "bun", "deno", "java", "next-server", "Python"}
REPORT = {
    "Xcode Archives (holds dSYMs)": f"{H}/Library/Developer/Xcode/Archives",
    "iOS DeviceSupport": f"{H}/Library/Developer/Xcode/iOS DeviceSupport",
    "Gradle cache": f"{H}/.gradle/caches", "npm cache": f"{H}/.npm", "pub cache": f"{H}/.pub-cache",
    "CocoaPods cache": f"{H}/Library/Caches/CocoaPods",
    "Android system images": f"{H}/Library/Android/sdk/system-images",
    "Kiri (container + volume)": f"{H}/Library/Application Support/Kiri",
    "Docker Desktop": f"{H}/Library/Containers/com.docker.docker/Data/vms",
}

def set_roots(given=None):
    paths = given or [p for p in (f"{H}/{n}" for n in GUESS) if os.path.isdir(p)]
    real = dict.fromkeys(os.path.realpath(os.path.expanduser(p)) for p in paths)
    ROOTS[:] = [p for p in real if p != H and not any(p.startswith(q + os.sep) for q in real)]

def project_of(path):
    """Folder that owns a build/dependency directory."""
    return re.split(r"/(?:build|\.build|target|\.next|\.dart_tool|\.gradle|node_modules|\.?venv)(?:/|$)", path)[0]

def run(*c, t=60):
    try:
        return subprocess.run(c, capture_output=True, text=True, timeout=t)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(c, 1, "", str(e))

def mb(path, t=50):
    out = run("du", "-sk", path, t=t).stdout.split()
    return int(out[0]) / 1024 if out else None

def df():
    return shutil.disk_usage(H).free / 2**30

def has(d, *names):
    return any(glob.glob(os.path.join(glob.escape(d), n)) for n in names)

def has_release(d):
    for _, ds, fs in os.walk(d):
        if any(n.endswith(RELEASE) for n in ds + fs):
            return True
    return False

def candidates(parent, name):
    """Yield (group, path) for one directory; the project type comes from marker files next to it."""
    d = os.path.join(parent, name)
    if name == "node_modules" and has(parent, "package.json"): yield "deps", d
    elif name in (".venv", "venv") and has(d, "pyvenv.cfg"): yield "deps", d
    elif name == ".build" and has(parent, "Package.swift"): yield "build", d
    elif name == "target" and has(parent, "Cargo.toml"): yield "build", d
    elif name == ".next" and has(parent, "package.json"): yield "build", d
    elif name == ".dart_tool" and has(parent, "pubspec.yaml"): yield "build", d
    elif name == ".gradle" and has(parent, "settings.gradle*", "build.gradle*"): yield "build", d
    elif name == "build":
        if has(parent, "pubspec.yaml"):
            if not has_release(d): yield "build", d; return
            for sub in (d, os.path.join(d, "app"), os.path.join(d, "ios")):
                for e in sorted(os.listdir(sub)) if os.path.isdir(sub) else []:
                    p = os.path.join(sub, e)
                    if (os.path.isdir(p) and not e.startswith("release-") and e not in ("debug-info", "outputs")
                            and not (sub == d and e in ("app", "ios")) and not has_release(p)):
                        yield "build", p
        elif has(parent, "build.gradle*"):
            for e in GRADLE:
                if os.path.isdir(os.path.join(d, e)): yield "build", os.path.join(d, e)
        elif has(parent, "*.xcodeproj", "project.yml", "Package.swift"):
            for base, ds, _ in os.walk(d):
                for e in [x for x in ds if x in XCODE]: yield "build", os.path.join(base, e)
                ds[:] = [x for x in ds if x not in XCODE and not x.endswith(".xcarchive")]

NAMES = {"node_modules", ".venv", "venv", ".build", "target", ".next", ".dart_tool", ".gradle", "build"}

def project_items():
    for root in ROOTS:
        for base, ds, _ in os.walk(root):
            for n in [x for x in ds if x in NAMES]:
                if not os.path.islink(os.path.join(base, n)):
                    yield from candidates(base, n)
            ds[:] = [x for x in ds if x not in NAMES and x != ".git"]

def git_problem(d):
    p, b = os.path.split(d)
    if run("git", "-C", p, "rev-parse").returncode: return "not in a git repo, may not be reproducible"
    ls = run("git", "-C", p, "ls-files", "--", b)
    if ls.returncode: return "could not read git"
    if ls.stdout.strip(): return "contains files committed to git"
    if run("git", "-C", p, "check-ignore", "-q", "--", b).returncode: return "not covered by .gitignore"

def procs():
    """[(program name, cwd)] - matched by program name, never by command line."""
    names, cwds, pid = {}, [], None
    for l in run("ps", "-axo", "pid=,comm=").stdout.splitlines():
        a = l.split(None, 1)
        if len(a) == 2: names[a[0]] = os.path.basename(a[1].strip())
    for l in run("lsof", "-a", "-d", "cwd", "-u", str(os.getuid()), "-Fpn").stdout.splitlines():
        if l[0] == "p": pid = l[1:]
        elif l[0] == "n": cwds.append((names.get(pid, "?"), l[1:]))
    return set(names.values()), cwds

def verify_project(d, group):
    real = os.path.realpath(d)
    if real != d or not any(real.startswith(r + os.sep) for r in ROOTS): return "path is outside the project roots"
    if not os.path.isdir(d): return "no longer exists"
    g = git_problem(d)
    if g: return g
    if group != "deps" and "node_modules" not in d and has_release(d): return "contains a release build"
    owner = project_of(d)
    for name, cwd in procs()[1]:
        if (name in BUILDERS or name in RUNTIMES or name.lower().startswith("python")) and (cwd + "/").startswith(owner + "/"):
            return f"in use by {name}"

def sims():
    o = run("xcrun", "simctl", "list", "devices", "-j")
    if o.returncode: return []
    return [d for ds in json.loads(o.stdout)["devices"].values() for d in ds]

def docker_unused():
    if run("docker", "info", t=15).returncode: return []
    ids = run("docker", "ps", "-aq", "--no-trunc").stdout.split()
    used = set(run("docker", "inspect", "-f", "{{.Image}}", *ids).stdout.split()) if ids else set()
    img = sorted(set(run("docker", "image", "ls", "-q", "--no-trunc").stdout.split()) - used)
    out = run("docker", "image", "inspect", "-f", '{{.Id}}|{{.Size}}|{{join .RepoTags ","}}|{{len .RepoDigests}}', *img).stdout if img else ""
    return [l.split("|") for l in out.splitlines()]

AVD_FILES = ("userdata-qemu.img", "userdata-qemu.img.qcow2", "cache.img", "cache.img.qcow2",
             "encryptionkey.img", "encryptionkey.img.qcow2", "snapshots")

def scan():
    items = []
    if not ROOTS: print("No project folders found. Use --roots to set them.")
    def add(group, target, size, note=""):
        items.append(dict(group=group, target=target, mb=round(size), note=note))
    with ThreadPoolExecutor(6) as ex:
        found = list(project_items())
        f_sizes = [ex.submit(mb, p) for _, p in found]
        f_rep = {k: ex.submit(mb, p) for k, p in REPORT.items() if os.path.exists(p)}
        f_dd = ex.submit(mb, DD)
        f_xct, f_sim, f_doc = ex.submit(mb, XCT), ex.submit(sims), ex.submit(docker_unused)
        f_avd = {a: ex.submit(mb, a) for a in glob.glob(f"{H}/.android/avd/*.avd")}
        big = [(g, p, f.result()) for (g, p), f in zip(found, f_sizes) if f.result() is None or f.result() >= MIN_MB]
        for (g, p, s), prob in zip(big, ex.map(lambda x: git_problem(x[1]), big)):
            add("blocked" if prob else g, p, s or 0, prob or ("" if s is not None else "timed out while measuring, size unknown"))
        if (f_xct.result() or 0) >= MIN_MB: add("xctest", XCT, f_xct.result())
        if (f_dd.result() or 0) >= MIN_MB: add("derived", DD, f_dd.result())
        for d in f_sim.result():
            s = d.get("dataPathSize", 0) / 2**20
            if s >= 500:
                off = d["state"] == "Shutdown"
                add("sim" if off else "blocked", d["udid"], s, d["name"] + ("" if off else " (running)"))
        for a, f in f_avd.items():
            if (f.result() or 0) >= 1024: add("avd", a, f.result())
        for i, s, tag, dig in f_doc.result():
            add("docker-images", i, int(s) / 1e6, (tag or "<none>") + (" - local build" if dig == "0" else ""))
        for k, f in f_rep.items():
            s = f.result()
            if s is None or s >= 500: add("report", REPORT[k], s or 0, k + ("" if s is not None else " (timed out, size unknown)"))
    items.sort(key=lambda x: (x["group"], -x["mb"]))
    for n, x in enumerate(items, 1): x["id"] = n
    os.makedirs(os.path.dirname(PLAN), exist_ok=True)
    json.dump({"time": time.time(), "roots": ROOTS, "items": items}, open(PLAN, "w"), ensure_ascii=False)
    print(f"Free space: {df():.0f} GB")
    for g in dict.fromkeys(x["group"] for x in items):
        xs = [x for x in items if x["group"] == g]
        print(f"\n## {g}: {len(xs)} items, {sum(x['mb'] for x in xs)/1024:.1f} GB")
        for x in xs[:40]:
            print(f"  [{x['id']}] {x['mb']}MB  {x['target'].replace(H, '~')}" + (f"  ({x['note']})" if x["note"] else ""))
        if len(xs) > 40: print(f"  ... and {len(xs)-40} smaller items")
    size, seen = {}, {}
    for x in items:
        if x["group"] in ("build", "deps"):
            n = top(x)
            size[n] = size.get(n, 0) + x["mb"]
            seen[n] = max(seen.get(n, 0), last_active(x))
    print("\n## Ask the user which projects to KEEP (pass to --keep)")
    for n, m in sorted(size.items(), key=lambda t: -seen[t[0]]):
        days = int((time.time() - seen[n]) / 86400)
        print(f"  {n}: {m}MB, active {'in the last 24 hours' if days < 1 else f'{days} day(s) ago'}" + (" <- may be in progress" if days < 7 else ""))

def top(x):
    """Project name shown in the keep question: first folders below the root, down to the project."""
    root = next((q for q in ROOTS if x["target"].startswith(q + os.sep)), None)
    if not root: return None
    parts = os.path.relpath(project_of(x["target"]), root).split(os.sep)
    here = root
    for n, part in enumerate(parts):
        here = os.path.join(here, part)
        if os.path.exists(os.path.join(here, ".git")): return os.sep.join(parts[:n + 1])
    return os.sep.join(parts[:2])

def last_active(x):
    """Latest commit/checkout or build time, as a hint for which project is in progress."""
    git = run("git", "-C", os.path.dirname(x["target"]), "rev-parse", "--absolute-git-dir").stdout.strip()
    paths = [x["target"]] + ([os.path.join(git, "logs", "HEAD")] if git else [])
    return max((os.stat(p).st_mtime for p in paths if os.path.exists(p)), default=0)

def rm(d):
    shutil.rmtree(d) if os.path.isdir(d) else os.remove(d)

def do(x, dry):
    """Verify once, then delete. Returns the reason when skipped."""
    g, t = x["group"], x["target"]
    if g in ("blocked", "report"): return x["note"] or "report only"
    if g in ("build", "deps"):
        kind = "deps" if os.path.basename(t) in ("node_modules", ".venv", "venv") else "build"
        why = verify_project(t, kind)
        if why or dry: return why
        rm(t)
    elif g == "xctest":
        if "xcodebuild" in procs()[0]: return "xcodebuild is running tests"
        if dry: return
        r = run("xcrun", "simctl", "--set", XCT, "delete", "all", t=500)
        if r.returncode: return r.stderr.strip()
    elif g == "derived":
        if procs()[0] & {"Xcode", "xcodebuild"}: return "Xcode is open, quit it first"
        if t != DD or os.path.islink(DD): return "unexpected path"
        if dry: return
        for e in os.listdir(DD): rm(os.path.join(DD, e))
    elif g == "sim":
        if not any(d["udid"] == t and d["state"] == "Shutdown" for d in sims()): return "simulator is not shut down"
        if dry: return
        r = run("xcrun", "simctl", "erase", t, t=300)
        if r.returncode: return r.stderr.strip()
    elif g == "avd":
        if any(n.startswith("qemu-system") or n == "emulator" for n in procs()[0]): return "Android Emulator is running"
        if os.path.dirname(t) != f"{H}/.android/avd": return "unexpected path"
        if dry: return
        for f in AVD_FILES:
            if os.path.lexists(os.path.join(t, f)): rm(os.path.join(t, f))
    elif g == "docker-images":
        now = {i[0]: i[2] for i in docker_unused()}
        if t not in now: return "image is in use or already gone"
        if dry: return
        r = run("docker", "rmi", *(now[t].split(",") if now[t] else [t]))  # no -f: docker refuses images in use
        if r.returncode: return r.stderr.strip()
    else: return "unknown group"

def clean(a):
    try: plan = json.load(open(PLAN))
    except OSError: sys.exit("No scan results yet. Run scan first.")
    if time.time() - plan["time"] > 86400: sys.exit("Scan results are over 24 hours old. Run scan again.")
    if a.keep is None: sys.exit("The user has not been asked what to keep. Ask first, then rerun with --keep name1,name2 (or --keep none to keep nothing).")
    set_roots(plan["roots"])
    keep = [] if a.keep.strip().lower() == "none" else [k.strip().lower() for k in a.keep.split(",") if k.strip()]
    if not keep and a.keep.strip().lower() != "none": sys.exit("--keep is empty: pass names to keep, or none.")
    text = lambda x: (x["target"] + " " + x["note"]).lower()
    lost = [k for k in keep if not any(k in text(x) for x in plan["items"])]
    if lost: sys.exit(f"Nothing matches: {', '.join(lost)}. Check the names. Nothing was deleted.")
    ids = {int(i) for i in a.ids.split(",")} if a.ids else set()
    groups = set(a.group.split(",")) if a.group else set()
    todo = [x for x in plan["items"] if x["id"] in ids or x["group"] in groups]
    held = [x for x in todo if any(k in text(x) for k in keep)]
    todo = [x for x in todo if x not in held]
    if held: print(f"KEEPING {len(held)} items because of --keep, {sum(x['mb'] for x in held)/1024:.1f} GB")
    if not todo: sys.exit("Nothing to delete.")
    before, ok = df(), []
    def one(x):
        try: return x, do(x, a.dry_run)
        except Exception as e: return x, f"error: {e}"
    with ThreadPoolExecutor(3) as ex:
        for x, why in ex.map(one, todo):
            if why: print(f"SKIP [{x['id']}] {x['target'].replace(H, '~')}: {why}")
            else: ok.append(x)
    print(f"{'Would delete' if a.dry_run else 'Deleted'} {len(ok)}/{len(todo)} items, up to {sum(x['mb'] for x in ok)/1024:.1f} GB")
    if not a.dry_run:
        time.sleep(5)
        print(f"Free space: {before:.0f} GB -> {df():.0f} GB")

p = argparse.ArgumentParser()
s = p.add_subparsers(dest="cmd", required=True)
sc = s.add_parser("scan")
sc.add_argument("--roots", help="folders that hold your projects, comma separated")
c = s.add_parser("clean")
c.add_argument("--group"); c.add_argument("--ids"); c.add_argument("--keep", help="names to keep, comma separated, or none"); c.add_argument("--dry-run", action="store_true")
a = p.parse_args()
if a.cmd == "scan":
    set_roots(a.roots.split(",") if a.roots else None)
    scan()
else:
    clean(a)
