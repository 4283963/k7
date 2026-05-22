import networkx as nx
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import logging
import json
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class StationNode:
    station_id: str
    station_name: str
    line_id: str
    line_name: str
    is_transfer: bool = False
    transfer_lines: List[str] = field(default_factory=list)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    design_capacity: int = 1000
    platform_count: int = 2
    attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LineEdge:
    from_station: str
    to_station: str
    line_id: str
    line_name: str
    travel_time: float = 2.0
    distance: float = 1.0
    capacity: int = 20000
    attributes: Dict[str, Any] = field(default_factory=dict)


class MetroGraph:
    """地铁网络图构建器"""

    def __init__(self):
        self.graph = nx.Graph()
        self.stations: Dict[str, StationNode] = {}
        self.lines: Dict[str, List[str]] = {}
        self.transfer_stations: List[str] = []

    def add_station(self, station: StationNode) -> None:
        """添加站点"""
        if station.station_id in self.stations:
            logger.warning(f"Station {station.station_id} already exists, updating...")

        self.stations[station.station_id] = station
        self.graph.add_node(
            station.station_id,
            station_name=station.station_name,
            line_id=station.line_id,
            line_name=station.line_name,
            is_transfer=station.is_transfer,
            transfer_lines=station.transfer_lines,
            latitude=station.latitude,
            longitude=station.longitude,
            design_capacity=station.design_capacity,
            platform_count=station.platform_count,
            **station.attributes
        )

        if station.line_id not in self.lines:
            self.lines[station.line_id] = []
        if station.station_id not in self.lines[station.line_id]:
            self.lines[station.line_id].append(station.station_id)

        if station.is_transfer and station.station_id not in self.transfer_stations:
            self.transfer_stations.append(station.station_id)

        logger.info(f"Added station: {station.station_name} ({station.station_id})")

    def add_edge(self, edge: LineEdge) -> None:
        """添加线路边"""
        if not self.graph.has_node(edge.from_station):
            logger.warning(f"Station {edge.from_station} not found in graph")
            return
        if not self.graph.has_node(edge.to_station):
            logger.warning(f"Station {edge.to_station} not found in graph")
            return

        self.graph.add_edge(
            edge.from_station,
            edge.to_station,
            line_id=edge.line_id,
            line_name=edge.line_name,
            travel_time=edge.travel_time,
            distance=edge.distance,
            capacity=edge.capacity,
            **edge.attributes
        )

        logger.info(f"Added edge: {edge.from_station} -> {edge.to_station}")

    def load_from_dataframes(
        self,
        stations_df: pd.DataFrame,
        edges_df: pd.DataFrame
    ) -> None:
        """从DataFrame加载网络数据"""
        logger.info("Loading metro network from dataframes...")

        for _, row in stations_df.iterrows():
            transfer_lines = []
            if pd.notna(row.get('transfer_lines')):
                transfer_lines = str(row['transfer_lines']).split(',')

            station = StationNode(
                station_id=str(row['station_id']),
                station_name=row.get('station_name', f"Station {row['station_id']}"),
                line_id=str(row.get('line_id', 'unknown')),
                line_name=row.get('line_name', 'Unknown Line'),
                is_transfer=bool(row.get('is_transfer', False)),
                transfer_lines=transfer_lines,
                latitude=row.get('latitude'),
                longitude=row.get('longitude'),
                design_capacity=int(row.get('design_capacity', 1000)),
                platform_count=int(row.get('platform_count', 2))
            )
            self.add_station(station)

        for _, row in edges_df.iterrows():
            edge = LineEdge(
                from_station=str(row['from_station']),
                to_station=str(row['to_station']),
                line_id=str(row.get('line_id', 'unknown')),
                line_name=row.get('line_name', 'Unknown Line'),
                travel_time=float(row.get('travel_time', 2.0)),
                distance=float(row.get('distance', 1.0)),
                capacity=int(row.get('capacity', 20000))
            )
            self.add_edge(edge)

        logger.info(f"Loaded {len(self.stations)} stations and {self.graph.number_of_edges()} edges")

    def load_from_json(self, json_path: str) -> None:
        """从JSON文件加载网络数据"""
        logger.info(f"Loading metro network from {json_path}")

        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for station_data in data.get('stations', []):
            station = StationNode(**station_data)
            self.add_station(station)

        for edge_data in data.get('edges', []):
            edge = LineEdge(**edge_data)
            self.add_edge(edge)

        logger.info(f"Loaded {len(self.stations)} stations and {self.graph.number_of_edges()} edges")

    def get_shortest_path(
        self,
        source: str,
        target: str,
        weight: str = 'travel_time'
    ) -> List[str]:
        """获取最短路径"""
        try:
            path = nx.shortest_path(self.graph, source, target, weight=weight)
            return path
        except nx.NetworkXNoPath:
            logger.warning(f"No path found between {source} and {target}")
            return []

    def get_path_length(
        self,
        path: List[str],
        weight: str = 'travel_time'
    ) -> float:
        """计算路径长度"""
        total = 0.0
        for i in range(len(path) - 1):
            if self.graph.has_edge(path[i], path[i+1]):
                total += self.graph[path[i]][path[i+1]].get(weight, 1.0)
        return total

    def get_neighbors(self, station_id: str) -> List[str]:
        """获取相邻站点"""
        return list(self.graph.neighbors(station_id))

    def get_stations_by_line(self, line_id: str) -> List[str]:
        """获取某条线路的所有站点"""
        return self.lines.get(line_id, [])

    def get_transfer_stations(self) -> List[str]:
        """获取所有换乘站"""
        return self.transfer_stations

    def compute_centrality(self) -> Dict[str, Dict[str, float]]:
        """计算各种中心性指标"""
        logger.info("Computing centrality measures...")

        centrality = {}

        for station_id in self.graph.nodes():
            centrality[station_id] = {
                'degree': nx.degree_centrality(self.graph).get(station_id, 0),
                'betweenness': nx.betweenness_centrality(self.graph, weight='travel_time').get(station_id, 0),
                'closeness': nx.closeness_centrality(self.graph, distance='travel_time').get(station_id, 0)
            }

        return centrality

    def get_subgraph(self, station_ids: List[str]) -> nx.Graph:
        """获取子图"""
        return self.graph.subgraph(station_ids)

    def export_to_dict(self) -> Dict[str, Any]:
        """导出为字典格式"""
        nodes = []
        for station_id, station in self.stations.items():
            nodes.append({
                'id': station_id,
                'name': station.station_name,
                'line_id': station.line_id,
                'line_name': station.line_name,
                'is_transfer': station.is_transfer,
                'transfer_lines': station.transfer_lines,
                'latitude': station.latitude,
                'longitude': station.longitude,
                'design_capacity': station.design_capacity,
                'platform_count': station.platform_count
            })

        edges = []
        for u, v, data in self.graph.edges(data=True):
            edges.append({
                'source': u,
                'target': v,
                'line_id': data.get('line_id', ''),
                'line_name': data.get('line_name', ''),
                'travel_time': data.get('travel_time', 0),
                'distance': data.get('distance', 0),
                'capacity': data.get('capacity', 0)
            })

        return {
            'nodes': nodes,
            'edges': edges,
            'lines': self.lines,
            'transfer_stations': self.transfer_stations
        }

    def save_to_json(self, output_path: str) -> None:
        """保存为JSON文件"""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.export_to_dict(), f, ensure_ascii=False, indent=2)

        logger.info(f"Metro graph saved to {output_path}")

    def __len__(self) -> int:
        return len(self.stations)

    def __contains__(self, station_id: str) -> bool:
        return station_id in self.stations
