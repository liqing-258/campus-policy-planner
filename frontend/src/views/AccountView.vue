<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  api,
  type SavedProfile,
  type SavedStudentRecord,
  type StudentRecordPayload,
  type User,
} from '../api/client'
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

/* R31：学生资料（学籍基本资料）与上面的“学生画像”是两份独立存储。
 * 这里全部用字符串作表单态（含年份/日期），提交时再把两列转回数值/日期。 */
type StudentRecordForm = {
  full_name: string
  student_no: string
  gender: string
  grade: string
  /** type="number" 的 v-model 在输入后会回传 number，保留两种类型避免运行时出错 */
  enrollment_year: string | number
  college: string
  major: string
  class_name: string
  hometown: string
  political_status: string
  birth_date: string
}

function emptyRecordForm(): StudentRecordForm {
  return {
    full_name: '', student_no: '', gender: '', grade: '', enrollment_year: '',
    college: '', major: '', class_name: '', hometown: '', political_status: '', birth_date: '',
  }
}

function recordToForm(record: StudentRecordPayload): StudentRecordForm {
  return {
    full_name: record.full_name ?? '',
    student_no: record.student_no ?? '',
    gender: record.gender ?? '',
    grade: record.grade ?? '',
    enrollment_year: record.enrollment_year == null ? '' : String(record.enrollment_year),
    college: record.college ?? '',
    major: record.major ?? '',
    class_name: record.class_name ?? '',
    hometown: record.hometown ?? '',
    political_status: record.political_status ?? '',
    birth_date: record.birth_date ?? '',
  }
}

function formToRecord(form: StudentRecordForm): StudentRecordPayload {
  const text = (value: string) => value.trim() || null
  const yearText = String(form.enrollment_year ?? '').trim()
  return {
    full_name: text(form.full_name),
    student_no: text(form.student_no),
    gender: text(form.gender),
    grade: text(form.grade),
    enrollment_year: yearText ? Number(yearText) : null,
    college: text(form.college),
    major: text(form.major),
    class_name: text(form.class_name),
    hometown: text(form.hometown),
    political_status: text(form.political_status),
    birth_date: text(form.birth_date),
  }
}

const recordForm = ref<StudentRecordForm>(emptyRecordForm())
const recordSavedAt = ref<string | null>(null)
const recordMsg = ref('')
const recordErr = ref('')
const savingRecord = ref(false)

async function loadRecord() {
  try {
    const data = await api.get<SavedStudentRecord>('/student-record')
    recordForm.value = recordToForm(data.record)
    recordSavedAt.value = data.updated_at
  } catch (err) {
    recordErr.value = err instanceof Error ? err.message : '读取学生资料失败'
  }
}

async function saveRecord() {
  recordMsg.value = ''
  recordErr.value = ''
  const payload = formToRecord(recordForm.value)
  if (!Object.values(payload).some((value) => value !== null && String(value).trim() !== '')) {
    recordErr.value = '尚未填写任何学生资料，无法保存'
    return
  }
  if (payload.enrollment_year != null && (
    !Number.isInteger(payload.enrollment_year)
    || payload.enrollment_year < 1900 || payload.enrollment_year > 2100
  )) {
    recordErr.value = '入学年份须为 1900–2100 之间的四位年份'
    return
  }
  if (payload.birth_date && payload.birth_date > new Date().toISOString().slice(0, 10)) {
    recordErr.value = '出生日期不能晚于今天'
    return
  }
  savingRecord.value = true
  try {
    const data = await api.put<SavedStudentRecord>('/student-record', payload)
    recordForm.value = recordToForm(data.record)
    recordSavedAt.value = data.updated_at
    recordMsg.value = '学生资料已保存'
  } catch (err) {
    recordErr.value = err instanceof Error ? err.message : '保存学生资料失败'
  } finally {
    savingRecord.value = false
  }
}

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
  if (!auth.isAdmin) {
    void loadRecord()
    void loadProfile()
  }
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
          {{ auth.isAdmin ? '管理显示名称与登录密码。' : '管理显示名称、登录密码、学生资料和可复用的学生画像。' }}
        </p>
      </div>
    </div>

    <!-- R32：账号信息与修改密码并排两列，填满原来右侧空着的宽度；窄屏再落回单列。 -->
    <div class="account-auth-grid">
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
    </div>

    <section v-if="!auth.isAdmin" class="card student-record-card">
      <h3>学生资料 <span class="tag plain">学籍基本资料</span></h3>
      <p class="muted small">
        个人基本资料，由本人填写并独立保存；与账号显示名称、下方“我的学生画像”（用于资格匹配）互不混用。
      </p>
      <div class="record-grid">
        <label class="record-field" for="record-full-name">
          <span>姓名</span>
          <input id="record-full-name" v-model="recordForm.full_name" maxlength="64" placeholder="如：张同学" />
        </label>
        <label class="record-field" for="record-student-no">
          <span>学号</span>
          <input id="record-student-no" v-model="recordForm.student_no" maxlength="32" placeholder="如：20240001" />
        </label>
        <label class="record-field" for="record-gender">
          <span>性别</span>
          <select id="record-gender" v-model="recordForm.gender">
            <option value="">未填写</option>
            <option value="男">男</option>
            <option value="女">女</option>
            <option value="其他">其他</option>
          </select>
        </label>
        <label class="record-field" for="record-grade">
          <span>年级</span>
          <input id="record-grade" v-model="recordForm.grade" maxlength="16" placeholder="如：2024级 / 大二" />
        </label>
        <label class="record-field" for="record-enrollment-year">
          <span>入学年份</span>
          <input id="record-enrollment-year" v-model="recordForm.enrollment_year" type="number" min="1900" max="2100" step="1" placeholder="如：2024" />
        </label>
        <label class="record-field" for="record-college">
          <span>学院</span>
          <input id="record-college" v-model="recordForm.college" maxlength="128" placeholder="如：计算机与信息工程学院" />
        </label>
        <label class="record-field" for="record-major">
          <span>专业</span>
          <input id="record-major" v-model="recordForm.major" maxlength="128" placeholder="如：计算机科学与技术" />
        </label>
        <label class="record-field" for="record-class-name">
          <span>班级</span>
          <input id="record-class-name" v-model="recordForm.class_name" maxlength="64" placeholder="如：2024级计算机1班" />
        </label>
        <label class="record-field" for="record-hometown">
          <span>籍贯</span>
          <input id="record-hometown" v-model="recordForm.hometown" maxlength="128" placeholder="如：江苏省南京市" />
        </label>
        <label class="record-field" for="record-political-status">
          <span>身份（政治面貌）</span>
          <select id="record-political-status" v-model="recordForm.political_status">
            <option value="">未填写</option>
            <option value="群众">群众</option>
            <option value="共青团员">共青团员</option>
            <option value="中共党员">中共党员</option>
          </select>
        </label>
        <label class="record-field" for="record-birth-date">
          <span>出生日期</span>
          <input id="record-birth-date" v-model="recordForm.birth_date" type="date" />
        </label>
      </div>
      <div class="actions">
        <button class="btn" :disabled="savingRecord" @click="saveRecord">{{ savingRecord ? '保存中…' : '保存学生资料' }}</button>
        <span v-if="recordSavedAt" class="muted tiny">上次保存：{{ new Date(recordSavedAt).toLocaleString() }}</span>
      </div>
      <p v-if="recordMsg" class="ok-line">{{ recordMsg }}</p>
      <p v-if="recordErr" class="err-line">{{ recordErr }}</p>
    </section>

    <section v-if="!auth.isAdmin" class="card student-portrait-card">
      <h3>我的学生画像 <span class="tag plain">资格匹配用</span></h3>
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
.account-page { max-width: 1480px; }
.account-auth-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: stretch;
  gap: 16px;
  margin-bottom: 16px;
}
.account-auth-grid > .card { margin-bottom: 0; }
.card { margin-bottom: 16px; }
.row-form { display: grid; grid-template-columns: 120px minmax(0, 1fr) auto; align-items: center; gap: 10px; margin: 10px 0; }
.row-form label { color: var(--c-text-2); font-size: 13px; }
.text-input { border: 1px solid var(--c-border); border-radius: 8px; padding: 8px 10px; background: var(--c-surface); color: var(--c-text); min-width: 0; }
.actions { align-items: center; gap: 12px; margin-top: 14px; }
.record-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.record-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  font-size: 13px;
  color: var(--c-text-2);
}
.record-field input,
.record-field select {
  width: 100%;
  min-width: 0;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  padding: 8px 10px;
  background: var(--c-surface);
  color: var(--c-text);
  font: inherit;
}
.record-field input:focus,
.record-field select:focus {
  outline: none;
  border-color: var(--c-primary-border);
  box-shadow: 0 0 0 3px var(--c-primary-weak);
}
@media (max-width: 820px) { .record-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .record-grid { grid-template-columns: 1fr; } }
@media (max-width: 600px) { .row-form { grid-template-columns: 1fr; } }
@media (max-width: 1100px) {
  .account-auth-grid { grid-template-columns: 1fr; gap: 0; margin-bottom: 0; }
  .account-auth-grid > .card { margin-bottom: 16px; }
}
</style>
