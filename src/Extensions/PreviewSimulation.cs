using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Reactive;
using System.Reactive.Concurrency;
using System.Reactive.Linq;
using System.Reactive.Subjects;
using AindVrForagingDataSchema;
using AllenNeuralDynamics.AindBehaviorServices.DataTypes;
using AllenNeuralDynamics.AindManipulator;
using Bonsai;
using Bonsai.Harp;
using Bonsai.Spinnaker;
using OpenCV.Net;

namespace AllenNeuralDynamics.VrForaging.Preview
{
    /// <summary>
    /// Synthetic task, sensor, camera and manipulator data for previewing the visualizers without
    /// hardware (see Preview/VisualizersPreview.bonsai). Not used by the task.
    /// </summary>
    /// <remarks>
    /// One clock drives everything, so events, patch state and sensors stay consistent. Each
    /// member is a hot stream; select it with MemberSelector and flatten it with Merge.
    /// </remarks>
    public sealed class PreviewSimulation : IDisposable
    {
        const double TickSeconds = 0.01;
        static readonly double[] RewardAmounts = { 5, 3, 4 };

        readonly CompositeDisposableList disposables = new CompositeDisposableList();
        readonly Random random = new Random(1);
        double now; // the latest clock time (written by the clock thread only)

        public PreviewSimulation(int cameraWidth, int cameraHeight)
        {
            var clock = Observable.Interval(TimeSpan.FromSeconds(TickSeconds), new EventLoopScheduler())
                .Select(i => (i + 1) * TickSeconds).Publish();

            disposables.Add(clock.Subscribe(t => now = t));
            HarpTimestamp = clock;
            Heartbeat = clock.Where(t => IsEvery(t, 1.0)).Select(t => Bonsai.Harp.Timestamped.Create((uint)t, t));
            Velocity = clock.Where(t => IsEvery(t, 0.02)).Select(t => Tuple.Create(SimulatedVelocity(t), t));
            Thermistor = clock.Where(t => IsEvery(t, 0.1)).Select(t => Bonsai.Harp.Timestamped.Create((ushort)(2400 + 40 * Math.Sin(t / 30) + random.Next(8)), t));

            // Sites: inter-patch, then three reward sites separated by inter-sites, for each of three patches.
            var sites = new Subject<Tuple<VirtualSite, int, double>>();
            var siteEvents = clock.Scan(new SiteCursor(), (cursor, t) => cursor.Advance(t, sites)).Subscribe();
            ActiveSite = sites.Select(s => s.Item1);
            ActivePatch = sites.Select(s => new Patch { StateIndex = s.Item2, Label = "Patch" + s.Item2 });

            var choices = sites.Where(s => s.Item1.Label == VirtualSiteLabels.RewardSite).Delay(TimeSpan.FromSeconds(0.6)).Publish();
            ChoiceFeedback = choices.Select(_ => Unit.Default);
            var states = new Dictionary<int, PatchState>();
            var rewards = choices.Select(s =>
            {
                lock (states)
                {
                    PatchState state;
                    if (!states.TryGetValue(s.Item2, out state)) state = new PatchState(RewardAmounts[s.Item2], 0.9, 6, s.Item2);
                    var rewarded = random.NextDouble() < state.Probability;
                    states[s.Item2] = new PatchState(state.Amount, Math.Max(0.1, state.Probability * 0.85), Math.Max(0, state.Available - (rewarded ? 1 : 0)), s.Item2);
                    return rewarded ? (float?)state.Amount : null;
                }
            }).Publish();
            GiveReward = rewards;
            PatchStates = sites.Where(s => s.Item1.Label == VirtualSiteLabels.InterPatch)
                .Select(s => { lock (states) return states[s.Item2] = new PatchState(RewardAmounts[s.Item2], 0.9, 6, s.Item2); })
                .Merge(rewards.Select(_ => { lock (states) return states.Values.ToArray(); }).SelectMany(x => x));

            Licks = clock.Where(t => random.NextDouble() < (InLickBout(t) ? 0.08 : 0.002));
            SoftwareEvents = Observable.Merge(
                sites.Select(s => new SoftwareEvent { Name = "ActiveSite", Timestamp = s.Item3, Data = Tuple.Create(s.Item1, s.Item2) }),
                choices.Select(s => new SoftwareEvent { Name = "ChoiceFeedback", Timestamp = s.Item3 + 0.6, Data = "Choice" }),
                rewards.Select(r => new SoftwareEvent { Name = "GiveReward", Timestamp = now, Data = r ?? 0f }));

            // Renderer sync quad and the photodiode watching it, flipping every 0.5 s.
            var quad = clock.Where(t => IsEvery(t, 0.5)).Select((t, i) => Tuple.Create(t, i % 2));
            RendererSyncState = quad.Select(q => new RenderSynchState { SyncQuadValue = q.Item2, FrameIndex = (int)(q.Item1 * 60), FrameTimestamp = q.Item1 });
            BehaviorEvents = quad.Delay(TimeSpan.FromMilliseconds(16)).Select(q =>
                HarpMessage.FromByte(32, q.Item1 + 0.016, MessageType.Event, (byte)q.Item2));

            TriggeredCameras = Cameras(clock, new[] { "FaceCamera", "BodyCamera" }, cameraWidth, cameraHeight,
                (image, t) => Bonsai.Harp.Timestamped.Create(new SpinnakerDataFrame(image, null), t));
            MonitoringCameras = Cameras(clock, new[] { "TopCamera" }, cameraWidth / 2, cameraHeight / 2,
                (image, t) => Bonsai.Harp.Timestamped.Create(image, t));

            // A manipulator that answers the UI: moves towards MoveTo/MoveBy targets at 5 mm/s, homes and stops.
            var manipulator = new ManipulatorChannel("PreviewManipulator");
            Manipulator = manipulator;
            var position = new double[4];
            var target = new double[4];
            var homed = false;
            var homing = 0.0;
            disposables.Add(manipulator.Commands.Subscribe(command =>
            {
                lock (position)
                {
                    var p = command.Position;
                    switch (command.Kind)
                    {
                        case ManipulatorCommandKind.Stop: Array.Copy(position, target, 4); homing = 0; break;
                        case ManipulatorCommandKind.Home: homing = 1.5; break;
                        case ManipulatorCommandKind.GoToInitialPosition: target = new double[] { 10, 5, 5, 2 }; break;
                        case ManipulatorCommandKind.MoveTo: target = new[] { p.X, p.Y1, p.Y2, p.Z }; break;
                        case ManipulatorCommandKind.MoveBy: target = new[] { target[0] + p.X, target[1] + p.Y1, target[2] + p.Y2, target[3] + p.Z }; break;
                    }
                }
            }));
            disposables.Add(clock.Where(t => IsEvery(t, 0.05)).Subscribe(t =>
            {
                bool moving;
                lock (position)
                {
                    if (homing > 0)
                    {
                        homing -= 0.05;
                        for (int i = 0; i < 4; i++) target[i] = 0;
                        if (homing <= 0) homed = true;
                    }
                    moving = false;
                    for (int i = 0; i < 4; i++)
                    {
                        var step = Math.Max(-0.25, Math.Min(0.25, target[i] - position[i]));
                        position[i] += step;
                        moving |= Math.Abs(step) > 1e-9;
                    }
                }
                manipulator.Publish(new ManipulatorState(
                    new ManipulatorPosition { X = position[0], Y1 = position[1], Y2 = position[2], Z = position[3] },
                    moving, homed, homing > 0, null));
            }));

            disposables.Add(siteEvents);
            disposables.Add(choices.Connect());
            disposables.Add(rewards.Connect());
            disposables.Add(clock.Connect());
        }

        public IObservable<double> HarpTimestamp { get; private set; }
        public IObservable<Bonsai.Harp.Timestamped<uint>> Heartbeat { get; private set; }
        public IObservable<Tuple<double, double>> Velocity { get; private set; }
        public IObservable<Bonsai.Harp.Timestamped<ushort>> Thermistor { get; private set; }
        public IObservable<VirtualSite> ActiveSite { get; private set; }
        public IObservable<Patch> ActivePatch { get; private set; }
        public IObservable<PatchState> PatchStates { get; private set; }
        public IObservable<Unit> ChoiceFeedback { get; private set; }
        public IObservable<float?> GiveReward { get; private set; }
        public IObservable<double> Licks { get; private set; }
        public IObservable<SoftwareEvent> SoftwareEvents { get; private set; }
        public IObservable<RenderSynchState> RendererSyncState { get; private set; }
        public IObservable<HarpMessage> BehaviorEvents { get; private set; }
        public IObservable<IGroupedObservable<string, Bonsai.Harp.Timestamped<SpinnakerDataFrame>>> TriggeredCameras { get; private set; }
        public IObservable<IGroupedObservable<string, Bonsai.Harp.Timestamped<IplImage>>> MonitoringCameras { get; private set; }
        public ManipulatorChannel Manipulator { get; private set; }

        public void Dispose()
        {
            disposables.Dispose();
        }

        static bool IsEvery(double t, double period)
        {
            return Math.Abs(Math.IEEERemainder(t, period)) < TickSeconds / 2;
        }

        static bool InLickBout(double t)
        {
            return Math.IEEERemainder(t, 4.0) > 1.0;
        }

        double SimulatedVelocity(double t)
        {
            return Math.Max(0, 25 + 20 * Math.Sin(t / 3) + 4 * (random.NextDouble() - 0.5));
        }

        // Camera groups replay to late subscribers, so a visualizer picking a camera later still finds it.
        IObservable<IGroupedObservable<string, T>> Cameras<T>(IObservable<double> clock, string[] names, int width, int height, Func<IplImage, double, T> wrap)
        {
            var groups = new ReplaySubject<IGroupedObservable<string, T>>();
            for (int k = 0; k < names.Length; k++)
            {
                var index = k;
                var frames = clock.Where(t => IsEvery(t, 1.0 / 30)).Select((t, i) => wrap(SyntheticFrame(width, height, index, i), t)).Publish();
                groups.OnNext(new Group<T>(names[k], frames));
                disposables.Add(frames.Connect());
            }
            return groups;
        }

        // A scrolling gradient with a moving bright blob (saturates) and a dark corner (underexposed).
        static IplImage SyntheticFrame(int width, int height, int seed, int frame)
        {
            var image = new IplImage(new OpenCV.Net.Size(width, height), IplDepth.U8, 1);
            var row = new IplImage(new OpenCV.Net.Size(width, 1), IplDepth.U8, 1);
            for (int x = 0; x < width; x++) row[0, x] = new Scalar((x * 255 / width + frame * 3 + seed * 60) % 256);
            CV.Repeat(row, image);
            var cx = (int)(width / 2 + Math.Cos(frame * 0.05 + seed) * width / 4);
            var cy = (int)(height / 2 + Math.Sin(frame * 0.05 + seed) * height / 4);
            CV.Circle(image, new Point(cx, cy), height / 8, Scalar.All(255), -1);
            CV.Rectangle(image, new Point(0, height - height / 6), new Point(width / 6, height - 1), Scalar.All(0), -1);
            return image;
        }

        sealed class Group<T> : IGroupedObservable<string, T>
        {
            readonly IObservable<T> source;
            public Group(string key, IObservable<T> source) { Key = key; this.source = source; }
            public string Key { get; private set; }
            public IDisposable Subscribe(IObserver<T> observer)
            {
                return source.Subscribe(observer);
            }
        }

        sealed class SiteCursor
        {
            int patch = -1, site = 99;
            double next;

            public SiteCursor Advance(double t, IObserver<Tuple<VirtualSite, int, double>> sites)
            {
                if (t < next) return this;
                site++;
                if (site > 6) { site = 0; patch = (patch + 1) % 3; }
                VirtualSiteLabels label;
                double duration;
                if (site == 0) { label = VirtualSiteLabels.InterPatch; duration = 3; }
                else if (site % 2 == 1) { label = VirtualSiteLabels.InterSite; duration = 1; }
                else if (site < 6) { label = VirtualSiteLabels.RewardSite; duration = 1.5; }
                else { label = VirtualSiteLabels.PostPatch; duration = 1; }
                next = t + duration;
                sites.OnNext(Tuple.Create(new VirtualSite { Id = site, Label = label, Length = duration * 25, StartPosition = t * 25 }, patch, t));
                return this;
            }
        }

        sealed class CompositeDisposableList : IDisposable
        {
            readonly List<IDisposable> items = new List<IDisposable>();
            public void Add(IDisposable item) { lock (items) items.Add(item); }
            public void Dispose() { lock (items) { foreach (var item in items) item.Dispose(); items.Clear(); } }
        }
    }

    /// <summary>Creates a <see cref="PreviewSimulation"/> for previewing the visualizers without hardware.</summary>
    [Combinator]
    [WorkflowElementCategory(ElementCategory.Source)]
    [Description("Creates synthetic task, sensor, camera and manipulator streams for previewing the visualizers without hardware.")]
    public class CreatePreviewSimulation
    {
        int cameraWidth = 720;
        [Description("The width of the synthetic camera frames.")]
        public int CameraWidth
        {
            get { return cameraWidth; }
            set { cameraWidth = value; }
        }

        int cameraHeight = 540;
        [Description("The height of the synthetic camera frames.")]
        public int CameraHeight
        {
            get { return cameraHeight; }
            set { cameraHeight = value; }
        }

        public IObservable<PreviewSimulation> Process()
        {
            return Observable.Using(
                () => new PreviewSimulation(CameraWidth, CameraHeight),
                simulation => Observable.Return(simulation).Concat(Observable.Never<PreviewSimulation>()));
        }
    }
}

namespace AllenNeuralDynamics.VrForaging.Preview
{
    /// <summary>
    /// Turns launcher button presses into experiment commands, like the task does, but on timers
    /// instead of hardware and renderer readiness. For previewing the visualizers only.
    /// </summary>
    [Combinator]
    [WorkflowElementCategory(ElementCategory.Combinator)]
    [Description("Turns launcher buttons into experiment commands on timers (start: StartCommand, StartLoggers, StartTask; stop: EndCommand, StopLoggers, End). For previews only.")]
    public class PreviewExperimentCommands
    {
        TimeSpan stepDelay = TimeSpan.FromSeconds(0.5);
        [Description("The delay between the steps of starting and stopping.")]
        public TimeSpan StepDelay
        {
            get { return stepDelay; }
            set { stepDelay = value; }
        }

        public IObservable<ExperimentCommand> Process(IObservable<ButtonCommand> source)
        {
            var step = StepDelay;
            Func<ExperimentCommand[], IObservable<ExperimentCommand>> sequence = commands =>
                commands.Select((command, i) => Observable.Return(command).Delay(TimeSpan.FromTicks(step.Ticks * i))).Merge();
            return Observable.Return(ExperimentCommand.NotStarted)
                .Concat(sequence(new[] { ExperimentCommand.WaitingToStart }).DelaySubscription(step))
                .Merge(source.Select(button => button == ButtonCommand.StartExperiment
                    ? sequence(new[] { ExperimentCommand.StartCommand, ExperimentCommand.StartLoggers, ExperimentCommand.StartTask })
                    : sequence(new[] { ExperimentCommand.EndCommand, ExperimentCommand.StopLoggers, ExperimentCommand.End })).Switch());
        }
    }
}
