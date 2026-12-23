import typing as t

import numpy as np
import pandas as pd
from contraqctor import contract, qc
from contraqctor.contract.harp import HarpDevice
from matplotlib.figure import Figure

from aind_behavior_vr_foraging.data_contract.v1 import VrForagingDataset


class VrForagingQcSuite(qc.Suite):
    def __init__(self, dataset: VrForagingDataset):
        self.dataset = dataset

    def test_end_session_exists(self):
        """Check that the session has an end event."""
        end_session = getattr(self.dataset.behavior.software_events, "end_session", None)
        if end_session is None:
            return self.skip_test("This contract version has no EndSession event.")

        if not end_session.has_data:
            return self.fail_test(
                None, "EndSession event does not exist. Session may be corrupted or not ended properly."
            )

        assert isinstance(end_session.data, pd.DataFrame)
        if end_session.data.empty:
            return self.fail_test(None, "No data in EndSession. Session may be corrupted or not ended properly.")
        else:
            return self.pass_test(None, "EndSession event exists with data.")

    def test_has_annotations(self):
        """Check that the session has annotations and surfaces them in the context if they exist."""
        stream = getattr(self.dataset.behavior.software_events, "annotations", None)
        if stream is None:
            return self.skip_test("This contract version has no Annotations stream.")
        annotations = stream.read() if stream.exists() else None

        if annotations is None or annotations.empty:
            return self.pass_test(
                None, "No Annotations stream found. This may be expected if no manual annotations were made."
            )

        data = annotations["data"].to_dict()  #  this will be a series of strings
        return self.warn_test(None, "Annotations found", context=data)


class Rendering(qc.Suite):
    def __init__(self, render_sync_state: contract.csv.Csv, photodiode_events: pd.Series, expected_fps: float):
        # Sessions before 0.4 spell the column "SynchQuadValue"
        self.render_sync_state = render_sync_state.data.rename(columns={"SynchQuadValue": "SyncQuadValue"})
        self.photodiode_events = photodiode_events
        self.expected_fps = expected_fps

    def test_has_binary_quad_state(self):
        """Tests if the RenderSyncState has a binary quad state."""
        if set(self.render_sync_state["SyncQuadValue"].unique()) == set([0, 1]):
            return self.pass_test(None, "Two quad states found in RenderSyncState (<0, 1>)")
        else:
            return self.fail_test(
                None,
                f"Quad states in RenderSyncState are not binary. Found: {self.render_sync_state['SyncQuadValue'].unique()}",
            )

    def test_all_frames_logged(self):
        """Tests if all frames are logged in the RenderSyncState."""
        diff = self.render_sync_state["FrameIndex"].diff()
        if diff.dropna().eq(1).all():
            return self.pass_test(None, "All frames are logged in RenderSyncState.")
        else:
            return self.fail_test(
                None,
                f"Not all frames are logged in RenderSyncState. Found breaks at frames: {self.render_sync_state.values[diff.values > 1]}",
            )

    def test_expected_fps(self, mean_fps_tolerance: float = 1, max_percentile_diff_s: float = 0.2):
        """Tests if the fps measured by the OpenGL context matches the expected one."""
        diff = self.render_sync_state["FrameTimestamp"].diff().dropna()
        metrics = {}
        metrics["fps_mean"], metrics["fps_std"] = diff.mean(), diff.std()
        metrics["fps_perc_0.99"] = diff.quantile(0.99)
        metrics["fps_perc_0.01"] = diff.quantile(0.01)

        metrics["is_fps_mean_ok"] = np.abs(metrics["fps_mean"] - (1 / self.expected_fps)) <= mean_fps_tolerance
        metrics["if_fps_max_percentile_ok"] = (
            metrics["fps_perc_0.99"] - (1.0 / self.expected_fps)
        ) < max_percentile_diff_s

        if metrics["if_fps_max_percentile_ok"] and metrics["is_fps_mean_ok"]:
            return self.pass_test(metrics, "FPS metrics are within expected bounds.", context=metrics)
        else:
            return self.fail_test(metrics, "FPS metrics are not within expected bounds.", context=metrics)

    def test_render_latency(self, max_latency: float | None = None):
        """Tests if the render latency is within acceptable bounds."""
        if self.photodiode_events.empty:
            return self.fail_test(
                None,
                "No photodiode events were recorded (DigitalInputState, DI_PORT0); render latency cannot be measured.",
            )
        _render_sync_state = self.render_sync_state.copy()
        max_latency = max_latency or (1.0 / self.expected_fps) * 5
        metrics = {}
        fig = Figure(figsize=(10, 8))
        axes = fig.subplots(2, 2)
        # Find the first transition that matches the expected direction
        mask = (_render_sync_state["SyncQuadValue"].diff() != 0).shift(0, fill_value=False)
        gpu_toggles = _render_sync_state[mask]
        first_photodiode_value = int(self.photodiode_events.iloc[0])
        first_idx = gpu_toggles[gpu_toggles["SyncQuadValue"] == first_photodiode_value].index[0]
        gpu_toggles = gpu_toggles.loc[first_idx:]

        ts_gpu = gpu_toggles["FrameTimestamp"].values
        ts_photodiode = self.photodiode_events.index.values

        # drop the first element just in case it was caught mid way through
        ts_photodiode = ts_photodiode[1:]
        ts_gpu = ts_gpu[1:]
        # Zero both arrays to make it easier to manipulate
        ts_gpu = ts_gpu - ts_gpu[0]
        ts_photodiode = ts_photodiode - ts_photodiode[0]

        aligned_gpu_photodiode = np.empty((len(ts_gpu), 2))  # Array to store aligned GPU and photodiode timestamps
        aligned_gpu_photodiode[:] = np.nan

        for i in range(ts_gpu.shape[0]):
            if i == min(len(ts_photodiode), len(ts_gpu)):
                break
            if i > 0:
                aligned_gpu_photodiode[i, 0] = ts_gpu[i]

                # Reset the potential drift using the last known aligned pair
                mask = ~np.isnan(aligned_gpu_photodiode).any(axis=1)
                last_correction_idx = np.where(mask)[0].max() if mask.any() else None
                last_correction = (
                    aligned_gpu_photodiode[last_correction_idx] if last_correction_idx is not None else np.array([0, 0])
                )

                # After resetting the drift, find the closest photodiode event to the render frame one
                diffs = np.abs((ts_photodiode - last_correction[1]) - (ts_gpu[i] - last_correction[0]))

                # Restrict search to events strictly after the last confirmed match to avoid
                # argmin tie-breaking picking an already-used event (lower index wins ties),
                # which would fail the monotonicity check and produce spurious NaNs.
                future_mask = ts_photodiode > last_correction[1]
                restricted_diffs = np.where(future_mask, diffs, np.inf)

                candidate_idx = np.argmin(restricted_diffs)
                candidate_min = restricted_diffs[candidate_idx]
                candidate_time = ts_photodiode[candidate_idx]

                if np.isfinite(candidate_min) and np.abs(candidate_min) < max_latency:
                    # If it is after the last candidate time and within the expected latency, keep it
                    aligned_gpu_photodiode[i, 1] = candidate_time
                    # Otherwise, we consider that the photodiode event is not aligned with the GPU frame and keep it as a NaN

            else:  # We consider the first sample is aligned
                aligned_gpu_photodiode[0, 0] = ts_gpu[0]
                aligned_gpu_photodiode[0, 1] = ts_photodiode[0]

        axes[0, 0].plot(aligned_gpu_photodiode[:, 0] - aligned_gpu_photodiode[:, 1])
        axes[0, 0].set_title(f"GPU vs Photodiode Timing Differences. Max threshold = {max_latency}s")
        axes[0, 0].set_xlabel("Toggle index")
        axes[0, 0].set_ylabel("Timing Difference (s)")

        # Perform linear regression between GPU and photodiode timestamps
        valid_mask = np.isfinite(aligned_gpu_photodiode).all(axis=1)
        valid_data = aligned_gpu_photodiode[valid_mask]

        if len(valid_data) < 2 or np.unique(valid_data[:, 0]).size < 2:
            return self.fail_test(
                None,
                f"Insufficient aligned GPU/photodiode pairs for regression ({len(valid_data)} valid rows). "
                "The photodiode signal may not be aligned with the rendered frames.",
            )

        diff_diff = np.diff(valid_data[:, 0]) - np.diff(valid_data[:, 1])

        axes[1, 0].plot(diff_diff)
        axes[1, 0].set_title(f"dGPU vs dPhotodiode Timing Differences. Max threshold = {max_latency}s")
        axes[1, 0].set_xlabel("Toggle index")
        axes[1, 0].set_ylabel("Timing Difference (ds)")

        coeffs = np.polyfit(valid_data[:, 0], valid_data[:, 1], 1)
        slope, intercept = coeffs[0], coeffs[1]

        # Calculate R-squared
        y_pred = slope * valid_data[:, 0] + intercept
        ss_res = np.sum((valid_data[:, 1] - y_pred) ** 2)
        ss_tot = np.sum((valid_data[:, 1] - np.mean(valid_data[:, 1])) ** 2)
        r_squared = 1 - (ss_res / ss_tot)

        # Generate regression line
        x_fit = np.linspace(valid_data[:, 0].min(), valid_data[:, 0].max(), 100)
        y_fit = slope * x_fit + intercept

        axes[0, 1].scatter(valid_data[:, 0], valid_data[:, 1], alpha=0.6, label="Data points")
        axes[0, 1].plot(x_fit, y_fit, "r-", label=f"Linear fit (slope={slope:.4f}, R²={r_squared:.4f})")
        axes[0, 1].set_xlabel("GPU Timestamp")
        axes[0, 1].set_ylabel("Photodiode Timestamp")
        axes[0, 1].set_title("Linear Regression: GPU vs Photodiode Timestamps")
        axes[0, 1].legend()

        metrics["toggles_gpu"] = np.sum(~np.isnan(aligned_gpu_photodiode[:, 0]))
        metrics["toggles_photodiode"] = np.sum(~np.isnan(aligned_gpu_photodiode[:, 1]))
        metrics["r_squared"] = r_squared
        metrics["slope"] = slope
        metrics["mean_toggle_diff"] = np.nanmean(aligned_gpu_photodiode[:, 0] - aligned_gpu_photodiode[:, 1])
        metrics["std_toggle_diff"] = np.nanstd(aligned_gpu_photodiode[:, 0] - aligned_gpu_photodiode[:, 1])
        metrics["mean_toggle_diff_diff"] = np.mean(diff_diff)
        metrics["std_toggle_diff_diff"] = np.std(diff_diff)

        axes[1, 1].hist(valid_data[:, 0] - valid_data[:, 1], bins=30, label="Timing Difference")
        axes[1, 1].hist(
            diff_diff,
            bins=30,
            label="Difference of Timing Difference",
        )
        axes[1, 1].set_xlabel("Difference (s)")
        axes[1, 1].set_ylabel("Counts")
        axes[1, 1].set_title("Histogram of Timing Differences: GPU vs Photodiode")
        fig.tight_layout()

        context = qc.ContextExportableObj.as_context(fig)
        context.update(metrics)

        match metrics["std_toggle_diff_diff"]:
            case v if v < 0.01:
                return self.pass_test(
                    metrics, "Standard deviation of toggle difference is within acceptable bounds.", context=context
                )
            case v if v < 0.02:
                return self.warn_test(
                    metrics, "Standard deviation of toggle difference is elevated and of concern.", context=context
                )
            case _:
                return self.fail_test(
                    metrics, "Standard deviation of toggle difference exceeds threshold.", context=context
                )


def _disabled_harp_devices(rig: dict[str, t.Any]) -> set[str]:
    """Names of optional Harp devices disabled in the rig.

    Disabled devices (e.g. the sniff detector for animals without a thermistor) are not logged,
    so their streams fail to load and must be skipped.
    """
    optional_devices = {
        "HarpSniffDetector": rig.get("harp_sniff_detector"),
        "HarpEnvironmentSensor": rig.get("harp_environment_sensor"),
    }
    return {name for name, device in optional_devices.items() if device is None}


def _present(stream: contract.DataStream) -> bool:
    """Whether a stream is in the session: an optional stream that is missing (pre-0.4 rigs) is not."""
    return not (stream.is_absent or (stream.optional and not stream.exists()))


def make_qc_runner(dataset: VrForagingDataset) -> qc.Runner:
    _runner = qc.Runner()
    dataset.load_all(strict=False)
    exclude: list[contract.DataStream] = []
    behavior = dataset.behavior
    # The raw rig file, not the validated model: the QC only reads a few fields, and the rig schema
    # changed across versions in ways that break validation (0.6 rigs fail the v1 model).
    rig: dict[str, t.Any] = dataset.metadata.rig.json

    disabled_devices = _disabled_harp_devices(rig)

    # Exclude commands to Harp boards as these are tested separately
    for cmd in behavior.harp_commands:
        if cmd.name in disabled_devices:
            continue
        for stream in cmd:
            if isinstance(stream, contract.harp.HarpRegister):
                exclude.append(stream)

    # Add Harp tests for ALL Harp devices in the dataset
    for stream in behavior:
        if isinstance(stream, HarpDevice) and _present(stream) and stream.name not in disabled_devices:
            commands = t.cast(HarpDevice, behavior.harp_commands[stream.name])
            _runner.add_suite(qc.harp.HarpDeviceTestSuite(stream, commands), stream.name)

    # Also add the HarpOlfactometerExtension if it exists: contracts before 0.6 do not declare it,
    # and it is not a HarpDevice itself but contains them
    olfactometer_extension = getattr(behavior, "harp_olfactometer_extension", None) or []
    for stream in olfactometer_extension:
        if isinstance(stream, HarpDevice):
            commands = behavior.harp_commands.harp_olfactometer_extension[stream.name]
            _runner.add_suite(qc.harp.HarpDeviceTestSuite(stream, commands), stream.name)

    # Add Harp Hub tests
    all_harp_devices = [
        harp_device
        for harp_device in behavior
        if isinstance(harp_device, HarpDevice) and _present(harp_device) and harp_device.name not in disabled_devices
    ]
    # Extend from the HarpOlfactometerExtension in case there are additional devices
    all_harp_devices.extend(
        [harp_device for harp_device in olfactometer_extension if isinstance(harp_device, HarpDevice)]
    )
    _runner.add_suite(
        qc.harp.HarpHubTestSuite(
            behavior.harp_clock_generator,
            all_harp_devices,
        ),
        "HarpHub",
    )

    # Add harp board specific tests
    if rig.get("harp_sniff_detector") is not None:
        _runner.add_suite(qc.harp.HarpSniffDetectorTestSuite(behavior.harp_sniff_detector), "HarpSniffDetector")

    if rig.get("harp_environment_sensor") is not None:
        _runner.add_suite(
            qc.harp.HarpEnvironmentSensorTestSuite(behavior.harp_environment_sensor),
            "HarpEnvironmentSensor",
        )

    if _present(behavior.harp_treadmill):
        _runner.add_suite(qc.harp.HarpTreadmillTestSuite(behavior.harp_treadmill), "HarpTreadmill")
    _runner.add_suite(qc.harp.HarpLicketySplitTestSuite(behavior.harp_lickometer), "HarpLickometer")

    # Add camera qc
    for camera in dataset.behavior_videos:
        _runner.add_suite(
            qc.camera.CameraTestSuite(camera, expected_fps=rig["triggered_camera_controller"]["frame_rate"]),
            camera.name,
        )

    # Add Csv tests
    csv_streams = [stream for stream in dataset.walk() if isinstance(stream, contract.csv.Csv)]
    for stream in csv_streams:
        _runner.add_suite(qc.csv.CsvTestSuite(stream), stream.name)

    # Add the VR foraging specific tests
    _runner.add_suite(VrForagingQcSuite(dataset), "VrForaging")

    # Registers are not split into one column per bit by default; changing the setting reloads the register.
    digital_input_state = behavior.harp_behavior.digital_input_state
    digital_input_state.demux_bit_masks = True
    _rendering = Rendering(
        render_sync_state=behavior.renderer.renderer_synch_state,
        photodiode_events=digital_input_state.data.query("message_type == 'Event'")["DI_PORT0"],
        expected_fps=rig["screen"]["target_render_frequency"],
    )

    _runner.add_suite(_rendering, "Rendering")

    return _runner
