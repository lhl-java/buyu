"""Restore missing skill directories only. Never run installers from source repos."""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "config/gamedev_skills.json").read_text("utf8"))
WORKSPACE = "luyuan-cpp__xuanming-ai-workspace"
LOCAL = ("xuanming-2d-clarity-and-prop-fidelity", "xuanming-production-quality-gates",
         "xuanming-ui-1to1-fidelity")


def restore_source(base, repo, rev):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch("[a-f0-9]{40}", rev):
        raise ValueError("Invalid repository lock")
    slug = repo.replace("/", "__")
    dest = base / slug
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    # Sparse checkout preserves the skill data and docs without large sample games.
    patterns = ["**/SKILL.md", "/README*", "/docs/", "/.claude/rules/", "/.claude/agents/"]
    patterns.extend("/" + path.split("/", 1)[1] + "/" for path in LOCK["skills"].values()
                    if path.startswith(slug + "/"))
    if slug in LOCK["skills"].values():
        patterns.extend(["/SKILL.md", "/references/", "/scripts/", "/templates/"])

    def git(*args):
        subprocess.run(["git", "-C", str(dest), *args], check=True)
    dest.mkdir(parents=True)
    git("init", "-q")
    git("remote", "add", "origin", "https://github.com/" + repo + ".git")
    git("config", "remote.origin.promisor", "true")
    git("config", "remote.origin.partialclonefilter", "blob:none")
    git("fetch", "--depth=1", "--filter=blob:none", "origin", rev)
    git("sparse-checkout", "set", "--no-cone", *patterns)
    git("checkout", "--detach", rev)


def restore(home, check, all_hosts):
    base = home / ".agents/gamedev-skills-repos"
    targets = [".agents/skills", ".codex/skills"]
    if all_hosts:
        targets += [".claude/skills", ".gemini/config/skills", ".copilot/skills"]
    missing = []
    for repo, rev in LOCK["repositories"].items():
        dest = base / repo.replace("/", "__")
        if not check and not dest.exists():
            restore_source(base, repo, rev)
        if not (dest / ".git").exists() or not any(x.name != ".git" for x in dest.iterdir()):
            missing.append(repo)
    dirs = {key: base / path for key, path in LOCK["skills"].items()}
    dirs.update({key: ROOT / ".agents/skills" / key for key in LOCAL})
    refs = {
        "gamedev-skills-hub": ("Route game tasks to the cached SKILL.md files.", "INDEX.json"),
        "claude-code-game-studios": ("Game studio rules and specialist roles.",
                                     "Donchitos__Claude-Code-Game-Studios/.claude/rules"),
        "unity-mcp": ("Unity editor integration.", "IvanMurzak__Unity-MCP/README.md"),
        "xuanming-2d-skeletal-8dir-pipeline": ("Eight-direction 2D skeletal animation workflow.",
                                               WORKSPACE + "/docs/rules/2d-skeletal-8dir-character-pipeline.md"),
    }
    if len(dirs) + len(refs) != 100 or len(LOCK["repositories"]) != 39:
        raise ValueError("Incomplete skill lock")
    index = base / "INDEX.json"
    if not index.is_file() and not check and not missing:
        entries = {repo: sorted(p.relative_to(base).as_posix()
                                 for p in (base / repo.replace("/", "__")).rglob("SKILL.md"))
                   for repo in LOCK["repositories"]}
        with index.open("x", encoding="utf8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
    if not index.is_file():
        missing.append("INDEX.json")
    for target in targets:
        for key in sorted(set(dirs) | set(refs)):
            dest = home / target / key
            if (dest / "SKILL.md").is_file() and (dest / "SKILL.md").stat().st_size:
                continue
            if check or dest.exists() or dest.is_symlink() or (home / target).is_symlink():
                missing.append(target + "/" + key)
                continue
            if key in dirs:
                src = dirs[key]
                parent = ROOT if key in LOCAL else base
                if not src.resolve().is_relative_to(parent.resolve()) or not (src / "SKILL.md").is_file():
                    missing.append(key)
                    continue
                # Copy skill material without importing git metadata or following symlinks.
                shutil.copytree(src, dest, ignore=lambda d, names: [
                    n for n in names if n == ".git" or (Path(d) / n).is_symlink()])
            else:
                description, ref = refs[key]
                if not (base / ref).exists():
                    missing.append(ref)
                    continue
                dest.mkdir(parents=True)
                (dest / "SKILL.md").write_text(
                    f"---\nname: {key}\ndescription: {description}\n---\n\n"
                    f"Read the local reference at ~/.agents/gamedev-skills-repos/{ref}.\n", encoding="utf8")
    if missing:
        raise SystemExit("Missing or incomplete, existing directories left intact: " + ", ".join(missing))
    print(f"Verified 38 GameDev source repositories + Xuanming, 100 skill entries in each of {len(targets)} hosts")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--all-hosts", action="store_true")
    args = cli.parse_args()
    restore(Path.home(), args.check, args.all_hosts)
