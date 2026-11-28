<template>
  <div class="page graph-page">
    <div class="toolbar">
      <el-select v-model="types" multiple collapse-tags collapse-tags-tooltip clearable placeholder="实体类型（全部）" style="width: 190px" @change="load">
        <el-option v-for="(n, t) in stats.entity_types" :key="t" :value="t" :label="`${t}（${n}）`" />
      </el-select>
      <el-select v-model="predicates" multiple collapse-tags collapse-tags-tooltip clearable placeholder="关系类型（全部）" style="width: 190px" @change="load">
        <el-option v-for="(n, p) in stats.predicates" :key="p" :value="p" :label="`${p}（${n}）`" />
      </el-select>
      <span class="muted">节点上限</span>
      <el-input-number v-model="limit" :min="10" :max="1000" :step="50" style="width: 120px" @change="load" />
      <el-checkbox v-model="includePending" @change="load">显示待复核</el-checkbox>
      <el-select v-model="layout" style="width: 130px">
        <el-option value="cose" label="力导向布局" /><el-option value="concentric" label="同心圆布局" />
        <el-option value="circle" label="环形布局" /><el-option value="breadthfirst" label="层次布局" /><el-option value="grid" label="网格布局" />
      </el-select>
      <el-select v-model="focusId" class="focus-select" filterable remote clearable :remote-method="searchEntity" placeholder="定位实体…" style="width: 180px" @change="onFocus">
        <el-option v-for="e in options" :key="e.id" :value="e.id" :label="e.name" />
      </el-select>
      <span style="flex: 1"></span>
      <span class="muted">{{ graph.nodes.length }} 个节点 · {{ graph.edges.length }} 条边</span>
      <el-button icon="Refresh" @click="load">刷新</el-button>
      <el-button icon="FullScreen" @click="view.fit()">适应窗口</el-button>
      <el-button icon="Picture" @click="exportPng">导出图片</el-button>
    </div>
    <div class="body">
      <GraphView ref="view" :nodes="graph.nodes" :edges="graph.edges" :layout="layout" v-loading="loading"
        @node-click="showEntity" @node-dblclick="expand" @edge-click="showEdge" @blank-click="closeSide" />
      <div v-if="side" class="side panel">
        <el-button class="close" link icon="Close" @click="closeSide" />
        <template v-if="side === 'entity'">
          <EntityCard :entity="entity" :relations="entity.relations" @pick="pick" />
          <el-button style="margin-top: 12px" size="small" icon="Plus" @click="expand(entity)">展开邻居</el-button>
        </template>
        <template v-else>
          <div class="edge-title triple">（{{ edge.head }}，<b>{{ edge.predicate }}</b>，{{ edge.tail }}）</div>
          <el-descriptions :column="1" size="small" border>
            <el-descriptions-item label="状态"><el-tag size="small" :type="STATUS[edge.status]?.type">{{ STATUS[edge.status]?.label }}</el-tag></el-descriptions-item>
            <el-descriptions-item label="置信度">{{ edge.confidence == null ? '—' : edge.confidence.toFixed(2) }}</el-descriptions-item>
            <el-descriptions-item label="来源">{{ SOURCE[edge.source] || edge.source }}</el-descriptions-item>
            <el-descriptions-item label="原文证据">{{ edge.evidence || '—' }}</el-descriptions-item>
            <el-descriptions-item label="审核理由">{{ edge.reason || '—' }}</el-descriptions-item>
            <el-descriptions-item label="来源任务">
              <el-button v-if="edge.doc_id" link type="primary" @click="$router.push(`/tasks/${edge.doc_id}`)">{{ edge.doc_id }}</el-button>
              <span v-else>—</span>
            </el-descriptions-item>
          </el-descriptions>
        </template>
      </div>
    </div>
    <div class="hint muted">单击节点或边查看详情，双击节点展开其邻居，滚轮缩放，拖拽平移。</div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import EntityCard from '../components/EntityCard.vue'
import GraphView from '../components/GraphView.vue'
import { SOURCE, STATUS } from '../store'

const stats = ref({ entity_types: {}, predicates: {} })
const types = ref([])
const predicates = ref([])
const limit = ref(200)
const includePending = ref(true)
const layout = ref('cose')
const graph = reactive({ nodes: [], edges: [] })
const loading = ref(false)
const view = ref(null)
const side = ref('')
const entity = ref(null)
const edge = ref(null)
const focusId = ref('')
const options = ref([])

async function load() {
  loading.value = true
  try {
    const data = await api.subgraph({ types: types.value.join(','), predicates: predicates.value.join(','), limit: limit.value, include_pending: includePending.value })
    graph.nodes = data.nodes
    graph.edges = data.edges
  } finally {
    loading.value = false
  }
}
onMounted(async () => {
  stats.value = await api.stats()
  await load()
})

function merge(data) {
  const nodeIds = new Set(graph.nodes.map((n) => n.id))
  const edgeIds = new Set(graph.edges.map((e) => e.id))
  const nodes = data.nodes.filter((n) => !nodeIds.has(n.id))
  const edges = data.edges.filter((e) => !edgeIds.has(e.id))
  if (nodes.length || edges.length) {
    graph.nodes = [...graph.nodes, ...nodes]
    graph.edges = [...graph.edges, ...edges]
  }
}
async function showEntity(node) {
  entity.value = await api.entity(node.id)
  side.value = 'entity'
}
function showEdge(e) {
  edge.value = e
  side.value = 'edge'
}
function closeSide() {
  side.value = ''
}
async function expand(node) {
  merge(await api.neighbors(node.id, 1))
}
async function pick(id) {
  if (!graph.nodes.some((n) => n.id === id)) merge(await api.neighbors(id, 1))
  setTimeout(() => view.value.focus(id), 80)
  showEntity({ id })
}
async function searchEntity(q) {
  options.value = q ? (await api.entities({ q, size: 10 })).items : []
}
async function onFocus(id) {
  if (id) await pick(id)
}
function exportPng() {
  const a = document.createElement('a')
  a.href = view.value.png()
  a.download = 'knowledge-graph.png'
  a.click()
}
</script>

<style scoped>
.graph-page { display: flex; flex-direction: column; height: calc(100vh - 54px); box-sizing: border-box; padding-bottom: 12px; }
.body { flex: 1; min-height: 0; display: flex; gap: 12px; }
.body > :first-child { flex: 1; }
.side { width: 320px; flex: none; position: relative; overflow: auto; margin-top: 0; }
.close { position: absolute; right: 8px; top: 8px; }
.edge-title { margin: 4px 24px 12px 0; line-height: 1.6; }
.hint { margin-top: 8px; font-size: 12px; }
</style>
