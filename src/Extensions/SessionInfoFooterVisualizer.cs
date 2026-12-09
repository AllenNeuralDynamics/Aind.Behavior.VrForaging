using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Reactive.Linq;
using AllenNeuralDynamics.Core.Design;
using Bonsai;
using Hexa.NET.ImGui;

[Combinator]
[WorkflowElementCategory(ElementCategory.Combinator)]
[Description("Draws the subject and experimenters as a one-line status bar on every frame tick.")]
public class SessionInfoFooterVisualizer
{
    bool visible = true;
    [Description("Whether the footer is drawn.")]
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

    [Description("The subject. Map it with PropertyMapping.")]
    public string Subject { get; set; }

    private List<string> experimenters = new List<string>();
    [Editor("System.Windows.Forms.Design.StringCollectionEditor, System.Design", DesignTypes.UITypeEditor)]
    [Description("The experimenters. Map them with PropertyMapping.")]
    public List<string> Experimenters { get { return experimenters; } set { experimenters = value; } }

    public IObservable<TSource> Process<TSource>(IObservable<TSource> source)
    {
        return Observable.Defer(() =>
        {
            var scopeId = ImGuiWidgets.NewScopeId();
            return source.Do(_ =>
            {
                ImGuiDpi.Apply();
                if (!Visible) return;
                ImGui.PushID(scopeId);
                ImGui.PushFont(ImGui.GetFont(), FontSize);
                Draw(Subject, Experimenters);
                ImGui.PopFont();
                ImGui.PopID();
            });
        });
    }

    static void Draw(string subject, List<string> experimenters)
    {
        // Center the line vertically in the space the footer was given.
        var height = ImGui.GetContentRegionAvail().Y;
        var lineHeight = ImGui.GetTextLineHeight();
        if (height > lineHeight) ImGui.SetCursorPosY(ImGui.GetCursorPosY() + (height - lineHeight) / 2f);

        Field("Subject", string.IsNullOrEmpty(subject) ? "-" : subject);
        ImGui.SameLine(0, ImGuiDpi.Px(24f));
        var names = experimenters != null && experimenters.Count > 0 ? string.Join(", ", experimenters) : "-";
        Field("Experimenters", names);
    }

    static void Field(string label, string value)
    {
        ImGuiWidgets.SectionHeader(label);
        ImGui.SameLine(0, ImGuiDpi.Px(6f));
        ImGui.TextUnformatted(value);
    }
}
