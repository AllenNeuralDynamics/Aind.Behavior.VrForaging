# Patches and sites

## Site sequence

When a patch is selected, the task logic emits `ActivePatch` and starts building corridor at the
mouse's current position:

1. one **InterPatch** site: the stretch between patches, usually without odor
2. one **InterSite** (a gap)
3. a **RewardSite** + **InterSite** pair, repeated, with each new pair created as the mouse reaches the
   end of the previous one
4. once the patch has ended, an optional **PostPatch** site

<figure class="diagram">
<svg viewBox="0 0 760 90" role="img" aria-label="Site order inside a patch">
  <g transform="translate(20,16)">
    <rect class="s-InterPatch" width="130" height="40"/><text x="65" y="25" text-anchor="middle">InterPatch</text>
    <rect class="s-InterSite" x="130" width="50" height="40"/>
    <rect class="s-RewardSite" x="180" width="110" height="40"/><text x="235" y="25" text-anchor="middle">RewardSite</text>
    <rect class="s-InterSite" x="290" width="60" height="40"/><text x="320" y="25" text-anchor="middle" class="small">Inter</text>
    <text x="400" y="25" text-anchor="middle" class="small">… repeat …</text>
    <rect class="s-PostPatch" x="450" width="130" height="40"/><text x="515" y="25" text-anchor="middle">PostPatch</text>
  </g>
  <text class="small" x="470" y="78">(optional)</text>
</svg>
<figcaption>Order of sites inside one patch.</figcaption>
</figure>

Each site's **length** is drawn independently from its generator's `length_distribution`, so patches
differ in size even when the configuration is the same. Each generator also carries a
`render_specification` (visual contrast) and an optional `treadmill_specification` (e.g. friction).

```python
from aind_behavior_vr_foraging import task_logic as tl

sites = tl.PatchVirtualSitesGenerator(
    inter_patch=tl.VirtualSiteGenerator(label=tl.VirtualSiteLabels.INTERPATCH,
                                        length_distribution=...),  # cm
    inter_site=tl.VirtualSiteGenerator(label=tl.VirtualSiteLabels.INTERSITE, ...),
    reward_site=tl.VirtualSiteGenerator(label=tl.VirtualSiteLabels.REWARDSITE, ...),
    post_patch=None,  # no PostPatch
)
```

## Odor and state index

A patch is defined once in the environment and can be visited many times. Its `state_index` is its
identity: the Markov chain and sequence samplers pick patches by `state_index`, and reward state is
tracked per `state_index`.

`odor_specification` is a list of concentrations, one per olfactometer channel (`[0, 1, 0]` = channel 1
at full concentration). The odor is delivered while the mouse is in the patch's sites, which is how
the animal can tell patches apart.

## Choosing the next patch


- [`MarkovEnvironment`][aind_behavior_vr_foraging.task_logic.MarkovEnvironment]: the row
  `transition_matrix[current]` gives the probabilities for the next patch. With the identity matrix the
  mouse stays in the same patch type forever (this is what `examples/task_patch_foraging.py` does).
- [`SequenceEnvironment`][aind_behavior_vr_foraging.task_logic.SequenceEnvironment]: walks through
  `patch_indices` using `sampling_mode`.

!!! info "Where this lives in code"
    - Site generation: [`src/Extensions/TaskLogic.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/TaskLogic.bonsai) (`WithinBlockLogic`), [`AddInterPatchSite.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/AddInterPatchSite.bonsai),
      [`AddGapSite.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/AddGapSite.bonsai), [`AddRewardSite.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/AddRewardSite.bonsai), [`AddPostPatchSite.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/AddPostPatchSite.bonsai), [`CreateSite.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/CreateSite.bonsai)
    - Next patch: [`src/Extensions/EnvironmentSampler.cs`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/EnvironmentSampler.cs)
    - Rendering: [`src/Extensions/CorridorFactory.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/CorridorFactory.bonsai)
