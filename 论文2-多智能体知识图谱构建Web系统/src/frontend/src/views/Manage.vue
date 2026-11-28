<template>
  <div class="page">
    <h2 class="page-title">知识管理</h2>
    <p class="page-desc">对图谱中的实体和关系进行人工维护。{{ user.isAdmin ? '' : '当前账号只有查看权限，修改需要管理员权限。' }}</p>
    <el-tabs v-model="tab" type="border-card">
      <el-tab-pane label="实体" name="entity">
        <div class="toolbar">
          <el-input v-model="eq.q" placeholder="名称或别名" clearable style="width: 220px" @keyup.enter="loadEntities(1)" />
          <el-select v-model="eq.type" clearable placeholder="类型" style="width: 140px" @change="loadEntities(1)">
            <el-option v-for="(n, t) in stats.entity_types" :key="t" :value="t" :label="t" />
          </el-select>
          <el-button icon="Search" @click="loadEntities(1)">检索</el-button>
          <span style="flex: 1"></span>
          <template v-if="user.isAdmin">
            <el-button icon="Connection" :disabled="selected.length !== 2" @click="openMerge">合并所选（需选 2 个）</el-button>
            <el-button type="primary" icon="Plus" @click="openEntity()">新增实体</el-button>
          </template>
          <el-dropdown @command="exportData">
            <el-button icon="Download">导出</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="json">全部（JSON）</el-dropdown-item>
                <el-dropdown-item command="csv:entities">实体（CSV）</el-dropdown-item>
                <el-dropdown-item command="csv:relations">关系（CSV）</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
        <el-table :data="entities.items" size="small" stripe @selection-change="(rows) => (selected = rows)">
          <el-table-column v-if="user.isAdmin" type="selection" width="42" />
          <el-table-column prop="name" label="名称" min-width="160" show-overflow-tooltip />
          <el-table-column label="类型" width="110"><template #default="{ row }"><i class="dot" :style="{ background: typeColor(row.type) }"></i>{{ row.type || '未分类' }}</template></el-table-column>
          <el-table-column label="别名" min-width="180" show-overflow-tooltip><template #default="{ row }">{{ row.aliases.join('、') }}</template></el-table-column>
          <el-table-column prop="description" label="描述" min-width="160" show-overflow-tooltip />
          <el-table-column prop="degree" label="关系数" width="76" align="right" />
          <el-table-column v-if="user.isAdmin" label="操作" width="130" align="center">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEntity(row)">编辑</el-button>
              <el-popconfirm title="删除实体会同时删除它的全部关系，确定吗？" width="260" @confirm="removeEntity(row)">
                <template #reference><el-button link type="danger">删除</el-button></template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination layout="total, prev, pager, next" :total="entities.total" :page-size="15" v-model:current-page="eq.page" @current-change="loadEntities" style="margin-top: 10px" />
      </el-tab-pane>

      <el-tab-pane label="关系" name="relation">
        <div class="toolbar">
          <el-input v-model="rq.head" placeholder="头实体" clearable style="width: 180px" @keyup.enter="loadRelations(1)" />
          <el-select v-model="rq.predicate" clearable filterable placeholder="关系（全部）" style="width: 160px" @change="loadRelations(1)">
            <el-option v-for="(n, p) in stats.predicates" :key="p" :value="p" :label="p" />
          </el-select>
          <el-input v-model="rq.tail" placeholder="尾实体" clearable style="width: 180px" @keyup.enter="loadRelations(1)" />
          <el-button icon="Search" @click="loadRelations(1)">查询</el-button>
          <span style="flex: 1"></span>
          <el-button v-if="user.isAdmin" type="primary" icon="Plus" @click="openRelation()">新增关系</el-button>
        </div>
        <el-table :data="relations.items" size="small" stripe>
          <el-table-column prop="head" label="头实体" min-width="140" show-overflow-tooltip />
          <el-table-column label="关系" width="130"><template #default="{ row }"><b style="color: var(--brand)">{{ row.predicate }}</b></template></el-table-column>
          <el-table-column prop="tail" label="尾实体" min-width="140" show-overflow-tooltip />
          <el-table-column label="状态" width="86"><template #default="{ row }"><el-tag size="small" :type="STATUS[row.status]?.type">{{ STATUS[row.status]?.label }}</el-tag></template></el-table-column>
          <el-table-column label="来源" width="90"><template #default="{ row }">{{ SOURCE[row.source] || row.source }}</template></el-table-column>
          <el-table-column prop="evidence" label="原文证据" min-width="220" show-overflow-tooltip />
          <el-table-column v-if="user.isAdmin" label="操作" width="130" align="center">
            <template #default="{ row }">
              <el-button link type="primary" @click="openRelation(row)">编辑</el-button>
              <el-popconfirm title="确定删除这条关系吗？" @confirm="removeRelation(row)">
                <template #reference><el-button link type="danger">删除</el-button></template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination layout="total, prev, pager, next" :total="relations.total" :page-size="15" v-model:current-page="rq.page" @current-change="loadRelations" style="margin-top: 10px" />
      </el-tab-pane>
    </el-tabs>

    <!-- 实体编辑 -->
    <el-dialog v-model="entityDlg.show" :title="entityDlg.id ? '编辑实体' : '新增实体'" width="480px">
      <el-form label-width="64px">
        <el-form-item label="名称"><el-input v-model="entityDlg.name" maxlength="200" /></el-form-item>
        <el-form-item label="类型">
          <el-select v-model="entityDlg.type" filterable allow-create clearable placeholder="选择或输入类型" style="width: 100%">
            <el-option v-for="t in typeOptions" :key="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="别名">
          <el-select v-model="entityDlg.aliases" multiple filterable allow-create default-first-option :reserve-keyword="false" placeholder="输入后回车添加" style="width: 100%" />
        </el-form-item>
        <el-form-item label="描述"><el-input v-model="entityDlg.description" type="textarea" :rows="3" maxlength="2000" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="entityDlg.show = false">取消</el-button><el-button type="primary" @click="saveEntity">保存</el-button></template>
    </el-dialog>

    <!-- 合并 -->
    <el-dialog v-model="mergeDlg.show" title="合并实体" width="460px">
      <p>选择要保留的实体，另一个实体的名称会成为它的别名，关系迁移到它上面：</p>
      <el-radio-group v-model="mergeDlg.keep">
        <el-radio v-for="e in selected" :key="e.id" :value="e.id" style="display: flex; margin: 6px 0">{{ e.name }}<span class="muted">（{{ e.type || '未分类' }}，{{ e.degree }} 条关系）</span></el-radio>
      </el-radio-group>
      <template #footer><el-button @click="mergeDlg.show = false">取消</el-button><el-button type="primary" @click="doMerge">合并</el-button></template>
    </el-dialog>

    <!-- 关系编辑 -->
    <el-dialog v-model="relDlg.show" :title="relDlg.id ? '编辑关系' : '新增关系'" width="500px">
      <el-form label-width="72px">
        <el-form-item label="头实体">
          <span v-if="relDlg.id">{{ relDlg.head }}</span>
          <el-select v-else v-model="relDlg.head_id" filterable remote :remote-method="(q) => suggest(q, 'head')" placeholder="输入名称检索" style="width: 100%">
            <el-option v-for="e in sug.head" :key="e.id" :value="e.id" :label="`${e.name}（${e.type || '未分类'}）`" />
          </el-select>
        </el-form-item>
        <el-form-item label="关系">
          <el-select v-model="relDlg.predicate" filterable allow-create placeholder="选择或输入关系名" style="width: 100%">
            <el-option v-for="(n, p) in stats.predicates" :key="p" :value="p" />
          </el-select>
        </el-form-item>
        <el-form-item label="尾实体">
          <span v-if="relDlg.id">{{ relDlg.tail }}</span>
          <el-select v-else v-model="relDlg.tail_id" filterable remote :remote-method="(q) => suggest(q, 'tail')" placeholder="输入名称检索" style="width: 100%">
            <el-option v-for="e in sug.tail" :key="e.id" :value="e.id" :label="`${e.name}（${e.type || '未分类'}）`" />
          </el-select>
        </el-form-item>
        <el-form-item label="原文证据"><el-input v-model="relDlg.evidence" type="textarea" :rows="2" maxlength="1000" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="relDlg.show = false">取消</el-button><el-button type="primary" @click="saveRelation">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ElMessage } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { api, downloadText } from '../api'
import { SOURCE, STATUS, typeColor, useUser } from '../store'

const emit = defineEmits(['changed'])
const user = useUser()
const tab = ref('entity')
const stats = ref({ entity_types: {}, predicates: {} })
const typeOptions = computed(() => Object.keys(stats.value.entity_types).filter((t) => t !== '未分类'))

const eq = reactive({ q: '', type: '', page: 1 })
const entities = reactive({ items: [], total: 0 })
const selected = ref([])
const rq = reactive({ head: '', predicate: '', tail: '', page: 1 })
const relations = reactive({ items: [], total: 0 })

async function loadEntities(page) {
  eq.page = page || eq.page
  Object.assign(entities, await api.entities({ q: eq.q, type: eq.type, page: eq.page, size: 15 }))
}
async function loadRelations(page) {
  rq.page = page || rq.page
  Object.assign(relations, await api.relations({ head: rq.head, predicate: rq.predicate, tail: rq.tail, page: rq.page, size: 15 }))
}
async function refresh() {
  stats.value = await api.stats()
  await Promise.all([loadEntities(), loadRelations()])
  emit('changed')
}
onMounted(refresh)

// —— 实体 ——
const entityDlg = reactive({ show: false, id: '', name: '', type: '', aliases: [], description: '' })
function openEntity(row) {
  Object.assign(entityDlg, { show: true, id: row?.id || '', name: row?.name || '', type: row?.type || '', aliases: [...(row?.aliases || [])], description: row?.description || '' })
}
async function saveEntity() {
  if (!entityDlg.name.trim()) return ElMessage.warning('请填写名称')
  const body = { name: entityDlg.name.trim(), type: entityDlg.type || '', aliases: entityDlg.aliases, description: entityDlg.description }
  if (entityDlg.id) await api.updateEntity(entityDlg.id, body)
  else await api.createEntity(body)
  entityDlg.show = false
  ElMessage.success('已保存')
  refresh()
}
async function removeEntity(row) {
  await api.deleteEntity(row.id)
  ElMessage.success('已删除')
  refresh()
}
const mergeDlg = reactive({ show: false, keep: '' })
function openMerge() {
  mergeDlg.keep = [...selected.value].sort((a, b) => b.degree - a.degree)[0].id
  mergeDlg.show = true
}
async function doMerge() {
  const remove = selected.value.find((e) => e.id !== mergeDlg.keep)
  await api.mergeEntities(mergeDlg.keep, remove.id)
  mergeDlg.show = false
  ElMessage.success('已合并')
  refresh()
}

// —— 关系 ——
const relDlg = reactive({ show: false, id: '', head_id: '', tail_id: '', head: '', tail: '', predicate: '', evidence: '' })
const sug = reactive({ head: [], tail: [] })
async function suggest(q, key) {
  sug[key] = q ? (await api.entities({ q, size: 10 })).items : []
}
function openRelation(row) {
  Object.assign(relDlg, { show: true, id: row?.id || '', head_id: '', tail_id: '', head: row?.head || '', tail: row?.tail || '', predicate: row?.predicate || '', evidence: row?.evidence || '' })
}
async function saveRelation() {
  if (!relDlg.predicate) return ElMessage.warning('请填写关系名')
  if (relDlg.id) {
    await api.updateRelation(relDlg.id, { predicate: relDlg.predicate, evidence: relDlg.evidence })
  } else {
    if (!relDlg.head_id || !relDlg.tail_id) return ElMessage.warning('请选择头实体和尾实体')
    await api.createRelation({ head_id: relDlg.head_id, predicate: relDlg.predicate, tail_id: relDlg.tail_id, evidence: relDlg.evidence })
  }
  relDlg.show = false
  ElMessage.success('已保存')
  refresh()
}
async function removeRelation(row) {
  await api.deleteRelation(row.id)
  ElMessage.success('已删除')
  refresh()
}

async function exportData(cmd) {
  if (cmd === 'json') {
    downloadText('knowledge-graph.json', JSON.stringify(await api.exportGraph('json'), null, 2))
  } else {
    const kind = cmd.split(':')[1]
    downloadText(`${kind}.csv`, await api.exportGraph('csv', kind), 'text/csv')
  }
}
</script>

<style scoped>
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; }
</style>
