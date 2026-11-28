<template>
  <div class="page">
    <h2 class="page-title">审核中心</h2>
    <p class="page-desc">审核智能体把握不足、或检测到取值冲突的三元组会停在这里等待人工复核。通过后正式入库，驳回则从图谱中删除。</p>
    <div class="panel">
      <el-table :data="items" v-loading="loading" empty-text="没有待复核的条目">
        <el-table-column label="三元组" min-width="260">
          <template #default="{ row }">
            <span class="triple">（{{ row.head }}<span class="muted">·{{ row.head_type }}</span>，<b>{{ row.predicate }}</b>，{{ row.tail }}<span class="muted">·{{ row.tail_type }}</span>）</span>
            <div v-if="row.evidence" class="evidence">证据：{{ row.evidence }}</div>
          </template>
        </el-table-column>
        <el-table-column label="置信度" width="80" align="right"><template #default="{ row }">{{ row.confidence == null ? '—' : row.confidence.toFixed(2) }}</template></el-table-column>
        <el-table-column prop="reason" label="审核智能体的说明" min-width="260" />
        <el-table-column label="来源任务" width="130">
          <template #default="{ row }"><el-button link type="primary" @click="$router.push(`/tasks/${row.doc_id}`)">{{ row.doc_id }}</el-button></template>
        </el-table-column>
        <el-table-column label="操作" width="150" align="center">
          <template #default="{ row }">
            <template v-if="user.isAdmin">
              <el-button type="success" size="small" plain @click="decide(row, 'approve')">通过</el-button>
              <el-button type="danger" size="small" plain @click="decide(row, 'reject')">驳回</el-button>
            </template>
            <span v-else class="muted">需管理员处理</span>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination layout="total, prev, pager, next" :total="total" :page-size="size" v-model:current-page="page" @current-change="load" style="margin-top: 12px; justify-content: flex-end" />
    </div>
  </div>
</template>

<script setup>
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { useUser } from '../store'

const emit = defineEmits(['changed'])
const user = useUser()
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 15
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const data = await api.pending(page.value, size)
    items.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}
async function decide(row, action) {
  await api.review(row.id, action)
  ElMessage.success(action === 'approve' ? '已通过并入库' : '已驳回')
  if (items.value.length === 1 && page.value > 1) page.value -= 1
  await load()
  emit('changed')
}
onMounted(load)
</script>
