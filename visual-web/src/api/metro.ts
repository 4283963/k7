import axios from 'axios'
import type {
  Station,
  Edge,
  PropagationStep,
  SimulationResult
} from '@/stores/metro'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000
})

api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error)
  }
)

export interface TopologyResponse {
  success: boolean
  nodes: Station[]
  edges: Edge[]
  lines: Record<string, string[]>
  transfer_stations: string[]
}

export interface StationPrediction {
  station_id: string
  station_name: string
  line_id: string
  status: string
  congestion_level: number
  edge_weight: number
}

export interface WhatIfPredictionRequest {
  timestamp: string
  failed_stations: string[]
  prediction_horizons?: number[]
}

export interface WhatIfPredictionResponse {
  success: boolean
  timestamp: string
  predictions: Record<number, StationPrediction[]>
  summary: {
    timestamp: string
    prediction_horizons: number[]
    failed_stations: string[]
    period: string
  }
}

export interface ScenarioRequest {
  scenario_id: string
  scenario_name: string
  failure_type: string
  failed_stations: string[]
  description?: string
}

export const metroApi = {
  async healthCheck() {
    return api.get('/health')
  },

  async uploadAFCData(file: File) {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/pipeline/upload', formData)
  },

  async analyzeCongestion(dataPath: string, stationInfoPath?: string, isPeak: boolean = false) {
    const params = new URLSearchParams()
    params.append('data_path', dataPath)
    if (stationInfoPath) params.append('station_info_path', stationInfoPath)
    params.append('is_peak', String(isPeak))
    return api.post(`/pipeline/analyze?${params.toString()}`)
  },

  async loadTopology(stationsFile: File, edgesFile: File) {
    const formData = new FormData()
    formData.append('stations_file', stationsFile)
    formData.append('edges_file', edgesFile)
    return api.post('/topology/load', formData)
  },

  async getTopology(): Promise<TopologyResponse> {
    return api.get('/topology')
  },

  async createScenario(scenarioData: ScenarioRequest) {
    return api.post('/simulation/scenario', scenarioData)
  },

  async getScenarios() {
    return api.get('/scenarios')
  },

  async runSimulation(scenarioId: string, maxSteps: number = 20): Promise<SimulationResult> {
    const params = new URLSearchParams()
    params.append('scenario_id', scenarioId)
    params.append('max_steps', String(maxSteps))
    return api.post(`/simulation/run?${params.toString()}`)
  },

  async getSimulationResult(scenarioId: string) {
    return api.get(`/simulation/results/${scenarioId}`)
  },

  async getAnalysisReport() {
    return api.get('/analysis/report')
  },

  async getCentrality() {
    return api.get('/analysis/centrality')
  },

  async whatIfPredict(request: WhatIfPredictionRequest): Promise<WhatIfPredictionResponse> {
    return api.post('/whatif/predict', request)
  }
}
