from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import List, Optional, Dict, Any
import pandas as pd
import json
import tempfile
import os
from pathlib import Path
import logging

from .schemas import (
    AFCDataUploadResponse,
    CongestionAnalysisResponse,
    NetworkTopologyResponse,
    FailureScenarioRequest,
    SimulationResponse,
    StationInfo,
    PropagationStep,
    AnalysisReportResponse,
    WhatIfPredictionRequest,
    WhatIfPredictionResponse,
    StationPrediction
)
from data_pipeline import AFCPipeline
from topology_engine import MetroGraph, FailureSimulator, GraphAnalyzer, PropagationConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="地铁故障传播分析系统 API",
    description="用于分析地铁故障后客运压力通过换乘站向全网扩散的系统",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pipeline = AFCPipeline()
metro_graph = MetroGraph()
simulator: Optional[FailureSimulator] = None
analyzer: Optional[GraphAnalyzer] = None

BASE_DATA_DIR = Path(__file__).parent.parent / "data"
BASE_DATA_DIR.mkdir(exist_ok=True)


@app.get("/")
async def root():
    return {
        "message": "地铁故障传播分析系统 API",
        "version": "1.0.0",
        "endpoints": {
            "data_pipeline": "/api/pipeline/*",
            "topology": "/api/topology/*",
            "simulation": "/api/simulation/*",
            "analysis": "/api/analysis/*"
        }
    }


@app.post("/api/pipeline/upload", response_model=AFCDataUploadResponse)
async def upload_afc_data(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None
):
    """上传AFC刷卡数据文件"""
    try:
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ['.csv', '.xlsx', '.xls', '.parquet']:
            raise HTTPException(status_code=400, detail="不支持的文件格式")

        temp_path = BASE_DATA_DIR / "raw" / file.filename
        temp_path.parent.mkdir(exist_ok=True)

        content = await file.read()
        with open(temp_path, "wb") as f:
            f.write(content)

        file_type = 'csv' if file_ext == '.csv' else ('excel' if file_ext in ['.xlsx', '.xls'] else 'parquet')
        df = pipeline.cleaner.load_data(str(temp_path), file_type)
        cleaned_df = pipeline.cleaner.clean(df)

        processed_path = BASE_DATA_DIR / "processed" / f"cleaned_{Path(file.filename).stem}.parquet"
        processed_path.parent.mkdir(exist_ok=True)
        cleaned_df.to_parquet(processed_path, index=False)

        return AFCDataUploadResponse(
            success=True,
            message=f"文件处理成功，共 {len(cleaned_df)} 条有效记录",
            original_record_count=len(df),
            cleaned_record_count=len(cleaned_df),
            output_path=str(processed_path)
        )

    except Exception as e:
        logger.error(f"文件处理失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pipeline/analyze", response_model=CongestionAnalysisResponse)
async def analyze_congestion(
    data_path: str,
    station_info_path: Optional[str] = None,
    is_peak: bool = False
):
    """分析拥堵指数"""
    try:
        if not Path(data_path).exists():
            raise HTTPException(status_code=404, detail="数据文件不存在")

        result = pipeline.run(data_path, station_info_path, is_peak=is_peak)

        station_data = []
        for sid, sc in result.station_congestion.items():
            station_data.append({
                "station_id": sc.station_id,
                "station_name": sc.station_name,
                "line_id": sc.line_id,
                "congestion_index": sc.congestion_index,
                "level": sc.level,
                "is_transfer": sc.is_transfer
            })

        return CongestionAnalysisResponse(
            success=True,
            summary=result.summary,
            station_congestion=station_data,
            anomaly_count=len(result.anomalies)
        )

    except Exception as e:
        logger.error(f"拥堵分析失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/topology/load")
async def load_network_topology(
    stations_file: UploadFile = File(...),
    edges_file: UploadFile = File(...)
):
    """加载地铁网络拓扑"""
    try:
        stations_content = await stations_file.read()
        edges_content = await edges_file.read()

        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as stemp:
            stemp.write(stations_content)
            stations_path = stemp.name

        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as etemp:
            etemp.write(edges_content)
            edges_path = etemp.name

        stations_df = pd.read_csv(stations_path)
        edges_df = pd.read_csv(edges_path)

        metro_graph.load_from_dataframes(stations_df, edges_df)

        global simulator, analyzer
        simulator = FailureSimulator(metro_graph)
        analyzer = GraphAnalyzer(metro_graph.graph)

        os.unlink(stations_path)
        os.unlink(edges_path)

        return {
            "success": True,
            "message": f"网络拓扑加载成功，共 {len(metro_graph)} 个站点，{metro_graph.graph.number_of_edges()} 条边",
            "station_count": len(metro_graph),
            "edge_count": metro_graph.graph.number_of_edges(),
            "line_count": len(metro_graph.lines),
            "transfer_station_count": len(metro_graph.transfer_stations)
        }

    except Exception as e:
        logger.error(f"加载网络拓扑失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/topology", response_model=NetworkTopologyResponse)
async def get_network_topology():
    """获取网络拓扑数据"""
    if len(metro_graph) == 0:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    try:
        data = metro_graph.export_to_dict()
        return NetworkTopologyResponse(
            success=True,
            nodes=[
                StationInfo(
                    id=node['id'],
                    name=node['name'],
                    line_id=node['line_id'],
                    line_name=node['line_name'],
                    is_transfer=node['is_transfer'],
                    latitude=node.get('latitude'),
                    longitude=node.get('longitude'),
                    design_capacity=node.get('design_capacity', 1000)
                )
                for node in data['nodes']
            ],
            edges=data['edges'],
            lines=data['lines'],
            transfer_stations=data['transfer_stations']
        )

    except Exception as e:
        logger.error(f"获取网络拓扑失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/simulation/scenario")
async def create_failure_scenario(request: FailureScenarioRequest):
    """创建故障场景"""
    if simulator is None:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    try:
        scenario = simulator.create_scenario(
            scenario_id=request.scenario_id,
            scenario_name=request.scenario_name,
            failure_type=request.failure_type,
            failed_stations=request.failed_stations,
            description=request.description
        )

        return {
            "success": True,
            "message": f"场景创建成功: {scenario.scenario_name}",
            "scenario": {
                "scenario_id": scenario.scenario_id,
                "scenario_name": scenario.scenario_name,
                "failure_type": scenario.failure_type.value,
                "failed_stations": scenario.failed_stations
            }
        }

    except Exception as e:
        logger.error(f"创建故障场景失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/simulation/run", response_model=SimulationResponse)
async def run_simulation(
    scenario_id: str,
    max_steps: int = 20
):
    """运行故障传播模拟"""
    if simulator is None:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    scenario = None
    for s in simulator.scenarios:
        if s.scenario_id == scenario_id:
            scenario = s
            break

    if scenario is None:
        raise HTTPException(status_code=404, detail="场景不存在")

    try:
        result = simulator.run_simulation(scenario, max_steps=max_steps)

        propagation_steps = []
        for step in result.propagation_history:
            propagation_steps.append(PropagationStep(
                time_step=step['time_step'],
                failed_stations=step['failed_stations'],
                congested_stations=step['congested_stations'],
                affected_stations=step['affected_stations'],
                normal_stations=step['normal_stations'],
                avg_congestion=step['avg_congestion'],
                max_congestion=step['max_congestion']
            ))

        station_results = []
        for sid, sr in result.station_results.items():
            station_results.append({
                "station_id": sid,
                "station_name": sr['station_name'],
                "line_id": sr['line_id'],
                "final_status": sr['final_status'],
                "max_congestion": sr['max_congestion'],
                "affected_time": sr['affected_time']
            })

        return SimulationResponse(
            success=True,
            scenario_id=scenario_id,
            summary=result.summary,
            propagation_steps=propagation_steps,
            station_results=station_results,
            metrics=result.metrics
        )

    except Exception as e:
        logger.error(f"模拟运行失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/analysis/report", response_model=AnalysisReportResponse)
async def get_analysis_report():
    """获取网络分析报告"""
    if analyzer is None:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    try:
        report = analyzer.get_full_analysis()
        return AnalysisReportResponse(
            success=True,
            basic_metrics=report['basic_metrics'],
            critical_stations=report['critical_stations'],
            line_importance=report['line_importance'],
            connectivity=report['connectivity']
        )

    except Exception as e:
        logger.error(f"生成分析报告失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/analysis/centrality")
async def get_centrality_measures():
    """获取中心性指标"""
    if analyzer is None:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    try:
        df = analyzer.compute_centrality_measures()
        return {
            "success": True,
            "data": df.to_dict('records')
        }

    except Exception as e:
        logger.error(f"计算中心性指标失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/scenarios")
async def list_scenarios():
    """列出所有故障场景"""
    if simulator is None:
        return {"success": True, "scenarios": []}

    try:
        scenarios = []
        for s in simulator.scenarios:
            scenarios.append({
                "scenario_id": s.scenario_id,
                "scenario_name": s.scenario_name,
                "failure_type": s.failure_type.value,
                "failed_stations": s.failed_stations,
                "description": s.description
            })

        return {"success": True, "scenarios": scenarios}

    except Exception as e:
        logger.error(f"获取场景列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/simulation/results/{scenario_id}")
async def get_simulation_result(scenario_id: str):
    """获取指定场景的模拟结果"""
    if simulator is None:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    result = simulator.get_result(scenario_id)
    if result is None:
        raise HTTPException(status_code=404, detail="场景结果不存在")

    try:
        return {
            "success": True,
            "scenario": {
                "scenario_id": result.scenario.scenario_id,
                "scenario_name": result.scenario.scenario_name
            },
            "summary": result.summary,
            "metrics": result.metrics,
            "propagation_history": result.propagation_history
        }

    except Exception as e:
        logger.error(f"获取模拟结果失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/whatif/predict", response_model=WhatIfPredictionResponse)
async def whatif_prediction(request: WhatIfPredictionRequest):
    """What-If 突发故障预测：根据时间戳预测不同时间点的全网拥堵"""
    if len(metro_graph) == 0:
        raise HTTPException(status_code=400, detail="请先加载网络拓扑数据")

    try:
        from topology_engine import PropagationModel, PropagationConfig

        stations_data = metro_graph.export_to_dict()['nodes']

        base_congestion = pipeline.calculator.generate_dynamic_base_congestion(
            request.timestamp,
            stations_data
        )

        config = PropagationConfig(
            transfer_impact_factor=0.3,
            neighbor_impact_factor=0.2,
            congestion_threshold=0.6,
            failure_threshold=0.9,
            max_propagation_steps=30
        )

        model = PropagationModel(metro_graph.graph, config)

        predictions = {}
        all_predictions = {}

        max_steps = max(request.prediction_horizons) + 1

        model._initialize_states()
        model.set_initial_failure(request.failed_stations)

        for step_num in range(1, max_steps + 1):
            result = model.step(step_num, base_congestion)

            if step_num in request.prediction_horizons:
                station_predictions = []
                for sid, state in model.states.items():
                    station_data = metro_graph.graph.nodes[sid]

                    edge_weight = 1.0
                    if state.status.value == 3:
                        edge_weight = 3.0
                    elif state.status.value == 2:
                        edge_weight = 2.0
                    elif state.status.value == 1:
                        edge_weight = 1.5

                    station_predictions.append(StationPrediction(
                        station_id=sid,
                        station_name=station_data.get('station_name', sid),
                        line_id=station_data.get('line_id', ''),
                        status=state.status.value_str,
                        congestion_level=state.congestion_level,
                        edge_weight=edge_weight
                    ))

                predictions[step_num] = station_predictions
                all_predictions[step_num] = {
                    'stations': station_predictions,
                    'summary': {
                        'failed': result['failed_stations'],
                        'congested': result['congested_stations'],
                        'affected': result['affected_stations'],
                        'normal': result['normal_stations'],
                        'avg_congestion': result['avg_congestion']
                    }
                }

        summary = {
            'timestamp': request.timestamp,
            'prediction_horizons': request.prediction_horizons,
            'failed_stations': request.failed_stations,
            'period': pipeline.calculator.get_time_period_profile(request.timestamp)['period']
        }

        return WhatIfPredictionResponse(
            success=True,
            timestamp=request.timestamp,
            predictions=predictions,
            summary=summary
        )

    except Exception as e:
        logger.error(f"What-If 预测失败: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "graph_loaded": len(metro_graph) > 0,
        "simulator_ready": simulator is not None,
        "analyzer_ready": analyzer is not None
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
