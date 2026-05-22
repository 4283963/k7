import pandas as pd
import numpy as np
from typing import Dict, Optional, Tuple, List, Any
from dataclasses import dataclass, field
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class StationCongestion:
    station_id: str
    station_name: str
    line_id: str
    total_entries: int = 0
    total_exits: int = 0
    entry_flow: float = 0.0
    exit_flow: float = 0.0
    congestion_index: float = 0.0
    level: str = "normal"
    is_transfer: bool = False
    transfer_lines: List[str] = field(default_factory=list)


class CongestionCalculator:
    """拥堵指数计算器"""

    CONGESTION_LEVELS = [
        (0.0, 0.3, 'normal'),
        (0.3, 0.6, 'moderate'),
        (0.6, 0.8, 'heavy'),
        (0.8, 1.0, 'severe'),
        (1.0, float('inf'), 'extreme')
    ]

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.time_window = self.config.get('time_window', 15)
        self.capacity_base = self.config.get('capacity_base', 1000)
        self.transfer_multiplier = self.config.get('transfer_multiplier', 1.5)
        self.peak_multiplier = self.config.get('peak_multiplier', 1.3)

    def calculate_flow(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算各站点分时流量"""
        logger.info("Calculating station flow...")

        df = df.copy()
        df['time_bin'] = df['transaction_time'].dt.floor(f'{self.time_window}min')

        flow_df = df.groupby(
            ['station_id', 'station_name', 'line_id', 'time_bin', 'transaction_type']
        ).agg(
            count=('card_id', 'nunique'),
            total_amount=('amount', 'sum')
        ).reset_index()

        flow_pivot = flow_df.pivot_table(
            index=['station_id', 'station_name', 'line_id', 'time_bin'],
            columns='transaction_type',
            values='count',
            fill_value=0
        ).reset_index()

        if 'entry' not in flow_pivot.columns:
            flow_pivot['entry'] = 0
        if 'exit' not in flow_pivot.columns:
            flow_pivot['exit'] = 0

        flow_pivot['net_flow'] = flow_pivot['entry'] - flow_pivot['exit']
        flow_pivot['total_flow'] = flow_pivot['entry'] + flow_pivot['exit']

        return flow_pivot

    def calculate_station_capacity(self, station_info: pd.DataFrame) -> Dict[str, float]:
        """计算各站点设计容量"""
        capacities = {}
        for _, row in station_info.iterrows():
            base_capacity = self.capacity_base
            if row.get('is_transfer', False):
                base_capacity *= self.transfer_multiplier
            capacities[row['station_id']] = base_capacity * (1 + 0.1 * row.get('platform_count', 2))
        return capacities

    def _get_congestion_level(self, index: float) -> str:
        """根据拥堵指数获取等级"""
        for lower, upper, level in self.CONGESTION_LEVELS:
            if lower <= index < upper:
                return level
        return 'extreme'

    def calculate_congestion_index(
        self,
        flow_df: pd.DataFrame,
        station_info: Optional[pd.DataFrame] = None,
        is_peak: bool = False
    ) -> pd.DataFrame:
        """计算拥堵指数"""
        logger.info("Calculating congestion indices...")

        df = flow_df.copy()

        if station_info is not None and 'station_id' in station_info.columns:
            df = df.merge(
                station_info[['station_id', 'is_transfer', 'design_capacity', 'transfer_lines']],
                on='station_id',
                how='left'
            )
            df['is_transfer'] = df['is_transfer'].fillna(False)
            capacities = df['design_capacity'].fillna(self.capacity_base).to_dict()
        else:
            df['is_transfer'] = False
            df['design_capacity'] = self.capacity_base
            capacities = {sid: self.capacity_base for sid in df['station_id'].unique()}

        peak_factor = self.peak_multiplier if is_peak else 1.0

        def calc_row_congestion(row):
            capacity = capacities.get(row['station_id'], self.capacity_base) * peak_factor
            if capacity <= 0:
                return 0.0

            flow_intensity = row['total_flow'] / capacity
            entry_exit_ratio = min(row['entry'], row['exit']) / (max(row['entry'], row['exit']) + 1e-6)
            transfer_factor = self.transfer_multiplier if row.get('is_transfer', False) else 1.0

            congestion = (0.6 * flow_intensity + 0.4 * (1 - entry_exit_ratio)) * transfer_factor
            return min(congestion, 2.0)

        df['congestion_index'] = df.apply(calc_row_congestion, axis=1)
        df['congestion_level'] = df['congestion_index'].apply(self._get_congestion_level)

        return df

    def aggregate_by_station(
        self,
        congestion_df: pd.DataFrame,
        station_info: Optional[pd.DataFrame] = None
    ) -> Dict[str, StationCongestion]:
        """按站点聚合拥堵数据"""
        logger.info("Aggregating congestion data by station...")

        result = {}

        for station_id, group in congestion_df.groupby('station_id'):
            first_row = group.iloc[0]
            is_transfer = first_row.get('is_transfer', False)
            transfer_lines = first_row.get('transfer_lines', []) if isinstance(first_row.get('transfer_lines'), list) else []

            congestion = StationCongestion(
                station_id=station_id,
                station_name=first_row['station_name'],
                line_id=first_row['line_id'],
                total_entries=int(group['entry'].sum()),
                total_exits=int(group['exit'].sum()),
                entry_flow=float(group['entry'].mean()),
                exit_flow=float(group['exit'].mean()),
                congestion_index=float(group['congestion_index'].mean()),
                level=self._get_congestion_level(group['congestion_index'].mean()),
                is_transfer=is_transfer,
                transfer_lines=transfer_lines
            )

            result[station_id] = congestion

        return result

    def detect_anomalies(
        self,
        congestion_df: pd.DataFrame,
        threshold: float = 0.8,
        min_duration: int = 2
    ) -> pd.DataFrame:
        """检测异常拥堵事件"""
        logger.info("Detecting congestion anomalies...")

        df = congestion_df.sort_values(['station_id', 'time_bin']).copy()
        df['is_anomaly'] = df['congestion_index'] >= threshold

        anomaly_events = []

        for station_id, group in df.groupby('station_id'):
            group = group.sort_values('time_bin')
            in_anomaly = False
            anomaly_start = None
            duration = 0

            for _, row in group.iterrows():
                if row['is_anomaly'] and not in_anomaly:
                    in_anomaly = True
                    anomaly_start = row['time_bin']
                    duration = 1
                elif row['is_anomaly'] and in_anomaly:
                    duration += 1
                elif not row['is_anomaly'] and in_anomaly:
                    if duration >= min_duration:
                        anomaly_events.append({
                            'station_id': station_id,
                            'station_name': row['station_name'],
                            'start_time': anomaly_start,
                            'end_time': row['time_bin'],
                            'duration_bins': duration,
                            'max_congestion': group[
                                (group['time_bin'] >= anomaly_start) &
                                (group['time_bin'] <= row['time_bin'])
                            ]['congestion_index'].max(),
                            'avg_congestion': group[
                                (group['time_bin'] >= anomaly_start) &
                                (group['time_bin'] <= row['time_bin'])
                            ]['congestion_index'].mean()
                        })
                    in_anomaly = False
                    duration = 0

            if in_anomaly and duration >= min_duration:
                last_row = group.iloc[-1]
                anomaly_events.append({
                    'station_id': station_id,
                    'station_name': last_row['station_name'],
                    'start_time': anomaly_start,
                    'end_time': last_row['time_bin'],
                    'duration_bins': duration,
                    'max_congestion': group[group['time_bin'] >= anomaly_start]['congestion_index'].max(),
                    'avg_congestion': group[group['time_bin'] >= anomaly_start]['congestion_index'].mean()
                })

        return pd.DataFrame(anomaly_events)

    def get_congestion_summary(
        self,
        congestion_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """获取拥堵情况汇总"""
        total_stations = congestion_df['station_id'].nunique()
        level_counts = congestion_df.groupby('station_id')['congestion_level'].last().value_counts()

        return {
            'total_stations': total_stations,
            'avg_congestion': float(congestion_df['congestion_index'].mean()),
            'max_congestion': float(congestion_df['congestion_index'].max()),
            'level_distribution': level_counts.to_dict(),
            'congested_stations': int((congestion_df.groupby('station_id')['congestion_index'].max() >= 0.6).sum())
        }

    def get_time_period_profile(self, timestamp: str) -> Dict[str, float]:
        """根据时间戳获取时段客流特征"""
        try:
            hour, minute = map(int, timestamp.split(':'))
            time_decimal = hour + minute / 60.0
        except (ValueError, AttributeError):
            time_decimal = 12.0

        peak_am_start, peak_am_end = 7.0, 9.0
        peak_pm_start, peak_pm_end = 17.0, 19.0

        if peak_am_start <= time_decimal <= peak_am_end or peak_pm_start <= time_decimal <= peak_pm_end:
            period = "peak"
            flow_multiplier = 1.8
        elif 11.0 <= time_decimal <= 13.0:
            period = "lunch"
            flow_multiplier = 1.3
        elif 22.0 <= time_decimal or time_decimal <= 6.0:
            period = "night"
            flow_multiplier = 0.3
        else:
            period = "normal"
            flow_multiplier = 1.0

        if peak_am_start <= time_decimal <= peak_am_end:
            hour_factor = 1.0 + 0.3 * np.sin((time_decimal - peak_am_start) / (peak_am_end - peak_am_start) * np.pi)
        elif peak_pm_start <= time_decimal <= peak_pm_end:
            hour_factor = 1.0 + 0.3 * np.sin((time_decimal - peak_pm_start) / (peak_pm_end - peak_pm_start) * np.pi)
        else:
            hour_factor = 1.0

        return {
            'period': period,
            'flow_multiplier': flow_multiplier * hour_factor,
            'congestion_base': 0.1 if period == 'night' else 0.3,
            'transfer_factor': 1.2 if period == 'peak' else 1.0
        }

    def generate_dynamic_base_congestion(
        self,
        timestamp: str,
        stations: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """根据时间戳和站点信息生成动态基础拥堵"""
        profile = self.get_time_period_profile(timestamp)

        base_congestion = {}
        for station in stations:
            station_id = station['id']
            is_transfer = station.get('is_transfer', False)
            capacity = station.get('design_capacity', 1000)

            capacity_factor = min(1.5, 1000.0 / (capacity + 1e-6))

            if is_transfer:
                base = profile['congestion_base'] * capacity_factor * profile['transfer_factor']
            else:
                base = profile['congestion_base'] * capacity_factor * 0.8

            base_congestion[station_id] = min(base, 1.0)

        return base_congestion
