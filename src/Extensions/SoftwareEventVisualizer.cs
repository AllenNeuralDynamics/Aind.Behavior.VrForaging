using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Numerics;
using System.Reactive;
using System.Reactive.Linq;
using System.Reactive.Disposables;
using AllenNeuralDynamics.AindBehaviorServices.DataTypes;
using AllenNeuralDynamics.Core.Design;
using Bonsai;
using Hexa.NET.ImGui;
using Hexa.NET.ImPlot;

namespace AllenNeuralDynamics.VrForaging
{
    [Combinator]
    [WorkflowElementCategory(ElementCategory.Combinator)]
    [Description("Draws a rolling ethogram of software events on every frame tick. Source1 = a Tuple of the frame tick and the current timestamp; Source2 = SoftwareEvent stream.")]
    public class SoftwareEventDisplay
    {
        bool visible = true;
        [Description("Whether the ethogram is drawn.")]
        public bool Visible
        {
            get { return visible; }
            set { visible = value; }
        }

        double windowSize = 1000;
        [Description("The width of the time window, in seconds.")]
        public double WindowSize
        {
            get { return windowSize; }
            set { windowSize = value; }
        }

        float fontSize = AindImGuiStyle.FontSize;
        [Description("The font size, in pixels at 96 DPI.")]
        public float FontSize
        {
            get { return fontSize; }
            set { fontSize = value; }
        }

        public IObservable<Tuple<TTick, double>> Process<TTick>(IObservable<Tuple<TTick, double>> frames, IObservable<SoftwareEvent> data)
        {
            return Draw(frames, data, null);
        }

        // Source3 = ((velocity, timestamp), stop threshold), drawn as a line on a second y axis.
        public IObservable<Tuple<TTick, double>> Process<TTick>(IObservable<Tuple<TTick, double>> frames, IObservable<SoftwareEvent> data, IObservable<Tuple<Tuple<double, double>, double>> velocity)
        {
            return Draw(frames, data, velocity);
        }

        IObservable<Tuple<TTick, double>> Draw<TTick>(IObservable<Tuple<TTick, double>> frames, IObservable<SoftwareEvent> data, IObservable<Tuple<Tuple<double, double>, double>> velocity)
        {
            return Observable.Defer(() =>
            {
                var scopeId = ImGuiWidgets.NewScopeId();
                var series = new List<ScatterEventSeries>
                {
                    new ScatterEventSeries(new SoftwareEventBuffer("GiveReward"),     new Vector4(0.30f, 0.62f, 1.00f, 1), yPoint: 0.25f, marker: ImPlotMarker.Circle, size: 5f),
                    new ScatterEventSeries(new SoftwareEventBuffer("ChoiceFeedback"), new Vector4(1.00f, 0.38f, 0.42f, 1), yPoint: 0.75f, marker: ImPlotMarker.Diamond, size: 5f),
                    // Lick ticks use the text color of the theme (null color), so they show on dark and light panels.
                    new ScatterEventSeries(new SoftwareEventBuffer("##Lick"),         null, marker: null, size: 0.06f, yPoint: 0.5f),
                };
                var ethogramBuffer = new VirtualSiteEventBuffer();
                double latestTimestamp = 0;
                var bufferLock = new object();

                var dataSub = data.Subscribe(evt =>
                {
                    if (evt == null) return;
                    lock (bufferLock)
                    {
                        var ts = evt.Timestamp ?? 0;
                        if (ts > latestTimestamp) latestTimestamp = ts;
                        var win = WindowSize;
                        foreach (var s in series)
                        {
                            s.Buffer.TryAddEvent(evt);
                            s.Buffer.RemovePast(latestTimestamp - win);
                        }
                        ethogramBuffer.TryAddEvent(evt);
                        ethogramBuffer.RemovePast(latestTimestamp - win);
                    }
                });

                var velocityTimes = new List<double>();
                var velocityValues = new List<double>();
                double threshold = double.NaN;
                var y2Top = new double[] { double.NaN }; // eased top of the cm/s axis, kept between frames
                var velocitySub = velocity == null ? Disposable.Empty : velocity.Subscribe(v =>
                {
                    lock (bufferLock)
                    {
                        var vts = v.Item1.Item2;
                        velocityTimes.Add(vts);
                        velocityValues.Add(v.Item1.Item1);
                        threshold = v.Item2;
                        var cut = 0;
                        while (cut < velocityTimes.Count && velocityTimes[cut] < vts - WindowSize - 1) cut++;
                        if (cut > 0) { velocityTimes.RemoveRange(0, cut); velocityValues.RemoveRange(0, cut); }
                    }
                });

                return frames.Do(tick =>
                {
                    ImGuiDpi.Apply();
                    if (!Visible) return;

                    // Copy the data inside the lock, so drawing never races with new events.
                    double ts, win;
                    List<ScatterSnapshot> scatterSnaps;
                    List<EthogramEventSnapshot> ethogramSnaps;
                    double[] vx, vy;
                    double vth;
                    lock (bufferLock)
                    {
                        if (tick.Item2 > latestTimestamp) latestTimestamp = tick.Item2;
                        ts = latestTimestamp;
                        win = WindowSize;
                        scatterSnaps = series.Select(s => s.TakeSnapshot()).ToList();
                        ethogramSnaps = EthogramEventSnapshot.FromBuffer(ethogramBuffer, latestTimestamp);
                        vx = velocityTimes.ToArray();
                        vy = velocityValues.ToArray();
                        vth = threshold;
                    }

                    ImGui.PushID(scopeId);
                    ImGui.PushFont(ImGui.GetFont(), FontSize);
                    var newWindow = RenderEthogram(scatterSnaps, ethogramSnaps, ts, win, velocity == null ? null : vx, vy, vth, y2Top);
                    // Edited in the plot: the buffers keep the longer history from now on.
                    if (newWindow != win) WindowSize = newWindow;
                    ImGui.PopFont();
                    ImGui.PopID();
                }).Finally(() => { dataSub.Dispose(); velocitySub.Dispose(); });
            });
        }

        static unsafe double RenderEthogram(
            List<ScatterSnapshot> scatterSnaps,
            List<EthogramEventSnapshot> ethogramSnaps,
            double latestTimestamp,
            double windowSize,
            double[] vx,
            double[] vy,
            double threshold,
            double[] y2Top)
        {
            var axesFlags = ImPlotAxisFlags.NoHighlight | ImPlotAxisFlags.NoInitialFit | ImPlotAxisFlags.AutoFit;

            var plotPos = Vector2.Zero;
            var plotSize = Vector2.Zero;
            var plotted = false;
            if (ImPlot.BeginPlot("##Ethogram", new Vector2(-1, -1), ImPlotFlags.NoTitle | ImPlotFlags.NoMenus | ImPlotFlags.NoLegend))
            {
                plotted = true;
                ImPlot.PushStyleVar(ImPlotStyleVar.FillAlpha, 0.5f);
                ImPlot.SetupAxes("Seconds", "", axesFlags | ImPlotAxisFlags.NoLabel, axesFlags | ImPlotAxisFlags.NoDecorations);
                ImPlot.SetupAxesLimits(latestTimestamp - windowSize, latestTimestamp, 0, 1, ImPlotCond.Always);
                if (vx != null)
                {
                    // Fixed, eased limits instead of AutoFit: the axis no longer jumps with every sample,
                    // starts at 0 and keeps headroom so the trace never touches the plot edges.
                    ImPlot.SetupAxis(ImAxis.Y2, "cm/s", (axesFlags & ~ImPlotAxisFlags.AutoFit) | ImPlotAxisFlags.AuxDefault | ImPlotAxisFlags.Lock);
                    double peak = double.IsNaN(threshold) ? 1 : threshold * 2;
                    foreach (var v in vy) if (v > peak) peak = v;
                    var target = peak * 1.15;
                    if (double.IsNaN(y2Top[0]) || target > y2Top[0]) y2Top[0] = target;
                    else y2Top[0] += (target - y2Top[0]) * 0.02; // shrink slowly when the animal slows down
                    double bottom = 0;
                    foreach (var v in vy) if (v < bottom) bottom = v;
                    ImPlot.SetupAxisLimits(ImAxis.Y2, bottom - 0.05 * y2Top[0], y2Top[0], ImPlotCond.Always);
                }
                ImPlot.SetupAxisTicks(ImAxis.X1, latestTimestamp - windowSize, latestTimestamp, 2,
                    new string[] { "", "0" });  // the left label is the window box, drawn after the plot

                EthogramEventSnapshot.PlotAll(ethogramSnaps);
                ImPlot.PopStyleVar();

                if (vx != null && vx.Length > 1)
                {
                    // Velocity on the right axis, over the events; the stop threshold dashed-looking and faint.
                    ImPlot.SetAxes(ImAxis.X1, ImAxis.Y2);
                    // Threshold first, so the velocity trace passes over it: amber, dashed
                    // (pairs of points drawn as separate segments), with a small label at the right.
                    if (!double.IsNaN(threshold))
                    {
                        const int dashes = 40;
                        var tx = new double[dashes * 2];
                        var ty = new double[dashes * 2];
                        var step = windowSize / dashes;
                        for (int i = 0; i < dashes; i++)
                        {
                            tx[2 * i] = latestTimestamp - windowSize + i * step;
                            tx[2 * i + 1] = tx[2 * i] + step * 0.55;
                            ty[2 * i] = ty[2 * i + 1] = threshold;
                        }
                        var amber = new Vector4(1.00f, 0.72f, 0.20f, 0.9f);
                        ImPlot.SetNextLineStyle(amber, ImGuiDpi.Px(1.5f));
                        fixed (double* x = tx)
                        fixed (double* y = ty)
                        {
                            ImPlot.PlotLine("Stop threshold", x, y, tx.Length, ImPlotLineFlags.Segments);
                        }
                        ImPlot.PushStyleColor(ImPlotCol.InlayText, amber);
                        ImPlot.PlotText("stop", latestTimestamp, threshold, new Vector2(-ImGuiDpi.Px(18f), -ImGuiDpi.Px(8f)));
                        ImPlot.PopStyleColor();
                    }

                    // Velocity: a dark under-stroke, then a light cyan line, so it reads on any band.
                    fixed (double* x = vx)
                    fixed (double* y = vy)
                    {
                        ImPlot.SetNextLineStyle(new Vector4(0.05f, 0.06f, 0.08f, 0.7f), ImGuiDpi.Px(4f));
                        ImPlot.PlotLine("##VelocityShadow", x, y, vx.Length);
                        ImPlot.SetNextLineStyle(new Vector4(0.55f, 0.85f, 1.00f, 1f), ImGuiDpi.Px(2f));
                        ImPlot.PlotLine("Velocity", x, y, vx.Length);
                    }
                }

                // Markers last, on the event axis, so rewards, choices and licks sit in front of the trace.
                ImPlot.SetAxes(ImAxis.X1, ImAxis.Y1);
                ImPlot.PushStyleVar(ImPlotStyleVar.FillAlpha, 0.5f);
                foreach (var snap in scatterSnaps)
                    snap.Plot();
                ImPlot.PopStyleVar();
                plotPos = ImPlot.GetPlotPos();
                plotSize = ImPlot.GetPlotSize();
                ImPlot.EndPlot();
            }
            if (!plotted) return windowSize;

            // The window, in seconds, as an editable box where the "-60" tick label was.
            var boxWidth = ImGuiDpi.Px(52f);
            var after = ImGui.GetCursorScreenPos();
            // Under the left end of the axis, but never outside the window (the cell clips it).
            var left = Math.Max(ImGui.GetWindowPos().X + ImGuiDpi.Px(4f), plotPos.X - boxWidth * 0.5f);
            ImGui.SetCursorScreenPos(new Vector2(left, plotPos.Y + plotSize.Y + ImGuiDpi.Px(2f)));
            ImGui.SetNextItemWidth(boxWidth);
            var seconds = windowSize;
            ImGui.InputDouble("##EthogramWindow", ref seconds, 0, 0, "-%.0f");
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Seconds shown. Click to edit.");
            var edited = ImGui.IsItemDeactivatedAfterEdit() && !double.IsNaN(seconds);
            // Back to where the plot ended, with an empty item there: moving the cursor alone is an ImGui error,
            // and placing it before the item spacing keeps the content height unchanged (no scrollbar).
            ImGui.SetCursorScreenPos(new Vector2(after.X, after.Y - ImGuiDpi.Px(8f)));
            ImGui.Dummy(Vector2.Zero);
            if (edited) return Math.Max(5, Math.Min(3600, Math.Abs(Math.Round(seconds))));
            return windowSize;
        }
    }
}
