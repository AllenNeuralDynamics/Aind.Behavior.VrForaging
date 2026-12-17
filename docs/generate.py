"""Generate every derived documentation asset before building the site.

Zensical (like any static build) does not run MkDocs ``hooks:``, so everything
that used to be produced at build time is written to disk here instead.

Usage (from the repository root)::

    uv run python docs/generate.py
    uv run zensical build --clean
"""

import importlib
import logging
import re
import shutil
from pathlib import Path

log = logging.getLogger("docs.generate")

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
ASSETS_DIR = DOCS_DIR / "assets"
CURRICULA_DIR = DOCS_DIR / "curricula_diagrams"

CURRICULA_PACKAGE = "aind_behavior_vr_foraging_curricula"
CURRICULA_SRC = (
    REPO_ROOT / "src" / "packages" / CURRICULA_PACKAGE / "src" / CURRICULA_PACKAGE
)


def copy_readme() -> None:
    shutil.copy(REPO_ROOT / "README.md", DOCS_DIR / "index.md")
    log.info("Copied README.md -> docs/index.md")


def copy_schemas() -> None:
    src = REPO_ROOT / "schema"
    if not src.exists():
        log.warning("schema/ not found, skipping schema copy")
        return
    shutil.copytree(src, DOCS_DIR / "schema", dirs_exist_ok=True)
    log.info("Copied schema/ -> docs/schema/")


def generate_dataset_fragment() -> None:
    try:
        import aind_behavior_vr_foraging.data_contract as contract

        html = contract.render_dataset()
        style_match = re.search(r"<style>(.*?)</style>", html, re.DOTALL)
        raw_css = style_match.group(1) if style_match else ""
        # Scope every rule under .dataset-tree so it doesn't leak into the theme
        scoped_css = re.sub(
            r"(?m)^(\s*)(\w[\w\s,:.#-]*)\s*\{", r"\1.dataset-tree \2 {", raw_css
        )
        scoped_css = scoped_css.replace(".dataset-tree body {", ".dataset-tree {")
        body_match = re.search(r"<body>(.*?)</body>", html, re.DOTALL)
        body_html = body_match.group(1).strip() if body_match else html
        fragment = f'<style>{scoped_css}</style>\n<div class="dataset-tree">\n{body_html}\n</div>\n'
        (ASSETS_DIR / "dataset_fragment.html").write_text(fragment, encoding="utf-8")
        log.info("Generated docs/assets/dataset_fragment.html")
    except Exception as e:
        log.warning(f"Skipping dataset HTML generation: {e}")


def get_module_readme_markdown(module_dir: Path) -> str | None:
    readme = next(
        (
            p
            for p in sorted(module_dir.iterdir())
            if p.is_file() and p.stem.lower() == "readme"
        ),
        None,
    )
    if readme is None:
        return None
    return readme.read_text(encoding="utf-8").strip() or None


def render_curricula(out_dir: Path = CURRICULA_DIR) -> list[str]:
    """Write one page + diagram per curriculum and an index page linking them all.

    Returns the curriculum module names, in the order they appear in the index.
    """
    from aind_behavior_curriculum.curriculum_utils import export_diagram

    out_dir.mkdir(parents=True, exist_ok=True)
    stems: list[str] = []
    for module_dir in sorted(
        p for p in CURRICULA_SRC.iterdir() if p.is_dir() and not p.name.startswith("_")
    ):
        stem = module_dir.name
        curriculum = importlib.import_module(f"{CURRICULA_PACKAGE}.{stem}").CURRICULUM
        export_diagram(curriculum, out_dir / f"{stem}.svg")
        export_diagram(curriculum, out_dir / f"{stem}.html")

        parts = [
            f"# {stem}\n",
            f"**Name**: {curriculum.name}\n",
            f"**Version**: {curriculum.version}\n",
            f"**Pkg-location**: {curriculum.pkg_location}\n",
        ]
        if curriculum.__doc__:
            parts.append(f"{curriculum.__doc__}\n")
        if readme := get_module_readme_markdown(module_dir):
            parts.append(f"## Module README\n\n{readme}\n")
        parts.append(
            f"## Diagram\n\n![{stem} diagram]({stem}.svg)\n\n"
            f"[Open the interactive explorer]({stem}.html){{ .md-button }} "
            "to see each stage's policies, transitions and parameters.\n"
        )
        parts.append(
            f"## Specification\n\n```json\n{curriculum.model_dump_json(indent=2)}\n```\n"
        )
        (out_dir / f"{stem}.md").write_text("\n".join(parts), encoding="utf-8")
        stems.append(stem)

    index = [
        "# Curricula\n",
        "Training curricula shipped with `aind-behavior-vr-foraging-curricula`.\n",
    ]
    index += [f"- [{curriculum_label(stem)}]({stem}.md)" for stem in stems]
    (out_dir / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    log.info(f"Rendered {len(stems)} curricula -> {out_dir}")
    return stems


NAV_BEGIN = "# BEGIN generated curricula"
NAV_END = "# END generated curricula"


def curriculum_label(stem: str) -> str:
    return stem.replace("_", " ").capitalize()


def update_curricula_nav(
    stems: list[str], config: Path = REPO_ROOT / "mkdocs.yml"
) -> None:
    """List every curriculum under Curricula in the left menu.

    Rewrites the lines between the BEGIN/END markers in mkdocs.yml, so the menu
    follows the curricula package without anyone editing the nav by hand.
    """
    text = config.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"^(?P<indent>[ ]*){re.escape(NAV_BEGIN)}.*?\n.*?^[ ]*{re.escape(NAV_END)}.*?$",
        re.M | re.S,
    )
    match = pattern.search(text)
    if match is None:
        raise RuntimeError(f"{config.name} has no '{NAV_BEGIN}' ... '{NAV_END}' block")
    indent = match["indent"]
    lines = [
        f"{indent}{NAV_BEGIN} (docs/generate.py rewrites this block)",
        f"{indent}- curricula_diagrams/index.md",
        *(f"{indent}- {curriculum_label(s)}: curricula_diagrams/{s}.md" for s in stems),
        f"{indent}{NAV_END}",
    ]
    new = text[: match.start()] + "\n".join(lines) + text[match.end() :]
    if new != text:
        config.write_text(new, encoding="utf-8")
        log.info(f"Updated the Curricula menu in {config.name}")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    copy_readme()
    copy_schemas()
    generate_dataset_fragment()
    update_curricula_nav(render_curricula())


if __name__ == "__main__":
    main()
