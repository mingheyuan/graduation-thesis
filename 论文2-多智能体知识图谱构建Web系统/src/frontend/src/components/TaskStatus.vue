<template>
  <el-tag :type="map[status]?.type || 'info'" size="small">{{ map[status]?.label || status }}</el-tag>
</template>

<script setup>
defineProps({ status: { type: String, default: '' } })
const map = {
  queued: { label: '排队中', type: 'info' },
  running: { label: '构建中', type: 'primary' },
  done: { label: '已完成', type: 'success' },
  failed: { label: '失败', type: 'danger' },
}
</script>
