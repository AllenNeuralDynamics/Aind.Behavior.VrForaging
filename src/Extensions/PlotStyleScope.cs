using System;
using System.ComponentModel;
using System.Reactive.Linq;
using AllenNeuralDynamics.Core.Design;
using Bonsai;
using Hexa.NET.ImGui;
using Hexa.NET.ImPlot;

/// <summary>
/// Represents an operator that applies a style scope to a plot sequence, pushing
/// style settings before each notification and popping them after all downstream
/// operators have processed it.
/// </summary>
[Combinator]
[WorkflowElementCategory(ElementCategory.Combinator)]
[Description("Applies font size and line width style settings to all downstream plot operators for each plot frame. Sizes are in pixels at 96 DPI.")]
public class PlotStyle
{
    [Description("The font size of the plot, in pixels at 96 DPI.")]
    public float FontSize { get; set; } = AindImGuiStyle.FontSize;

    [Description("The width of plotted lines, in pixels at 96 DPI.")]
    public float LineWidth { get; set; } = 1f;

    public IObservable<T> Process<T>(IObservable<T> source)
    {
        return Observable.Create<T>(observer =>
            source.Subscribe(
                value =>
                {
                    ImGuiDpi.Apply();
                    // Font sizes are scaled by the DPI factor by ImGui itself; line widths are not.
                    ImGui.PushFont(ImGui.GetFont(), FontSize);
                    ImPlot.PushStyleVar(ImPlotStyleVar.LineWeight, ImGuiDpi.Px(LineWidth));
                    try { observer.OnNext(value); }
                    finally
                    {
                        ImPlot.PopStyleVar();
                        ImGui.PopFont();
                    }
                },
                observer.OnError,
                observer.OnCompleted));
    }
}
