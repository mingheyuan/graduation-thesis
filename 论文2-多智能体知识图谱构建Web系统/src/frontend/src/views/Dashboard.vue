<template>
  <div class="page">
    <h2 class="page-title">系统概览</h2>
    <p class="page-desc">当前知识图谱的规模、构成和最近的构建任务。</p>
    <div class="stat-grid">
      <div class="stat"><div class="num">{{ stats.entities ?? '—' }}</div><div class="label">实体</div></div>
      <div class="stat"><div class="num">{{ stats.relations ?? '—' }}</div><div class="label">关系（已入库）</div></div>
      <div class="stat"><div class="num" :style="{ color: stats.pending ? 'var(--accent)' : '' }">{{ stats.pending ?? '—' }}</div><div class="label">待人工复核</div></div>
      <div class="stat"><div class="num">{{ taskTotal }}</div><div class="label">构建任务</div></div>
    </div>
    <div class="row" style="margin-top: 16px">
      <div class="panel grow"><div class="panel-title">实体类型分布</div><div ref="pieEl" class="chart"></div></div>
      <div class="panel grow" style="margin-top: 0"><div class="panel-title">关系类型分布（前 12）</div><div ref="barEl" class="chart"></div></div>
    </div>
    <div class="panel">
      <div class="panel-title">最近任务<el-button link type="primary" @click="$router.push('/tasks')">全部任务</el-button></div>
      <el-table :data="tasks" size="small" @row-click="(row) => $router.push(`/tasks/${row.id}`)" style="cursor: pointer">
        <el-table-column prop="title" label="标题" min-width="180" show-overflow-tooltip />
        <el-table-column prop="schema_name" label="Schema" width="160" />
        <el-table-column label="状态" width="90"><template #default="{ row }"><TaskStatus :status="row.status" /></template></el-table-column>
        <el-table-column label="新增实体" width="90" align="right"><template #default="{ row }">{{ row.stats.entities_created ?? '—' }}</template></el-table-column>
        <el-table-column label="新增关系" width="90" align="right"><template #default="{ row }">{{ row.stats.relations_added ?? '—' }}</template></el-table-column>
        <el-table-column label="提交时间" width="170"><template #default="{ row }">{{ fmt(row.created_at) }}</template></el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import * as echarts from 'echarts'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '../api'
import TaskStatus from '../components/TaskStatus.vue'
import { typeColor } from '../store'

const stats = ref({})
const tasks = ref([])
const taskTotal = ref('—')
const pieEl = ref(null)
const barEl = ref(null)
let charts = []
const fmt = (s) => (s ? new Date(s).toLocaleString('zh-CN', { hour12: false }) : '')

onMounted(async () => {
  const [s, t] = await Promise.all([api.stats(), api.tasks(1, 6)])
  stats.value = s
  tasks.value = t.items
  taskTotal.value = t.total
  if (!pieEl.value || !barEl.value) return // 数据返回前页面已被切走
  const pie = echarts.init(pieEl.value)
  pie.setOption({
    tooltip: { trigger: 'item' },
    legend: { orient: 'vertical', right: 8, top: 'middle', textStyle: { fontSize: 12 } },
    series: [{
      type: 'pie', radius: ['42%', '70%'], center: ['36%', '50%'], label: { show: false },
      data: Object.entries(s.entity_types).map(([name, value]) => ({ name, value, itemStyle: { color: typeColor(name === '未分类' ? '' : name) } })),
    }],
  })
  const preds = Object.entries(s.predicates).slice(0, 12).reverse()
  const bar = echarts.init(barEl.value)
  bar.setOption({
    grid: { left: 96, right: 28, top: 8, bottom: 24 },
    tooltip: {},
    xAxis: { type: 'value', minInterval: 1 },
    yAxis: { type: 'category', data: preds.map((p) => p[0]) },
    series: [{ type: 'bar', data: preds.map((p) => p[1]), itemStyle: { color: '#2f5d8a' }, barMaxWidth: 16 }],
  })
  charts = [pie, bar]
  window.addEventListener('resize', resize)
})
const resize = () => charts.forEach((c) => c.resize())
onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  charts.forEach((c) => c.dispose())
})
</script>

<style scoped>
.chart { height: 260px; }
</style>
