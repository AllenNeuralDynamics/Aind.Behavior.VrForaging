using Bonsai;
using System;
using System.ComponentModel;
using System.Numerics;
using System.Reactive.Linq;
using AllenNeuralDynamics.Core.Design;
using Hexa.NET.ImGui;
using ImGui = Hexa.NET.ImGui.ImGui;

public enum RigControlKind
{
    RunCalibration,
    OpenValves,
    CloseValves,
    TriggerAudio,
    ForceReward
}

public class RigControlCommand
{
    public RigControlCommand(RigControlKind kind, TimeSpan interval, int openingTimeMs, int repeats)
    {
        Kind = kind;
        Interval = interval;
        OpeningTimeMs = openingTimeMs;
        Repeats = repeats;
    }

    public RigControlKind Kind { get; private set; }

    public TimeSpan Interval { get; private set; }

    public int OpeningTimeMs { get; private set; }

    public int Repeats { get; private set; }

    public override string ToString()
    {
        return Kind.ToString();
    }
}

// Shared drawing loop: one ID scope per subscription, one command per press.
static class RigControlLoop
{
    public static IObservable<RigControlCommand> Run<TTickSource>(IObservable<TTickSource> frames, Func<bool> visible, Func<RigControlKind?> draw, Func<RigControlKind, RigControlCommand> create)
    {
        return Observable.Defer(() =>
        {
            var scope = ImGuiWidgets.NewScopeId();
            return Observable.Create<RigControlCommand>(observer => frames.Subscribe(_ =>
            {
                ImGuiDpi.Apply();
                if (!visible()) return;
                ImGui.PushID(scope);
                RigControlKind? pressed = null;
                try { pressed = draw(); }
                finally { ImGui.PopID(); }
                if (pressed.HasValue) observer.OnNext(create(pressed.Value));
            }, observer.OnError, observer.OnCompleted));
        });
    }

    public static Vector2 ButtonSize(int perRow)
    {
        var spacing = ImGuiDpi.Px(8f);
        var width = ImGui.GetContentRegionAvail().X;
        return new Vector2((width - spacing * (perRow - 1)) / perRow, Math.Max(ImGui.GetFrameHeight() * 1.4f, ImGuiDpi.Px(32f)));
    }
}

[Combinator]
[Description("Draws the rig shortcut buttons (reward, sound) on every frame tick. Emits a RigControlCommand per press. Add new shortcuts to RigControlKind and to Draw.")]
[WorkflowElementCategory(ElementCategory.Combinator)]
public class RigShortcutsVisualizer
{
    public RigShortcutsVisualizer()
    {
        Visible = true;
        Enabled = true;
    }

    [Description("Whether the buttons are drawn.")]
    public bool Visible { get; set; }

    [Description("Whether the buttons can be pressed. Map it from EnableExperimentUI. The reward button ignores this and is always enabled.")]
    public bool Enabled { get; set; }

    public IObservable<RigControlCommand> Process<TTickSource>(IObservable<TTickSource> frames)
    {
        return RigControlLoop.Run(frames, () => Visible, Draw,
            kind => new RigControlCommand(kind, TimeSpan.Zero, 0, 0));
    }

    RigControlKind? Draw()
    {
        RigControlKind? pressed = null;
        var size = RigControlLoop.ButtonSize(2);
        // Always enabled, even while the task runs.
        if (ImGuiWidgets.ColoredButton("Give reward##RigReward", ImGuiWidgets.Primary, size)) pressed = RigControlKind.ForceReward;
        ImGui.SameLine();

        // Everything else locks while the task runs. Add new buttons inside this block.
        ImGui.BeginDisabled(!Enabled);
        if (ImGui.Button("Play sound##RigAudio", size)) pressed = RigControlKind.TriggerAudio;
        ImGui.EndDisabled();
        return pressed;
    }
}

[Combinator]
[Description("Draws the valve calibration (settings, Run calibration, Open/Close valves) on every frame tick. Emits a RigControlCommand per press, carrying the settings.")]
[WorkflowElementCategory(ElementCategory.Combinator)]
public class ValveCalibrationVisualizer
{
    public ValveCalibrationVisualizer()
    {
        Visible = true;
        Enabled = true;
        IntervalSeconds = 0.5f;
        OpeningTimeMs = 100;
        Repeats = 200;
    }

    [Description("Whether the calibration is drawn.")]
    public bool Visible { get; set; }

    [Description("Whether the controls can be pressed. Map it from EnableExperimentUI.")]
    public bool Enabled { get; set; }

    [Description("Whether the valves are open. Map it from ValveFlushState.")]
    public bool ValvesOpen { get; set; }

    [Category("ValveCalibration")]
    [Description("The time between valve openings, in seconds.")]
    public float IntervalSeconds { get; set; }

    [Category("ValveCalibration")]
    [Description("How long the valve opens each time, in milliseconds.")]
    public int OpeningTimeMs { get; set; }

    [Category("ValveCalibration")]
    [Description("How many times the valve opens.")]
    public int Repeats { get; set; }

    public IObservable<RigControlCommand> Process<TTickSource>(IObservable<TTickSource> frames)
    {
        return RigControlLoop.Run(frames, () => Visible, Draw,
            kind => new RigControlCommand(kind, TimeSpan.FromSeconds(IntervalSeconds), OpeningTimeMs, Repeats));
    }

    RigControlKind? Draw()
    {
        RigControlKind? pressed = null;
        var size = RigControlLoop.ButtonSize(2);
        var fieldWidth = Math.Max(ImGuiDpi.Px(60f), ImGui.GetContentRegionAvail().X * 0.4f);
        ImGui.BeginDisabled(!Enabled);
        var interval = IntervalSeconds;
        ImGui.SetNextItemWidth(fieldWidth);
        if (ImGui.InputFloat("Interval (s)##RigInterval", ref interval, 0.1f, 1f, "%.2f")) IntervalSeconds = Math.Max(0.01f, interval);
        var opening = OpeningTimeMs;
        ImGui.SetNextItemWidth(fieldWidth);
        if (ImGui.InputInt("Opening time (ms)##RigOpening", ref opening, 10, 100)) OpeningTimeMs = Math.Max(1, opening);
        var repeats = Repeats;
        ImGui.SetNextItemWidth(fieldWidth);
        if (ImGui.InputInt("Repeats##RigRepeats", ref repeats, 10, 100)) Repeats = Math.Max(1, repeats);

        if (ImGui.Button("Run calibration##RigCalibrate", size)) pressed = RigControlKind.RunCalibration;
        ImGuiWidgets.Tooltip("Opens the valve Repeats times. Shift+Q stops it.");
        ImGui.SameLine();
        var open = ValvesOpen;
        if (ImGuiWidgets.ColoredButton((open ? "Close valves" : "Open valves") + "##RigFlush",
            open ? ImGuiWidgets.Danger : ImGuiWidgets.CardColor, size))
        {
            pressed = open ? RigControlKind.CloseValves : RigControlKind.OpenValves;
        }
        ImGui.EndDisabled();
        return pressed;
    }
}

[Combinator]
[Description("Keeps only the RigControlCommand values of the given kind.")]
[WorkflowElementCategory(ElementCategory.Combinator)]
public class RigControlOfKind
{
    public RigControlKind Kind { get; set; }

    public IObservable<RigControlCommand> Process(IObservable<RigControlCommand> source)
    {
        var kind = Kind;
        return source.Where(command => command.Kind == kind);
    }
}

[Combinator]
[Description("Emits the calibration command Repeats times, one Interval apart, so each emission opens the valve once.")]
[WorkflowElementCategory(ElementCategory.Combinator)]
public class ValveCalibrationTicks
{
    public IObservable<RigControlCommand> Process(IObservable<RigControlCommand> source)
    {
        return source.SelectMany(command => Observable.Interval(command.Interval)
            .Take(command.Repeats)
            .Select(_ => command));
    }
}
