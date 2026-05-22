import pandas as pd
import numpy as np
from typing import Optional, Dict, Any
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataCleaner:
    """AFC刷卡数据清洗器"""

    EXPECTED_COLUMNS = [
        'card_id', 'station_id', 'station_name', 'line_id', 'line_name',
        'transaction_type', 'transaction_time', 'amount', 'device_id'
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.min_time = self.config.get('min_time', '2020-01-01')
        self.max_time = self.config.get('max_time', pd.Timestamp.now().strftime('%Y-%m-%d'))

    def load_data(self, file_path: str, file_type: str = 'csv') -> pd.DataFrame:
        """加载原始AFC数据"""
        logger.info(f"Loading data from {file_path}")
        try:
            if file_type == 'csv':
                df = pd.read_csv(file_path)
            elif file_type == 'parquet':
                df = pd.read_parquet(file_path)
            elif file_type == 'excel':
                df = pd.read_excel(file_path)
            else:
                raise ValueError(f"Unsupported file type: {file_type}")
            logger.info(f"Loaded {len(df)} records")
            return df
        except Exception as e:
            logger.error(f"Failed to load data: {e}")
            raise

    def validate_schema(self, df: pd.DataFrame) -> bool:
        """验证数据schema"""
        missing_cols = [col for col in self.EXPECTED_COLUMNS if col not in df.columns]
        if missing_cols:
            logger.warning(f"Missing expected columns: {missing_cols}")
            return False
        return True

    def handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """处理缺失值"""
        initial_count = len(df)

        df = df.dropna(subset=['card_id', 'station_id', 'transaction_time', 'transaction_type'])

        df['station_name'] = df['station_name'].fillna('未知站点')
        df['line_name'] = df['line_name'].fillna('未知线路')
        df['amount'] = df['amount'].fillna(df['amount'].median())
        df['device_id'] = df['device_id'].fillna('unknown')

        removed_count = initial_count - len(df)
        if removed_count > 0:
            logger.info(f"Removed {removed_count} records with missing critical values")

        return df

    def remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """移除重复记录"""
        initial_count = len(df)
        df = df.drop_duplicates(subset=['card_id', 'transaction_time', 'station_id', 'transaction_type'])
        removed_count = initial_count - len(df)
        if removed_count > 0:
            logger.info(f"Removed {removed_count} duplicate records")
        return df

    def parse_datetime(self, df: pd.DataFrame) -> pd.DataFrame:
        """解析时间字段"""
        df['transaction_time'] = pd.to_datetime(df['transaction_time'], errors='coerce')
        df = df.dropna(subset=['transaction_time'])

        df = df[
            (df['transaction_time'] >= self.min_time) &
            (df['transaction_time'] <= self.max_time)
        ]

        df['date'] = df['transaction_time'].dt.date
        df['hour'] = df['transaction_time'].dt.hour
        df['weekday'] = df['transaction_time'].dt.weekday
        df['is_weekend'] = df['weekday'].isin([5, 6])

        return df

    def filter_transaction_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """过滤交易类型"""
        valid_types = ['entry', 'exit', 'in', 'out', '进站', '出站']
        type_mapping = {
            'in': 'entry',
            '进站': 'entry',
            'out': 'exit',
            '出站': 'exit'
        }

        df['transaction_type'] = df['transaction_type'].str.lower().map(type_mapping).fillna(df['transaction_type'])
        df = df[df['transaction_type'].isin(['entry', 'exit'])]

        return df

    def add_time_period(self, df: pd.DataFrame) -> pd.DataFrame:
        """添加时间段标签"""
        def get_period(hour):
            if 6 <= hour < 9:
                return 'morning_peak'
            elif 9 <= hour < 17:
                return 'off_peak'
            elif 17 <= hour < 20:
                return 'evening_peak'
            elif 20 <= hour < 24:
                return 'night'
            else:
                return 'late_night'

        df['time_period'] = df['hour'].apply(get_period)
        return df

    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行完整的数据清洗流程"""
        logger.info("Starting data cleaning process...")

        if not self.validate_schema(df):
            logger.warning("Schema validation failed, proceeding with available columns")

        df = self.handle_missing_values(df)
        df = self.remove_duplicates(df)
        df = self.parse_datetime(df)
        df = self.filter_transaction_types(df)
        df = self.add_time_period(df)

        logger.info(f"Data cleaning completed. {len(df)} records remaining.")
        return df

    def save_cleaned_data(self, df: pd.DataFrame, output_path: str, file_type: str = 'parquet') -> None:
        """保存清洗后的数据"""
        logger.info(f"Saving cleaned data to {output_path}")
        if file_type == 'parquet':
            df.to_parquet(output_path, index=False)
        elif file_type == 'csv':
            df.to_csv(output_path, index=False)
        else:
            raise ValueError(f"Unsupported output file type: {file_type}")
        logger.info("Data saved successfully")
