using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Numerics;
using System.Reactive;
using System.Reactive.Linq;
using AllenNeuralDynamics.AindBehaviorServices.DataTypes;
using AllenNeuralDynamics.Core.Design;
using Bonsai;
using Hexa.NET.ImGui;
using Hexa.NET.ImPlot;

namespace AllenNeuralDynamics.VrForaging
{
    [Combinator]
    [WorkflowElementCategory(ElementCategory.Combinator)]
    [Description("Draws a rolling ethogram of software events on every frame tick. Source1 = Tuple<Unit, double> (tick and current timestamp); Source2 = SoftwareEvent stream.")]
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

        public IObservable<Tuple<Unit, double>> Process(IObservable<Tuple<Unit, double>> frames, IObservable<SoftwareEvent> data)
        {
            return Observable.Defer(() =>
            {
                var scopeId = ImGuiWidgets.NewScopeId();
                var series = new List<ScatterEventSeries>
                {
                    new ScatterEventSeries(new SoftwareEventBuffer("GiveReward"),     new Vector4(0.30f, 0.62f, 1.00f, 1), yPoint: 0.45f),
                    new ScatterEventSeries(new SoftwareEventBuffer("ChoiceFeedback"), new Vector4(1.00f, 0.38f, 0.42f, 1), yPoint: 0.55f),
                    // Lick ticks use the text color of the theme (null color), so they show on dark and light panels.
                    new ScatterEventSeries(new SoftwareEventBuffer("##Lick"),         null, marker: null, size: 0.05f, yPoint: 0.5f),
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

                return frames.Do(tick =>
                {
                    ImGuiDpi.Apply();
                    if (!Visible) return;

                    // Copy the data inside the lock, so drawing never races with new events.
                    double ts, win;
                    List<ScatterSnapshot> scatterSnaps;
                    List<EthogramEventSnapshot> ethogramSnaps;
                    lock (bufferLock)
                    {
                        if (tick.Item2 > latestTimestamp) latestTimestamp = tick.Item2;
                        ts = latestTimestamp;
                        win = WindowSize;
                        scatterSnaps = series.Select(s => s.TakeSnapshot()).ToList();
                        ethogramSnaps = EthogramEventSnapshot.FromBuffer(ethogramBuffer, latestTimestamp);
                    }

                    ImGui.PushID(scopeId);
                    ImGui.PushFont(ImGui.GetFont(), FontSize);
                    RenderEthogram(scatterSnaps, ethogramSnaps, ts, win);
                    ImGui.PopFont();
                    ImGui.PopID();
                }).Finally(dataSub.Dispose);
            });
        }

        static unsafe void RenderEthogram(
            List<ScatterSnapshot> scatterSnaps,
            List<EthogramEventSnapshot> ethogramSnaps,
            double latestTimestamp,
            double windowSize)
        {
            var axesFlags = ImPlotAxisFlags.NoHighlight | ImPlotAxisFlags.NoInitialFit | ImPlotAxisFlags.AutoFit;

            if (ImPlot.BeginPlot("##Ethogram", new Vector2(-1, -1), ImPlotFlags.NoTitle | ImPlotFlags.NoMenus | ImPlotFlags.NoLegend))
            {
                ImPlot.PushStyleVar(ImPlotStyleVar.FillAlpha, 0.5f);
                ImPlot.SetupAxes("Seconds", "", axesFlags | ImPlotAxisFlags.NoLabel, axesFlags | ImPlotAxisFlags.NoDecorations);
                ImPlot.SetupAxesLimits(latestTimestamp - windowSize, latestTimestamp, 0, 1, ImPlotCond.Always);
                ImPlot.SetupAxisTicks(ImAxis.X1, latestTimestamp - windowSize, latestTimestamp, 2,
                    new string[] { "-" + windowSize.ToString(), "0" });

                EthogramEventSnapshot.PlotAll(ethogramSnaps);
                foreach (var snap in scatterSnaps)
                    snap.Plot();

                ImPlot.PopStyleVar();
                ImPlot.EndPlot();
            }
        }
    }
}
