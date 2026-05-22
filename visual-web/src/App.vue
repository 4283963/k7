<template>
  <el-container class="app-container">
    <el-aside width="220px" class="sidebar">
      <div class="logo">
        <el-icon size="32" color="#409eff">
          <Connection />
        </el-icon>
        <span class="logo-text">地铁故障传播分析系统</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        class="sidebar-menu"
        background-color="#1f2d3d"
        text-color="#c0c4cc"
        active-text-color="#409eff"
        router
      >
        <el-menu-item index="/dashboard">
          <el-icon><DataAnalysis /></el-icon>
          <span>数据概览</span>
        </el-menu-item>
        <el-menu-item index="/topology">
          <el-icon><Share /></el-icon>
          <span>网络拓扑</span>
        </el-menu-item>
        <el-menu-item index="/simulation">
          <el-icon><VideoPlay /></el-icon>
          <span>故障模拟</span>
        </el-menu-item>
        <el-menu-item index="/analysis">
          <el-icon><Document /></el-icon>
          <span>分析报告</span>
        </el-menu-item>
        <el-menu-item index="/data">
          <el-icon><FolderOpened /></el-icon>
          <span>数据管理</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="header-title">{{ pageTitle }}</div>
        <div class="header-right">
          <el-tag v-if="metroStore.isGraphLoaded" type="success" effect="dark">
            <el-icon size="12"><Check /></el-icon>
            拓扑已加载
          </el-tag>
          <el-tag v-else type="info" effect="dark">
            <el-icon size="12"><Warning /></el-icon>
            未加载拓扑
          </el-tag>
        </div>
      </el-header>

      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useMetroStore } from '@/stores/metro'
import {
  Connection,
  DataAnalysis,
  Share,
  VideoPlay,
  Document,
  FolderOpened,
  Check,
  Warning
} from '@element-plus/icons-vue'

const route = useRoute()
const metroStore = useMetroStore()

const activeMenu = computed(() => route.path)
const pageTitle = computed(() => route.meta.title as string || '地铁故障传播分析系统')
</script>

<style scoped>
.app-container {
  height: 100vh;
}

.sidebar {
  background-color: #1f2d3d;
  overflow: hidden;
}

.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  border-bottom: 1px solid #303e50;
}

.logo-text {
  color: #fff;
  font-size: 14px;
  font-weight: 600;
}

.sidebar-menu {
  border-right: none;
}

.header {
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
}

.header-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.main-content {
  background: #f5f7fa;
  padding: 20px;
  overflow-y: auto;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
