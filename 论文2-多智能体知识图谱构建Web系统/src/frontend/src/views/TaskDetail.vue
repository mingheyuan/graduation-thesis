<template>
  <div class="page" v-loading="loading">
    <el-page-header @back="$router.push('/tasks')" style="margin-bottom: 16px">
      <template #content>
        <span style="font-weight: 600">{{ task.title }}</span>
        <TaskStatus :status="task.status" style="margin-left: 10px" />
      </template>
    </el-page-header>
    <template v-if="task.id">
      <div class="panel">
        <div class="panel-title">基本信息</div>
        <el-descriptions :column="4" size="small" border>
          <el-descriptions-item label="任务编号">{{ task.id }}</el-descriptions-item>
          <el-descriptions-item label="Schema">{{ task.schema_name }}</el-descriptions-item>
          <el-descriptions-item label="提交人">{{ task.username }}</el-descriptions-item>
          <el-descriptions-item label="提交时间">{{ new Date(task.created_at).toLocaleString('zh-CN', { hour12: false }) }}</el-descriptions-item>
          <el-descriptions-item label="模式">{{ task.options.mode === 'single' ? '单智能体基线' : '多智能体协同' }}</el-descriptions-item>
          <el-descriptions-item label="融合">{{ task.options.fusion ? '开' : '关' }}</el-descriptions-item>
          <el-descriptions-item label="审核">{{ task.options.audit ? '开' : '关' }}</el-descriptions-item>
          <el-descriptions-item label="反馈回路">{{ task.options.feedback ? '开' : '关' }}</el-descriptions-item>
        </el-descriptions>
        <el-alert v-if="task.error" type="error" :closable="false" :title="task.error" style="margin-top: 12px" />
        <BuildSummary v-if="task.status === 'done'" :stats="task.stats" style="margin-top: 14px" />
      </div>
      <div class="row" style="margin-top: 16px">
        <div class="panel grow">
          <div class="panel-title">原文</div>
          <div class="text">{{ task.text }}</div>
        </div>
        <div class="panel grow" style="margin-top: 0">
          <div class="panel-title">智能体消息轨迹（{{ task.messages.length }} 条）</div>
          <div class="scroll"><AgentTimeline :messages="task.messages" /></div>
        </div>
      </div>
      <div class="panel">
        <div class="panel-title">审核记录（{{ task.audit_records.length }} 条）</div>
        <AuditTable :records="task.audit_records" :max-height="480" />
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import AgentTimeline from '../components/AgentTimeline.vue'
import AuditTable from '../components/AuditTable.vue'
import BuildSummary from '../components/BuildSummary.vue'
import TaskStatus from '../components/TaskStatus.vue'

const route = useRoute()
const task = ref({ options: {}, stats: {}, messages: [], audit_records: [] })
const loading = ref(true)

onMounted(async () => {
  try {
    task.value = await api.task(route.params.id)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.text { white-space: pre-wrap; line-height: 1.8; max-height: 420px; overflow: auto; }
.scroll { max-height: 420px; overflow: auto; padding-right: 6px; }
</style>
