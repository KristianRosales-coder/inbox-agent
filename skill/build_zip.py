"""Build dist/inbox-triage.zip for upload to a skills marketplace (SKILL.md at the zip root).

Run:  python skill/build_zip.py
"""
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).parent / "inbox-triage"
OUT = Path(__file__).parent.parent / "dist" / "inbox-triage.zip"
BLOCKED_NAMES = {"credentials.json", "token.json", ".env"}
BLOCKED_PARTS = {"__pycache__", ".venv", "output"}

OUT.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(SKILL_DIR.rglob("*")):
        rel = f.relative_to(SKILL_DIR)
        if f.is_dir() or f.name in BLOCKED_NAMES or BLOCKED_PARTS & set(rel.parts):
            continue
        z.write(f, rel.as_posix())

with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
assert "SKILL.md" in names, "SKILL.md must be at the zip root"
print(f"Built {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")
for n in names:
    print("  ", n)
