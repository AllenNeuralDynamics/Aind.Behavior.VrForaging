# Leaving patches and blocks

## Patch terminators

A patch keeps generating RewardSite + InterSite pairs until one of its **terminators** fires. Each
terminator draws its threshold (`count`) once when the patch starts and counts from that moment.

| Terminator | Fires when the patch has seen ≥ `count` of… |
|---|---|
| [`PatchTerminatorOnRejection`][aind_behavior_vr_foraging.task_logic.PatchTerminatorOnRejection] | reward sites passed **without stopping** (cumulative, not consecutive) |
| [`PatchTerminatorOnChoice`][aind_behavior_vr_foraging.task_logic.PatchTerminatorOnChoice] | choices |
| [`PatchTerminatorOnReward`][aind_behavior_vr_foraging.task_logic.PatchTerminatorOnReward] | reward outcomes, **including unrewarded ones** |
| [`PatchTerminatorOnRewardSite`][aind_behavior_vr_foraging.task_logic.PatchTerminatorOnRewardSite] | reward sites entered |
| [`PatchTerminatorOnTime`][aind_behavior_vr_foraging.task_logic.PatchTerminatorOnTime] | seconds |
| [`PatchTerminatorOnDistance`][aind_behavior_vr_foraging.task_logic.PatchTerminatorOnDistance] | cm travelled |


When a terminator fires, the task logs `PatchTermination` and adds the PostPatch site (if any).
It then checks the block end conditions and samples the next patch.

!!! example "Classic patch-leaving"
    `PatchTerminatorOnRejection(count=1)` means *the patch ends the first time the mouse runs
    past a reward site.* Leaving is under the animal's control, which is what you want for
    marginal-value-theorem style experiments.

## Blocks

A [`Block`][aind_behavior_vr_foraging.task_logic.Block] pairs an environment with **end conditions**.
They are checked once per patch, after it ends, and the block ends if **any** of them is met:

| Condition | Counts since the block started |
|---|---|
| [`BlockEndConditionDuration`][aind_behavior_vr_foraging.task_logic.BlockEndConditionDuration] | seconds |
| [`BlockEndConditionDistance`][aind_behavior_vr_foraging.task_logic.BlockEndConditionDistance] | cm |
| [`BlockEndConditionReward`][aind_behavior_vr_foraging.task_logic.BlockEndConditionReward] | rewarded outcomes |
| [`BlockEndConditionChoice`][aind_behavior_vr_foraging.task_logic.BlockEndConditionChoice] | choices |
| [`BlockEndConditionPatchCount`][aind_behavior_vr_foraging.task_logic.BlockEndConditionPatchCount] | patches visited |

[`BlockStructure.sampling_mode`][aind_behavior_vr_foraging.task_logic.BlockStructure] runs the blocks
`Sequential`ly or in `Random` order. When the list runs out, it starts over. Each new block
re-samples every patch's state (amount, probability, available) and logs `Block`.

!!! info "Where this lives in code"
    - Terminators: [`src/Extensions/PatchTerminationLogic.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/PatchTerminationLogic.bonsai)
    - Block transitions: [`src/Extensions/SolveBlockTransitions.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/SolveBlockTransitions.bonsai)
    - Patch loop (where the checks happen): [`src/Extensions/TaskLogic.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/TaskLogic.bonsai)
