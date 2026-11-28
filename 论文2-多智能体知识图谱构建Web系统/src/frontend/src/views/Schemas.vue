<template>
  <div class="page">
    <h2 class="page-title">Schema 管理</h2>
    <p class="page-desc">Schema 规定了要抽取哪些类型的实体和关系，以及每种关系对头尾实体类型的约束。内置 Schema 不能删除。</p>
    <div class="row">
      <div class="panel list">
        <div class="panel-title">Schema 列表<el-button v-if="user.isAdmin" size="small" type="primary" icon="Plus" @click="create">新建</el-button></div>
        <div v-for="s in schemas" :key="s.id" class="item" :class="{ active: current?.id === s.id }" @click="select(s)">
          <div><b>{{ s.name }}</b><el-tag v-if="s.builtin" size="small" effect="plain" style="margin-left: 6px">内置</el-tag></div>
          <div class="muted" style="font-size: 12px; margin-top: 3px">{{ s.content.entity_types.length }} 类实体 · {{ s.content.relation_types.length }} 种关系 · {{ s.content.language === 'zh' ? '中文' : '英文' }}</div>
        </div>
      </div>
      <div v-if="current" class="panel grow" style="margin-top: 0">
        <div class="panel-title">
          {{ current.id ? current.name : '新建 Schema' }}
          <span v-if="user.isAdmin">
            <el-button size="small" @click="mode = mode === 'json' ? 'view' : 'json'">{{ mode === 'json' ? '结构视图' : '编辑 JSON' }}</el-button>
            <el-button v-if="mode === 'json'" size="small" type="primary" @click="save">保存</el-button>
            <el-popconfirm v-if="current.id && !current.builtin" title="确定删除该 Schema 吗？" @confirm="remove">
              <template #reference><el-button size="small" type="danger" plain>删除</el-button></template>
            </el-popconfirm>
          </span>
        </div>
        <template v-if="mode === 'json'">
          <el-input v-model="jsonText" type="textarea" :rows="26" spellcheck="false" class="mono" />
          <p class="muted" style="font-size: 12px">字段：name、description、language（zh/en）、entity_types[name, description]、relation_types[name, description, domain, range, symmetric, functional]、examples、guidelines。</p>
        </template>
        <template v-else>
          <p class="muted">{{ current.content.description }}</p>
          <div class="sub">实体类型</div>
          <div class="types">
            <el-tooltip v-for="t in current.content.entity_types" :key="t.name" :content="t.description || t.name" placement="top">
              <el-tag effect="dark" :color="typeColor(t.name)" style="border: none">{{ t.name }}</el-tag>
            </el-tooltip>
          </div>
          <div class="sub">关系类型</div>
          <el-table :data="current.content.relation_types" size="small" max-height="430">
            <el-table-column prop="name" label="关系" width="150" />
            <el-table-column label="头实体类型" width="140"><template #default="{ row }">{{ row.domain.join(' / ') || '任意' }}</template></el-table-column>
            <el-table-column label="尾实体类型" width="140"><template #default="{ row }">{{ row.range.join(' / ') || '任意' }}</template></el-table-column>
            <el-table-column label="性质" width="120">
              <template #default="{ row }">
                <el-tag v-if="row.symmetric" size="small" type="info">对称</el-tag>
                <el-tag v-if="row.functional" size="small" type="warning">函数型</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="说明" min-width="200" show-overflow-tooltip />
          </el-table>
          <div class="sub">小样本示例：{{ current.content.examples?.length ?? 0 }} 个</div>
          <div v-if="current.content.guidelines" class="sub">补充约定</div>
          <div v-if="current.content.guidelines" class="guide">{{ current.content.guidelines }}</div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { typeColor, useUser } from '../store'

const user = useUser()
const schemas = ref([])
const current = ref(null)
const mode = ref('view')
const jsonText = ref('')

const TEMPLATE = {
  name: '我的 Schema', description: '', language: 'zh',
  entity_types: [{ name: '人物', description: '' }, { name: '机构', description: '' }],
  relation_types: [{ name: '任职于', description: '人物 → 工作的机构', domain: ['人物'], range: ['机构'], symmetric: false, functional: false }],
  examples: [], guidelines: '',
}

async function load(selectId) {
  schemas.value = await api.schemas()
  select(schemas.value.find((s) => s.id === selectId) || schemas.value[0])
}
function select(s) {
  current.value = s
  mode.value = 'view'
  jsonText.value = JSON.stringify(s.content, null, 2)
}
function create() {
  current.value = { id: 0, name: '', builtin: false, content: TEMPLATE }
  jsonText.value = JSON.stringify(TEMPLATE, null, 2)
  mode.value = 'json'
}
async function save() {
  let content
  try {
    content = JSON.parse(jsonText.value)
  } catch (e) {
    return ElMessage.error('JSON 格式错误：' + e.message)
  }
  const saved = current.value.id ? await api.updateSchema(current.value.id, content) : await api.createSchema(content)
  ElMessage.success('已保存')
  load(saved.id)
}
async function remove() {
  await api.deleteSchema(current.value.id)
  ElMessage.success('已删除')
  load()
}
onMounted(() => load())
</script>

<style scoped>
.list { width: 280px; flex: none; align-self: flex-start; }
.item { padding: 10px 12px; border-radius: 6px; cursor: pointer; border: 1px solid transparent; }
.item:hover { background: #f7f9fb; }
.item.active { background: #eef3f8; border-color: #c9d8e8; }
.sub { font-weight: 600; margin: 16px 0 8px; }
.types { display: flex; flex-wrap: wrap; gap: 8px; }
.guide { background: #f7f9fb; padding: 10px 12px; border-radius: 6px; line-height: 1.7; white-space: pre-wrap; }
.mono :deep(textarea) { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: 12.5px; line-height: 1.5; }
</style>
