"""Data contracts of VrForaging datasets, one per format version.

``dataset(path, version=None)`` opens a session with the contract for its version, read from the
task logic file; without one, the latest contract is used (with a warning).
"""

from contraqctor.contract import ContractVersions
from contraqctor.contract.render import to_html

from . import v0_4_0, v0_5_0, v0_6_0, v1

versions = ContractVersions[
    v1.VrForagingDataset
    | v0_6_0.VrForagingDataset
    | v0_5_0.VrForagingDataset
    | v0_4_0.VrForagingDataset
    | v0_4_0.LegacyVrForagingDataset
](prerelease="warn")
# Registered newest first: the version is read from the first contract's task logic file found
# (v1: tasklogic_output.json, else tasklogic_input.json).
versions.register(">=1,<2", v1.VrForagingDataset)
versions.register(">=0.6,<0.7", v0_6_0.VrForagingDataset)
versions.register(">=0.5,<0.6", v0_5_0.VrForagingDataset)
versions.register(">=0.4,<0.5", v0_4_0.VrForagingDataset)
versions.register(
    "<0.4", v0_4_0.LegacyVrForagingDataset, best_effort="no dedicated contract; loaded with the v0.4 contract"
)

dataset = versions.open


def render_dataset(version: str | None = None) -> str:
    """Render the contract of a version (the latest by default) as an HTML tree."""
    return to_html(versions.describe(version if version is not None else versions.latest.version))
