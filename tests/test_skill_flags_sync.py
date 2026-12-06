"""Every command-line flag SKILL.md tells the host to use must exist in the shipped scripts."""
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "photographic-studio"


def test_skill_md_flags_are_accepted_by_shipped_scripts():
    skill = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
    sources = "\n".join(p.read_text(encoding="utf-8") for p in (PACKAGE / "optional").glob("*.py"))
    # The scripts parse sys.argv by hand, so a flag "exists" when the code compares or
    # prefix-matches a string literal of it (e.g. '--g-direct' in sys.argv, a.startswith('--g-draw=')).
    # pipeline.py also collects --key=value pairs into a dict read with opt.get('key').
    declared = set(re.findall(r"['\"](--[a-z][a-z0-9-]*)=?['\"]", sources))
    declared |= {"--" + key for key in re.findall(r"\bopt\.get\(\s*['\"]([a-z][a-z0-9-]*)['\"]", sources)}
    mentioned = set(re.findall(r"(?<![\w-])(--[a-z][a-z0-9-]+)", skill))
    missing = sorted(mentioned - declared)
    assert not missing, f"SKILL.md mentions flags no script defines: {missing}"
