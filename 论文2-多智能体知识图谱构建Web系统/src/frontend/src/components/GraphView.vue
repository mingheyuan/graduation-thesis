<template>
  <div class="graph-wrap">
    <div ref="el" class="canvas"></div>
    <div v-if="legend.length" class="legend">
      <span v-for="item in legend" :key="item.type"><i :style="{ background: item.color }"></i>{{ item.type }}（{{ item.count }}）</span>
      <span><i class="dash"></i>待复核</span>
    </div>
    <div v-if="!nodes.length" class="empty">暂无图谱数据</div>
  </div>
</template>

<script setup>
// 对 Cytoscape.js 的封装：传入节点与边，负责渲染、布局和交互事件
import cytoscape from 'cytoscape'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { typeColor } from '../store'

const props = defineProps({
  nodes: { type: Array, default: () => [] },
  edges: { type: Array, default: () => [] },
  layout: { type: String, default: 'cose' },
  highlight: { type: Array, default: () => [] }, // 需要高亮的节点 id
})
const emit = defineEmits(['node-click', 'node-dblclick', 'edge-click', 'blank-click'])

const el = ref(null)
let cy = null
let observer = null

const legend = computed(() => {
  const counts = {}
  for (const n of props.nodes) counts[n.type || '未分类'] = (counts[n.type || '未分类'] || 0) + 1
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .map(([type, count]) => ({ type, count, color: typeColor(type === '未分类' ? '' : type) }))
})

function elements() {
  const ids = new Set(props.nodes.map((n) => n.id))
  const degree = {}
  for (const e of props.edges) {
    degree[e.head_id] = (degree[e.head_id] || 0) + 1
    degree[e.tail_id] = (degree[e.tail_id] || 0) + 1
  }
  return [
    ...props.nodes.map((n) => ({
      group: 'nodes',
      data: { id: n.id, label: n.name, color: typeColor(n.type), size: Math.min(26 + (degree[n.id] || 0) * 5, 64), raw: n },
    })),
    ...props.edges
      .filter((e) => ids.has(e.head_id) && ids.has(e.tail_id))
      .map((e) => ({
        group: 'edges',
        data: { id: e.id, source: e.head_id, target: e.tail_id, label: e.predicate, raw: e },
        classes: e.status === 'pending' ? 'pending' : '',
      })),
  ]
}

function layoutOptions(name) {
  const base = { name, animate: false, fit: true, padding: 40 }
  if (name === 'cose') return { ...base, nodeRepulsion: () => 9000, idealEdgeLength: () => 110, gravity: 0.3, numIter: 1500, nodeDimensionsIncludeLabels: true }
  if (name === 'concentric') return { ...base, minNodeSpacing: 40, concentric: (n) => n.degree(), levelWidth: () => 2 }
  if (name === 'breadthfirst') return { ...base, spacingFactor: 1.2, directed: true }
  return base
}

function render() {
  if (!cy) return
  cy.elements().remove()
  cy.add(elements())
  cy.layout(layoutOptions(props.layout)).run()
  applyHighlight()
}

function applyHighlight() {
  if (!cy) return
  cy.elements().removeClass('hl faded')
  if (!props.highlight.length) return
  const set = new Set(props.highlight)
  cy.nodes().forEach((n) => n.addClass(set.has(n.id()) ? 'hl' : 'faded'))
  cy.edges().forEach((e) => e.addClass(set.has(e.source().id()) && set.has(e.target().id()) ? 'hl' : 'faded'))
}

onMounted(() => {
  cy = cytoscape({
    container: el.value,
    wheelSensitivity: 0.25,
    minZoom: 0.15,
    maxZoom: 3,
    style: [
      {
        selector: 'node',
        style: {
          'background-color': 'data(color)', width: 'data(size)', height: 'data(size)', label: 'data(label)',
          'font-size': 12, color: '#1f2a37', 'text-valign': 'bottom', 'text-margin-y': 5, 'text-wrap': 'ellipsis',
          'text-max-width': 120, 'border-width': 2, 'border-color': '#ffffff', 'text-background-color': '#ffffff',
          'text-background-opacity': 0.75, 'text-background-padding': 2,
        },
      },
      {
        selector: 'edge',
        style: {
          width: 1.5, 'line-color': '#9fb0c2', 'target-arrow-color': '#9fb0c2', 'target-arrow-shape': 'triangle',
          'curve-style': 'bezier', label: 'data(label)', 'font-size': 10, color: '#52616f', 'text-rotation': 'autorotate',
          'text-background-color': '#ffffff', 'text-background-opacity': 0.9, 'text-background-padding': 2,
        },
      },
      { selector: 'edge.pending', style: { 'line-style': 'dashed', 'line-color': '#c8792b', 'target-arrow-color': '#c8792b', color: '#c8792b' } },
      { selector: 'node:selected', style: { 'border-color': '#c8792b', 'border-width': 4 } },
      { selector: 'edge:selected', style: { width: 3, 'line-color': '#2f5d8a', 'target-arrow-color': '#2f5d8a' } },
      { selector: '.faded', style: { opacity: 0.18 } },
      { selector: 'node.hl', style: { 'border-color': '#c8792b', 'border-width': 4 } },
      { selector: 'edge.hl', style: { width: 3, 'line-color': '#c8792b', 'target-arrow-color': '#c8792b' } },
    ],
  })
  cy.on('tap', 'node', (evt) => emit('node-click', evt.target.data('raw')))
  cy.on('dbltap', 'node', (evt) => emit('node-dblclick', evt.target.data('raw')))
  cy.on('tap', 'edge', (evt) => emit('edge-click', evt.target.data('raw')))
  cy.on('tap', (evt) => evt.target === cy && emit('blank-click'))
  render()
  // 容器尺寸变化（如侧栏展开）时通知 Cytoscape 重新计算画布大小
  observer = new ResizeObserver(() => cy && cy.resize())
  observer.observe(el.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  cy?.destroy()
})
watch(() => [props.nodes, props.edges], render)
watch(() => props.layout, () => cy && cy.layout(layoutOptions(props.layout)).run())
watch(() => props.highlight, applyHighlight)

defineExpose({
  fit: () => cy && cy.fit(undefined, 40),
  png: () => (cy ? cy.png({ full: true, scale: 2, bg: '#ffffff' }) : ''),
  focus: (id) => {
    const node = cy && cy.getElementById(id)
    if (node && node.length) {
      cy.elements().unselect()
      node.select()
      cy.animate({ center: { eles: node }, zoom: Math.max(cy.zoom(), 1.1) }, { duration: 300 })
    }
  },
})
</script>

<style scoped>
.graph-wrap { position: relative; width: 100%; height: 100%; min-height: 320px; background: #fbfcfd; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
.canvas { position: absolute; inset: 0; }
.legend { position: absolute; left: 10px; bottom: 10px; display: flex; flex-wrap: wrap; gap: 4px 14px; max-width: 80%; font-size: 12px; color: var(--muted); background: rgba(255, 255, 255, 0.9); padding: 6px 10px; border-radius: 6px; border: 1px solid var(--line); }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: -1px; }
.legend i.dash { width: 18px; height: 0; border-radius: 0; border-top: 2px dashed #c8792b; vertical-align: 3px; }
.empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: var(--muted); }
</style>
