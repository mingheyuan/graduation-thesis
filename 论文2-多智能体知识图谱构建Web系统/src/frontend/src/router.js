import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from './api'

const routes = [
  { path: '/login', component: () => import('./views/Login.vue'), meta: { public: true } },
  {
    path: '/',
    component: () => import('./views/Layout.vue'),
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', component: () => import('./views/Dashboard.vue'), meta: { title: '系统概览' } },
      { path: 'build', component: () => import('./views/Build.vue'), meta: { title: '图谱构建' } },
      { path: 'tasks', component: () => import('./views/Tasks.vue'), meta: { title: '任务记录' } },
      { path: 'tasks/:id', component: () => import('./views/TaskDetail.vue'), meta: { title: '任务详情' } },
      { path: 'graph', component: () => import('./views/Graph.vue'), meta: { title: '图谱可视化' } },
      { path: 'query', component: () => import('./views/Query.vue'), meta: { title: '图谱查询' } },
      { path: 'manage', component: () => import('./views/Manage.vue'), meta: { title: '知识管理' } },
      { path: 'review', component: () => import('./views/Review.vue'), meta: { title: '审核中心' } },
      { path: 'schemas', component: () => import('./views/Schemas.vue'), meta: { title: 'Schema 管理' } },
      { path: 'system', component: () => import('./views/System.vue'), meta: { title: '系统设置' } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  if (!to.meta.public && !getToken()) return { path: '/login', query: { redirect: to.fullPath } }
  return true
})

export default router
