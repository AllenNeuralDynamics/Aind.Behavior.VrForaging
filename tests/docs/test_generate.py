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
