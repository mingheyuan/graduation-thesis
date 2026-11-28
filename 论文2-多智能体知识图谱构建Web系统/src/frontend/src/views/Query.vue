<template>
  <div class="page">
    <h2 class="page-title">图谱查询</h2>
    <p class="page-desc">实体检索、三元组查询、路径查询，以及基于图谱的自然语言问答。</p>
    <el-tabs v-model="tab" type="border-card">
      <!-- 实体检索 -->
      <el-tab-pane label="实体检索" name="entity">
        <div class="toolbar">
          <el-input v-model="eq.q" placeholder="实体名称或别名" clearable style="width: 240px" @keyup.enter="searchEntities(1)" />
          <el-select v-model="eq.type" clearable placeholder="实体类型" style="width: 150px" @change="searchEntities(1)">
            <el-option v-for="(n, t) in stats.entity_types" :key="t" :value="t" :label="t" />
          </el-select>
          <el-button type="primary" icon="Search" @click="searchEntities(1)">检索</el-button>
        </div>
        <div class="row">
          <div class="grow">
            <el-table :data="entities.items" size="small" highlight-current-row @current-change="pickEntity" height="430">
              <el-table-column prop="name" label="名称" min-width="140" show-overflow-tooltip />
              <el-table-column prop="type" label="类型" width="90" />
              <el-table-column label="别名" min-width="140" show-overflow-tooltip><template #default="{ row }">{{ row.aliases.join('、') }}</template></el-table-column>
              <el-table-column prop="degree" label="关系数" width="70" align="right" />
            </el-table>
            <el-pagination small layout="total, prev, pager, next" :total="entities.total" :page-size="12" v-model:current-page="eq.page" @current-change="searchEntities" style="margin-top: 10px" />
          </div>
          <div class="grow" style="display: flex; flex-direction: column; gap: 10px">
            <div style="height: 330px"><GraphView :nodes="hood.nodes" :edges="hood.edges" :highlight="picked ? [picked.id] : []" @node-click="(n) => pickEntity(n)" /></div>
            <div class="toolbar" style="margin: 0">
              <span class="muted">邻域范围</span>
              <el-radio-group v-model="depth" size="small" @change="loadHood"><el-radio-button :value="1">1 跳</el-radio-button><el-radio-button :value="2">2 跳</el-radio-button><el-radio-button :value="3">3 跳</el-radio-button></el-radio-group>
            </div>
            <EntityCard v-if="picked" :entity="picked" :relations="picked.relations || []" @pick="(id) => pickEntity({ id })" />
          </div>
        </div>
      </el-tab-pane>

      <!-- 关系查询 -->
      <el-tab-pane label="关系查询" name="relation">
        <div class="toolbar">
          <el-input v-model="rq.head" placeholder="头实体（可留空）" clearable style="width: 200px" @keyup.enter="searchRelations(1)" />
          <el-select v-model="rq.predicate" clearable filterable placeholder="关系（全部）" style="width: 170px" @change="searchRelations(1)">
            <el-option v-for="(n, p) in stats.predicates" :key="p" :value="p" :label="`${p}（${n}）`" />
          </el-select>
          <el-input v-model="rq.tail" placeholder="尾实体（可留空）" clearable style="width: 200px" @keyup.enter="searchRelations(1)" />
          <el-button type="primary" icon="Search" @click="searchRelations(1)">查询</el-button>
        </div>
        <el-table :data="relations.items" size="small" stripe>
          <el-table-column label="头实体" min-width="140"><template #default="{ row }">{{ row.head }}<span class="muted"> · {{ row.head_type }}</span></template></el-table-column>
          <el-table-column label="关系" width="130"><template #default="{ row }"><b style="color: var(--brand)">{{ row.predicate }}</b></template></el-table-column>
          <el-table-column label="尾实体" min-width="140"><template #default="{ row }">{{ row.tail }}<span class="muted"> · {{ row.tail_type }}</span></template></el-table-column>
          <el-table-column label="状态" width="86"><template #default="{ row }"><el-tag size="small" :type="STATUS[row.status]?.type">{{ STATUS[row.status]?.label }}</el-tag></template></el-table-column>
          <el-table-column label="置信度" width="76" align="right"><template #default="{ row }">{{ row.confidence == null ? '—' : row.confidence.toFixed(2) }}</template></el-table-column>
          <el-table-column prop="evidence" label="原文证据" min-width="240" show-overflow-tooltip />
        </el-table>
        <el-pagination layout="total, prev, pager, next" :total="relations.total" :page-size="15" v-model:current-page="rq.page" @current-change="searchRelations" style="margin-top: 10px" />
      </el-tab-pane>

      <!-- 路径查询 -->
      <el-tab-pane label="路径查询" name="path">
        <div class="toolbar">
          <el-select v-model="pq.source" class="path-source" filterable remote :remote-method="(q) => suggest(q, 'source')" placeholder="起点实体" style="width: 220px">
            <el-option v-for="e in sug.source" :key="e.id" :value="e.id" :label="`${e.name}（${e.type || '未分类'}）`" />
          </el-select>
          <el-icon><Right /></el-icon>
          <el-select v-model="pq.target" class="path-target" filterable remote :remote-method="(q) => suggest(q, 'target')" placeholder="终点实体" style="width: 220px">
            <el-option v-for="e in sug.target" :key="e.id" :value="e.id" :label="`${e.name}（${e.type || '未分类'}）`" />
          </el-select>
          <el-button type="primary" icon="Connection" :disabled="!pq.source || !pq.target" @click="findPath">查找最短路径</el-button>
        </div>
        <el-alert v-if="path.searched && !path.found" type="info" :closable="false" title="两个实体之间在 6 跳以内没有路径。" />
        <template v-if="path.found">
          <div class="path-text">
            <template v-for="(n, i) in path.nodes" :key="n.id">
              <el-tag effect="dark" :color="typeColor(n.type)" style="border: none">{{ n.name }}</el-tag>
              <span v-if="i < path.edges.length" class="hop">
                {{ path.edges[i].head_id === n.id ? '' : '←' }} {{ path.edges[i].predicate }} {{ path.edges[i].head_id === n.id ? '→' : '' }}
              </span>
            </template>
            <span class="muted">（{{ path.edges.length }} 跳）</span>
          </div>
          <div style="height: 360px"><GraphView :nodes="path.nodes" :edges="path.edges" layout="breadthfirst" /></div>
        </template>
      </el-tab-pane>

      <!-- 智能问答 -->
      <el-tab-pane label="智能问答" name="qa">
        <div class="toolbar">
          <el-input v-model="question" placeholder="用自然语言提问，例如：李彦宏毕业于哪所学校？" clearable style="flex: 1; max-width: 640px" @keyup.enter="ask" />
          <el-button type="primary" icon="ChatDotRound" :loading="asking" @click="ask">提问</el-button>
        </div>
        <div v-if="qa" class="row">
          <div class="grow">
            <div class="answer">{{ qa.answer }}</div>
            <div class="muted" style="margin: 10px 0 6px">识别出的实体：{{ qa.keywords.join('、') || '无' }}；检索到 {{ qa.edges.length }} 条相关三元组</div>
            <el-table :data="qa.edges" size="small" max-height="260">
              <el-table-column prop="head" label="头实体" /><el-table-column prop="predicate" label="关系" width="120" /><el-table-column prop="tail" label="尾实体" />
            </el-table>
          </div>
          <div class="grow" style="height: 380px"><GraphView :nodes="qa.nodes" :edges="qa.edges" :highlight="qa.matched.map((m) => m.id)" /></div>
        </div>
        <p v-else class="muted">系统先从问题中识别实体，在图谱中检索其邻域三元组，再由大模型仅依据这些三元组作答。</p>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import EntityCard from '../components/EntityCard.vue'
import GraphView from '../components/GraphView.vue'
import { STATUS, typeColor } from '../store'

const tab = ref('entity')
const stats = ref({ entity_types: {}, predicates: {} })

// —— 实体检索 ——
const eq = reactive({ q: '', type: '', page: 1 })
const entities = reactive({ items: [], total: 0 })
const picked = ref(null)
const hood = reactive({ nodes: [], edges: [] })
const depth = ref(1)
async function searchEntities(page) {
  eq.page = page || eq.page
  Object.assign(entities, await api.entities({ q: eq.q, type: eq.type, page: eq.page, size: 12 }))
}
async function pickEntity(row) {
  if (!row) return
  picked.value = await api.entity(row.id)
  await loadHood()
}
async function loadHood() {
  if (picked.value) Object.assign(hood, await api.neighbors(picked.value.id, depth.value))
}

// —— 关系查询 ——
const rq = reactive({ head: '', predicate: '', tail: '', page: 1 })
const relations = reactive({ items: [], total: 0 })
async function searchRelations(page) {
  rq.page = page || rq.page
  Object.assign(relations, await api.relations({ head: rq.head, predicate: rq.predicate, tail: rq.tail, page: rq.page, size: 15 }))
}

// —— 路径查询 ——
const pq = reactive({ source: '', target: '' })
const sug = reactive({ source: [], target: [] })
const path = reactive({ searched: false, found: false, nodes: [], edges: [] })
async function suggest(q, key) {
  sug[key] = q ? (await api.entities({ q, size: 10 })).items : []
}
async function findPath() {
  Object.assign(path, await api.path(pq.source, pq.target), { searched: true })
}

// —— 智能问答 ——
const question = ref('')
const qa = ref(null)
const asking = ref(false)
async function ask() {
  if (question.value.trim().length < 2) return
  asking.value = true
  try {
    qa.value = await api.qa(question.value.trim())
  } finally {
    asking.value = false
  }
}

onMounted(async () => {
  stats.value = await api.stats()
  searchEntities(1)
  searchRelations(1)
})
</script>

<style scoped>
.path-text { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 6px 0 14px; }
.hop { color: var(--brand); font-weight: 600; }
.answer { background: #f7f9fb; border-left: 3px solid var(--brand); padding: 12px 14px; line-height: 1.8; white-space: pre-wrap; border-radius: 0 6px 6px 0; }
</style>
