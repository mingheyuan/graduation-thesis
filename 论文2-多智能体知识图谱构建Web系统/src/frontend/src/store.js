import { defineStore } from 'pinia'
import { api } from './api'

export const useUser = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('makg_token') || '',
    user: JSON.parse(localStorage.getItem('makg_user') || 'null'),
  }),
  getters: {
    isAdmin: (s) => s.user?.role === 'admin',
  },
  actions: {
    async login(username, password) {
      const data = await api.login(username, password)
      this.token = data.token
      this.user = data.user
      localStorage.setItem('makg_token', data.token)
      localStorage.setItem('makg_user', JSON.stringify(data.user))
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('makg_token')
      localStorage.removeItem('makg_user')
    },
  },
})

// 智能体的显示名与配色（与后端 AGENT_LABELS 对应）
export const AGENTS = {
  coordinator: { label: '协调器', color: '#6b7785' },
  entity_agent: { label: '实体抽取智能体', color: '#2f5d8a' },
  relation_agent: { label: '关系抽取智能体', color: '#3a8f6b' },
  fusion_agent: { label: '知识融合智能体', color: '#8a5fb0' },
  audit_agent: { label: '知识审核智能体', color: '#c8792b' },
  single_agent: { label: '单智能体基线', color: '#b0473f' },
}

export const STATUS = {
  accepted: { label: '通过', type: 'success' },
  pending: { label: '待复核', type: 'warning' },
  rejected: { label: '拒绝', type: 'danger' },
  unreviewed: { label: '未审核', type: 'info' },
}

export const SOURCE = { extract: '抽取', feedback: '反馈补充', revise: '审核修正', manual: '人工录入' }

// 实体类型 → 颜色：常见类型用固定颜色，其余类型按首次出现的顺序依次取色板中尚未使用的颜色，
// 保证同一会话内不同类型颜色不重复、同一类型在各页面颜色一致
const PALETTE = ['#2f5d8a', '#c8792b', '#3a8f6b', '#8a5fb0', '#b0473f', '#2a8c9c', '#a3862a', '#5b6bb0', '#7a8a3a', '#b05f8a', '#4d7fa8', '#8c6a4f']
const KNOWN = ['人物', '机构', '地点', '作品', '事件', '产品', '奖项', '时间', '日期', '数值', '文本', '学科专业']
const assigned = new Map(KNOWN.map((t, i) => [t, PALETTE[i % PALETTE.length]]))
let nextColor = 0
export function typeColor(type) {
  if (!type) return '#9aa5b1'
  if (!assigned.has(type)) {
    assigned.set(type, PALETTE[(KNOWN.length + nextColor) % PALETTE.length])
    nextColor += 1
  }
  return assigned.get(type)
}
