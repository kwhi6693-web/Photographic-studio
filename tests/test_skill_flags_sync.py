"""Command-line flags the docs tell the host to use must be accepted by the script they are written for.

One-way check: a flag the docs write that the script would not accept fails; flags a script accepts but
the docs never mention are fine. Fixed file mapping (design v2): SKILL.md -> pipeline.py,
references/reframe_rules.md -> reframe.py. Flags must be written inside `code spans`.

pipeline.py is checked against KNOWN_SWITCHES / KNOWN_OPTIONS, the sets its parser really uses, and the
written form matters: switches take no `=`, value options must use `--key=value`. A value option named
on its own (a span holding only `--g-draw`) is a reference to the option, not a command, and is allowed.
"""
import ast
import re
import shlex
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "photographic-studio"
SPAN = re.compile(r"`([^`]*)`")
FLAG_ANYWHERE = re.compile(r"(?<![\w-])--[A-Za-z]")


def _pipeline_sets() -> tuple[set[str], set[str]]:
    tree = ast.parse((PACKAGE / "optional" / "pipeline.py").read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in {"KNOWN_SWITCHES", "KNOWN_OPTIONS"}:
                found[node.targets[0].id] = set(ast.literal_eval(node.value))
    return found["KNOWN_SWITCHES"], found["KNOWN_OPTIONS"]


def _reframe_flags() -> set[str]:
    source = (PACKAGE / "optional" / "reframe.py").read_text(encoding="utf-8")
    return set(re.findall(r"add_argument\(\s*['\"](--[a-z][a-z0-9-]*)['\"]", source))


def _reframe_switches() -> set[str]:
    """reframe.py flags declared store_true: argparse rejects an explicit value for them."""
    source = (PACKAGE / "optional" / "reframe.py").read_text(encoding="utf-8")
    return set(re.findall(r"add_argument\(\s*['\"](--[a-z][a-z0-9-]*)['\"][^)]*action\s*=\s*['\"]store_true['\"]", source))


def _words(span: str) -> list[str]:
    """Split a command example the way a shell would, so quotes and spaces inside values are handled."""
    try:
        return shlex.split(span)
    except ValueError:  # unbalanced quote in prose: fall back to whitespace
        return span.split()


def _pipeline_problems(span: str) -> list[str]:
    switches, options = _pipeline_sets()
    tokens = _words(span)
    problems = []
    for token in tokens:
        if not token.startswith("--"):
            continue
        key, equals, _ = token[2:].partition("=")
        if equals:
            if key not in options:
                problems.append(f"{token}: pipeline.py has no value option --{key}")
        elif token in switches:
            continue
        elif key in options and tokens == [token]:
            continue  # a bare reference to the option's name
        elif key in options:
            problems.append(f"{token}: value options must be written --{key}=value")
        else:
            problems.append(f"{token}: pipeline.py has no switch {token}")
    return problems


def _reframe_problems(span: str) -> list[str]:
    accepted, switches = _reframe_flags(), _reframe_switches()
    problems = []
    for token in _words(span):
        if not token.startswith("--"):
            continue
        name, equals, _ = token.partition("=")
        if name not in accepted:
            problems.append(f"{token}: reframe.py does not accept {name}")
        elif equals and name in switches:
            problems.append(f"{token}: {name} is a switch and takes no value")
    return problems


DOCS = {"SKILL.md": _pipeline_problems, "references/reframe_rules.md": _reframe_problems}


def check(doc: str, text: str) -> list[str]:
    problems = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if FLAG_ANYWHERE.search(SPAN.sub("", line)):
            problems.append(f"{doc}:{lineno}: write command-line flags inside `code spans`")
        for span in SPAN.findall(line):
            problems += [f"{doc}:{lineno}: {p}" for p in DOCS[doc](span)]
    return problems


def test_documented_flags_are_accepted_by_their_script():
    assert all(_pipeline_sets()) and _reframe_flags(), "could not read the scripts' accepted flags"
    problems = []
    for doc in DOCS:
        problems += check(doc, (PACKAGE / doc).read_text(encoding="utf-8"))
    assert not problems, "\n".join(problems)


def test_checker_catches_the_forms_the_parser_rejects():
    """Mutations from review round 1 (Codex): each must be reported."""
    bad = [
        "`--g-direct --g-draw 2`",   # value option without =
        "`--g-direct=1`",            # switch with =
        "`--g-direct_typo`",         # not a prefix match
        "`--rotate`",                # reframe flag under pipeline.py
        "run with --g-direct",       # outside a code span
    ]
    for line in bad:
        assert check("SKILL.md", line), line
    assert check("references/reframe_rules.md", "`--g-direct`")
    assert check("references/reframe_rules.md", "`--rotate_typo`")
    assert not check("SKILL.md", "`--g-draw`")  # bare name reference is allowed
    # Review round 2 (Codex): shell quoting, in both directions.
    assert check("SKILL.md", '`python3 optional/pipeline.py a b c d "--g-direct=1"`')
    assert not check("SKILL.md", '`python3 optional/pipeline.py a b c d --g-direct --g-prev="/tmp/file --name=1.png"`')
    assert check("references/reframe_rules.md", "`--allow-aspect-change=1`")
    assert not check("references/reframe_rules.md", "`--rotate=2.5`")
    assert not check("references/reframe_rules.md", "`--box ... --allow-aspect-change`")
