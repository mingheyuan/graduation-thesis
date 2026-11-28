// 后端接口封装：axios 实例自动携带令牌，401 时跳回登录页
import axios from 'axios'
import { ElMessage } from 'element-plus'

const http = axios.create({ baseURL: '/api', timeout: 120000 })

export function getToken() {
  return localStorage.getItem('makg_token') || ''
}

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (resp) => resp.data,
  (error) => {
    const status = error.response?.status
    const detail = error.response?.data?.detail
    const message = typeof detail === 'string' ? detail : error.message || '请求失败'
    if (status === 401 && !error.config.url.includes('/auth/login')) {
      localStorage.removeItem('makg_token')
      localStorage.removeItem('makg_user')
      if (location.pathname !== '/login') location.href = '/login'
    } else if (!error.config.silent) {
      ElMessage.error(message)
    }
    return Promise.reject(new Error(message))
  },
)

export const api = {
  login: (username, password) => http.post('/auth/login', { username, password }),
  me: () => http.get('/auth/me'),
  users: () => http.get('/users'),
  createUser: (body) => http.post('/users', body),
  deleteUser: (id) => http.delete(`/users/${id}`),

  schemas: () => http.get('/schemas'),
  createSchema: (content) => http.post('/schemas', content),
  updateSchema: (id, content) => http.put(`/schemas/${id}`, content),
  deleteSchema: (id) => http.delete(`/schemas/${id}`),

  createTask: (form) => http.post('/tasks', form),
  tasks: (page, size) => http.get('/tasks', { params: { page, size } }),
  task: (id) => http.get(`/tasks/${id}`),

  stats: () => http.get('/graph/stats'),
  subgraph: (params) => http.get('/graph/subgraph', { params }),
  entities: (params) => http.get('/graph/entities', { params }),
  entity: (id) => http.get(`/graph/entities/${id}`),
  neighbors: (id, depth = 1) => http.get(`/graph/neighbors/${id}`, { params: { depth } }),
  path: (source, target) => http.get('/graph/path', { params: { source, target } }),
  relations: (params) => http.get('/graph/relations', { params }),
  qa: (question) => http.post('/graph/qa', { question }),

  createEntity: (body) => http.post('/graph/entities', body),
  updateEntity: (id, body) => http.put(`/graph/entities/${id}`, body),
  deleteEntity: (id) => http.delete(`/graph/entities/${id}`),
  mergeEntities: (keep_id, remove_id) => http.post('/graph/entities/merge', { keep_id, remove_id }),
  createRelation: (body) => http.post('/graph/relations', body),
  updateRelation: (id, body) => http.put(`/graph/relations/${id}`, body),
  deleteRelation: (id) => http.delete(`/graph/relations/${id}`),
  exportGraph: (format, kind) => http.get('/graph/export', { params: { format, kind }, responseType: format === 'csv' ? 'text' : 'json' }),

  pending: (page, size) => http.get('/review/pending', { params: { page, size } }),
  review: (id, action) => http.post(`/review/${id}`, { action }),

  systemInfo: () => http.get('/system/info'),
  llmTest: () => http.post('/system/llm-test'),
}

// 以流的方式读取任务的 SSE 事件（EventSource 不能带 Authorization 头，所以用 fetch）
export async function streamTask(taskId, onEvent, signal) {
  const resp = await fetch(`/api/tasks/${taskId}/events`, {
    headers: { Authorization: `Bearer ${getToken()}` },
    signal,
  })
  if (!resp.ok || !resp.body) throw new Error('无法订阅任务进度')
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)
      let type = 'message'
      let data = ''
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) type = line.slice(6).trim()
        else if (line.startsWith('data:')) data += line.slice(5).trim()
      }
      if (data) onEvent(type, JSON.parse(data))
    }
  }
}

export function downloadText(filename, text, mime = 'application/json') {
  const blob = new Blob([text], { type: `${mime};charset=utf-8` })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
