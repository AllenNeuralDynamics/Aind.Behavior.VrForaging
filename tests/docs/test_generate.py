import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_generate():
    spec = importlib.util.spec_from_file_location(
        "docs_generate", REPO_ROOT / "docs" / "generate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_render_curricula_writes_index(tmp_path):
    generate = _load_generate()
    stems = generate.render_curricula(tmp_path)
    assert stems, "expected at least one curriculum"
    index = (tmp_path / "index.md").read_text(encoding="utf-8")
    for stem in stems:
        assert (tmp_path / f"{stem}.md").is_file()
        assert (tmp_path / f"{stem}.svg").is_file()
        assert (tmp_path / f"{stem}.html").is_file()
        assert f"({stem}.md)" in index


def test_update_curricula_nav_rewrites_only_the_marked_block(tmp_path):
    generate = _load_generate()
    config = tmp_path / "mkdocs.yml"
    config.write_text(
        "nav:\n"
        "  - Home: index.md\n"
        "  - Curricula:\n"
        "      # BEGIN generated curricula\n"
        "      - curricula_diagrams/index.md\n"
        "      - Old: curricula_diagrams/old.md\n"
        "      # END generated curricula\n"
        "  - After: after.md\n",
        encoding="utf-8",
    )
    generate.update_curricula_nav(["single_site", "learning_sets"], config)
    text = config.read_text(encoding="utf-8")
    assert "      - Single site: curricula_diagrams/single_site.md\n" in text
    assert "      - Learning sets: curricula_diagrams/learning_sets.md\n" in text
    assert "old.md" not in text
    assert text.startswith("nav:\n  - Home: index.md\n")
    assert text.endswith("  - After: after.md\n")
