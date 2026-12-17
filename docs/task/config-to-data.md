# From config to data

Each mechanism on the previous pages leaves a trace in the dataset. Software events live under
`behavior/SoftwareEvents/` (the full layout is in the [Data Contract](../dataset.md)).

!!! warning "Timing"
    Software event timestamps are low precision. For alignment to physiology, use the Harp device
    streams (e.g. `HarpBehavior`, `HarpLickometer`, `HarpTreadmill`).

| Mechanism | Configured by | Event(s) | When it's emitted |
|---|---|---|---|
| Block change | `BlockStructure`, `Block` | `Block` | a new block starts (logs the block's spec) |
| Patch selection | `MarkovEnvironment` / `SequenceEnvironment` | `ActivePatch` | the next patch is chosen, **before** its InterPatch is built |
| Corridor | `PatchVirtualSitesGenerator` | `ActiveSite`, `VisualCorridorSpecs` | the mouse enters a site / corridor geometry is updated |
| Odor | `Patch.odor_specification` | `ArmOdor` | an odor site is instantiated |
| Stop / choice | `OperantLogic.stop_duration`, `PositionControl.velocity_threshold` | `ChoiceFeedback` | a stop is held long enough inside a reward site |
| Delay / lick outcome | `delay`, `grace_distance_threshold`, `time_to_collect_reward` | `WaitRewardOutcome`, `WaitLickOutcome` | the delay / lick window resolves (success or abort) |
| Reward | `RewardSpecification` | `PatchStateAtReward`, `GiveReward` | right before the draw / the outcome (`null` = not rewarded, `0.0` = delivered but zero) |
| Patch dynamics | reward functions | `PatchState` (also `PatchRewardAmount`, `PatchRewardProbability`, `PatchRewardAvailable`) | a patch's state changes |
| Leaving a patch | `patch_terminators` | `PatchTermination` | a terminator fires |
| Updaters | `task_parameters.updaters` | `UpdaterStopDurationOffset`, `UpdaterRewardDelayOffset`, `UpdaterStopVelocityThreshold` | after each `GiveReward` |
| Manual reward | (operator) | `ForceGiveReward` | the experimenter delivers a reward by hand |

The exact configuration that produced a session is saved alongside the data (`InputSchemas`:
`TaskLogic`, `Rig`, `Session`), so you can always replay a session's rules against its events.

## Example event sequence

A typical rewarded visit to a reward site produces, in order:

```text
ActiveSite        {label: "RewardSite", ...}
ChoiceFeedback
WaitRewardOutcome {success}
WaitLickOutcome   {success}      # operant sites only
PatchStateAtReward {amount, probability, available}
GiveReward        5.0
PatchState        {available: 45, ...}   # if a reward function reacts to OnReward
ActiveSite        {label: "InterSite", ...}
```

A **rejection** is a `RewardSite` `ActiveSite` followed by the next `ActiveSite` with no
`ChoiceFeedback` in between.

!!! info "Where this lives in code"
    - Stream definitions: `src/packages/aind_behavior_vr_foraging/src/aind_behavior_vr_foraging/data_contract/`
    - Event emission: `src/Extensions/Logging.bonsai` and the workflows named on each page
