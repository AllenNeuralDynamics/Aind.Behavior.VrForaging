# Depletion and replenishment

Every patch keeps three numbers, its **patch state**: `amount` (µL per reward), `probability`
(chance a harvest attempt pays off) and `available` (µL left in the patch). They start from the
patch's `RewardSpecification` and stay fixed unless something changes them.

That something is a **reward function**. Depletion, replenishment, resets: they're all just reward
functions attached to a patch.

## Anatomy of a reward function

A reward function has three parts: where it applies, when it fires, and what it changes.

<figure class="diagram">
<svg viewBox="0 0 760 110" role="img" aria-label="While WHERE, every time WHEN, change WHAT">
  <rect class="box" x="10" y="20" width="230" height="62" rx="8"/>
  <text x="125" y="46" text-anchor="middle">While the mouse is…</text>
  <text class="small" x="125" y="66" text-anchor="middle">in this patch · away · always</text>
  <rect class="box" x="265" y="20" width="230" height="62" rx="8"/>
  <text x="380" y="46" text-anchor="middle">…every time…</text>
  <text class="small" x="380" y="66" text-anchor="middle">a reward · a second passes · …</text>
  <rect class="box" x="520" y="20" width="230" height="62" rx="8"/>
  <text x="635" y="46" text-anchor="middle">…change a number</text>
  <text class="small" x="635" y="66" text-anchor="middle">available − 1 · probability × 0.9 · …</text>
</svg>
<figcaption>Where (the function type) · When (the rule) · What (the update applied to amount, probability or available).</figcaption>
</figure>

| Part | In the config | Common choices |
|---|---|---|
| **Where** | the function's type | `PatchRewardFunction` (in this patch), `OutsideRewardFunction` (anywhere else) |
| **When** | `rule` | `OnReward` (after each reward), `OnTime` (per second, applied every 0.1 s) |
| **What** | `amount=` / `probability=` / `available=` | `ClampedRateFunction`: add `rate` each time, kept within `[minimum, maximum]` |

## Example: depletion with replenishment

Two reward functions on the same patch:

- *While in the patch, after every reward, `available` goes down by 1.*
- *While away, every second, `available` goes up by 1 (up to 5).*

```python
deplete = tl.PatchRewardFunction(
    rule=tl.RewardFunctionRule.ON_REWARD,
    available=tl.ClampedRateFunction(rate=tl.scalar_value(-1), minimum=0, maximum=5),
)
replenish = tl.OutsideRewardFunction(
    rule=tl.RewardFunctionRule.ON_TIME,
    available=tl.ClampedRateFunction(rate=tl.scalar_value(+1), minimum=0, maximum=5),
)
patch.reward_specification.reward_function = [deplete, replenish]
```

<figure class="diagram">
<svg viewBox="0 0 760 170" role="img" aria-label="Available reward over a visit and an absence">
  <rect class="o-1" x="60" y="20" width="250" height="120" opacity=".12"/>
  <rect class="o-1" x="520" y="20" width="220" height="120" opacity=".12"/>
  <line class="grid" x1="60" y1="140" x2="740" y2="140"/><line class="grid" x1="60" y1="20" x2="60" y2="140"/>
  <text class="small" x="14" y="30">5 µL</text><text class="small" x="40" y="144">0</text>
  <text class="small" x="150" y="160">in patch</text><text class="small" x="390" y="160">away</text><text class="small" x="600" y="160">in patch</text>
  <path class="curve" d="M60,28 L100,28 L100,52 L140,52 L140,76 L180,76 L180,100 L220,100 L220,124 L310,124 L470,28 L560,28 L560,52 L600,52 L600,76 L740,76"/>
  <g class="accent"><circle cx="100" cy="40" r="3.5"/><circle cx="140" cy="64" r="3.5"/><circle cx="180" cy="88" r="3.5"/><circle cx="220" cy="112" r="3.5"/><circle cx="560" cy="40" r="3.5"/><circle cx="600" cy="64" r="3.5"/></g>
</svg>
<figcaption>Each reward (dot) steps "available" down; while the mouse is away it climbs back to the maximum.</figcaption>
</figure>

Other designs combine the same three parts differently. For example, *probability halves
after each reward* gives a probabilistic depletion instead of a volume one.

??? note "Reference: all function types, rules and update functions"

    **Where** (function type)

    | Type | Active when |
    |---|---|
    | [`PatchRewardFunction`][aind_behavior_vr_foraging.task_logic.PatchRewardFunction] | the mouse is in this patch |
    | [`OutsideRewardFunction`][aind_behavior_vr_foraging.task_logic.OutsideRewardFunction] | the mouse is anywhere else (optionally after a `delay`) |
    | [`OnThisPatchEntryRewardFunction`][aind_behavior_vr_foraging.task_logic.OnThisPatchEntryRewardFunction] | once, each time this patch is entered (e.g. to reset) |
    | [`PersistentRewardFunction`][aind_behavior_vr_foraging.task_logic.PersistentRewardFunction] | always |

    **When** ([`RewardFunctionRule`][aind_behavior_vr_foraging.task_logic.RewardFunctionRule]):
    `OnReward`, `OnRewardAmount`, `OnChoice`, `OnTime`, `OnDistance`, `OnThisPatchEntry`,
    `OnPatchEntry`. The `…Accumulated` variants pass the running total since the function became
    active, instead of the increment.

    **What** (update functions; `v` is the current value, `tick` what the rule passes)

    | Function | New value |
    |---|---|
    | [`ClampedRateFunction`][aind_behavior_vr_foraging.task_logic.ClampedRateFunction] | `v + rate × tick`, clamped |
    | [`ClampedMultiplicativeRateFunction`][aind_behavior_vr_foraging.task_logic.ClampedMultiplicativeRateFunction] | `v × rate^tick`, clamped |
    | [`SaturatingMultiplicativeRateFunction`][aind_behavior_vr_foraging.task_logic.SaturatingMultiplicativeRateFunction] | `v × rate^tick`, jumping to a set value past a bound |
    | [`SetValueFunction`][aind_behavior_vr_foraging.task_logic.SetValueFunction] | a fresh sample of `value` |
    | [`LookupTableFunction`][aind_behavior_vr_foraging.task_logic.LookupTableFunction] | `tick` looked up in a table |
    | [`CtcmFunction`][aind_behavior_vr_foraging.task_logic.CtcmFunction] | a random jump between discrete levels |

!!! info "Where this lives in code"
    - Scoping and ticks: [`src/Extensions/PatchManagement.bonsai`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/PatchManagement.bonsai)
    - Update functions: [`src/Extensions/AindBehaviorVrForaging.cs`](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/Extensions/AindBehaviorVrForaging.cs) (`Invoke` overrides)
