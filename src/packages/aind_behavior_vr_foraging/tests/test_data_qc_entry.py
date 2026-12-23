"""Tests of the QC entry point that writes the results into the output folder."""

import pathlib
from importlib.metadata import entry_points

import pytest

pytest.importorskip("contraqctor")

from contraqctor.qc.results import ASSETS_FOLDER, RESULTS_FILE, ResultsFile

from aind_behavior_vr_foraging.data_qc.entry import run_qc


def _read(folder) -> ResultsFile:
    return ResultsFile.model_validate_json((folder / RESULTS_FILE).read_text(encoding="utf-8"))


def test_entry_point_is_registered():
    (entry_point,) = entry_points(group="contraqctor.qc_pipelines", name="vr_foraging")
    assert entry_point.load() is run_qc


def test_run_qc_on_an_empty_folder_writes_one_error(tmp_path: pathlib.Path):
    session = tmp_path / "session"
    session.mkdir()
    output = tmp_path / "out"
    stale = output / ASSETS_FOLDER
    stale.mkdir(parents=True)
    (stale / "old.png").write_bytes(b"stale")

    folder = run_qc(session, output)

    assert pathlib.Path(folder) == output
    assert (output / RESULTS_FILE).is_file()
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
