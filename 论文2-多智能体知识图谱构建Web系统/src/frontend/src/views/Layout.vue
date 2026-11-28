<template>
  <el-container class="shell">
    <el-aside width="216px" class="side">
      <div class="logo">
        <svg viewBox="0 0 64 64" width="26" height="26" aria-hidden="true">
          <g stroke="#fff" stroke-width="4" fill="none">
            <line x1="32" y1="14" x2="14" y2="46" /><line x1="32" y1="14" x2="50" y2="46" /><line x1="14" y1="46" x2="50" y2="46" />
          </g>
          <circle cx="32" cy="14" r="8" fill="#fff" /><circle cx="14" cy="46" r="8" fill="#fff" /><circle cx="50" cy="46" r="8" fill="#c8792b" />
        </svg>
        <span>知识图谱构建系统</span>
      </div>
      <el-menu :default-active="active" router background-color="transparent" text-color="#c9d6e4" active-text-color="#ffffff">
        <el-menu-item index="/dashboard"><el-icon><DataBoard /></el-icon>系统概览</el-menu-item>
        <div class="group">构建</div>
        <el-menu-item index="/build"><el-icon><MagicStick /></el-icon>图谱构建</el-menu-item>
        <el-menu-item index="/tasks"><el-icon><List /></el-icon>任务记录</el-menu-item>
        <div class="group">使用</div>
        <el-menu-item index="/graph"><el-icon><Share /></el-icon>图谱可视化</el-menu-item>
        <el-menu-item index="/query"><el-icon><Search /></el-icon>图谱查询</el-menu-item>
        <div class="group">管理</div>
        <el-menu-item index="/manage"><el-icon><EditPen /></el-icon>知识管理</el-menu-item>
        <el-menu-item index="/review">
          <el-icon><Stamp /></el-icon>审核中心
          <el-badge v-if="pending" :value="pending" class="badge" />
        </el-menu-item>
        <el-menu-item index="/schemas"><el-icon><Collection /></el-icon>Schema 管理</el-menu-item>
        <el-menu-item index="/system"><el-icon><Setting /></el-icon>系统设置</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="top">
        <span class="crumb">{{ route.meta.title }}</span>
        <el-dropdown @command="onCommand">
          <span class="who">
            <el-icon><UserFilled /></el-icon>{{ user.user?.username }}
            <el-tag size="small" :type="user.isAdmin ? 'warning' : 'info'" effect="plain">{{ user.isAdmin ? '管理员' : '普通用户' }}</el-tag>
          </span>
          <template #dropdown>
            <el-dropdown-menu><el-dropdown-item command="logout">退出登录</el-dropdown-item></el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="main"><router-view :key="route.fullPath" @changed="refreshPending" /></el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { useUser } from '../store'

const route = useRoute()
const router = useRouter()
const user = useUser()
const pending = ref(0)
const active = computed(() => (route.path.startsWith('/tasks') ? '/tasks' : route.path))

async function refreshPending() {
  try {
    pending.value = (await api.stats()).pending
  } catch {
    /* 统计失败不影响页面 */
  }
}
onMounted(refreshPending)
watch(() => route.path, refreshPending)

function onCommand(cmd) {
  if (cmd === 'logout') {
    user.logout()
    router.replace('/login')
  }
}
</script>

<style scoped>
.shell { height: 100%; }
.side { background: var(--brand-dark); color: #fff; display: flex; flex-direction: column; }
.logo { display: flex; align-items: center; gap: 10px; padding: 18px 20px; font-weight: 600; font-size: 15px; letter-spacing: 0.5px; }
.group { padding: 14px 20px 4px; font-size: 12px; color: #7f95ad; letter-spacing: 2px; }
.el-menu { border-right: none; }
.el-menu-item { height: 44px; line-height: 44px; margin: 2px 10px; border-radius: 6px; }
.el-menu-item:hover { background: rgba(255, 255, 255, 0.08); }
.el-menu-item.is-active { background: var(--brand); }
.badge { margin-left: 8px; }
.badge :deep(.el-badge__content) { position: static; transform: none; border: none; }
.top { display: flex; align-items: center; justify-content: space-between; background: #fff; border-bottom: 1px solid var(--line); height: 54px; }
.crumb { font-weight: 600; font-size: 15px; }
.who { display: flex; align-items: center; gap: 6px; cursor: pointer; color: var(--ink); }
.main { padding: 0; overflow: auto; }
</style>
