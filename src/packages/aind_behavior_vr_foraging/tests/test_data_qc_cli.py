"""The QC command writes results.json and assets/ into --output-path."""

import json
import pathlib

import pytest

pytest.importorskip("contraqctor")

from contraqctor import qc
from contraqctor.qc.results import ASSETS_FOLDER, RESULTS_FILE
from matplotlib.figure import Figure

import aind_behavior_vr_foraging.data_contract as data_contract
import aind_behavior_vr_foraging.data_qc.data_qc as data_qc
from aind_behavior_vr_foraging.data_qc import DataQcCli


class _Suite(qc.Suite):
    def test_passes(self):
        return self.pass_test(1, "ok")

    def test_with_figure(self):
        fig = Figure()
        fig.subplots().plot([0, 1], [0, 1])
        return self.fail_test(2, "bad", context=qc.ContextExportableObj.as_context(fig))


def test_output_path_writes_results_and_assets(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    def _runner(_dataset):
        runner = qc.Runner()
        runner.add_suite(_Suite(), "Group")
        return runner

    monkeypatch.setattr(data_contract, "dataset", lambda path, version=None: None)
    monkeypatch.setattr(data_qc, "make_qc_runner", _runner)
    output = tmp_path / "qc"

    DataQcCli(data_path=tmp_path, output_path=output).cli_cmd()

    results = json.loads((output / RESULTS_FILE).read_text(encoding="utf-8"))
    statuses = sorted(entry["status"] for entry in results["results"])
    assert statuses == ["failed", "passed"]
    assert any((output / ASSETS_FOLDER).glob("*.png"))


def test_version_is_read_from_the_session(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    calls = []

    def _dataset(path, version=None):
        calls.append(version)
        return None

    monkeypatch.setattr(data_contract, "dataset", _dataset)
    monkeypatch.setattr(data_qc, "make_qc_runner", lambda _dataset: qc.Runner())

    DataQcCli(data_path=tmp_path).cli_cmd()

    assert calls == [None]
