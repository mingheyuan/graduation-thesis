<template>
  <div class="page">
    <h2 class="page-title">系统设置</h2>
    <p class="page-desc">大模型与图数据库的当前配置。这些配置来自服务器的环境变量，密钥不会显示在页面上。</p>
    <div class="panel">
      <div class="panel-title">
        运行配置
        <el-button v-if="user.isAdmin" size="small" icon="Connection" :loading="testing" @click="test">测试大模型连通性</el-button>
      </div>
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="大模型服务地址">{{ info.llm_base_url }}</el-descriptions-item>
        <el-descriptions-item label="模型">{{ info.llm_model }}</el-descriptions-item>
        <el-descriptions-item label="API 密钥"><el-tag size="small" :type="info.llm_key_configured ? 'success' : 'danger'">{{ info.llm_key_configured ? '已配置' : '未配置' }}</el-tag></el-descriptions-item>
        <el-descriptions-item label="图数据库">{{ info.graph_backend === 'neo4j' ? 'Neo4j' : '内存存储（JSON 持久化）' }}</el-descriptions-item>
        <el-descriptions-item label="单次文本上限">{{ info.max_text_chars }} 字</el-descriptions-item>
        <el-descriptions-item label="文本块大小">{{ info.chunk_max_chars }} 字</el-descriptions-item>
        <el-descriptions-item label="本次运行以来的模型调用">{{ info.llm_usage?.calls }} 次（其中本地缓存命中 {{ info.llm_usage?.local_cache_hits }} 次）</el-descriptions-item>
        <el-descriptions-item label="累计 token">输入 {{ info.llm_usage?.prompt_tokens }} / 输出 {{ info.llm_usage?.completion_tokens }}</el-descriptions-item>
      </el-descriptions>
      <el-alert v-if="testResult" :type="testResult.ok ? 'success' : 'error'" :closable="false" style="margin-top: 12px"
        :title="testResult.ok ? `连通正常：模型 ${testResult.model} 回复「${testResult.reply}」` : `连接失败：${testResult.detail}`" />
    </div>
    <div v-if="user.isAdmin" class="panel">
      <div class="panel-title">用户管理<el-button size="small" type="primary" icon="Plus" @click="dlg.show = true">新增用户</el-button></div>
      <el-table :data="users" size="small">
        <el-table-column prop="username" label="用户名" />
        <el-table-column label="角色" width="120"><template #default="{ row }">{{ row.role === 'admin' ? '管理员' : '普通用户' }}</template></el-table-column>
        <el-table-column label="创建时间" width="200"><template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN', { hour12: false }) }}</template></el-table-column>
        <el-table-column label="操作" width="100" align="center">
          <template #default="{ row }">
            <el-popconfirm v-if="row.id !== user.user.id" title="确定删除该用户吗？" @confirm="removeUser(row)">
              <template #reference><el-button link type="danger">删除</el-button></template>
            </el-popconfirm>
            <span v-else class="muted">当前账号</span>
          </template>
        </el-table-column>
      </el-table>
    </div>
    <el-dialog v-model="dlg.show" title="新增用户" width="420px">
      <el-form label-width="64px">
        <el-form-item label="用户名"><el-input v-model="dlg.username" placeholder="3–32 位字母、数字、下划线" /></el-form-item>
        <el-form-item label="密码"><el-input v-model="dlg.password" type="password" show-password placeholder="至少 8 位" /></el-form-item>
        <el-form-item label="角色">
          <el-radio-group v-model="dlg.role"><el-radio value="user">普通用户</el-radio><el-radio value="admin">管理员</el-radio></el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="dlg.show = false">取消</el-button><el-button type="primary" @click="addUser">创建</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { useUser } from '../store'

const user = useUser()
const info = ref({})
const users = ref([])
const testing = ref(false)
const testResult = ref(null)
const dlg = reactive({ show: false, username: '', password: '', role: 'user' })

async function load() {
  info.value = await api.systemInfo()
  if (user.isAdmin) users.value = await api.users()
}
async function test() {
  testing.value = true
  try {
    testResult.value = await api.llmTest()
    info.value = await api.systemInfo()
  } finally {
    testing.value = false
  }
}
async function addUser() {
  await api.createUser({ username: dlg.username, password: dlg.password, role: dlg.role })
  ElMessage.success('已创建')
  Object.assign(dlg, { show: false, username: '', password: '', role: 'user' })
  load()
}
async function removeUser(row) {
  await api.deleteUser(row.id)
  ElMessage.success('已删除')
  load()
}
onMounted(load)
</script>
