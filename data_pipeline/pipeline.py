import pandas as pd
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass
import logging
from pathlib import Path

from .data_cleaner import DataCleaner
from .congestion_calculator import CongestionCalculator, StationCongestion

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    cleaned_data: pd.DataFrame
    flow_data: pd.DataFrame
    congestion_data: pd.DataFrame
    station_congestion: Dict[str, StationCongestion]
    anomalies: pd.DataFrame
    summary: Dict[str, Any]


class AFCPipeline:
    """AFC数据处理管线"""

    def __init__(
        self,
        cleaner_config: Optional[Dict] = None,
        calculator_config: Optional[Dict] = None
    ):
        self.cleaner = DataCleaner(cleaner_config)
        self.calculator = CongestionCalculator(calculator_config)

    def run(
        self,
        input_path: str,
        station_info_path: Optional[str] = None,
        file_type: str = 'csv',
        is_peak: bool = False
    ) -> PipelineResult:
        """运行完整的数据处理管线"""
        logger.info("Starting AFC pipeline...")

        df = self.cleaner.load_data(input_path, file_type)
        cleaned_df = self.cleaner.clean(df)

        station_info = None
        if station_info_path and Path(station_info_path).exists():
            station_info = pd.read_csv(station_info_path)

        flow_df = self.calculator.calculate_flow(cleaned_df)
        congestion_df = self.calculator.calculate_congestion_index(flow_df, station_info, is_peak)
        station_congestion = self.calculator.aggregate_by_station(congestion_df, station_info)
        anomalies = self.calculator.detect_anomalies(congestion_df)
        summary = self.calculator.get_congestion_summary(congestion_df)

        result = PipelineResult(
            cleaned_data=cleaned_df,
            flow_data=flow_df,
            congestion_data=congestion_df,
            station_congestion=station_congestion,
            anomalies=anomalies,
            summary=summary
        )

        logger.info("AFC pipeline completed successfully")
        return result

    def save_results(self, result: PipelineResult, output_dir: str) -> None:
        """保存处理结果"""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        logger.info(f"Saving results to {output_path}")

        result.cleaned_data.to_parquet(output_path / 'cleaned_data.parquet', index=False)
        result.flow_data.to_parquet(output_path / 'flow_data.parquet', index=False)
        result.congestion_data.to_parquet(output_path / 'congestion_data.parquet', index=False)

        if len(result.anomalies) > 0:
            result.anomalies.to_csv(output_path / 'anomalies.csv', index=False)

        summary_df = pd.DataFrame([result.summary])
        summary_df.to_csv(output_path / 'summary.csv', index=False)

        station_data = []
        for sc in result.station_congestion.values():
            station_data.append({
                'station_id': sc.station_id,
                'station_name': sc.station_name,
                'line_id': sc.line_id,
                'total_entries': sc.total_entries,
                'total_exits': sc.total_exits,
                'entry_flow': sc.entry_flow,
                'exit_flow': sc.exit_flow,
                'congestion_index': sc.congestion_index,
                'level': sc.level,
                'is_transfer': sc.is_transfer,
                'transfer_lines': ','.join(sc.transfer_lines) if sc.transfer_lines else ''
            })

        pd.DataFrame(station_data).to_csv(output_path / 'station_congestion.csv', index=False)

        logger.info("All results saved successfully")
