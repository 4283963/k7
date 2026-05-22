import { createRouter, createWebHistory, RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
    meta: { title: '数据概览' }
  },
  {
    path: '/topology',
    name: 'Topology',
    component: () => import('@/views/Topology.vue'),
    meta: { title: '网络拓扑' }
  },
  {
    path: '/simulation',
    name: 'Simulation',
    component: () => import('@/views/Simulation.vue'),
    meta: { title: '故障模拟' }
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('@/views/Analysis.vue'),
    meta: { title: '分析报告' }
  },
  {
    path: '/data',
    name: 'Data',
    component: () => import('@/views/DataManagement.vue'),
    meta: { title: '数据管理' }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, _from, next) => {
  document.title = `${to.meta.title || '地铁故障传播分析系统'} - 地铁故障传播分析系统`
  next()
})

export default router
