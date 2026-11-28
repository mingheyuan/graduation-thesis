<template>
  <div class="page">
    <h2 class="page-title">图谱构建</h2>
    <p class="page-desc">提交一段文本，四个智能体依次完成实体抽取、关系抽取、知识融合和知识审核，审核通过的知识自动入库。</p>
    <div class="row">
      <div class="panel left">
        <div class="panel-title">输入</div>
        <el-form label-position="top" :disabled="running">
          <el-form-item label="标题">
            <el-input v-model="form.title" placeholder="可选，便于在任务记录中查找" maxlength="80" />
          </el-form-item>
          <el-form-item label="图谱 Schema">
            <el-select v-model="form.schema_id" placeholder="选择 Schema" style="width: 100%">
              <el-option v-for="s in schemas" :key="s.id" :value="s.id" :label="s.name">
                <span>{{ s.name }}</span>
                <span class="muted" style="float: right; font-size: 12px">{{ s.content.entity_types.length }} 类实体 / {{ s.content.relation_types.length }} 种关系</span>
              </el-option>
            </el-select>
          </el-form-item>
          <el-form-item>
            <template #label>
              <span class="label-row">文本<el-button link type="primary" @click="loadDemo">载入示例文本</el-button></span>
            </template>
            <el-input v-model="form.text" type="textarea" :rows="11" placeholder="在此粘贴文本，或在下方上传 .txt / .md 文件"
              :maxlength="maxChars" show-word-limit />
          </el-form-item>
          <el-form-item>
            <el-upload :auto-upload="false" :limit="1" accept=".txt,.md" :on-change="onFile" :on-remove="() => (file = null)" :file-list="fileList">
              <el-button icon="Upload">上传文本文件</el-button>
              <template #tip><span class="muted" style="margin-left: 10px; font-size: 12px">上传文件后以文件内容为准</span></template>
            </el-upload>
          </el-form-item>
          <el-form-item label="构建选项">
            <div class="opts">
              <el-radio-group v-model="options.mode" size="small">
                <el-radio-button value="multi">多智能体协同</el-radio-button>
                <el-radio-button value="single">单智能体基线</el-radio-button>
              </el-radio-group>
              <template v-if="options.mode === 'multi'">
                <el-checkbox v-model="options.fusion">知识融合</el-checkbox>
                <el-checkbox v-model="options.audit">知识审核</el-checkbox>
                <el-checkbox v-model="options.feedback" :disabled="!options.audit">审核反馈回路</el-checkbox>
              </template>
            </div>
          </el-form-item>
          <el-button type="primary" size="large" icon="MagicStick" :loading="running" style="width: 100%" @click="submit">
            {{ running ? '构建中…' : '开始构建' }}
          </el-button>
        </el-form>
      </div>

      <div class="grow">
        <div class="panel">
          <div class="panel-title">
            协同过程
            <TaskStatus v-if="status" :status="status" />
          </div>
          <el-steps :active="stage" finish-status="success" align-center style="margin-bottom: 18px">
            <el-step v-for="s in steps" :key="s" :title="s" />
          </el-steps>
          <div class="scroll" ref="scrollEl"><AgentTimeline :messages="messages" /></div>
        </div>
        <div v-if="status === 'failed'" class="panel"><el-alert type="error" :closable="false" :title="'构建失败：' + error" /></div>
        <div v-if="status === 'done'" class="panel">
          <div class="panel-title">
            构建结果
            <span>
              <el-button link type="primary" @click="$router.push(`/tasks/${taskId}`)">任务详情</el-button>
              <el-button type="primary" plain size="small" icon="Share" @click="$router.push('/graph')">在图谱中查看</el-button>
            </span>
          </div>
          <BuildSummary :stats="stats" />
          <AuditTable :records="records" style="margin-top: 14px" :max-height="360" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ElMessage } from 'element-plus'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { api, streamTask } from '../api'
import AgentTimeline from '../components/AgentTimeline.vue'
import AuditTable from '../components/AuditTable.vue'
import BuildSummary from '../components/BuildSummary.vue'
import TaskStatus from '../components/TaskStatus.vue'

const emit = defineEmits(['changed'])
const schemas = ref([])
const maxChars = ref(20000)
const form = reactive({ title: '', schema_id: null, text: '' })
const options = reactive({ mode: 'multi', fusion: true, audit: true, feedback: true })
const file = ref(null)
const fileList = ref([])
const running = ref(false)
const status = ref('')
const error = ref('')
const taskId = ref('')
const messages = ref([])
const stats = ref({})
const records = ref([])
const scrollEl = ref(null)
let abort = null

const steps = computed(() => (options.mode === 'single' ? ['单智能体抽取', '入库'] : ['实体抽取', '关系抽取', '知识融合', '知识审核', '入库']))
// 根据已收到的消息推断当前进行到哪个阶段
const stage = computed(() => {
  if (status.value === 'done') return steps.value.length
  const senders = new Set(messages.value.map((m) => m.sender))
  if (options.mode === 'single') return senders.has('single_agent') ? 1 : 0
  if (senders.has('audit_agent')) return 4
  if (senders.has('fusion_agent')) return 3
  if (senders.has('relation_agent')) return 2
  if (senders.has('entity_agent')) return 1
  return 0
})

onMounted(async () => {
  const [list, info] = await Promise.all([api.schemas(), api.systemInfo()])
  schemas.value = list
  maxChars.value = info.max_text_chars
  form.schema_id = (list.find((s) => s.name.includes('通用')) || list[0])?.id ?? null
})
onBeforeUnmount(() => abort?.abort())

async function loadDemo() {
  form.text = await (await fetch('/demo_zh.txt')).text()
  form.title = form.title || '示例：北京大学与校友'
}
function onFile(f) {
  file.value = f.raw
  fileList.value = [f]
}

async function submit() {
  if (!form.schema_id) return ElMessage.warning('请选择 Schema')
  if (!form.text.trim() && !file.value) return ElMessage.warning('请输入文本或上传文件')
  const fd = new FormData()
  fd.append('schema_id', form.schema_id)
  fd.append('title', form.title)
  fd.append('options', JSON.stringify(options))
  if (file.value) fd.append('file', file.value)
  else fd.append('text', form.text)

  running.value = true
  status.value = 'queued'
  error.value = ''
  messages.value = []
  records.value = []
  try {
    taskId.value = (await api.createTask(fd)).id
    abort = new AbortController()
    await streamTask(taskId.value, onEvent, abort.signal)
  } catch (e) {
    if (e.name !== 'AbortError') {
      status.value = 'failed'
      error.value = e.message
    }
  } finally {
    running.value = false
  }
}

async function onEvent(type, data) {
  if (type === 'message') {
    messages.value.push(data)
    await nextTick()
    if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight
  } else if (type === 'status') {
    status.value = data.status
  } else if (type === 'done') {
    status.value = data.status
    stats.value = data.stats
    error.value = data.error
    if (data.status === 'done') {
      records.value = (await api.task(taskId.value)).audit_records
      emit('changed')
    }
  }
}
</script>

<style scoped>
.left { width: 400px; flex: none; align-self: flex-start; }
.opts { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 16px; }
.scroll { max-height: 380px; overflow: auto; padding-right: 6px; }
</style>
