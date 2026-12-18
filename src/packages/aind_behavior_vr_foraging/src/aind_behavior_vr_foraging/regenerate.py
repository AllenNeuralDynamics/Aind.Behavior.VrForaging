from pathlib import Path
from typing import Union

import pydantic
from aind_behavior_services.schema import BonsaiSgenSerializers, convert_pydantic_to_bonsai
from aind_behavior_services.session import Session

import aind_behavior_vr_foraging.rig
import aind_behavior_vr_foraging.task_logic

SCHEMA_ROOT = Path("./schema/")
EXTENSIONS_ROOT = Path("./src/Extensions/")
SPRIG_CONFIG = Path("./sprig.toml")
NAMESPACE_PREFIX = "AindVrForagingDataSchema"


def main():
    from sprig.codegen.cli import generate as generate_sprig_protocols

    models = [
        aind_behavior_vr_foraging.task_logic.AindVrForagingTaskLogic,
        aind_behavior_vr_foraging.rig.AindVrForagingRig,
        Session,
        aind_behavior_vr_foraging.task_logic.VirtualSite,
        aind_behavior_vr_foraging.task_logic.VisualCorridor,
    ]
    model = pydantic.RootModel[Union[tuple(models)]]

    convert_pydantic_to_bonsai(
        model,
        model_name="aind_behavior_vr_foraging",
        root_element="Root",
        cs_namespace=NAMESPACE_PREFIX,
        json_schema_output_dir=SCHEMA_ROOT,
        cs_output_dir=EXTENSIONS_ROOT,
        cs_serializer=[BonsaiSgenSerializers.JSON],
    )

    if generate_sprig_protocols(SPRIG_CONFIG, check=False) != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
