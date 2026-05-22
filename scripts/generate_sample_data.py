#!/usr/bin/env python3
"""生成示例地铁网络数据和AFC刷卡数据"""

import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
from pathlib import Path
import argparse

DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

LINES = {
    "1号线": {"color": "#e53935", "stations": ["S001", "S002", "S003", "S004", "S005", "S006", "S007", "S008", "S009", "S010"]},
    "2号线": {"color": "#1e88e5", "stations": ["S011", "S012", "S003", "S013", "S014", "S015", "S007", "S016", "S017"]},
    "3号线": {"color": "#43a047", "stations": ["S018", "S019", "S020", "S005", "S021", "S022", "S015", "S023"]},
    "4号线": {"color": "#ff9800", "stations": ["S024", "S025", "S020", "S026", "S013", "S027", "S028"]},
    "5号线": {"color": "#9c27b0", "stations": ["S029", "S030", "S001", "S031", "S012", "S032", "S018", "S033"]}
}

STATION_NAMES = {
    "S001": "火车站", "S002": "文化宫", "S003": "人民广场", "S004": "市政府", "S005": "科技园",
    "S006": "大学城", "S007": "商业中心", "S008": "体育馆", "S009": "医院", "S010": "机场",
    "S011": "北站", "S012": "东大街", "S013": "世纪公园", "S014": "图书馆", "S015": "博物馆",
    "S016": "动物园", "S017": "南站", "S018": "西站", "S019": "工厂区", "S020": "中环路",
    "S021": "软件园", "S022": "金融街", "S023": "东站", "S024": "开发区", "S025": "保税区",
    "S026": "艺术中心", "S027": "美食街", "S028": "度假区", "S029": "港口", "S030": "客运站",
    "S031": "老城区", "S032": "新城区", "S033": "物流园"
}

TRANSFER_STATIONS = ["S003", "S005", "S007", "S013", "S015", "S020"]


def generate_stations_data() -> pd.DataFrame:
    """生成站点数据"""
    stations = []

    base_lat, base_lon = 39.9042, 116.4074

    for line_id, line_info in LINES.items():
        line_stations = line_info["stations"]
        for idx, station_id in enumerate(line_stations):
            is_transfer = station_id in TRANSFER_STATIONS
            transfer_lines = []

            if is_transfer:
                for other_line, other_info in LINES.items():
                    if other_line != line_id and station_id in other_info["stations"]:
                        transfer_lines.append(other_line)

            angle = (idx / len(line_stations)) * 2 * np.pi
            radius = 0.05 * (list(LINES.keys()).index(line_id) + 1)

            stations.append({
                "station_id": station_id,
                "station_name": STATION_NAMES.get(station_id, f"站点{station_id}"),
                "line_id": line_id,
                "line_name": line_id,
                "is_transfer": is_transfer,
                "transfer_lines": ",".join(transfer_lines) if transfer_lines else "",
                "design_capacity": 1500 if is_transfer else 1000,
                "platform_count": 4 if is_transfer else 2,
                "latitude": base_lat + radius * np.sin(angle),
                "longitude": base_lon + radius * np.cos(angle)
            })

    return pd.DataFrame(stations)


def generate_edges_data() -> pd.DataFrame:
    """生成边数据"""
    edges = []

    for line_id, line_info in LINES.items():
        stations = line_info["stations"]
        for i in range(len(stations) - 1):
            edges.append({
                "from_station": stations[i],
                "to_station": stations[i + 1],
                "line_id": line_id,
                "line_name": line_id,
                "travel_time": random.uniform(1.5, 3.0),
                "distance": random.uniform(0.8, 2.0),
                "capacity": 20000
            })

    return pd.DataFrame(edges)


def generate_afc_data(num_records: int = 10000, start_date: str = "2024-01-15") -> pd.DataFrame:
    """生成AFC刷卡数据"""
    all_stations = []
    for line_info in LINES.values():
        all_stations.extend(line_info["stations"])

    station_to_line = {}
    for line_id, line_info in LINES.items():
        for station_id in line_info["stations"]:
            if station_id not in station_to_line:
                station_to_line[station_id] = line_id

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    records = []

    for i in range(num_records):
        card_id = f"C{i:06d}"
        station_id = random.choice(all_stations)
        line_id = station_to_line[station_id]

        hour = np.random.choice(
            [7, 8, 9, 12, 13, 17, 18, 19, 10, 11, 14, 15, 16, 20, 21],
            p=[0.12, 0.18, 0.10, 0.05, 0.05, 0.15, 0.15, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.00]
        )
        minute = random.randint(0, 59)
        second = random.randint(0, 59)

        transaction_dt = start_dt + timedelta(hours=int(hour), minutes=minute, seconds=second)
        transaction_type = random.choice(["entry", "exit"])

        records.append({
            "card_id": card_id,
            "station_id": station_id,
            "station_name": STATION_NAMES.get(station_id, f"站点{station_id}"),
            "line_id": line_id,
            "line_name": line_id,
            "transaction_type": transaction_type,
            "transaction_time": transaction_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "amount": round(random.uniform(2.0, 8.0), 1),
            "device_id": f"D{random.randint(1, 50):03d}"
        })

    df = pd.DataFrame(records)
    df = df.sort_values("transaction_time").reset_index(drop=True)
    return df


def main():
    parser = argparse.ArgumentParser(description="生成示例地铁网络数据")
    parser.add_argument("--afc-records", type=int, default=10000, help="AFC记录数量")
    parser.add_argument("--date", type=str, default="2024-01-15", help="数据日期 (YYYY-MM-DD)")
    args = parser.parse_args()

    print("生成站点数据...")
    stations_df = generate_stations_data()
    stations_path = DATA_DIR / "stations.csv"
    stations_df.to_csv(stations_path, index=False, encoding="utf-8-sig")
    print(f"  保存到: {stations_path} ({len(stations_df)} 条记录)")

    print("生成边数据...")
    edges_df = generate_edges_data()
    edges_path = DATA_DIR / "edges.csv"
    edges_df.to_csv(edges_path, index=False, encoding="utf-8-sig")
    print(f"  保存到: {edges_path} ({len(edges_df)} 条记录)")

    print(f"生成AFC刷卡数据 ({args.afc_records} 条)...")
    afc_df = generate_afc_data(args.afc_records, args.date)
    afc_path = DATA_DIR / "afc_sample.csv"
    afc_df.to_csv(afc_path, index=False, encoding="utf-8-sig")
    print(f"  保存到: {afc_path} ({len(afc_df)} 条记录)")

    print("\n示例数据生成完成!")
    print(f"站点数: {stations_df['station_id'].nunique()}")
    print(f"线路数: {len(LINES)}")
    print(f"换乘站数: {len(TRANSFER_STATIONS)}")


if __name__ == "__main__":
    main()
