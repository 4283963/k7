import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { metroApi } from '@/api/metro'

export interface Station {
  id: string
  name: string
  line_id: string
  line_name: string
  is_transfer: boolean
  latitude?: number
  longitude?: number
  design_capacity: number
}

export interface Edge {
  source: string
  target: string
  line_id: string
  line_name: string
  travel_time: number
  distance: number
  capacity: number
}

export interface PropagationStep {
  time_step: number
  failed_stations: number
  congested_stations: number
  affected_stations: number
  normal_stations: number
  avg_congestion: number
  max_congestion: number
}

export interface SimulationResult {
  scenario_id: string
  summary: Record<string, any>
  propagation_steps: PropagationStep[]
  station_results: Array<{
    station_id: string
    station_name: string
    line_id: string
    final_status: string
    max_congestion: number
    affected_time: number | null
  }>
  metrics: Record<string, any>
}

export const useMetroStore = defineStore('metro', () => {
  const stations = ref<Station[]>([])
  const edges = ref<Edge[]>([])
  const lines = ref<Record<string, string[]>>({})
  const transferStations = ref<string[]>([])
  const isGraphLoaded = ref(false)
  const isLoading = ref(false)
  const currentSimulation = ref<SimulationResult | null>(null)
  const scenarios = ref<any[]>([])

  const stationCount = computed(() => stations.value.length)
  const edgeCount = computed(() => edges.value.length)
  const lineCount = computed(() => Object.keys(lines.value).length)
  const transferCount = computed(() => transferStations.value.length)

  async function loadTopology(stationsFile: File, edgesFile: File) {
    isLoading.value = true
    try {
      const response = await metroApi.loadTopology(stationsFile, edgesFile)
      if (response.success) {
        await fetchTopology()
      }
      return response
    } finally {
      isLoading.value = false
    }
  }

  async function fetchTopology() {
    try {
      const response = await metroApi.getTopology()
      if (response.success) {
        stations.value = response.nodes
        edges.value = response.edges
        lines.value = response.lines
        transferStations.value = response.transfer_stations
        isGraphLoaded.value = true
      }
      return response
    } catch (error) {
      console.error('Failed to fetch topology:', error)
      throw error
    }
  }

  async function createScenario(scenarioData: any) {
    const response = await metroApi.createScenario(scenarioData)
    if (response.success) {
      await fetchScenarios()
    }
    return response
  }

  async function fetchScenarios() {
    try {
      const response = await metroApi.getScenarios()
      if (response.success) {
        scenarios.value = response.scenarios
      }
      return response
    } catch (error) {
      console.error('Failed to fetch scenarios:', error)
      throw error
    }
  }

  async function runSimulation(scenarioId: string, maxSteps: number = 20) {
    isLoading.value = true
    try {
      const response = await metroApi.runSimulation(scenarioId, maxSteps)
      if (response.success) {
        currentSimulation.value = response
      }
      return response
    } finally {
      isLoading.value = false
    }
  }

  function setSimulation(result: SimulationResult) {
    currentSimulation.value = result
  }

  function clearSimulation() {
    currentSimulation.value = null
  }

  function getStationById(id: string): Station | undefined {
    return stations.value.find(s => s.id === id)
  }

  function getStationsByLine(lineId: string): Station[] {
    const stationIds = lines.value[lineId] || []
    return stations.value.filter(s => stationIds.includes(s.id))
  }

  return {
    stations,
    edges,
    lines,
    transferStations,
    isGraphLoaded,
    isLoading,
    currentSimulation,
    scenarios,
    stationCount,
    edgeCount,
    lineCount,
    transferCount,
    loadTopology,
    fetchTopology,
    createScenario,
    fetchScenarios,
    runSimulation,
    setSimulation,
    clearSimulation,
    getStationById,
    getStationsByLine
  }
})
