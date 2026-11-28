<template>
  <div class="login">
    <div class="brand">
      <div class="mark">
        <svg viewBox="0 0 64 64" width="56" height="56" aria-hidden="true">
          <g stroke="#fff" stroke-width="2.5" fill="none">
            <line x1="32" y1="14" x2="14" y2="44" /><line x1="32" y1="14" x2="50" y2="44" />
            <line x1="14" y1="44" x2="50" y2="44" /><line x1="32" y1="14" x2="32" y2="34" />
            <line x1="32" y1="34" x2="14" y2="44" /><line x1="32" y1="34" x2="50" y2="44" />
          </g>
          <circle cx="32" cy="14" r="6" fill="#fff" /><circle cx="14" cy="44" r="6" fill="#fff" />
          <circle cx="50" cy="44" r="6" fill="#fff" /><circle cx="32" cy="34" r="5" fill="#c8792b" />
        </svg>
      </div>
      <h1>多智能体知识图谱<br />自动构建系统</h1>
      <p>实体抽取 · 关系抽取 · 知识融合 · 知识审核</p>
    </div>
    <div class="form-side">
      <el-form class="card" :model="form" @submit.prevent="submit">
        <h2>登录</h2>
        <el-form-item>
          <el-input v-model="form.username" placeholder="用户名" size="large" prefix-icon="User" autocomplete="username" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" type="password" placeholder="密码" size="large" prefix-icon="Lock" show-password
            autocomplete="current-password" @keyup.enter="submit" />
        </el-form-item>
        <el-button type="primary" size="large" :loading="loading" style="width: 100%" @click="submit">登 录</el-button>
        <p v-if="error" class="error">{{ error }}</p>
      </el-form>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUser } from '../store'

const form = reactive({ username: '', password: '' })
const loading = ref(false)
const error = ref('')
const user = useUser()
const router = useRouter()
const route = useRoute()

async function submit() {
  if (!form.username || !form.password) {
    error.value = '请输入用户名和密码'
    return
  }
  loading.value = true
  error.value = ''
  try {
    await user.login(form.username, form.password)
    router.replace(route.query.redirect || '/dashboard')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login { display: flex; height: 100%; }
.brand {
  flex: 1.1; background: linear-gradient(160deg, var(--brand-dark), var(--brand) 70%); color: #fff;
  display: flex; flex-direction: column; justify-content: center; padding: 0 9%;
}
.brand h1 { font-size: 34px; line-height: 1.35; margin: 22px 0 14px; font-weight: 600; letter-spacing: 1px; }
.brand p { opacity: 0.8; letter-spacing: 2px; margin: 0; }
.form-side { flex: 1; display: flex; align-items: center; justify-content: center; background: #fff; }
.card { width: 340px; }
.card h2 { font-size: 22px; margin: 0 0 24px; font-weight: 600; }
.error { color: #c0392b; margin: 12px 0 0; font-size: 13px; }
</style>
