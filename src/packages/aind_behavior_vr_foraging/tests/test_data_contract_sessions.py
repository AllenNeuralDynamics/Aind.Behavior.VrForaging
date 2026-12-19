"""Integration tests: load real sessions with ``dataset(path)``.

Every folder under ``$VRFORAGING_TEST_DATA`` is one session and one test. The tests are skipped
when the variable is not set or the folder does not exist. Run them with::

    VRFORAGING_TEST_DATA=/path/to/aind-open-data uv run pytest -m integration

Each session must pick the expected contract and load with no errors other than the ones listed
for it in ``ALLOWED_ERRORS``; an allowed error that no longer occurs fails too, so the list stays
accurate.
"""

import io
import os
import pathlib
from dataclasses import dataclass, field

import pytest

pytest.importorskip("contraqctor")

import rich.console
from contraqctor.contract import ContractVersions, print_contract

from aind_behavior_vr_foraging.data_contract import dataset, versions

pytestmark = pytest.mark.integration

DATA_ENV = "VRFORAGING_TEST_DATA"


@dataclass(frozen=True)
class Expected:
    """What a session must load as."""

    version: str
    """The version read from the session's task logic file."""
    contract: str
    """``module:Class`` of the contract picked for it."""
    allowed_errors: dict[str, str] = field(default_factory=dict)
    """Streams (``resolved_name`` without the dataset class) allowed to fail, with the reason."""


_NO_VIDEO = "camera with no video file: the test data excludes *.mp4/*.avi/*.mkv"

_V06_CAMERAS = {
    "BehaviorVideos::FaceCamera": _NO_VIDEO,
    "BehaviorVideos::FrontCamera": _NO_VIDEO,
    "BehaviorVideos::SideCamera": _NO_VIDEO,
}

_CLOCK_GENERATOR_FW_1_1 = (
    "register added in TimestampGeneratorGen3 firmware 1.2; the device ran firmware 1.1 and the 1.1 "
    "device.yml does not parse with the current Harp schema, so the contract pins the 1.2 one"
)

_PRE_0_4 = {
    "Behavior::HarpBehavior::EncoderMode": "not in the read dump of this firmware (3.2) on pre-0.4 rigs",
    "Behavior::HarpOlfactometer::MimicEndvalve0": "not in the read dump of this firmware (1.1) on pre-0.4 rigs",
    "Behavior::HarpOlfactometer::MimicEndvalve1": "not in the read dump of this firmware (1.1) on pre-0.4 rigs",
    "Behavior::HarpClockGenerator::Timer": _CLOCK_GENERATOR_FW_1_1,
    "Behavior::HarpClockGenerator::TimerFrequency": _CLOCK_GENERATOR_FW_1_1,
    "BehaviorVideos": "pre-0.4 sessions have no behavior-videos folder",
}

_TREADMILL_EARLY_FW = (
    "register declared by every published treadmill device.yml but absent from this early firmware's read dump"
)

EXPECTED: dict[str, Expected] = {
    "707349_2024-04-09_10-02-40": Expected("0.2.0", "v0_4_0:LegacyVrForagingDataset", _PRE_0_4),
    "716458_2024-05-13_09-03-55": Expected("0.3.0", "v0_4_0:LegacyVrForagingDataset", _PRE_0_4),
    "behavior_754559_2024-08-26_09-24-17": Expected(
        "0.4.0",
        "v0_4_0:VrForagingDataset",
        {
            "Behavior::HarpClockGenerator::Timer": _CLOCK_GENERATOR_FW_1_1,
            "Behavior::HarpClockGenerator::TimerFrequency": _CLOCK_GENERATOR_FW_1_1,
            "Behavior::HarpTreadmill::ResetTareSensors": _TREADMILL_EARLY_FW,
            "Behavior::HarpTreadmill::EnableTorqueLimit": _TREADMILL_EARLY_FW,
            "Behavior::HarpTreadmill::TorqueLimitState": _TREADMILL_EARLY_FW,
            "BehaviorVideos::FaceCamera": _NO_VIDEO,
            "BehaviorVideos::SideCamera": _NO_VIDEO,
        },
    ),
    "behavior_815103_2025-11-05_22-52-21": Expected("0.6.1", "v0_6_0:VrForagingDataset", _V06_CAMERAS),
    "behavior_815103_2025-11-24_22-54-13": Expected("0.6.2", "v0_6_0:VrForagingDataset", _V06_CAMERAS),
    "behavior_808728_2025-12-10_20-40-41": Expected("0.6.3", "v0_6_0:VrForagingDataset", _V06_CAMERAS),
    "behavior_815103_2025-12-06_19-55-41": Expected("0.6.3", "v0_6_0:VrForagingDataset", _V06_CAMERAS),
    "815103_2026-02-09_22-01-14": Expected("0.6.4", "v0_6_0:VrForagingDataset", _V06_CAMERAS),
    "841299_2026-05-07_19-32-56": Expected("0.6.7", "v0_6_0:VrForagingDataset", _V06_CAMERAS),
}


def _data_dir() -> pathlib.Path | None:
    value = os.environ.get(DATA_ENV)
    if not value:
        return None
    path = pathlib.Path(value)
    return path if path.is_dir() else None


def _sessions() -> list[pathlib.Path]:
    root = _data_dir()
    if root is None:
        return []
    return sorted(p for p in root.iterdir() if p.is_dir())


_SESSIONS = _sessions()


@pytest.mark.skipif(not _SESSIONS, reason=f"set {DATA_ENV} to a folder of VrForaging sessions")
@pytest.mark.parametrize("session", _SESSIONS, ids=[p.name for p in _SESSIONS])
def test_session_loads(session: pathlib.Path):
    expected = EXPECTED.get(session.name)
    assert expected is not None, f"No expectations recorded for session '{session.name}'; add it to EXPECTED."

    assert versions.infer_version(session) == expected.version
    reversed_versions = ContractVersions(*reversed(versions.ranges), prerelease=versions.prerelease)
    assert reversed_versions.infer_version(session) == expected.version  # the order of the ranges does not matter
    assert reversed_versions.resolve(expected.version) is versions.resolve(expected.version)
    ds = dataset(session)
    contract = f"{type(ds).__module__.rsplit('.', 1)[-1]}:{type(ds).__name__}"
    assert contract == expected.contract
    # Only sessions before 0.4 are opened with a best-effort contract.
    assert (ds.best_effort is not None) == (type(ds).__name__ == "LegacyVrForagingDataset")

    ds.load_all()
    errors = {
        error.data_stream.resolved_name.split("::", 1)[1]: f"{type(error.exception).__name__}: {error.exception}"
        for error in ds.collect_errors()
    }
    unexpected = {name: message for name, message in errors.items() if name not in expected.allowed_errors}
    assert unexpected == {}, "Unexpected load errors"
    no_longer_failing = sorted(set(expected.allowed_errors) - set(errors))
    assert no_longer_failing == [], "Allowed errors that no longer occur; remove them from EXPECTED"

    description = ds.describe()
    assert description["metadata"] is not None and description["version"] == type(ds).version
    assert description["best_effort"] == ds.best_effort
    console = rich.console.Console(file=io.StringIO(), width=200, color_system=None)
    print_contract(ds, console=console)
    assert type(ds).__name__ in console.file.getvalue()  # type: ignore[attr-defined]
