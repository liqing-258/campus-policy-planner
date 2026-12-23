<script setup lang="ts">
/**
 * 计划与任务（R37）。
 *
 * 单栏任务工作区：右上“新建日程”直接创建个人任务/计划；任务按后台用当前北京时间
 * 派生的 view_status 自动进入待办 / 进行中 / 已逾期 / 已完成。日历个人日程也在这里可见。
 * 旧“左侧计划列表 + 选中计划详情”的入口已按需求删除；政策计划仍保留在后端。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ApiError, api, type CalendarEventRow, type Paged, type TaskRow } from '../api/client'

type BoardStatus = 'todo' | 'doing' | 'overdue' | 'done'
type Group = { key: BoardStatus; label: string; items: TaskRow[] }
const ORDER: BoardStatus[] = ['doing', 'todo', 'overdue', 'done']
const LABEL: Record<BoardStatus, string> = { doing: '进行中', todo: '待办', overdue: '已逾期', done: '已完成' }
const PRIORITY_OPTIONS = [
  { value: 'P0', label: 'P0 · 紧急' },
  { value: 'P1', label: 'P1 · 重要' },
  { value: 'P2', label: 'P2 · 普通' },
  { value: 'P3', label: 'P3 · 较低' },
]

const tasks = ref<TaskRow[]>([])
const events = ref<CalendarEventRow[]>([])
const loading = ref(false)
const error = ref('')
const notice = ref('')
const acting = ref('')
let noticeTimer: number | undefined
let refreshTimer: number | undefined

const createOpen = ref(false)
const creating = ref(false)
const form = ref({ title: '', start_local: '', due_local: '', priority: 'P2', description: '' })
const formError = ref('')
const titleInput = ref<HTMLInputElement | null>(null)

const extendTask = ref<TaskRow | null>(null)
const extendValue = ref('')
const extendError = ref('')
const timeTask = ref<TaskRow | null>(null)
const timeStart = ref('')
const timeDue = ref('')
const timeError = ref('')
const deleting = ref<{ kind: 'task' | 'event'; id: string; title: string } | null>(null)
const deleteError = ref('')

const bjFmt = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
})

function toMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : err instanceof Error ? err.message : fallback
}

function bjParts(date: Date): Record<string, string> {
  const out: Record<string, string> = {}
  for (const part of bjFmt.formatToParts(date)) {
    if (part.type !== 'literal') out[part.type] = part.value
  }
  return out
}

/** 展示固定北京时间：页面不依赖浏览器本地时区。 */
function formatBeijing(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = bjParts(d)
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`
}

/** 当前北京时间 → datetime-local 的 YYYY-MM-DDTHH:mm（不依赖浏览器时区）。 */
function toBeijingInput(date: Date): string {
  const p = bjParts(date)
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`
}

/** datetime-local 是北京时间墙上时间；明确按 +08:00 解析后生成 UTC ISO。 */
function parseBeijingInput(value: string): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(value)
  if (!m) return null
  const d = new Date(`${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:00+08:00`)
  return Number.isNaN(d.getTime()) ? null : d.toISOString()
}

function viewStatus(t: TaskRow): BoardStatus | 'cancelled' {
  if (t.view_status) return t.view_status as BoardStatus | 'cancelled'
  if (t.status === 'done') return 'done'
  if (t.status === 'cancelled') return 'cancelled'
  if (t.due_at && Date.parse(t.due_at) <= Date.now()) return 'overdue'
  if (t.status === 'doing' || (t.start_at && Date.parse(t.start_at) <= Date.now())) return 'doing'
  return 'todo'
}

function priorityRank(p: string): number {
  const i = ['P0', 'P1', 'P2', 'P3'].indexOf(p)
  return i < 0 ? 2 : i
}

function byTime(a: string | null, b: string | null): number {
  return (a ? Date.parse(a) : Number.POSITIVE_INFINITY) - (b ? Date.parse(b) : Number.POSITIVE_INFINITY)
}

const visibleTasks = computed(() => tasks.value.filter((t) => viewStatus(t) !== 'cancelled'))
const groups = computed<Group[]>(() => ORDER.map((key) => {
  const items = visibleTasks.value.filter((t) => viewStatus(t) === key)
  items.sort((a, b) => {
    if (key === 'done') {
      const byDone = byTime(b.completed_at, a.completed_at)
      return byDone || priorityRank(a.priority) - priorityRank(b.priority) || a.title.localeCompare(b.title)
    }
    const byDue = byTime(a.due_at, b.due_at)
    const byStart = byTime(a.start_at, b.start_at)
    return (key === 'doing' ? byDue : key === 'overdue' ? byDue : byStart)
      || priorityRank(a.priority) - priorityRank(b.priority) || a.title.localeCompare(b.title)
  })
  return { key, label: LABEL[key], items }
}).filter((g) => g.items.length > 0))

const sortedEvents = computed(() => [...events.value].sort((a, b) =>
  a.date.localeCompare(b.date) || (a.time ?? '').localeCompare(b.time ?? '')))

function showNotice(text: string) {
  notice.value = text
  if (noticeTimer) window.clearTimeout(noticeTimer)
  noticeTimer = window.setTimeout(() => { notice.value = '' }, 3200)
}

async function loadAll(showSpinner = true) {
  if (showSpinner && !tasks.value.length) loading.value = true
  try {
    // 最多翻20页(2000条)，防止遗漏旧任务；每页用后端上限100。
    const all: TaskRow[] = []
    for (let page = 1; page <= 20; page++) {
      const data = await api.get<Paged<TaskRow>>(`/tasks?page=${page}&page_size=100`)
      all.push(...data.items)
      if (!data.has_more) break
    }
    tasks.value = all
    events.value = await api.get<CalendarEventRow[]>('/calendar/events')
    error.value = ''
  } catch (err) {
    error.value = toMessage(err, '任务加载失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  form.value = {
    title: '', start_local: '', due_local: '',
    priority: 'P2', description: '',
  }
  formError.value = ''
  createOpen.value = true
  nextTick(() => titleInput.value?.focus())
}

function closeCreate() {
  if (creating.value) return
  createOpen.value = false
}

async function submitCreate() {
  formError.value = ''
  const title = form.value.title.trim()
  if (!title) { formError.value = '请填写项目名称'; return }
  // R38：起始与截止均可留空；两字段都有值时才比较先后。空时间的新任务落待办。
  const startIso = form.value.start_local ? parseBeijingInput(form.value.start_local) : null
  if (form.value.start_local && !startIso) { formError.value = '项目起始时间格式不正确'; return }
  const dueIso = form.value.due_local ? parseBeijingInput(form.value.due_local) : null
  if (form.value.due_local && !dueIso) { formError.value = '截止时间格式不正确'; return }
  if (startIso && dueIso && Date.parse(dueIso) <= Date.parse(startIso)) {
    formError.value = '截止时间必须晚于项目起始时间'; return
  }
  creating.value = true
  try {
    await api.post<TaskRow>('/tasks', {
      title,
      start_at: startIso,
      due_at: dueIso,
      priority: form.value.priority,
      description: form.value.description.trim() || null,
    })
    createOpen.value = false
    await loadAll(false)
    showNotice('日程已创建')
  } catch (err) {
    formError.value = toMessage(err, '创建失败')
  } finally {
    creating.value = false
  }
}

async function startTask(task: TaskRow) {
  if (acting.value) return
  acting.value = task.id
  try {
    await api.post<TaskRow>(`/tasks/${task.id}/start`, {})
    await loadAll(false)
    showNotice('任务已开始')
  } catch (err) {
    error.value = toMessage(err, '开始失败')
  } finally { acting.value = '' }
}

async function completeTask(task: TaskRow) {
  if (acting.value) return
  acting.value = task.id
  try {
    await api.post<TaskRow>(`/tasks/${task.id}/status`, { status: 'done' })
    await loadAll(false)
    showNotice('已标记完成')
  } catch (err) {
    error.value = toMessage(err, '更新失败')
  } finally { acting.value = '' }
}

async function restoreTask(task: TaskRow) {
  if (acting.value) return
  acting.value = task.id
  try {
    await api.post<TaskRow>(`/tasks/${task.id}/status`, { status: 'todo' })
    await loadAll(false)
    showNotice('已恢复为未完成')
  } catch (err) {
    error.value = toMessage(err, '更新失败')
  } finally { acting.value = '' }
}

function openExtend(task: TaskRow) {
  extendTask.value = task
  extendError.value = ''
  const currentDue = task.due_at ? new Date(task.due_at) : null
  const seed = currentDue && currentDue.getTime() > Date.now()
    ? currentDue
    : new Date(Date.now() + 24 * 60 * 60 * 1000)
  extendValue.value = toBeijingInput(seed)
}

function closeExtend() {
  if (acting.value) return
  extendTask.value = null
  extendError.value = ''
}

async function submitExtend() {
  const task = extendTask.value
  if (!task) return
  extendError.value = ''
  if (!extendValue.value) { extendError.value = '请选择新的截止时间'; return }
  const dueIso = parseBeijingInput(extendValue.value)
  if (!dueIso) { extendError.value = '截止时间格式不正确'; return }
  acting.value = task.id
  try {
    await api.patch<TaskRow>(`/tasks/${task.id}`, { due_at: dueIso })
    extendTask.value = null
    await loadAll(false)
    showNotice('截止时间已更新')
  } catch (err) {
    extendError.value = toMessage(err, '修改截止时间失败')
  } finally { acting.value = '' }
}

/** R38：起止都为空的待办/进行中任务 → 设置时间（起始必填、截止可选）。 */
function openSetTime(task: TaskRow) {
  timeTask.value = task
  timeStart.value = ''
  timeDue.value = ''
  timeError.value = ''
}

function closeSetTime() {
  if (acting.value) return
  timeTask.value = null
  timeError.value = ''
}

async function submitSetTime() {
  const task = timeTask.value
  if (!task) return
  timeError.value = ''
  if (!timeStart.value) { timeError.value = '请选择项目起始时间'; return }
  const startIso = parseBeijingInput(timeStart.value)
  if (!startIso) { timeError.value = '项目起始时间格式不正确'; return }
  const dueIso = timeDue.value ? parseBeijingInput(timeDue.value) : null
  if (timeDue.value && !dueIso) { timeError.value = '截止时间格式不正确'; return }
  if (dueIso && Date.parse(dueIso) <= Date.parse(startIso)) {
    timeError.value = '截止时间必须晚于项目起始时间'; return
  }
  acting.value = task.id
  try {
    await api.patch<TaskRow>(`/tasks/${task.id}`, { start_at: startIso, due_at: dueIso })
    timeTask.value = null
    await loadAll(false)
    showNotice('时间已设置')
  } catch (err) {
    timeError.value = toMessage(err, '设置时间失败')
  } finally { acting.value = '' }
}

function askDelete(kind: 'task' | 'event', item: { id: string; title: string }) {
  deleteError.value = ''
  deleting.value = { kind, id: item.id, title: item.title }
}

function closeDelete() {
  if (acting.value) return
  deleting.value = null
  deleteError.value = ''
}

async function confirmDelete() {
  const target = deleting.value
  if (!target) return
  acting.value = target.id
  deleteError.value = ''
  try {
    if (target.kind === 'task') await api.remove(`/tasks/${target.id}`)
    else await api.remove(`/calendar/events/${target.id}`)
    deleting.value = null
    await loadAll(false)
    showNotice('已删除')
  } catch (err) {
    deleteError.value = toMessage(err, '删除失败')
  } finally { acting.value = '' }
}

onMounted(async () => {
  await loadAll()
  // 到点自动换区/24h提醒由后端派生；页面定时重新取数，不依赖用户刷新。
  refreshTimer = window.setInterval(() => { void loadAll(false) }, 30000)
})
onBeforeUnmount(() => {
  if (refreshTimer) window.clearInterval(refreshTimer)
  if (noticeTimer) window.clearTimeout(noticeTimer)
})
</script>

<template>
  <div class="page plans-page">
    <header class="page-head">
      <div>
        <h2>计划与任务</h2>
      </div>
      <button class="btn new-schedule-btn" @click="openCreate">新建日程</button>
    </header>

    <p v-if="error" class="err-line" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice" role="status">{{ notice }}</p>

    <section class="card task-board" aria-label="我的任务">
      <div class="board-head">
        <h3>我的任务</h3>
        <span class="muted small">共 {{ visibleTasks.length }} 项</span>
      </div>

      <p v-if="loading" class="muted small">任务加载中…</p>
      <template v-else>
        <p v-if="!visibleTasks.length" class="empty">
          还没有任务。点击右上角「新建日程」创建第一条任务或计划。
        </p>
        <section v-for="group in groups" :key="group.key" class="task-group">
          <h4 :class="['group-head', group.key]">{{ group.label }}（{{ group.items.length }}）</h4>
          <ul class="tasks">
            <li v-for="t in group.items" :key="t.id" :class="['task-row', { done: group.key === 'done' }]">
              <div class="task-info">
                <div class="task-head">
                  <span class="tag plain priority-tag">{{ t.priority }}</span>
                  <span class="task-title">{{ t.title }}</span>
                  <span v-if="group.key === 'overdue'" class="overdue-tag">已逾期</span>
                  <span v-if="t.due_soon" class="due-soon">还差{{ t.hours_to_due }}小时截止</span>
                </div>
                <p v-if="t.description" class="task-desc">{{ t.description }}</p>
                <div class="task-times">
                  <span class="time-item"><span class="time-label">开始时间</span><span class="mono">{{ formatBeijing(t.start_at) || '未设置' }}</span></span>
                  <span class="time-item"><span class="time-label">截止时间</span><span class="mono">{{ formatBeijing(t.due_at) || '未设置' }}</span></span>
                </div>
              </div>
              <div class="task-actions">
                <template v-if="group.key === 'todo'">
                  <button v-if="t.can_set_time" class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="openSetTime(t)">设置时间</button>
                  <button class="btn btn-sm" :disabled="acting === t.id" @click="startTask(t)">开始</button>
                  <button class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="completeTask(t)">完成</button>
                </template>
                <template v-else-if="group.key === 'doing'">
                  <button v-if="t.can_set_time" class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="openSetTime(t)">设置时间</button>
                  <button class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="completeTask(t)">完成</button>
                  <button v-if="t.can_extend" class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="openExtend(t)">延期</button>
                </template>
                <template v-else-if="group.key === 'overdue'">
                  <button class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="completeTask(t)">完成</button>
                  <button class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="openExtend(t)">延期</button>
                </template>
                <template v-else>
                  <button class="btn btn-ghost btn-sm" :disabled="acting === t.id" @click="restoreTask(t)">撤销完成</button>
                </template>
                <button class="btn btn-ghost btn-sm danger-btn" :disabled="acting === t.id" @click="askDelete('task', t)">删除</button>
              </div>
            </li>
          </ul>
        </section>

        <section v-if="sortedEvents.length" class="calendar-events">
          <h4 class="group-head">来自校园日历的日程（{{ sortedEvents.length }}）</h4>
          <ul class="event-list">
            <li v-for="e in sortedEvents" :key="e.id" class="event-row">
              <span class="mono event-date">{{ e.date }}<template v-if="e.time"> {{ e.time }}</template></span>
              <span class="event-title">{{ e.title }}</span>
              <span v-if="e.note" class="muted small event-note">{{ e.note }}</span>
              <button class="btn btn-ghost btn-sm danger-btn" @click="askDelete('event', e)">删除</button>
            </li>
          </ul>
        </section>
      </template>
    </section>

    <!-- 新建日程 -->
    <div v-if="createOpen" class="modal-mask" @click.self="closeCreate">
      <section class="modal-card" role="dialog" aria-modal="true" aria-labelledby="create-schedule-title" @keydown.esc="closeCreate">
        <header class="modal-head">
          <h3 id="create-schedule-title">新建日程</h3>
          <button class="modal-x" type="button" aria-label="关闭" :disabled="creating" @click="closeCreate">×</button>
        </header>
        <form class="modal-form" @submit.prevent="submitCreate">
          <label class="form-field">
            <span>项目名称 <em>*</em></span>
            <input ref="titleInput" v-model="form.title" class="input" maxlength="100" placeholder="例如：申请国家励志奖学金" />
          </label>
          <div class="field-grid">
            <label class="form-field">
              <span>项目起始时间（可不填）</span>
              <input v-model="form.start_local" class="input" type="datetime-local" />
            </label>
            <label class="form-field">
              <span>截止时间（可不填）</span>
              <input v-model="form.due_local" class="input" type="datetime-local" />
            </label>
          </div>
          <label class="form-field">
            <span>重要级</span>
            <select v-model="form.priority" class="input">
              <option v-for="opt in PRIORITY_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </label>
          <label class="form-field">
            <span>项目描述</span>
            <textarea v-model="form.description" class="input" rows="3" maxlength="2000" placeholder="补充说明这个项目的目标或注意事项（可选）" />
          </label>
          <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
          <div class="modal-actions">
            <button class="btn btn-ghost" type="button" :disabled="creating" @click="closeCreate">取消</button>
            <button class="btn" type="submit" :disabled="creating">{{ creating ? '创建中…' : '创建' }}</button>
          </div>
        </form>
      </section>
    </div>

    <!-- 延期：只改截止时间 -->
    <div v-if="extendTask" class="modal-mask" @click.self="closeExtend">
      <section class="modal-card small-modal" role="dialog" aria-modal="true" aria-labelledby="extend-title" @keydown.esc="closeExtend">
        <header class="modal-head">
          <h3 id="extend-title">修改截止时间</h3>
          <button class="modal-x" type="button" aria-label="关闭" :disabled="!!acting" @click="closeExtend">×</button>
        </header>
        <form class="modal-form" @submit.prevent="submitExtend">
          <p class="modal-item-title">{{ extendTask.title }}</p>
          <label class="form-field">
            <span>新的截止时间</span>
            <input v-model="extendValue" class="input" type="datetime-local" />
          </label>
          <p v-if="extendError" class="form-error" role="alert">{{ extendError }}</p>
          <div class="modal-actions">
            <button class="btn btn-ghost" type="button" :disabled="!!acting" @click="closeExtend">取消</button>
            <button class="btn" type="submit" :disabled="!!acting">{{ acting ? '保存中…' : '保存' }}</button>
          </div>
        </form>
      </section>
    </div>

    <!-- R38：给起止时间都未填写的任务补时间 -->
    <div v-if="timeTask" class="modal-mask" @click.self="closeSetTime">
      <section class="modal-card small-modal" role="dialog" aria-modal="true" aria-labelledby="set-time-title" @keydown.esc="closeSetTime">
        <header class="modal-head">
          <h3 id="set-time-title">设置时间</h3>
          <button class="modal-x" type="button" aria-label="关闭" :disabled="!!acting" @click="closeSetTime">×</button>
        </header>
        <form class="modal-form" @submit.prevent="submitSetTime">
          <p class="modal-item-title">{{ timeTask.title }}</p>
          <label class="form-field">
            <span>项目起始时间 <em>*</em></span>
            <input v-model="timeStart" class="input" type="datetime-local" />
          </label>
          <label class="form-field">
            <span>截止时间（可不填）</span>
            <input v-model="timeDue" class="input" type="datetime-local" />
          </label>
          <p v-if="timeError" class="form-error" role="alert">{{ timeError }}</p>
          <div class="modal-actions">
            <button class="btn btn-ghost" type="button" :disabled="!!acting" @click="closeSetTime">取消</button>
            <button class="btn" type="submit" :disabled="!!acting">{{ acting ? '保存中…' : '保存' }}</button>
          </div>
        </form>
      </section>
    </div>

    <!-- 删除确认 -->
    <div v-if="deleting" class="modal-mask" @click.self="closeDelete">
      <section class="modal-card small-modal" role="dialog" aria-modal="true" aria-labelledby="delete-title" @keydown.esc="closeDelete">
        <header class="modal-head">
          <h3 id="delete-title">删除{{ deleting.kind === 'task' ? '任务' : '日程' }}</h3>
          <button class="modal-x" type="button" aria-label="关闭" :disabled="!!acting" @click="closeDelete">×</button>
        </header>
        <p class="modal-item-title">{{ deleting.title }}</p>
        <p class="muted small">删除后无法恢复，该{{ deleting.kind === 'task' ? '任务' : '日程' }}将从计划与任务和校园日历中同步移除。</p>
        <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
        <div class="modal-actions">
          <button class="btn btn-ghost" type="button" :disabled="!!acting" @click="closeDelete">取消</button>
          <button class="btn btn-danger" type="button" :disabled="!!acting" @click="confirmDelete">{{ acting ? '删除中…' : '确认删除' }}</button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-4);
  flex-wrap: wrap;
}
.page-head h2 { margin: 0; }
.new-schedule-btn { min-width: 132px; min-height: 46px; padding: 0 22px; font-size: 15.5px; }
.small { font-size: 12px; }

.task-board { min-width: 0; }
.board-head {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  margin-bottom: var(--space-2);
}
.board-head h3 { margin: 0; }
.empty { margin: var(--space-3) 0 0; color: var(--c-text-2); }

.task-group { margin-top: var(--space-4); }
.group-head {
  margin: 0 0 var(--space-2);
  font-size: 16px;
  font-weight: 600;
  color: var(--c-text-2);
}
.group-head.doing { color: var(--c-primary); }
.group-head.overdue { color: var(--c-not-met); }
.group-head.done { color: var(--c-met); }

.tasks { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--space-2); }
.task-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--c-border);
  border-radius: var(--radius-control);
  background: var(--c-surface);
}
.task-row.done { opacity: .68; }
.task-info { min-width: 0; flex: 1; }
.task-head { display: flex; align-items: center; gap: var(--space-2); flex-wrap: wrap; }
.task-title { font-size: 16px; font-weight: 500; min-width: 0; overflow-wrap: anywhere; }
.task-row.done .task-title { text-decoration: line-through; }
.task-desc { margin: var(--space-1) 0 0; font-size: 13px; color: var(--c-text-2); white-space: pre-wrap; overflow-wrap: anywhere; }
.task-times { display: flex; flex-wrap: wrap; gap: 6px var(--space-4); margin-top: var(--space-2); font-size: 12.5px; color: var(--c-text-2); }
.time-item { display: inline-flex; align-items: baseline; gap: 6px; }
.time-label { color: var(--c-dim); }
.due-soon { color: var(--c-unknown); font-size: 12.5px; font-weight: 600; white-space: nowrap; }
.overdue-tag { color: var(--c-not-met); font-size: 12px; font-weight: 600; }
.task-actions { flex: none; display: flex; gap: 8px; align-items: center; justify-content: flex-end; flex-wrap: nowrap; }
/* R38：计划与任务页的右侧操作按钮整体放大；其他页面全局 .btn/.btn-sm 不变。 */
.task-actions .btn, .event-row > .btn { min-width: 86px; min-height: 44px; padding: 0 16px; font-size: 15px; font-weight: 500; white-space: nowrap; }
.danger-btn { color: var(--c-not-met); }
.btn:disabled { opacity: .5; }

.calendar-events { margin-top: var(--space-4); padding-top: var(--space-3); border-top: 1px dashed var(--c-border); }
.event-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: var(--space-2); }
.event-row { display: flex; align-items: center; flex-wrap: wrap; gap: var(--space-2); padding: var(--space-2) var(--space-3); border: 1px solid var(--c-border); border-radius: var(--radius-control); }
.event-date { font-size: 12px; color: var(--c-text-2); flex: none; }
.event-title { font-size: 15px; font-weight: 500; flex: 1; min-width: 120px; overflow-wrap: anywhere; }
.event-note { max-width: 420px; overflow-wrap: anywhere; }

.tag { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px; border: 1px solid var(--c-border); white-space: nowrap; }
.tag.plain { color: var(--c-text-2); background: var(--c-bg); }
.err-line { color: var(--c-not-met); font-size: 13px; margin: 0; }
.notice { margin: 0; color: var(--c-met); font-size: 13px; }

.modal-mask {
  position: fixed; inset: 0; z-index: 80;
  display: flex; align-items: center; justify-content: center;
  padding: 20px; background: rgba(15, 40, 36, .32);
}
.modal-card {
  width: min(620px, 100%); max-height: calc(100vh - 40px); overflow: auto;
  background: var(--c-surface); border: 1px solid var(--c-border); border-radius: 18px;
  box-shadow: var(--shadow-pop); padding: 22px 24px;
}
.small-modal { width: min(480px, 100%); }
.modal-head { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); margin-bottom: var(--space-3); }
.modal-head h3 { margin: 0; }
.modal-x { border: 0; background: transparent; color: var(--c-dim); font-size: 24px; line-height: 1; cursor: pointer; padding: 2px 6px; border-radius: 8px; }
.modal-x:hover { background: var(--c-surface-2); color: var(--c-text); }
.modal-form { display: flex; flex-direction: column; gap: var(--space-3); }
.field-grid { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3); }
.form-field { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--c-text-2); min-width: 0; }
.form-field em { color: var(--c-not-met); font-style: normal; }
.form-field .input { width: 100%; box-sizing: border-box; min-height: 40px; padding: 8px 10px; border: 1px solid var(--c-border); border-radius: var(--radius-control); background: var(--c-surface-2); font: inherit; font-size: 14px; color: var(--c-text); }
.form-field textarea.input { resize: vertical; line-height: 1.55; }
.form-error { margin: 0; color: var(--c-not-met); font-size: 13px; }
.modal-actions { display: flex; justify-content: flex-end; gap: var(--space-2); margin-top: var(--space-1); }
.modal-item-title { margin: 0; font-size: 15px; font-weight: 500; overflow-wrap: anywhere; }
.small-modal > p { margin: 0 0 var(--space-3); }

@media (max-width: 760px) {
  .task-row { flex-direction: column; }
  .task-actions { justify-content: flex-start; flex-wrap: wrap; }
  .field-grid { grid-template-columns: 1fr; }
  .new-schedule-btn { min-height: 46px; }
}
</style>
