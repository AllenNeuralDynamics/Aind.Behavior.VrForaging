# Adaptive parameters and curricula

Parameters can change on two timescales: **within a session** through updaters, and **between
sessions** through curricula.

## Updaters (within a session)

`task_parameters.updaters` maps an
[`UpdaterTarget`][aind_behavior_vr_foraging.task_logic.UpdaterTarget] to a
[`NumericalUpdater`][aind_behavior_vr_foraging.task_logic.NumericalUpdater]. Each updater is applied
on **every** `GiveReward` emission (rewarded or not), using `on_success`, and clamped to
`[minimum, maximum]`.

| Target | Effect |
|---|---|
| `StopDurationOffset` | added to every site's `stop_duration`, so stops gradually have to last longer |
| `RewardDelayOffset` | added to every reward `delay` |
| `StopVelocityThreshold` | replaces the stop speed threshold, e.g. `Gain` < 1 tightens it |

This is how one session can shape a naive mouse from "any slowdown pays" towards the final
requirement. Updater values are logged as `UpdaterStopDurationOffset`, `UpdaterRewardDelayOffset`
and `UpdaterStopVelocityThreshold`.

## Curricula (across sessions)

A curriculum is a graph of **stages**. Each stage holds a complete task configuration, plus
**policies** that adjust it. After each session, metrics computed from the data decide whether the
mouse stays, moves forward, or goes back, and the next session's `task.json` is produced from the
resulting stage. Curricula are built with the
[aind-behavior-curriculum](https://github.com/AllenNeuralDynamics/aind-behavior-curriculum/)
library, which defines stages, policies and transitions.

<figure class="diagram">
<svg viewBox="0 0 760 96" role="img" aria-label="Stages of a curriculum; metrics after each session decide whether the mouse moves on."><defs><marker id="dg-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" style="fill:var(--dg-muted)"/></marker></defs><rect class="box" x="115.0" y="20" width="150" height="56" rx="6"/><text x="190.0" y="48.0" text-anchor="middle">Stage A</text><text class="small" x="190.0" y="66.0" text-anchor="middle">task + policies</text><rect class="box" x="305.0" y="20" width="150" height="56" rx="6"/><text x="380.0" y="48.0" text-anchor="middle">Stage B</text><text class="small" x="380.0" y="66.0" text-anchor="middle">task + policies</text><line class="arrow" x1="267.0" y1="48.0" x2="301.0" y2="48.0"/><rect class="box" x="495.0" y="20" width="150" height="56" rx="6"/><text x="570.0" y="53.0" text-anchor="middle">Graduated</text><line class="arrow" x1="457.0" y1="48.0" x2="491.0" y2="48.0"/></svg>
<figcaption>Stages of a curriculum; metrics after each session decide whether the mouse moves on.</figcaption>
</figure>

Every curriculum shipped with the package has its own generated page with the full stage diagram
and specification: see **[Curricula](../curricula_diagrams/index.md)**.

!!! info "Where this lives in code"
    - Updaters: [`src/Extensions/VariableUpdaters.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/VariableUpdaters.bonsai), [`src/Extensions/UpdateVariable.cs`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/UpdateVariable.cs)
    - Curricula: [`src/packages/aind_behavior_vr_foraging_curricula/src/aind_behavior_vr_foraging_curricula/<name>/`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/tree/main/src/packages/aind_behavior_vr_foraging_curricula/src/aind_behavior_vr_foraging_curricula)
      (`stages.py`, `policies.py`, `metrics.py`, `curriculum.py`)
