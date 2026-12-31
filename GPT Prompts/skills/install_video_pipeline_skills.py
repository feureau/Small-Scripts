#!/usr/bin/env python3
"""Cross-platform installer & validator for modular GPT Prompts skills."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPTS_ROOT = ROOT.parent
HARNESS_DIRS = {
    "antigravity": Path.home() / ".agents" / "skills",
    "claude": Path.home() / ".claude" / "skills",
    "codex": Path.home() / ".codex" / "skills",
    "cursor": Path.home() / ".cursor" / "skills",
    "gemini": Path.home() / ".gemini" / "skills",
}


def discover_skills() -> list[Path]:
    return sorted(ROOT.glob("*/*/SKILL.md"))


def parse_frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return {}
    block = m.group(1)
    out: dict[str, str] = {}
    m_name = re.search(r"^name:\s*(.+)$", block, re.M)
    if m_name:
        out["name"] = m_name.group(1).strip().strip("\"'")
    if re.search(r"^description:\s*", block, re.M):
        out["description"] = "present"
    return out


def validate_skill(skill_md: Path) -> list[str]:
    errors: list[str] = []
    text = skill_md.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    expected_name = skill_md.parent.name
    if fm.get("name") != expected_name:
        errors.append(f"frontmatter name '{fm.get('name')}' != dir '{expected_name}'")
    if not fm.get("description"):
        errors.append("missing description in YAML frontmatter")

    for raw_target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        target = raw_target.split("#", 1)[0].strip()
        if not target or "://" in target:
            continue
        decoded = urllib.parse.unquote(target)
        resolved = (skill_md.parent / decoded).resolve()
        if not resolved.exists():
            errors.append(f"broken relative link: {raw_target} -> {resolved}")
    return errors


def validate_prompt_skill_links() -> tuple[int, list[str]]:
    """Verify every relative prompt -> skill link across GPT Prompts/*.md and domain subfolders."""
    checked = 0
    errors: list[str] = []
    scan_dirs = [
        PROMPTS_ROOT,
        PROMPTS_ROOT / "EDLFCPX",
        PROMPTS_ROOT / "DaVinci Resolve",
        PROMPTS_ROOT / "SEO",
        PROMPTS_ROOT / "Thumbnail",
        PROMPTS_ROOT / "Monologue",
    ]
    for folder in scan_dirs:
        if not folder.is_dir():
            continue
        for md_file in sorted(folder.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            for raw_target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                target = raw_target.split("#", 1)[0].strip()
                if not target or "://" in target or "<" in target or ">" in target:
                    continue
                if "skills/" not in target and "SKILL.md" not in target:
                    continue
                checked += 1
                decoded = urllib.parse.unquote(target)
                resolved = (md_file.parent / decoded).resolve()
                if not resolved.exists():
                    rel = md_file.relative_to(PROMPTS_ROOT)
                    errors.append(f"{rel}: broken skill link {raw_target} -> {resolved}")
    return checked, errors


def link_skill(src_dir: Path, dst_dir: Path, *, copy: bool = False) -> str:
    if dst_dir.exists() or dst_dir.is_symlink():
        if dst_dir.is_symlink() or (os.name == "nt" and dst_dir.is_junction()):
            if dst_dir.resolve() == src_dir.resolve():
                return "ok (already linked)"
            dst_dir.unlink()
        elif copy:
            shutil.rmtree(dst_dir)
        else:
            return f"skipped (non-link exists at {dst_dir})"

    dst_dir.parent.mkdir(parents=True, exist_ok=True)
    if copy:
        shutil.copytree(src_dir, dst_dir)
        return "copied"
    if os.name == "nt":
        proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(dst_dir), str(src_dir)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"mklink /J failed for {dst_dir}: {proc.stderr or proc.stdout}")
        return "junctioned"
    os.symlink(src_dir, dst_dir, target_is_directory=True)
    return "symlinked"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install and verify GPT Prompts modular skills.")
    parser.add_argument("--harness", choices=sorted(HARNESS_DIRS), default="antigravity")
    parser.add_argument("--target", type=Path, help="Explicit target skills directory override")
    parser.add_argument("--copy", action="store_true", help="Copy files instead of junction/symlink")
    parser.add_argument("--verify", action="store_true", help="Validate frontmatter, links, and installed targets only")
    args = parser.parse_args(argv)

    target_root = args.target if args.target else HARNESS_DIRS[args.harness]
    skills = discover_skills()
    if not skills:
        print("No skills discovered.", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for smd in skills:
        errs = validate_skill(smd)
        dst = target_root / smd.parent.name
        if args.verify:
            if not (dst / "SKILL.md").exists():
                errs.append(f"not installed at {dst}")
            status = "PASS" if not errs else "FAIL"
            print(f"[{status}] {smd.parent.name} ({smd.relative_to(ROOT)})")
        else:
            res = link_skill(smd.parent, dst, copy=args.copy)
            print(f"[{res}] {smd.parent.name} -> {dst}")
        for e in errs:
            all_errors.append(f"{smd.parent.name}: {e}")

    if args.verify:
        checked_inbound, inbound_errors = validate_prompt_skill_links()
        all_errors.extend(inbound_errors)
        print(f"\nVerified {checked_inbound} inbound prompt -> skill links across GPT Prompts.")

    if all_errors:
        print("\nErrors:", file=sys.stderr)
        for e in all_errors:
            print(f"  - {e}", file=sys.stderr)
        return 2
    print(f"\nVerified {len(skills)}/{len(skills)} skills cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
