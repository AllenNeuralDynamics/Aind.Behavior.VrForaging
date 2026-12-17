# How the task works

This section explains how a VR Foraging task is put together. It's for people **designing task
variants** (what will the mouse experience if I write this config?) and people **analysing data**
(what produced the events in this session?). It stays conceptual. Every field is documented in the
[Task Logic API reference](../api/task_logic.md).

## Structure of a session

The mouse runs on a treadmill in front of a screen that shows a **linear virtual corridor**. The
corridor isn't fixed in advance. The task logic builds it a few pieces ahead of the animal, by
sampling from the distributions in the task configuration.

<figure class="diagram">
<svg viewBox="0 0 760 210" role="img" aria-label="Nesting of blocks, patches and sites">
  <rect class="frame" x="10" y="10" width="740" height="190" rx="10"/><text x="26" y="34">Block</text>
  <rect class="frame" x="30" y="46" width="340" height="140" rx="8"/><text x="46" y="70">Patch</text>
  <rect class="frame" x="390" y="46" width="340" height="140" rx="8"/><text x="406" y="70">Patch</text>
  <g transform="translate(46,90)"><rect class="s-InterPatch" width="80" height="40"/><rect class="s-RewardSite" x="90" width="60" height="40"/><rect class="s-InterSite" x="160" width="40" height="40"/><rect class="s-RewardSite" x="210" width="60" height="40"/><text class="small" x="280" y="25">…</text></g>
  <g transform="translate(406,90)"><rect class="s-InterPatch" width="80" height="40"/><rect class="s-RewardSite" x="90" width="60" height="40"/><rect class="s-InterSite" x="160" width="40" height="40"/><rect class="s-RewardSite" x="210" width="60" height="40"/><text class="small" x="280" y="25">…</text></g>
  <text class="small" x="46" y="160">sites: InterPatch, RewardSite, InterSite, …</text>
</svg>
<figcaption>A session runs blocks; a block visits patches; a patch is a run of virtual sites.</figcaption>
</figure>

| Layer | What it is | Configured by |
|---|---|---|
| **Block** | A stretch of the session with one environment. It ends when an end condition is met. | [`Block`][aind_behavior_vr_foraging.task_logic.Block], [`BlockStructure`][aind_behavior_vr_foraging.task_logic.BlockStructure] |
| **Environment** | The set of patch types and the rule for choosing the next one (Markov chain or sequence). | [`MarkovEnvironment`][aind_behavior_vr_foraging.task_logic.MarkovEnvironment], [`SequenceEnvironment`][aind_behavior_vr_foraging.task_logic.SequenceEnvironment] |
| **Patch** | A foraging opportunity with an odor identity, a reward specification and rules for leaving it. | [`Patch`][aind_behavior_vr_foraging.task_logic.Patch] |
| **Virtual site** | One segment of corridor: InterPatch, InterSite, RewardSite or PostPatch. | [`PatchVirtualSitesGenerator`][aind_behavior_vr_foraging.task_logic.PatchVirtualSitesGenerator] |

The whole configuration is one [`AindVrForagingTaskLogic`][aind_behavior_vr_foraging.task_logic.AindVrForagingTaskLogic]
object, serialized as `task.json` and handed to the Bonsai workflow (`src/main.bonsai`).

## Contents

1. [Patches and sites](patches-and-sites.md): how the corridor is generated.
2. [Stopping and reward](stopping-and-reward.md): what the mouse has to do at a reward site.
3. [Depletion and replenishment](depletion.md): how a patch's reward changes over time.
4. [Leaving patches and blocks](leaving.md): terminators and block end conditions.
5. [Adaptive parameters and curricula](curricula.md): what changes within and across sessions.

!!! info "Where this lives in code"
    - DSL: [`src/packages/aind_behavior_vr_foraging/src/aind_behavior_vr_foraging/task_logic.py`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/packages/aind_behavior_vr_foraging/src/aind_behavior_vr_foraging/task_logic.py)
    - Runtime: [`src/main.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/main.bonsai) → [`src/Extensions/TaskLogic.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/TaskLogic.bonsai) (patch/site loop)
    - Examples: [`examples/task_patch_foraging.py`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/examples/task_patch_foraging.py), [`examples/task_learning_sets.py`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/examples/task_learning_sets.py), [`examples/task_mcm.py`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/examples/task_mcm.py)
