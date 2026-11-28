<template>
  <el-table :data="records" size="small" stripe :max-height="maxHeight">
    <el-table-column label="三元组" min-width="260">
      <template #default="{ row }">
        <span class="triple">（{{ row.head }}，<b>{{ row.relation }}</b>，{{ row.tail }}）</span>
        <div v-if="row.evidence" class="evidence">证据：{{ row.evidence }}</div>
      </template>
    </el-table-column>
    <el-table-column label="结论" width="92">
      <template #default="{ row }"><el-tag :type="STATUS[row.status]?.type" size="small">{{ STATUS[row.status]?.label }}</el-tag></template>
    </el-table-column>
    <el-table-column label="置信度" width="76" align="right">
      <template #default="{ row }">{{ row.confidence == null ? '—' : row.confidence.toFixed(2) }}</template>
    </el-table-column>
    <el-table-column label="来源" width="90">
      <template #default="{ row }">{{ SOURCE[row.source] || row.source }}</template>
    </el-table-column>
    <el-table-column prop="reason" label="审核理由" min-width="220" show-overflow-tooltip />
    <el-table-column prop="decided_by" label="审核者" width="110">
      <template #default="{ row }">{{ row.decided_by === 'audit_agent' ? '审核智能体' : row.decided_by }}</template>
    </el-table-column>
  </el-table>
</template>

<script setup>
import { SOURCE, STATUS } from '../store'

defineProps({ records: { type: Array, default: () => [] }, maxHeight: { type: [Number, String], default: 420 } })
</script>
