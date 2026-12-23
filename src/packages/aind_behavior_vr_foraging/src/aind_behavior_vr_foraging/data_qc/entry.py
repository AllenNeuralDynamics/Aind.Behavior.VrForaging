"""QC entry point: run the VrForaging QC on a session and write the results into a folder.

Registered in the ``contraqctor.qc_pipelines`` entry-point group as ``vr_foraging``, so a runner can
call it without knowing this package::

    from importlib.metadata import entry_points

    (run_qc,) = [ep.load() for ep in entry_points(group="contraqctor.qc_pipelines", name="vr_foraging")]
    run_qc("/data/841299_2026-05-07_19-32-56", "/results/841299_2026-05-07_19-32-56")
"""

import logging
import os
import pathlib
import traceback

from contraqctor.contract import Dataset
from contraqctor.qc.base import Result, Status
from contraqctor.qc.results import write_results
from packaging.version import InvalidVersion, Version

from ..data_contract import v1, versions
from .data_qc import make_qc_runner

logger = logging.getLogger(__name__)

__all__ = ["run_qc"]

_V1_FROM = (0, 6)
"""Sessions from this version on are opened with the v1 contract.

The 0.6 contract stops at ``harp_olfactometer_extension``, which the QC needs, while the v1
contract reads 0.6 sessions.
"""


def _open(session: str | os.PathLike) -> Dataset:
    """Open a session: with the v1 contract from version 0.6 on, otherwise with the contract for its version.

    Args:
        session: The root folder of the session.

    Returns:
        The opened dataset.
    """
    version = versions.infer_version(session)
    if version is not None:
        try:
            release = Version(version).release
        except InvalidVersion:
            release = None
        if release is not None and _V1_FROM <= release < (1,):
            return v1.VrForagingDataset(session)
    return versions.open(session, version)


def _pipeline_error(exception: Exception) -> Result:
    """Return an ``error`` result for a QC run that could not start."""
    return Result(
        status=Status.ERROR,
        result=None,
        test_name="run_qc",
        suite_name=__name__,
        message=f"The QC could not run: {type(exception).__name__}: {exception}",
        exception=exception,
        traceback=traceback.format_exc(),
    )


def run_qc(session: str | os.PathLike, output: str | os.PathLike) -> pathlib.Path:
    """Run the VrForaging QC on a session and write the results into ``output``.

    Writes ``output/results.json`` and the artifacts in ``output/assets/``.

    If the session cannot be opened or the QC runner cannot be built, the results file holds one
    ``error`` result (group ``"pipeline"``) with the traceback instead.

    Args:
        session: The root folder of the session.
        output: The results folder on disk, for example ``<output>/<asset>``.

    Returns:
        The results folder (``output``).
    """
    folder = pathlib.Path(output)
    try:
        dataset = _open(session)
        runner = make_qc_runner(dataset)
    except Exception as exception:
        logger.exception("The QC of '%s' could not run.", session)
        return write_results({"pipeline": [_pipeline_error(exception)]}, folder)
    return write_results(runner.run_all(), folder, dataset=dataset)
