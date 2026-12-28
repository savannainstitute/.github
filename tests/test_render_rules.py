"""Each rendered file is what the rule list gives, and a rule renders once."""

from pathlib import Path

from standards import render_rules, rules

ROOT = Path(__file__).parents[1]


def test_rules_doc_is_current():
    rendered = (ROOT / "docs" / "RULES.md").read_text(encoding="utf-8")
    assert rendered == render_rules.render()


def test_the_plugins_rules_are_current():
    path = ROOT / "plugins" / "standards" / "rules.md"
    rendered = path.read_text(encoding="utf-8")
    assert rendered == render_rules.render_plugin()


def test_the_plugins_rules_hold_the_words_of_every_rule():
    text = " ".join(render_rules.render_plugin().split())
    for rule in rules.RULES:
        assert f"- `{rule.id}`: {rule.rule} {rule.fix}" in text


def test_every_rule_has_a_heading():
    text = render_rules.render()
    for rule in rules.RULES:
        assert f"\n### {rule.id}\n" in text
    assert text.count("\n### ") == len(rules.RULES)


def test_blocking_and_advisory_requirements_are_separate():
    """Each published severity must agree with the check's rule definitions."""
    text = render_rules.render()
    blocking, advisory = text.split("## Advisory findings\n", 1)
    for rule in rules.RULES:
        section = blocking if rule.blocks else advisory
        assert f"\n### {rule.id}\n" in section


def test_the_page_says_which_settings_the_test_steps_read():
    """The names of pytest's and coverage's files are the ones each tries."""
    text = " ".join(render_rules.render().split())
    section = text.split("## What the test steps read of a project ")[1]
    section = section.split(" ## ")[0]
    for name in (
        *("pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini"),
        *("pyproject.toml", "tox.ini", "setup.cfg", "conftest.py"),
        *("`test` extra", ".coveragerc", ".coveragerc.toml"),
        *("vitest.config", "vite.config", "tsconfig.json"),
        *("helper", "setup", ".Rprofile"),
    ):
        assert name in section, name
    fails, unseen = section.split("The check does not see")
    for name in (
        *("`--deselect`", "`--ignore`", "`--ignore-glob`", "`--help`"),
        *("pytest-xdist", "`--cov`"),
    ):
        assert name in fails, name
    for name in (
        *("python_files", "norecursedirs", "collect_ignore"),
        *("python_classes", "python_functions", "vitest"),
        *("`-p no:unittest`", "`pytest_ignore_collect`"),
        "`collect_imported_tests = false`",
    ):
        assert name in unseen, name


def test_the_page_says_which_forms_of_project_fail_the_steps():
    text = " ".join(render_rules.render().split())
    section = text.split("## The Python version the lint reads ")[1]
    section = section.split(" ## ")[0]
    assert "where `project` in it is no table of settings" in section
    assert "a text, a number or a list" in section
    assert "`[[project]]`" in section
    assert "no section of its own" not in section


def test_no_rule_names_a_hook_the_hosted_check_or_a_copied_file():
    gone = ("pre-commit", "hosted", "repository settings", "standards-adopt")
    for rule in rules.RULES:
        text = f"{rule.scope} {rule.rule} {rule.fix}".lower()
        assert [word for word in gone if word in text] == [], rule.id


def test_rule_ids_are_unique_and_kebab_case():
    ids = [rule.id for rule in rules.RULES]
    assert len(ids) == len(set(ids))
    for rule_id in ids:
        assert rule_id == rule_id.lower()
        assert " " not in rule_id
        assert "_" not in rule_id
