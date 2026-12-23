import logging
import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, CliPositionalArg

logger = logging.getLogger(__name__)


class DataQcCli(BaseSettings, cli_kebab_case=True):
    data_path: CliPositionalArg[os.PathLike] = Field(description="Path to the session data directory.")
    report_path: Path | None = Field(
        default=None, description="Path to save the Html QC report. If not provided, report is not saved."
    )
    output_path: Path | None = Field(
        default=None,
        description="Folder to write the QC results into (results.json and assets/). If not provided, results are not saved.",
    )

    def cli_cmd(self):
        """Run data quality checks on the VR Foraging dataset located at the specified path."""
        from ..data_contract import dataset
        from ..data_contract.v1 import VrForagingDataset
        from .data_qc import make_qc_runner

        # The contract version is read from the session; the QC is written for the v1 contract,
        # so older sessions are checked on a best-effort basis.
        vr_dataset = dataset(Path(self.data_path))
        if not isinstance(vr_dataset, VrForagingDataset):
            logger.warning(
                "Session opened with contract version %s; the QC targets the v1 contract and runs on a best-effort basis.",
                getattr(vr_dataset, "version", None),
            )
        runner = make_qc_runner(vr_dataset)  # pyright: ignore[reportArgumentType]
        results = runner.run_all_with_progress()
        if report_path := self.report_path:
            from contraqctor.qc.reporters import HtmlReporter

            reporter = HtmlReporter(output_path=report_path)
            reporter.report_results(results, serialize_context_exportable_obj=True, render_traceback=False)
        if output_path := self.output_path:
            from contraqctor.qc.results import write_results

            folder = write_results(results, output_path, dataset=vr_dataset)
            logger.info("QC results written to %s", folder)
