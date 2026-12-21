<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, type SavedProfile, type User } from '../api/client'
import { useAuthStore } from '../stores/auth'
import { emptyProfileForm, formToProfile, profileToForm } from '../utils/profile'
import ProfileFields from '../components/ProfileFields.vue'

const auth = useAuthStore()
const displayName = ref(auth.displayName)
const nameMsg = ref('')
const nameErr = ref('')
const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const pwdMsg = ref('')
const pwdErr = ref('')
const profileForm = ref<Record<string, string>>(emptyProfileForm())
const profileSavedAt = ref<string | null>(null)
const profileMsg = ref('')
const profileErr = ref('')
const savingProfile = ref(false)

async function loadProfile() {
  try {
    const data = await api.get<SavedProfile>('/student-profile')
    profileForm.value = profileToForm(data.profile)
    profileSavedAt.value = data.updated_at
  } catch (err) {
    profileErr.value = err instanceof Error ? err.message : '读取画像失败'
  }
}
onMounted(() => {
  // 管理员账号不承担学生画像功能；不要发无意义的画像请求。
  if (!auth.isAdmin) void loadProfile()
})

async function saveName() {
  nameMsg.value = ''
  nameErr.value = ''
  try {
    await api.patch<User>('/auth/me', { display_name: displayName.value })
    await auth.restore()
    nameMsg.value = '显示名称已保存'
  } catch (err) {
    nameErr.value = err instanceof Error ? err.message : '保存失败'
  }
}

async function changePassword() {
  pwdMsg.value = ''
  pwdErr.value = ''
  if (newPassword.value !== confirmPassword.value) {
    pwdErr.value = '两次输入的新密码不一致'
    return
  }
  try {
    await api.post('/auth/change-password', {
      current_password: currentPassword.value,
      new_password: newPassword.value,
    })
    currentPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    pwdMsg.value = '密码已更新。当前浏览器仍保持登录。'
  } catch (err) {
    pwdErr.value = err instanceof Error ? err.message : '修改密码失败'
  }
}

async function saveProfile() {
  profileMsg.value = ''
  profileErr.value = ''
  const payload = formToProfile(profileForm.value)
  if (!Object.keys(payload).length) {
    profileErr.value = '尚未填写任何信息，无法保存'
    return
  }
  savingProfile.value = true
  try {
    const data = await api.put<SavedProfile>('/student-profile', payload)
    profileSavedAt.value = data.updated_at
    profileMsg.value = '保存成功'
  } catch (err) {
    profileErr.value = err instanceof Error ? err.message : '保存画像失败'
  } finally {
    savingProfile.value = false
  }
}
</script>

<template>
  <div class="page account-page">
    <div class="page-head">
      <div>
        <h2>个人资料与设置</h2>
        <p class="muted small">
          {{ auth.isAdmin ? '管理显示名称与登录密码。' : '管理显示名称、登录密码和可复用的学生画像。' }}
        </p>
      </div>
    </div>

    <section class="card">
      <h3>账号信息</h3>
      <p class="muted small">账号 {{ auth.user?.username }} · {{ auth.isAdmin ? '管理员' : '学生' }}。账号名和角色由管理员维护。</p>
      <div class="row-form">
        <label for="account-name">显示名称</label>
        <input id="account-name" v-model="displayName" maxlength="64" class="text-input" />
        <button class="btn btn-sm" @click="saveName">保存名称</button>
      </div>
      <p v-if="nameMsg" class="ok-line">{{ nameMsg }}</p>
      <p v-if="nameErr" class="err-line">{{ nameErr }}</p>
    </section>

    <section class="card">
      <h3>修改密码</h3>
      <div class="row-form"><label for="pwd-old">当前密码</label><input id="pwd-old" v-model="currentPassword" type="password" autocomplete="current-password" class="text-input" /></div>
      <div class="row-form"><label for="pwd-new">新密码</label><input id="pwd-new" v-model="newPassword" type="password" autocomplete="new-password" class="text-input" placeholder="至少 6 位" /></div>
      <div class="row-form"><label for="pwd-confirm">确认新密码</label><input id="pwd-confirm" v-model="confirmPassword" type="password" autocomplete="new-password" class="text-input" /></div>
      <button class="btn btn-sm" :disabled="!currentPassword || !newPassword" @click="changePassword">更新密码</button>
      <p v-if="pwdMsg" class="ok-line">{{ pwdMsg }}</p>
      <p v-if="pwdErr" class="err-line">{{ pwdErr }}</p>
    </section>

    <section v-if="!auth.isAdmin" class="card">
      <h3>我的学生画像</h3>
      <p class="muted small">只用于下次在“资格匹配”里复用；留空的字段会作为缺少信息处理，不会被当成“不符合”。不存在自动提交或资格认定。</p>
      <ProfileFields v-model="profileForm" />
      <div class="actions">
        <button class="btn" :disabled="savingProfile" @click="saveProfile">{{ savingProfile ? '保存中…' : '保存我的画像' }}</button>
        <span v-if="profileSavedAt" class="muted tiny">上次保存：{{ new Date(profileSavedAt).toLocaleString() }}</span>
      </div>
      <p v-if="profileMsg" class="ok-line">{{ profileMsg }}</p>
      <p v-if="profileErr" class="err-line">{{ profileErr }}</p>
    </section>
  </div>
</template>

<style scoped>
.account-page { max-width: 1040px; }
.card { margin-bottom: 16px; }
.row-form { display: grid; grid-template-columns: 120px minmax(0, 1fr) auto; align-items: center; gap: 10px; margin: 10px 0; }
.row-form label { color: var(--c-text-2); font-size: 13px; }
.text-input { border: 1px solid var(--c-border); border-radius: 8px; padding: 8px 10px; background: var(--c-surface); color: var(--c-text); min-width: 0; }
.actions { align-items: center; gap: 12px; margin-top: 14px; }
@media (max-width: 600px) { .row-form { grid-template-columns: 1fr; } }
</style>
