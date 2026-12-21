<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import {
  api,
  type AdminUserRow,
  type Paged,
  type PolicyReviewData,
  type PolicyReviewRow,
  type SavedProfile,
  type StudentProfileAdminRow,
} from '../api/client'
import { useAuthStore } from '../stores/auth'
import { emptyProfileForm, formToProfile, profileToForm } from '../utils/profile'
import ProfileFields from '../components/ProfileFields.vue'

const auth = useAuthStore()
type Tab = 'users' | 'reviews' | 'profiles'
const tab = ref<Tab>('users')
const err = ref('')
const msg = ref('')

// ---------- 用户管理 ----------
const users = ref<AdminUserRow[]>([])
const userQuery = ref('')
const newUser = reactive({ username: '', display_name: '', role: 'student', password: '' })
const editing = ref<AdminUserRow | null>(null)
const editName = ref('')
const editRole = ref<'student' | 'admin'>('student')
const editPassword = ref('')

async function loadUsers() {
  err.value = ''
  try {
    const data = await api.get<Paged<AdminUserRow>>(`/admin/users?page=1&page_size=100&q=${encodeURIComponent(userQuery.value)}`)
    users.value = data.items
  } catch (e) { err.value = e instanceof Error ? e.message : '读取用户失败' }
}
async function createUser() {
  err.value = ''; msg.value = ''
  try {
    await api.post('/admin/users', { ...newUser })
    newUser.username = ''; newUser.display_name = ''; newUser.password = ''; newUser.role = 'student'
    msg.value = '用户已创建'
    await loadUsers()
  } catch (e) { err.value = e instanceof Error ? e.message : '创建用户失败' }
}
function beginEdit(u: AdminUserRow) {
  editing.value = u; editName.value = u.display_name; editRole.value = u.role; editPassword.value = ''
}
async function saveUser() {
  if (!editing.value) return
  err.value = ''; msg.value = ''
  try {
    const body: Record<string, string> = { display_name: editName.value, role: editRole.value }
    if (editPassword.value) body.new_password = editPassword.value
    await api.patch(`/admin/users/${editing.value.id}`, body)
    editing.value = null
    msg.value = '用户资料已更新'
    await loadUsers()
  } catch (e) { err.value = e instanceof Error ? e.message : '更新用户失败' }
}

// ---------- 政策内容核对 ----------
const reviews = ref<PolicyReviewRow[]>([])
const reviewEditId = ref('')
const reviewStatus = ref<'pending' | 'needs_changes' | 'reviewed'>('pending')
const reviewNote = ref('')
const reviewLabels: Record<string, string> = { pending: '待核对', needs_changes: '需修订', reviewed: '已核对' }

async function loadReviews() {
  try { reviews.value = (await api.get<PolicyReviewData>('/admin/policies/review')).items }
  catch (e) { err.value = e instanceof Error ? e.message : '读取政策核对失败' }
}
function beginReview(r: PolicyReviewRow) {
  reviewEditId.value = r.document_id; reviewStatus.value = r.content_review_status; reviewNote.value = r.content_review_note ?? ''
}
async function saveReview() {
  if (!reviewEditId.value) return
  err.value = ''; msg.value = ''
  try {
    await api.patch(`/admin/policies/review/${reviewEditId.value}`, { status: reviewStatus.value, note: reviewNote.value })
    reviewEditId.value = ''
    msg.value = '政策内容核对状态已保存'
    await loadReviews()
  } catch (e) { err.value = e instanceof Error ? e.message : '保存核对状态失败' }
}
function effectiveText(s: string) {
  // R28：按用户要求不再在政策文件里显示“效力未核实”；未标注时整段状态省略。
  if (s === 'unknown') return ''
  return ({ active: '原文标注：现行', superseded: '原文标注：已被替代', expired: '原文标注：已失效' } as Record<string, string>)[s] ?? s
}

// ---------- 学生画像管理 ----------
const profiles = ref<StudentProfileAdminRow[]>([])
const profileForms = reactive<Record<string, Record<string, string>>>({})
const savingProfile = ref('')
async function loadProfiles() {
  try {
    profiles.value = (await api.get<{ items: StudentProfileAdminRow[] }>('/admin/student-profiles')).items
    for (const p of profiles.value) profileForms[p.user.id] = profileToForm(p.profile)
  } catch (e) { err.value = e instanceof Error ? e.message : '读取学生画像失败' }
}
async function saveStudentProfile(userId: string) {
  savingProfile.value = userId; err.value = ''; msg.value = ''
  try {
    const data = await api.put<StudentProfileAdminRow>(`/admin/student-profiles/${userId}`, formToProfile(profileForms[userId] ?? emptyProfileForm()))
    msg.value = `${data.user.display_name} 的画像已保存（由管理员更新）`
    await loadProfiles()
  } catch (e) { err.value = e instanceof Error ? e.message : '保存学生画像失败' }
  finally { savingProfile.value = '' }
}
async function loadAll() {
  await Promise.all([loadUsers(), loadReviews(), loadProfiles()])
}
onMounted(loadAll)
function switchTab(next: Tab) { tab.value = next; err.value = ''; msg.value = '' }
</script>

<template>
  <div class="page admin-manage">
    <div class="page-head">
      <div><h2>用户与内容管理</h2><p class="muted small">管理员专用：管理账号、核对政策内容、维护学生画像。</p></div>
    </div>
    <div class="tabs">
      <button :class="{ on: tab === 'users' }" @click="switchTab('users')">用户管理</button>
      <button :class="{ on: tab === 'reviews' }" @click="switchTab('reviews')">政策内容核对</button>
      <button :class="{ on: tab === 'profiles' }" @click="switchTab('profiles')">学生画像管理</button>
    </div>
    <p v-if="msg" class="ok-line">{{ msg }}</p>
    <p v-if="err" class="err-line">{{ err }}</p>

    <template v-if="tab === 'users'">
      <section class="card">
        <h3>用户账号</h3>
        <div class="search-row"><input v-model="userQuery" placeholder="按账号或姓名搜索" @keyup.enter="loadUsers" /><button class="btn btn-sm" @click="loadUsers">搜索</button></div>
        <table>
          <thead><tr><th>账号</th><th>姓名</th><th>角色</th><th>会话</th><th>匹配</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td>{{ u.username }}</td><td>{{ u.display_name }}</td><td>{{ u.role === 'admin' ? '管理员' : '学生' }}</td>
              <td>{{ u.conversation_count }}</td><td>{{ u.match_count }}</td>
              <td><button class="link" @click="beginEdit(u)">编辑</button></td>
            </tr>
          </tbody>
        </table>
        <p class="muted tiny">出于数据留存与审计要求，不提供直接删除用户；不在这里展示密码哈希。</p>
      </section>
      <section v-if="editing" class="card edit-card">
        <h3>编辑用户：{{ editing.username }}</h3>
        <div class="form-grid">
          <label>显示名称<input v-model="editName" class="text-input" /></label>
          <label>角色<select v-model="editRole" :disabled="editing.id === auth.user?.id"><option value="student">学生</option><option value="admin">管理员</option></select></label>
          <label>重置密码（可不填）<input v-model="editPassword" type="password" class="text-input" placeholder="至少 6 位" /></label>
        </div>
        <div class="actions"><button class="btn btn-sm" @click="saveUser">保存用户</button><button class="btn btn-sm btn-ghost" @click="editing = null">取消</button></div>
      </section>
      <section class="card">
        <h3>新建用户</h3>
        <div class="form-grid four">
          <label>用户名<input v-model="newUser.username" class="text-input" placeholder="4–64 位字母/数字等" /></label>
          <label>显示名称<input v-model="newUser.display_name" class="text-input" /></label>
          <label>角色<select v-model="newUser.role"><option value="student">学生</option><option value="admin">管理员</option></select></label>
          <label>初始密码<input v-model="newUser.password" type="password" class="text-input" placeholder="至少 6 位" /></label>
        </div>
        <button class="btn btn-sm" :disabled="!newUser.username || !newUser.display_name || newUser.password.length < 6" @click="createUser">创建用户</button>
      </section>
    </template>

    <template v-else-if="tab === 'reviews'">
      <section class="card">
        <h3>政策内容核对</h3>
        <p class="muted small">这是对“演示语料内容是否已人工核对”的记录，不等于官方生效认定。当前 18 份均为 AI 撰写演示资料；未核对的内容请保持“待核对”。</p>
        <div class="review-list">
          <div v-for="r in reviews" :key="r.document_id" class="review-row">
            <div class="review-head">
              <strong>{{ r.title }}</strong>
              <span class="tag plain">{{ reviewLabels[r.content_review_status] }}</span>
              <span v-if="effectiveText(r.effective_status)" class="muted tiny">{{ effectiveText(r.effective_status) }}</span>
              <button class="link" @click="beginReview(r)">{{ r.content_review_status === 'pending' ? '核对' : '修改' }}</button>
            </div>
            <p v-if="r.content_review_note" class="muted small">核对说明：{{ r.content_review_note }}<span v-if="r.content_reviewed_at">（{{ new Date(r.content_reviewed_at).toLocaleString() }}）</span></p>
          </div>
        </div>
      </section>
      <section v-if="reviewEditId" class="card edit-card">
        <h3>{{ reviews.find((x) => x.document_id === reviewEditId)?.title }}</h3>
        <div class="form-grid">
          <label>核对状态<select v-model="reviewStatus"><option value="pending">待核对</option><option value="needs_changes">需修订</option><option value="reviewed">已核对（演示）</option></select></label>
          <label class="wide">核对说明<textarea v-model="reviewNote" rows="3" placeholder="已核对标记为已完成时必填；说明只记录演示语料内容核对，不代表官方效力。"></textarea></label>
        </div>
        <div class="actions"><button class="btn btn-sm" @click="saveReview">保存核对状态</button><button class="btn btn-sm btn-ghost" @click="reviewEditId = ''">取消</button></div>
      </section>
    </template>

    <template v-else>
      <section v-for="p in profiles" :key="p.user.id" class="card">
        <div class="profile-head">
          <h3>{{ p.user.display_name }} <small class="muted">（{{ p.user.username }}）</small></h3>
          <span class="muted tiny">{{ p.has_saved_profile ? `上次保存：${p.updated_at ? new Date(p.updated_at).toLocaleString() : '—'}` : '尚未保存画像' }}</span>
        </div>
        <details :open="!!p.has_saved_profile">
          <summary>查看 / 编辑学生画像</summary>
          <ProfileFields v-model="profileForms[p.user.id]" />
          <div class="actions"><button class="btn btn-sm" :disabled="savingProfile === p.user.id" @click="saveStudentProfile(p.user.id)">{{ savingProfile === p.user.id ? '保存中…' : '保存画像' }}</button></div>
        </details>
      </section>
      <p v-if="!profiles.length" class="muted">还没有学生账号。</p>
    </template>
  </div>
</template>

<style scoped>
.admin-manage { max-width: 1180px; }
.tabs { display: flex; gap: 8px; margin: 12px 0 16px; flex-wrap: wrap; }
.tabs button { border: 1px solid var(--c-border); background: var(--c-surface); color: var(--c-text-2); border-radius: 999px; padding: 7px 14px; cursor: pointer; }
.tabs button.on { background: var(--c-primary); color: #fff; border-color: var(--c-primary); }
.card { margin-bottom: 14px; }
.search-row { display: flex; gap: 8px; margin: 10px 0; }
.search-row input, .text-input, select, textarea { border: 1px solid var(--c-border); border-radius: 8px; padding: 8px 10px; background: var(--c-surface); color: var(--c-text); font: inherit; min-width: 0; }
.search-row input { flex: 1; max-width: 360px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--c-border); }
.form-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 10px 0; }
.form-grid.four { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.form-grid label { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--c-text-2); }
.form-grid .wide { grid-column: 1 / -1; }
.edit-card { border-color: var(--c-primary); }
.review-list { max-height: 460px; overflow: auto; }
.review-row { padding: 9px 0; border-bottom: 1px solid var(--c-border); }
.review-head { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; font-size: 15px; }
.review-head strong { min-width: 240px; font-size: 16.5px; }
.profile-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
details summary { cursor: pointer; color: var(--c-primary); margin: 8px 0 12px; font-size: 14.5px; }
.actions { display: flex; gap: 8px; margin-top: 10px; }
@media (max-width: 820px) { .form-grid, .form-grid.four { grid-template-columns: 1fr 1fr; } }
@media (max-width: 560px) { .form-grid, .form-grid.four { grid-template-columns: 1fr; } table { display: block; overflow-x: auto; white-space: nowrap; } }
</style>
