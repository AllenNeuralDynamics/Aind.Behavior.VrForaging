# Stopping and reward

A **RewardSite** is where the mouse can attempt to harvest. In VR Foraging, a harvest attempt is a **stop**.
The rules come from the patch's [`RewardSpecification`][aind_behavior_vr_foraging.task_logic.RewardSpecification]
and its [`OperantLogic`][aind_behavior_vr_foraging.task_logic.OperantLogic].

## Reward site sequence

<figure class="diagram">
<svg viewBox="0 0 760 96" role="img" aria-label="What the mouse does at a reward site. Moving away during the wait aborts it."><defs><marker id="dg-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" style="fill:var(--dg-muted)"/></marker></defs><rect class="box" x="20.0" y="20" width="150" height="56" rx="6"/><text x="95.0" y="48.0" text-anchor="middle">Stop</text><text class="small" x="95.0" y="66.0" text-anchor="middle">stop_duration</text><rect class="box" x="210.0" y="20" width="150" height="56" rx="6"/><text x="285.0" y="48.0" text-anchor="middle">Wait</text><text class="small" x="285.0" y="66.0" text-anchor="middle">delay</text><line class="arrow" x1="172.0" y1="48.0" x2="206.0" y2="48.0"/><rect class="box" x="400.0" y="20" width="150" height="56" rx="6"/><text x="475.0" y="48.0" text-anchor="middle">Lick</text><text class="small" x="475.0" y="66.0" text-anchor="middle">if operant</text><line class="arrow" x1="362.0" y1="48.0" x2="396.0" y2="48.0"/><rect class="box" x="590.0" y="20" width="150" height="56" rx="6"/><text x="665.0" y="48.0" text-anchor="middle">Draw</text><text class="small" x="665.0" y="66.0" text-anchor="middle">probability</text><line class="arrow" x1="552.0" y1="48.0" x2="586.0" y2="48.0"/></svg>
<figcaption>What the mouse does at a reward site. Moving away during the wait aborts it.</figcaption>
</figure>

<figure class="diagram">
<svg viewBox="0 0 760 250" role="img" aria-label="Speed at a reward site with threshold, choice tone and reward">
  <rect class="s-RewardSite" x="120" y="24" width="560" height="140" opacity=".15"/>
  <text class="small" x="126" y="38">inside RewardSite</text>
  <line class="grid" x1="60" y1="164" x2="740" y2="164"/>
  <line class="grid" x1="60" y1="24" x2="60" y2="164"/>
  <text class="small" x="12" y="34">speed</text><text class="small" x="700" y="180">time →</text>
  <line x1="60" y1="118" x2="740" y2="118" style="stroke:var(--dg-muted)" stroke-dasharray="5 4"/>
  <text class="small" x="636" y="112">velocity_threshold</text>
  <path class="curve" d="M60,52 L150,52 C190,52 205,100 230,118 C245,130 255,140 275,142 L560,142 C600,142 615,60 660,52 L740,52"/>
  <g style="stroke:var(--dg-fg)" stroke-width="1.5">
    <line x1="120" y1="24" x2="120" y2="200"/>
    <line x1="230" y1="24" x2="230" y2="200" stroke-dasharray="3 3"/>
    <line x1="340" y1="24" x2="340" y2="200" style="stroke:var(--dg-accent)" stroke-width="2"/>
    <line x1="500" y1="24" x2="500" y2="200" style="stroke:var(--dg-accent)" stroke-width="2"/>
  </g>
  <path d="M232,186 L338,186" class="grid" style="stroke:var(--dg-fg)"/><text class="small" x="285" y="181" text-anchor="middle">stop_duration</text>
  <path d="M342,186 L498,186" class="grid" style="stroke:var(--dg-fg)"/><text class="small" x="420" y="181" text-anchor="middle">delay</text>
  <text x="120" y="218" text-anchor="middle">site entry</text><text class="small" x="120" y="234" text-anchor="middle">ActiveSite</text>
  <text x="230" y="218" text-anchor="middle">stop</text><text class="small" x="230" y="234" text-anchor="middle">speed &lt; threshold</text>
  <text x="340" y="218" text-anchor="middle">choice tone</text><text class="small" x="340" y="234" text-anchor="middle">ChoiceFeedback</text>
  <text x="500" y="218" text-anchor="middle">reward</text><text class="small" x="500" y="234" text-anchor="middle">GiveReward</text>
  <circle class="accent" cx="500" cy="142" r="6"/>
</svg>
<figcaption>Speed while crossing a reward site. Holding the stop for stop_duration triggers the choice tone; the reward follows after the delay (plus a lick, if the site is operant).</figcaption>
</figure>

1. **Stop → choice.** The mouse must stay below `velocity_threshold` (in
   [`PositionControl`][aind_behavior_vr_foraging.task_logic.PositionControl]), inside the site, for
   `stop_duration` seconds. That locked stop is a **choice**. It emits `ChoiceFeedback` (an audio cue,
   from [`AudioControl`][aind_behavior_vr_foraging.task_logic.AudioControl]). A reward site passed
   without a choice is a **rejection**.
2. **Delay.** The reward waits `delay` seconds. The trial is aborted (no `GiveReward`) if the mouse moves
   more than `grace_distance_threshold` cm or leaves the site, or, with `abort_on_not_stop`, if it simply
   starts moving.
3. **Collection.** If `is_operant`, the mouse must lick within `time_to_collect_reward`. Otherwise
   (Pavlovian) the reward is delivered without a lick.
4. **Outcome.** A reward is delivered with probability `probability`. The volume is
   `min(amount, available)`. `GiveReward` is logged with the volume, or `null` when the draw fails.

!!! note "Delivering a reward does not deplete the patch by itself"
    `available` only goes down if you add a reward function that does it (e.g. `OnReward` with a
    negative rate). See [Depletion and replenishment](depletion.md).

## Patch state

Every patch has three numbers, sampled from the `RewardSpecification` when each block starts:

| Field | Meaning |
|---|---|
| `amount` | volume (µL) of one reward |
| `probability` | chance that a choice is rewarded |
| `available` | total volume (µL) left in the patch; caps `amount` |

These three numbers are what reward functions change. They're logged as `PatchState`, and as
`PatchStateAtReward` right before each draw.

```python
tl.RewardSpecification(
    amount=tl.scalar_value(5),  # µL per reward
    probability=tl.scalar_value(0.9),
    available=tl.scalar_value(50),  # µL in the patch
    delay=...,  # distribution, s
    operant_logic=tl.OperantLogic(
        is_operant=True,
        stop_duration=tl.scalar_value(0.5),
        time_to_collect_reward=2,
        grace_distance_threshold=10,
    ),
)
```

!!! info "Where this lives in code"
    - [`src/Extensions/InstantiateSite.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/InstantiateSite.bonsai) (`RewardControl`: `CheckStop`, `WaitDelay`, `WaitForLick`, `DetermineReward`)
    - Stopped/velocity filter: [`src/Extensions/PositionControl.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/PositionControl.bonsai)
    - Valve, audio and lick handling: [`src/Extensions/OperationControl.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/OperationControl.bonsai)
