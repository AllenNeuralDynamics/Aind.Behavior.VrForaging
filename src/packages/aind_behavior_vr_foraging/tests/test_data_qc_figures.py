"""QC figures are built without pyplot, so running the QC never opens a window."""

import ast
import pathlib
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("contraqctor")

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

import aind_behavior_vr_foraging.data_qc
from aind_behavior_vr_foraging.data_qc.data_qc import Rendering

FPS = 60.0
LATENCY_S = 0.02


def _rendering(n_frames: int = 600) -> Rendering:
    frame_ts = np.arange(n_frames) / FPS
    quad = np.arange(n_frames) % 2
    render_sync_state = pd.DataFrame(
        {"FrameIndex": np.arange(n_frames), "FrameTimestamp": frame_ts, "SyncQuadValue": quad}
    )
    photodiode_events = pd.Series(quad, index=frame_ts + LATENCY_S)
    return Rendering(SimpleNamespace(data=render_sync_state), photodiode_events, expected_fps=FPS)


def _no_window(*args, **kwargs):
    raise AssertionError("The QC tried to show a figure")


def test_render_latency_figure_opens_no_window(monkeypatch: pytest.MonkeyPatch):
    plt.close("all")
    monkeypatch.setattr(plt, "show", _no_window)
    monkeypatch.setattr(Figure, "show", _no_window)

    result = _rendering().test_render_latency()

    assert str(result.status) != "error", result.message
    assets = [getattr(value, "asset", value) for value in (result.context or {}).values()]
    figures = [asset for asset in assets if isinstance(asset, Figure)]
    assert len(figures) == 1  # the figure is kept as an artifact
    assert figures[0].canvas.manager is None  # and is not managed by pyplot
    assert plt.get_fignums() == []


def _imports_pyplot(path: pathlib.Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import) and any(alias.name == "matplotlib.pyplot" for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and (
            node.module == "matplotlib.pyplot"
            or (node.module == "matplotlib" and any(alias.name == "pyplot" for alias in node.names))
        ):
            return True
    return False


def test_data_qc_does_not_import_pyplot():
    root = pathlib.Path(aind_behavior_vr_foraging.data_qc.__file__).parent
    offenders = [str(path.relative_to(root)) for path in root.rglob("*.py") if _imports_pyplot(path)]
    assert not offenders, f"Build figures with matplotlib.figure.Figure, not pyplot: {offenders}"
