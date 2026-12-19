import functools
import logging
import os
import typing as t
from pathlib import Path

from aind_behavior_vr_foraging import __semver__

if t.TYPE_CHECKING:
    from contraqctor.contract import ContractVersions

    from . import v0_4_0, v0_5_0, v0_6_0, v1

    AnyVrForagingDataset: t.TypeAlias = (
        v0_4_0.LegacyVrForagingDataset
        | v0_4_0.VrForagingDataset
        | v0_5_0.VrForagingDataset
        | v0_6_0.VrForagingDataset
        | v1.VrForagingDataset
    )

logger = logging.getLogger(__name__)


@functools.cache
def _versions() -> "ContractVersions[AnyVrForagingDataset]":
    """The contract of each dataset version; the contract modules are imported on first use."""
    from contraqctor.contract import ContractVersions

    from . import v0_4_0, v0_5_0, v0_6_0, v1

    # The version is read from the task logic file (``version``, else ``schema_version`` in
    # datasets before 0.4) through each contract's metadata; v1 is registered first so that its
    # ``tasklogic_output.json`` (else ``tasklogic_input.json``) is tried first.
    versions = ContractVersions["AnyVrForagingDataset"]()
    versions.register(">=1,<2", v1.VrForagingDataset)
    versions.register(">=0.6,<0.7", v0_6_0.VrForagingDataset)
    versions.register(">=0.5,<0.6", v0_5_0.VrForagingDataset)
    versions.register(">=0.4,<0.5", v0_4_0.VrForagingDataset)
    # Versions before 0.4 have no dedicated contract; they are loaded with the v0.4 contract, with
    # the devices those rigs did not have made optional, as a best effort.
    versions.register("<0.4", v0_4_0.LegacyVrForagingDataset)
    return versions


def _is_prerelease(version: str) -> bool:
    """Whether a semantic version has a pre-release suffix (False when it is not a semantic version)."""
    import semver

    try:
        return semver.Version.parse(version).prerelease is not None
    except ValueError:
        return False


def _warn_best_effort(version: str) -> None:
    """Warn when a version is loaded on a best-effort basis (pre-0.4, or a 1.x pre-release)."""
    from contraqctor.contract.versions import release_version

    release = release_version(version)
    if release.major == 0 and release.minor < 4:
        logger.warning(
            "Version %s does not have a dedicated data contract. Loading it with the v0.4 contract "
            "as a best-effort attempt.",
            version,
        )
    elif release.major == 1 and _is_prerelease(version):
        logger.warning(
            "Version %s is a pre-release version. This will be considered a best-effort attempt to load the dataset.",
            version,
        )


def dataset(path: os.PathLike, version: str | None = None) -> "AnyVrForagingDataset":
    """
    Loads the dataset for the Aind VR Foraging project from a specified version.

    Args:
        path (os.PathLike): The path to the dataset root directory.
        version (str, optional): The version of the dataset to load. If not provided, it will be inferred from the dataset or default to the package version.

    Returns:
        The data contract of that version, rooted at `path`.

    Raises:
        contraqctor.contract.UnsupportedVersionError: If no contract supports the version (a ``ValueError``).
    """
    versions = _versions()
    if version is None:
        version = versions.infer_version(path)
        if version is None:
            logger.warning(
                "Could not infer dataset version from path: %s. Defaulting to package version: %s",
                path,
                __semver__,
            )
            version = __semver__
    _warn_best_effort(version)
    return versions.open(Path(path), version=version)


def render_dataset(version: str = __semver__) -> str:
    """Renders the dataset as a tree-like structure for visualization."""
    from contraqctor.contract import describe_contract
    from contraqctor.contract.render import to_html

    return to_html(describe_contract(_versions().resolve(version), check_presence=False))
