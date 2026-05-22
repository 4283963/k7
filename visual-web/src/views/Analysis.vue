<template>
  <div class="analysis">
    <el-row :gutter="20">
      <el-col :span="24">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><DataLine /></el-icon>
            网络基本指标
          </div>
          <el-row :gutter="20">
            <el-col :span="4">
              <el-statistic title="总站点数" :value="report.basic_metrics?.total_nodes || 0" />
            </el-col>
            <el-col :span="4">
              <el-statistic title="总连接数" :value="report.basic_metrics?.total_edges || 0" />
            </el-col>
            <el-col :span="4">
              <el-statistic title="网络直径" :value="report.basic_metrics?.diameter || 0" />
            </el-col>
            <el-col :span="4">
              <el-statistic title="平均度" :value="Number(report.basic_metrics?.average_degree?.toFixed(2) || 0" />
            </el-col>
            <el-col :span="4">
              <el-statistic title="网络密度" :value="Number(report.basic_metrics?.density?.toFixed(4) || 0" />
            </el-col>
            <el-col :span="4">
              <el-statistic title="连通分支数" :value="report.basic_metrics?.components || 0" />
            </el-col>
          </el-row>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-20">
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Trophy /></el-icon>
            关键站点识别
          </div>
          <el-table :data="report.critical_stations || []" size="small">
            <el-table-column prop="ranking" label="排名" width="60" />
            <el-table-column prop="station_name" label="站点名称" />
            <el-table-column prop="score" label="关键度" width="100">
              <template #default="{ row }">
                {{ row.score?.toFixed(4) }}
              </template>
            </el-table-column>
            <el-table-column prop="reasons" label="原因">
              <template #default="{ row }">
                <el-tag
                  v-for="reason in row.reasons"
                  :key="reason"
                  size="small"
                  type="info"
                  style="margin-right: 5px"
                >
                  {{ reason }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Guide /></el-icon>
            线路重要性分析
          </div>
          <div ref="lineChartRef" class="chart-container"></div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-20">
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Connection /></el-icon>
            网络连通性分析
          </div>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="是否连通">
              <el-tag :type="report.connectivity?.is_connected ? 'success' : 'danger'">
                {{ report.connectivity?.is_connected ? '是' : '否' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="节点连通度">
              {{ report.connectivity?.node_connectivity || 0
            </el-descriptions-item>
            <el-descriptions-item label="边连通度">
              {{ report.connectivity?.edge_connectivity || 0 }}
            </el-descriptions-item>
            <el-descriptions-item label="关节点数量">
              {{ report.connectivity?.num_articulation_points || 0
            </el-descriptions-item>
            <el-descriptions-item label="桥数量">
              {{ report.connectivity?.num_bridges || 0
            </el-descriptions-item>
            <el-descriptions-item label="最大分支大小">
              {{ report.connectivity?.largest_component_size || 0
            </el-descriptions-item>
          </el-descriptions>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><PieChart /></el-icon>
            中心性分布
          </div>
          <div ref="centralityChartRef" class="chart-container"></div>
        </div>
      </el-col>
    </el-row>

    <el-empty
      v-if="!metroStore.isGraphLoaded"
      description="请先在数据管理页面加载地铁网络拓扑数据"
      class="empty-state"
    >
      <el-button type="primary" @click="$router.push('/data')">去加载数据</el-button>
    </el-empty>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { useMetroStore } from '@/stores/metro'
import { metroApi } from '@/api/metro'
import {
  DataLine,
  Trophy,
  Guide,
  Connection,
  PieChart
} from '@element-plus/icons-vue'

const metroStore = useMetroStore()

const report = ref<any>({
  basic_metrics: {},
  critical_stations: [],
  line_importance: [],
  connectivity: {}
})

const lineChartRef = ref<HTMLElement>()
const centralityChartRef = ref<HTMLElement>()

async function loadAnalysisReport() {
  try {
    const response = await metroApi.getAnalysisReport()
    if (response.success) {
      report.value = response
      nextTick(() => {
        initLineChart()
        initCentralityChart()
      })
    }
  } catch (error) {
    console.error('Failed to load analysis report:', error)
  }
}

function initLineChart() {
  if (!lineChartRef.value || !report.value.line_importance?.length) return

  const chart = echarts.init(lineChartRef.value)
  const data = report.value.line_importance

  chart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['站点数', '换乘站数'], bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '15%', containLabel: true },
    xAxis: {
      type: 'category',
      data: data.map((d: any) => d.line_id),
      axisLabel: { rotate: 45 }
    },
    yAxis: { type: 'value' },
    series: [
      {
        name: '站点数',
        type: 'bar',
        data: data.map((d: any) => d.total_stations),
        itemStyle: { color: '#409eff' }
      },
      {
        name: '换乘站数',
        type: 'bar',
        data: data.map((d: any) => d.transfer_stations),
        itemStyle: { color: '#f56c6c' }
      }
    ]
  })
}

function initCentralityChart() {
  if (!centralityChartRef.value) return

  metroApi.getCentrality().then(response => {
    if (response.success) {
      const data = response.data
      const chart = echarts.init(centralityChartRef.value)

      chart.setOption({
        tooltip: { trigger: 'item' },
        grid: { left: '10%', right: '10%', bottom: '10%', containLabel: true },
        xAxis: {},
        yAxis: {
          type: 'category',
          data: data.slice(0, 15).map((d: any) => d.station_name).reverse()
        },
        series: [{
          type: 'bar',
          data: data.slice(0, 15).map((d: any) => d.composite_centrality).reverse(),
          itemStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
              { offset: 0, color: '#83bff6' },
              { offset: 1, color: '#188df0' }
            ])
          },
          label: {
            show: true,
            position: 'right',
            formatter: '{c}'
          }
        }]
      })
    }
  })
}

watch(
  () => metroStore.isGraphLoaded,
  (loaded) => {
    if (loaded) {
      loadAnalysisReport()
    }
  }
)

onMounted(() => {
  if (metroStore.isGraphLoaded) {
    loadAnalysisReport()
  }
})
</script>

<style scoped>
.mt-20 { margin-top: 20px; }

.empty-state {
  margin-top: 60px;
}
</style>
