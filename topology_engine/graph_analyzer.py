import networkx as nx
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import logging
from scipy import stats

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class NetworkMetrics:
    total_nodes: int
    total_edges: int
    average_degree: float
    density: float
    diameter: float
    average_path_length: float
    clustering_coefficient: float
    assortativity: float
    components: int
    largest_component_size: int


@dataclass
class CriticalStation:
    station_id: str
    station_name: str
    criticality_score: float
    ranking: int
    reasons: List[str] = field(default_factory=list)


class GraphAnalyzer:
    """图分析器"""

    def __init__(self, graph: nx.Graph):
        self.graph = graph
        self.metrics: Optional[NetworkMetrics] = None

    def compute_basic_metrics(self) -> NetworkMetrics:
        """计算基本网络指标"""
        logger.info("Computing basic network metrics...")

        total_nodes = self.graph.number_of_nodes()
        total_edges = self.graph.number_of_edges()

        if total_nodes > 0:
            average_degree = 2 * total_edges / total_nodes
        else:
            average_degree = 0.0

        density = nx.density(self.graph)

        if nx.is_connected(self.graph):
            diameter = nx.diameter(self.graph)
            average_path_length = nx.average_shortest_path_length(self.graph, weight='travel_time')
        else:
            largest_cc = max(nx.connected_components(self.graph), key=len)
            subgraph = self.graph.subgraph(largest_cc)
            diameter = nx.diameter(subgraph) if len(largest_cc) > 1 else 0
            average_path_length = nx.average_shortest_path_length(subgraph, weight='travel_time') if len(largest_cc) > 1 else 0

        clustering_coefficient = nx.average_clustering(self.graph)

        try:
            assortativity = nx.degree_assortativity_coefficient(self.graph)
        except:
            assortativity = 0.0

        components = nx.number_connected_components(self.graph)
        largest_component_size = len(max(nx.connected_components(self.graph), key=len))

        self.metrics = NetworkMetrics(
            total_nodes=total_nodes,
            total_edges=total_edges,
            average_degree=average_degree,
            density=density,
            diameter=diameter,
            average_path_length=average_path_length,
            clustering_coefficient=clustering_coefficient,
            assortativity=assortativity,
            components=components,
            largest_component_size=largest_component_size
        )

        return self.metrics

    def compute_centrality_measures(self) -> pd.DataFrame:
        """计算各种中心性指标"""
        logger.info("Computing centrality measures...")

        degree_centrality = nx.degree_centrality(self.graph)
        betweenness_centrality = nx.betweenness_centrality(self.graph, weight='travel_time')
        closeness_centrality = nx.closeness_centrality(self.graph, distance='travel_time')
        eigenvector_centrality = nx.eigenvector_centrality(self.graph, weight='travel_time', max_iter=1000)

        data = []
        for node in self.graph.nodes():
            node_data = self.graph.nodes[node]
            data.append({
                'station_id': node,
                'station_name': node_data.get('station_name', node),
                'line_id': node_data.get('line_id', ''),
                'is_transfer': node_data.get('is_transfer', False),
                'degree_centrality': degree_centrality.get(node, 0),
                'betweenness_centrality': betweenness_centrality.get(node, 0),
                'closeness_centrality': closeness_centrality.get(node, 0),
                'eigenvector_centrality': eigenvector_centrality.get(node, 0),
                'degree': self.graph.degree(node)
            })

        df = pd.DataFrame(data)
        df['composite_centrality'] = (
            df['degree_centrality'] * 0.2 +
            df['betweenness_centrality'] * 0.4 +
            df['closeness_centrality'] * 0.2 +
            df['eigenvector_centrality'] * 0.2
        )

        return df

    def identify_critical_stations(
        self,
        top_n: int = 10
    ) -> List[CriticalStation]:
        """识别关键站点"""
        logger.info(f"Identifying top {top_n} critical stations...")

        centrality_df = self.compute_centrality_measures()

        critical_stations = []

        for idx, row in centrality_df.nlargest(top_n, 'composite_centrality').iterrows():
            reasons = []
            if row['is_transfer']:
                reasons.append('换乘站')
            if row['betweenness_centrality'] > centrality_df['betweenness_centrality'].median():
                reasons.append('高介数中心性')
            if row['degree'] >= 3:
                reasons.append(f'高度连接度({row["degree"]})')

            critical_stations.append(CriticalStation(
                station_id=row['station_id'],
                station_name=row['station_name'],
                criticality_score=row['composite_centrality'],
                ranking=len(critical_stations) + 1,
                reasons=reasons
            ))

        return critical_stations

    def analyze_line_importance(self) -> pd.DataFrame:
        """分析各线路重要性"""
        logger.info("Analyzing line importance...")

        line_data = {}

        for node in self.graph.nodes():
            node_data = self.graph.nodes[node]
            line_id = node_data.get('line_id', 'unknown')
            is_transfer = node_data.get('is_transfer', False)

            if line_id not in line_data:
                line_data[line_id] = {
                    'stations': [],
                    'transfer_stations': [],
                    'total_degree': 0
                }

            line_data[line_id]['stations'].append(node)
            if is_transfer:
                line_data[line_id]['transfer_stations'].append(node)
            line_data[line_id]['total_degree'] += self.graph.degree(node)

        results = []
        for line_id, data in line_data.items():
            subgraph = self.graph.subgraph(data['stations'])
            results.append({
                'line_id': line_id,
                'total_stations': len(data['stations']),
                'transfer_stations': len(data['transfer_stations']),
                'avg_degree': data['total_degree'] / len(data['stations']) if data['stations'] else 0,
                'internal_edges': subgraph.number_of_edges(),
                'external_edges': data['total_degree'] // 2 - subgraph.number_of_edges(),
                'transfer_ratio': len(data['transfer_stations']) / len(data['stations']) if data['stations'] else 0
            })

        return pd.DataFrame(results)

    def analyze_connectivity(self) -> Dict[str, Any]:
        """分析网络连通性"""
        logger.info("Analyzing network connectivity...")

        is_connected = nx.is_connected(self.graph)
        components = list(nx.connected_components(self.graph))

        node_connectivity = nx.node_connectivity(self.graph) if is_connected else 0
        edge_connectivity = nx.edge_connectivity(self.graph) if is_connected else 0

        articulation_points = list(nx.articulation_points(self.graph))
        bridges = list(nx.bridges(self.graph))

        return {
            'is_connected': is_connected,
            'num_components': len(components),
            'component_sizes': [len(c) for c in components],
            'node_connectivity': node_connectivity,
            'edge_connectivity': edge_connectivity,
            'articulation_points': articulation_points,
            'num_articulation_points': len(articulation_points),
            'bridges': bridges,
            'num_bridges': len(bridges)
        }

    def simulate_station_removal(
        self,
        station_ids: List[str]
    ) -> Dict[str, Any]:
        """模拟移除站点后的网络变化"""
        logger.info(f"Simulating removal of stations: {station_ids}")

        original_metrics = self.compute_basic_metrics()

        new_graph = self.graph.copy()
        new_graph.remove_nodes_from(station_ids)

        if new_graph.number_of_nodes() == 0:
            return {
                'removed_stations': station_ids,
                'original_metrics': original_metrics.__dict__,
                'new_metrics': None,
                'impact': 'All nodes removed'
            }

        new_analyzer = GraphAnalyzer(new_graph)
        new_metrics = new_analyzer.compute_basic_metrics()

        original_centrality = self.compute_centrality_measures()
        new_centrality = new_analyzer.compute_centrality_measures()

        impact = {
            'node_reduction': (original_metrics.total_nodes - new_metrics.total_nodes) / original_metrics.total_nodes,
            'edge_reduction': (original_metrics.total_edges - new_metrics.total_edges) / original_metrics.total_edges,
            'diameter_change': new_metrics.diameter - original_metrics.diameter,
            'avg_path_change': new_metrics.average_path_length - original_metrics.average_path_length
        }

        most_affected = []
        if not original_centrality.empty and not new_centrality.empty:
            merged = original_centrality.merge(
                new_centrality,
                on='station_id',
                suffixes=('_orig', '_new')
            )
            if 'composite_centrality_orig' in merged.columns and 'composite_centrality_new' in merged.columns:
                merged['centrality_change'] = (
                    merged['composite_centrality_new'] - merged['composite_centrality_orig']
                )
                most_affected = merged.nlargest(5, 'centrality_change')[
                    ['station_id', 'station_name_orig', 'centrality_change']
                ].to_dict('records')

        return {
            'removed_stations': station_ids,
            'original_metrics': original_metrics.__dict__,
            'new_metrics': new_metrics.__dict__,
            'impact': impact,
            'most_affected_stations': most_affected
        }

    def get_full_analysis(self) -> Dict[str, Any]:
        """获取完整分析报告"""
        logger.info("Generating full network analysis...")

        basic_metrics = self.compute_basic_metrics()
        centrality_df = self.compute_centrality_measures()
        critical_stations = self.identify_critical_stations()
        line_importance = self.analyze_line_importance()
        connectivity = self.analyze_connectivity()

        return {
            'basic_metrics': basic_metrics.__dict__,
            'centrality_statistics': {
                'degree': centrality_df['degree_centrality'].describe().to_dict(),
                'betweenness': centrality_df['betweenness_centrality'].describe().to_dict(),
                'closeness': centrality_df['closeness_centrality'].describe().to_dict()
            },
            'critical_stations': [
                {
                    'station_id': cs.station_id,
                    'station_name': cs.station_name,
                    'score': cs.criticality_score,
                    'ranking': cs.ranking,
                    'reasons': cs.reasons
                }
                for cs in critical_stations
            ],
            'line_importance': line_importance.to_dict('records'),
            'connectivity': connectivity
        }

    def export_analysis_to_dataframe(self) -> pd.DataFrame:
        """导出分析结果为DataFrame"""
        centrality_df = self.compute_centrality_measures()
        return centrality_df
