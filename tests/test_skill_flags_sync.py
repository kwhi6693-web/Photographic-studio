"""Command-line flags the docs tell the host to use must exist in the script they are written for.

One-way check: a flag the docs mention but the script does not accept fails; flags the scripts
accept but the docs never mention are allowed. Each flag is checked against its own script, so a
pipeline.py flag written under a reframe.py command (or the reverse) fails too.
"""
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "photographic-studio"
FLAG = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")


def _pipeline_flags() -> set[str]:
    source = (PACKAGE / "optional" / "pipeline.py").read_text(encoding="utf-8")
    # pipeline.py parses sys.argv by hand: switches are compared as literals ('--g-direct' in sys.argv),
    # --key=value options are read back with opt.get('key').
    # (Literals such as '--rotate' that pipeline.py only forwards to reframe.py do not count.)
    flags = set(re.findall(r"['\"](--[a-z][a-z0-9-]*)['\"]\s+in\s+sys\.argv", source))
    flags |= {"--" + key for key in re.findall(r"\bopt\.get\(\s*['\"]([a-z][a-z0-9-]*)['\"]", source)}
    return flags


def _reframe_flags() -> set[str]:
    source = (PACKAGE / "optional" / "reframe.py").read_text(encoding="utf-8")
    return set(re.findall(r"add_argument\(\s*['\"](--[a-z][a-z0-9-]*)['\"]", source))


# Which script a doc's flags belong to, unless the line itself names reframe.py.
DOCS = {"SKILL.md": "pipeline", "references/reframe_rules.md": "reframe"}


def test_documented_flags_exist_in_their_own_script():
    accepted = {"pipeline": _pipeline_flags(), "reframe": _reframe_flags()}
    assert accepted["pipeline"] and accepted["reframe"], "could not read either script's flags"
    missing = []
    for doc, default in DOCS.items():
        for lineno, line in enumerate((PACKAGE / doc).read_text(encoding="utf-8").splitlines(), 1):
            script = "reframe" if "reframe.py" in line and "pipeline.py" not in line else default
            for flag in FLAG.findall(line):
                if flag not in accepted[script]:
                    missing.append(f"{doc}:{lineno}: {flag} (not accepted by {script}.py)")
    assert not missing, "\n".join(missing)
