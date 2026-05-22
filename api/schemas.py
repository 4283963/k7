from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class FailureTypeEnum(str, Enum):
    SINGLE_STATION = "single_station"
    LINE_SEGMENT = "line_segment"
    ENTIRE_LINE = "entire_line"
    MULTIPLE_STATIONS = "multiple_stations"
    RANDOM = "random"


class AFCDataUploadResponse(BaseModel):
    success: bool
    message: str
    original_record_count: int
    cleaned_record_count: int
    output_path: Optional[str] = None


class StationCongestionInfo(BaseModel):
    station_id: str
    station_name: str
    line_id: str
    congestion_index: float
    level: str
    is_transfer: bool


class CongestionAnalysisResponse(BaseModel):
    success: bool
    summary: Dict[str, Any]
    station_congestion: List[StationCongestionInfo]
    anomaly_count: int


class StationInfo(BaseModel):
    id: str
    name: str
    line_id: str
    line_name: str
    is_transfer: bool
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    design_capacity: int = 1000


class EdgeInfo(BaseModel):
    source: str
    target: str
    line_id: str
    line_name: str
    travel_time: float
    distance: float
    capacity: int


class NetworkTopologyResponse(BaseModel):
    success: bool
    nodes: List[StationInfo]
    edges: List[Dict[str, Any]]
    lines: Dict[str, List[str]]
    transfer_stations: List[str]


class FailureScenarioRequest(BaseModel):
    scenario_id: str
    scenario_name: str
    failure_type: FailureTypeEnum
    failed_stations: List[str]
    description: str = ""
    start_time: float = 0.0
    duration: float = 60.0


class PropagationStep(BaseModel):
    time_step: float
    failed_stations: int
    congested_stations: int
    affected_stations: int
    normal_stations: int
    avg_congestion: float
    max_congestion: float


class SimulationResponse(BaseModel):
    success: bool
    scenario_id: str
    summary: Dict[str, Any]
    propagation_steps: List[PropagationStep]
    station_results: List[Dict[str, Any]]
    metrics: Dict[str, Any]


class AnalysisReportResponse(BaseModel):
    success: bool
    basic_metrics: Dict[str, Any]
    critical_stations: List[Dict[str, Any]]
    line_importance: List[Dict[str, Any]]
    connectivity: Dict[str, Any]


class WhatIfPredictionRequest(BaseModel):
    timestamp: str = Field(..., description="时间戳，格式: HH:MM")
    failed_stations: List[str] = Field(..., description="初始故障站点列表")
    prediction_horizons: List[int] = Field(default=[5, 15, 30], description="预测时间点（分钟）")


class StationPrediction(BaseModel):
    station_id: str
    station_name: str
    line_id: str
    status: str
    congestion_level: float
    edge_weight: float


class WhatIfPredictionResponse(BaseModel):
    success: bool
    timestamp: str
    predictions: Dict[int, List[StationPrediction]]
    summary: Dict[str, Any]
