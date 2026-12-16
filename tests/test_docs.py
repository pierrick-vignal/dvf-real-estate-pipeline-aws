"""Docs must not drift from the code: links resolve, index is complete, columns exist."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD = [p for p in ROOT.rglob("*.md") if not {".pytest_cache", ".venv", "node_modules"} & set(p.parts)]


def test_relative_links_resolve():
    for md in MD:
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", md.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("mailto:"):
                continue
            assert (md.parent / target).exists(), f"{md.relative_to(ROOT)} -> {target}"


def test_docs_index_lists_every_doc_and_adr():
    index = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    for p in (ROOT / "docs").glob("*.md"):
        assert p.name == "README.md" or p.name in index, f"{p.name} missing from docs/README.md"
    for p in (ROOT / "docs/decisions").glob("*.md"):
        assert p.name in index, f"{p.name} missing from docs/README.md"


def test_data_dictionary_columns_exist_in_models():
    sections = re.split(r"^## ", (ROOT / "docs/data-dictionary.md").read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]
    for sec in sections:
        model = sec.split("\n", 1)[0].strip()
        sql = (ROOT / f"dbt/models/marts/{model}.sql").read_text(encoding="utf-8")
        for col in re.findall(r"^\| `(\w+)` \|", sec, flags=re.MULTILINE):
            if model == "dim_property_type" and col not in sql:
                continue  # rows of the fixed list, not columns
            assert re.search(rf"\b{col}\b", sql), f"{model}.{col} documented but not in the model"


def test_readme_er_diagram_matches_dictionary():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    dictionary = (ROOT / "docs/data-dictionary.md").read_text(encoding="utf-8")
    for table, body in re.findall(r"^\s+(\w+) \{\n(.*?)\n\s+\}", readme, flags=re.MULTILINE | re.DOTALL):
        for col in re.findall(r"^\s+\w+ (\w+)", body, flags=re.MULTILINE):
            assert f"`{col}`" in dictionary, f"{table}.{col} in README diagram, not in dictionary"


def test_region_is_consistent_with_adr():
    # ADR 0005: deployment region; the README must state the same one.
    assert "eu-north-1" in (ROOT / "docs/decisions/0005-aws-region-eu-north-1.md").read_text(encoding="utf-8")
    assert "-var region=eu-north-1" in (ROOT / "README.md").read_text(encoding="utf-8")
