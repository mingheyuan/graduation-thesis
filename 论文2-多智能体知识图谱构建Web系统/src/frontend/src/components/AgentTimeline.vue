<template>
  <div class="timeline">
    <div v-for="m in messages" :key="m.seq" class="msg">
      <div class="dot" :style="{ background: agent(m.sender).color }"></div>
      <div class="body">
        <div class="head">
          <b :style="{ color: agent(m.sender).color }">{{ agent(m.sender).label }}</b>
          <template v-if="m.receiver !== m.sender">
            <el-icon class="arrow"><Right /></el-icon><span class="to">{{ agent(m.receiver).label }}</span>
          </template>
          <el-tag size="small" :type="tagType(m.type)" effect="plain">{{ typeLabel(m.type) }}</el-tag>
          <span class="time">{{ time(m.ts) }}</span>
        </div>
        <div class="summary">{{ m.summary }}</div>
        <div v-if="chips(m).length" class="chips">
          <span v-for="(c, i) in chips(m)" :key="i" class="chip">{{ c }}</span>
          <span v-if="more(m)" class="muted">等 {{ more(m) }} 项</span>
        </div>
      </div>
    </div>
    <div v-if="!messages.length" class="muted">等待智能体开始工作…</div>
  </div>
</template>

<script setup>
// 智能体消息轨迹：按时间顺序显示"谁 → 谁、做了什么"
import { AGENTS } from '../store'

defineProps({ messages: { type: Array, default: () => [] } })

const LIMIT = 12
const agent = (id) => AGENTS[id] || { label: id, color: '#6b7785' }
const typeLabel = (t) => ({ task: '任务', result: '结果', feedback: '反馈', decision: '结论', info: '信息', request: '请求' })[t] || t
const tagType = (t) => ({ feedback: 'warning', decision: 'success', task: 'info' })[t] || 'primary'
const time = (ts) => new Date(ts * 1000).toLocaleTimeString('zh-CN', { hour12: false })

function items(m) {
  const p = m.payload || {}
  if (p.entities) return p.entities.map((e) => `${e.name}·${e.type || '?'}`)
  if (p.triples) return p.triples.map((t) => `${t.head} —${t.relation}→ ${t.tail}`)
  if (p.suggestions) return p.suggestions.map((t) => `${t.head} —${t.relation}→ ${t.tail}`)
  if (p.decisions) return p.decisions.filter((d) => d.same).map((d) => `${d.a} ≡ ${d.b}`)
  return []
}
const chips = (m) => items(m).slice(0, LIMIT)
const more = (m) => Math.max(0, items(m).length - LIMIT)
</script>

<style scoped>
.timeline { display: flex; flex-direction: column; gap: 14px; }
.msg { display: flex; gap: 10px; }
.dot { width: 10px; height: 10px; border-radius: 50%; margin-top: 5px; flex: none; }
.body { flex: 1; min-width: 0; }
.head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 13px; }
.arrow { color: var(--muted); }
.to { color: var(--muted); }
.time { margin-left: auto; color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
.summary { margin-top: 3px; line-height: 1.6; }
.chips { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { background: #f1f4f8; border-radius: 4px; padding: 2px 8px; font-size: 12px; color: #3d4a57; }
</style>
