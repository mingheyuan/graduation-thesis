<template>
  <div class="page">
    <h2 class="page-title">任务记录</h2>
    <p class="page-desc">历次构建任务及其结果。{{ user.isAdmin ? '管理员可以看到所有用户的任务。' : '' }}</p>
    <div class="panel">
      <el-table :data="items" v-loading="loading" @row-click="(row) => $router.push(`/tasks/${row.id}`)" style="cursor: pointer">
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="schema_name" label="Schema" width="150" show-overflow-tooltip />
        <el-table-column label="模式" width="110"><template #default="{ row }">{{ row.options.mode === 'single' ? '单智能体' : '多智能体' }}</template></el-table-column>
        <el-table-column label="状态" width="90"><template #default="{ row }"><TaskStatus :status="row.status" /></template></el-table-column>
        <el-table-column label="文本长度" width="90" align="right"><template #default="{ row }">{{ row.text_length }}</template></el-table-column>
        <el-table-column label="通过 / 待复核 / 拒绝" width="170" align="center">
          <template #default="{ row }">
            <template v-if="row.status === 'done'">
              <span style="color: #3a8f6b">{{ row.stats.triples_accepted }}</span> /
              <span style="color: #c8792b">{{ row.stats.triples_pending }}</span> /
              <span style="color: #b0473f">{{ row.stats.triples_rejected }}</span>
            </template>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="耗时" width="80" align="right"><template #default="{ row }">{{ row.stats.elapsed ? row.stats.elapsed + 's' : '—' }}</template></el-table-column>
        <el-table-column prop="username" label="提交人" width="100" />
        <el-table-column label="提交时间" width="170"><template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN', { hour12: false }) }}</template></el-table-column>
      </el-table>
      <el-pagination style="margin-top: 14px; justify-content: flex-end" layout="total, prev, pager, next" :total="total" :page-size="size"
        v-model:current-page="page" @current-change="load" />
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'
import TaskStatus from '../components/TaskStatus.vue'
import { useUser } from '../store'

const user = useUser()
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 12
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const data = await api.tasks(page.value, size)
    items.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>
