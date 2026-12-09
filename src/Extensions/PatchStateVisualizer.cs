using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Numerics;
using System.Reactive.Linq;
using AllenNeuralDynamics.Core.Design;
using Bonsai;
using Hexa.NET.ImGui;
using Hexa.NET.ImPlot;

namespace AllenNeuralDynamics.VrForaging
{
    [Combinator]
    [WorkflowElementCategory(ElementCategory.Combinator)]
    [Description("Draws the probability, amount or availability of each patch as one bar chart, with a combo to pick which, on every frame tick.")]
    public class PatchStateVisualizer
    {
        static readonly string[] Fields = { "Probability", "Amount", "Available" };

        bool visible = true;
        [Description("Whether the chart is drawn.")]
        public bool Visible
        {
            get { return visible; }
            set { visible = value; }
        }

        float fontSize = AindImGuiStyle.FontSize;
        [Description("The font size, in pixels at 96 DPI.")]
        public float FontSize
        {
            get { return fontSize; }
            set { fontSize = value; }
        }

        public IObservable<TTickSource> Process<TTickSource>(IObservable<TTickSource> frames, IObservable<PatchState> data)
        {
            return Draw(frames, data, Observable.Never<AindVrForagingDataSchema.Patch>());
        }

        // Source3 = the patches (for example GlobalActivePatch), so hovering a bar shows the patch label.
        public IObservable<TTickSource> Process<TTickSource>(IObservable<TTickSource> frames, IObservable<PatchState> data, IObservable<AindVrForagingDataSchema.Patch> patches)
        {
            return Draw(frames, data, patches);
        }

        IObservable<TTickSource> Draw<TTickSource>(IObservable<TTickSource> frames, IObservable<PatchState> data, IObservable<AindVrForagingDataSchema.Patch> patches)
        {
            return Observable.Defer(() =>
            {
                var scopeId = ImGuiWidgets.NewScopeId();
                var patchStates = new SortedDictionary<int, PatchState>();
                var stateLock = new object();
                var mode = 0;
                var labels = new Dictionary<int, string>();
                var dataSub = data.Subscribe(state => { lock (stateLock) patchStates[state.PatchId] = state; });
                var patchSub = patches.Subscribe(patch =>
                {
                    if (patch == null) return;
                    lock (stateLock) labels[patch.StateIndex] = patch.Label;
                });

                return frames.Do(_ =>
                {
                    ImGuiDpi.Apply();
                    if (!Visible) return;

                    PatchState[] snapshot;
                    Dictionary<int, string> names;
                    lock (stateLock)
                    {
                        snapshot = patchStates.Values.ToArray();
                        names = new Dictionary<int, string>(labels);
                    }

                    ImGui.PushID(scopeId);
                    ImGui.PushFont(ImGui.GetFont(), FontSize);
                    if (snapshot.Length == 0)
                    {
                        ImGui.TextDisabled("No patch state yet");
                    }
                    else
                    {
                        // One chart; the combo picks which value of the patches it shows.
                        ImGui.SetNextItemWidth(Math.Max(ImGuiDpi.Px(100f), ImGui.CalcTextSize("Probability").X + ImGuiDpi.Px(40f)));
                        ImGui.Combo("##PatchMode", ref mode, Fields, Fields.Length);
                        DrawChart(snapshot, Fields[mode], names);
                    }
                    ImGui.PopFont();
                    ImGui.PopID();
                }).Finally(() => { dataSub.Dispose(); patchSub.Dispose(); });
            });
        }

        static double Value(PatchState state, string field)
        {
            switch (field)
            {
                case "Probability": return state.Probability;
                case "Amount": return state.Amount;
                case "Available": return state.Available;
                default: throw new ArgumentException("Invalid field.", "field");
            }
        }

        static unsafe void DrawChart(PatchState[] states, string field, Dictionary<int, string> names)
        {
            if (!ImPlot.BeginPlot("##" + field, new Vector2(-1, -1), ImPlotFlags.NoLegend | ImPlotFlags.NoMenus)) return;

            var axesFlags = ImPlotAxisFlags.NoHighlight | ImPlotAxisFlags.NoInitialFit | ImPlotAxisFlags.NoLabel;
            ImPlot.SetupAxes((string)null, (string)null, axesFlags, axesFlags);

            var values = states.Select(s => Value(s, field)).ToArray();
            var yMax = field == "Probability" ? 1.0 : Math.Max(values.Max() * 1.1, 1e-6);
            ImPlot.SetupAxesLimits(-0.5, states.Length - 0.5, 0, yMax, ImPlotCond.Always);

            var positions = Enumerable.Range(0, states.Length).Select(i => (double)i).ToArray();
            var labels = states.Select(s => s.PatchId.ToString()).ToArray();
            fixed (double* x = positions)
            {
                ImPlot.SetupAxisTicks(ImAxis.X1, x, positions.Length, labels);
            }

            for (int i = 0; i < states.Length; i++)
            {
                var color = ColorExtensions.PatchColors[states[i].PatchId % ColorExtensions.PatchColors.Count];
                ImPlot.SetNextFillStyle(color, 0.95f);
                ImPlot.SetNextLineStyle(color, ImGuiDpi.Px(1f));
                double y = values[i];
                double xi = i;
                ImPlot.PlotBars("##patch" + states[i].PatchId, &xi, &y, 1, 0.8);
            }

            if (ImPlot.IsPlotHovered())
            {
                var index = (int)Math.Round(ImPlot.GetPlotMousePos().X);
                if (index >= 0 && index < states.Length)
                {
                    var id = states[index].PatchId;
                    string label;
                    if (!names.TryGetValue(id, out label) || string.IsNullOrEmpty(label)) label = "Patch " + id;
                    ImGui.SetTooltip(string.Format("{0} (#{1})\n{2}: {3:0.###}", label, id, field, values[index]));
                }
            }
            ImPlot.EndPlot();
        }
    }
}
