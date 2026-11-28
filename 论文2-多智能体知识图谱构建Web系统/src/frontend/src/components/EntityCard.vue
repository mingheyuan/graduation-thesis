<template>
  <div v-if="entity" class="card">
    <div class="name">
      <i :style="{ background: typeColor(entity.type) }"></i>{{ entity.name }}
      <el-tag size="small" effect="plain">{{ entity.type || '未分类' }}</el-tag>
    </div>
    <div v-if="entity.aliases?.length" class="line"><span class="k">别名</span>{{ entity.aliases.join('、') }}</div>
    <div v-if="entity.description" class="line"><span class="k">描述</span>{{ entity.description }}</div>
    <div class="line"><span class="k">来源</span>{{ entity.doc_ids?.length || 0 }} 个构建任务</div>
    <div class="rels-title">关系（{{ relations.length }}）</div>
    <div class="rels">
      <div v-for="r in relations" :key="r.id" class="rel" @click="$emit('pick', r.head_id === entity.id ? r.tail_id : r.head_id)">
        <template v-if="r.head_id === entity.id">
          <span class="pred">{{ r.predicate }}</span><el-icon><Right /></el-icon><span>{{ r.tail }}</span>
        </template>
        <template v-else>
          <span>{{ r.head }}</span><el-icon><Right /></el-icon><span class="pred">{{ r.predicate }}</span>
        </template>
        <el-tag v-if="r.status === 'pending'" size="small" type="warning">待复核</el-tag>
      </div>
      <div v-if="!relations.length" class="muted">暂无关系</div>
    </div>
  </div>
</template>

<script setup>
// 实体详情卡片：属性 + 关系列表，点击关系可跳到对端实体
import { typeColor } from '../store'

defineProps({ entity: { type: Object, default: null }, relations: { type: Array, default: () => [] } })
defineEmits(['pick'])
</script>

<style scoped>
.name { font-size: 17px; font-weight: 600; display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.name i { width: 12px; height: 12px; border-radius: 50%; flex: none; }
.line { margin: 6px 0; line-height: 1.6; }
.k { color: var(--muted); margin-right: 10px; }
.rels-title { margin: 14px 0 8px; font-weight: 600; }
.rels { display: flex; flex-direction: column; gap: 4px; max-height: 320px; overflow: auto; }
.rel { display: flex; align-items: center; gap: 6px; padding: 5px 8px; border-radius: 4px; cursor: pointer; }
.rel:hover { background: #f1f4f8; }
.pred { color: var(--brand); font-weight: 600; }
</style>
