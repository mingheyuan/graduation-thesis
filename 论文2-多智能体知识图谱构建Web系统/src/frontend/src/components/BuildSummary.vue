<template>
  <div class="summary">
    <div v-for="item in items" :key="item.label" class="cell">
      <div class="num" :style="{ color: item.color }">{{ item.value }}</div>
      <div class="label">{{ item.label }}</div>
    </div>
  </div>
</template>

<script setup>
// 一次构建任务的结果摘要
import { computed } from 'vue'

const props = defineProps({ stats: { type: Object, default: () => ({}) } })
const items = computed(() => {
  const s = props.stats
  return [
    { label: '文本块', value: s.chunks ?? '—' },
    { label: '实体名→节点', value: s.fusion_mentions == null ? '—' : `${s.fusion_mentions}→${s.fusion_nodes}` },
    { label: '新增实体', value: s.entities_created ?? '—' },
    { label: '对齐已有实体', value: s.entities_linked ?? '—' },
    { label: '通过', value: s.triples_accepted ?? '—', color: '#3a8f6b' },
    { label: '待复核', value: s.triples_pending ?? '—', color: '#c8792b' },
    { label: '拒绝', value: s.triples_rejected ?? '—', color: '#b0473f' },
    { label: '模型调用', value: s.llm?.calls ?? '—' },
    { label: '耗时', value: s.elapsed == null ? '—' : `${s.elapsed}s` },
  ]
})
</script>

<style scoped>
.summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(84px, 1fr)); gap: 8px; }
.cell { background: #f7f9fb; border-radius: 6px; padding: 10px 4px; text-align: center; white-space: nowrap; }
.num { font-size: 18px; font-weight: 600; font-variant-numeric: tabular-nums; }
.label { font-size: 12px; color: var(--muted); margin-top: 2px; }
</style>
