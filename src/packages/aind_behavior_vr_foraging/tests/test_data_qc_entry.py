"""Tests of the QC entry point that writes a ``contraqctor_qc`` results folder.

The run on a real session needs ``$VRFORAGING_TEST_DATA`` and is skipped without it::

    VRFORAGING_TEST_DATA=/path/to/aind-open-data uv run pytest -m integration
"""

import os
import pathlib
from importlib.metadata import entry_points

import pytest

pytest.importorskip("contraqctor")

from contraqctor.qc.results import RESULTS_FILE, RESULTS_FOLDER, ResultsFile

from aind_behavior_vr_foraging.data_qc.entry import run_qc

DATA_ENV = "VRFORAGING_TEST_DATA"
SESSION = "841299_2026-05-07_19-32-56"


def _session() -> pathlib.Path | None:
    value = os.environ.get(DATA_ENV)
    if not value:
        return None
    path = pathlib.Path(value) / SESSION
    return path if path.is_dir() else None


def _read(folder) -> ResultsFile:
    return ResultsFile.model_validate_json((folder / RESULTS_FILE).read_text(encoding="utf-8"))


def test_entry_point_is_registered():
    (entry_point,) = entry_points(group="contraqctor.qc_pipelines", name="vr_foraging")
    assert entry_point.load() is run_qc


def test_run_qc_on_an_empty_folder_writes_one_error(tmp_path: pathlib.Path):
    session = tmp_path / "session"
    session.mkdir()
    output = tmp_path / "out"
    stale = output / RESULTS_FOLDER / "assets"
    stale.mkdir(parents=True)
    (stale / "old.png").write_bytes(b"stale")

    folder = run_qc(session, output)

    assert pathlib.Path(folder) == output / RESULTS_FOLDER
    results = _read(folder)
    assert len(results.results) == 1
    (entry,) = results.results
    assert entry.status == "error"
    assert entry.group == "pipeline"
    assert entry.suite == "aind_behavior_vr_foraging.data_qc.entry"
    assert entry.test == "run_qc"
    assert entry.error is not None and entry.error.traceback
    assert results.summary.error == 1
    assert not (stale / "old.png").exists()


@pytest.mark.integration
@pytest.mark.skipif(_session() is None, reason=f"set {DATA_ENV} to a folder containing {SESSION}")
def test_run_qc_on_a_session(tmp_path: pathlib.Path):
    folder = run_qc(_session(), tmp_path)

    assert pathlib.Path(folder) == tmp_path / RESULTS_FOLDER
    results = _read(folder)
    assert results.contract is not None and results.contract.version == "1.0.0"
    assert results.summary.passed >= 80
    pngs = [artifact for entry in results.results for artifact in entry.artifacts if artifact.path.endswith(".png")]
    assert pngs
    assert all((folder / artifact.path).is_file() for artifact in pngs)
