<script setup lang="ts">
/**
 * 规则管理（M5，仅管理员）。
 *
 * 规则是匹配的唯一依据，所以这里有一条硬规矩：**抽取出来的规则默认是
 * needs_review，不参与匹配**。管理员逐条看过原文、确认字段与算子，
 * 点「通过」之后才进入判定。没复核就用，等于拿模型的一次猜测去回答
 * "你符不符合条件"。
 */
import { computed, nextTick, onMounted, ref } from 'vue'
import {
  ApiError,
  api,
  type DocumentRow,
  type ExtractResult,
  type Paged,
  type RuleRow,
} from '../api/client'
import { useAuthStore } from '../stores/auth'
import {
  REVIEW_LABEL,
  RULE_STATE,
  RULE_TYPE_LABEL,
  evidenceLabel,
  formatTime,
  truncate,
} from '../utils/format'

const auth = useAuthStore()

const documents = ref<DocumentRow[]>([])
const documentId = ref('')
const reviewFilter = ref('')
const rules = ref<RuleRow[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref('')
const notice = ref('')

const extracting = ref(false)
const extractResult = ref<ExtractResult | null>(null)
const elapsed = ref(0)

const busyRule = ref('')

/* R25：管理员在复核前可以把抽取错的字段/算子/阈值改对。
 * 原来后端已有 RulePatch，但界面没有入口，只能直接点通过——例如一条
 * `student_type equals 全日制在校本科生（具有本校正式学籍）` 的规则，按现选项
 * 永远无法等于，通过后会错误输出 not_met。修改后必须重新复核，见 saveRule。 */
const RULE_FIELD_OPTIONS = [
  ['student_type', '学生类型'],
  ['grade', '年级'],
  ['gpa', '平均学分绩点'],
  ['rank_percent', '专业排名百分比'],
  ['disciplinary_record', '纪律处分记录'],
  ['poverty_certified', '家庭经济困难认定'],
  ['major', '专业'],
  ['credits_earned', '已修学分'],
  ['enrollment_status', '学籍状态'],
] as const
const RULE_FIELD_LABEL: Record<string, string> = Object.fromEntries(RULE_FIELD_OPTIONS)
const RULE_OPERATOR_OPTIONS = [
  ['equals', '等于'],
  ['not_equals', '不等于'],
  ['in', '属于集合（如 [2, 3]）'],
  ['gte', '大于等于'],
  ['lte', '小于等于'],
  ['exists', '已填写/存在'],
  ['contains_any', '包含任一值'],
  ['manual_review', '转人工复核，不自动判定'],
] as const
const RULE_OPERATOR_LABEL: Record<string, string> = Object.fromEntries(RULE_OPERATOR_OPTIONS)
const RULE_TYPE_OPTIONS = Object.entries(RULE_TYPE_LABEL)
const EXPECTED_SUGGESTIONS: Record<string, string[]> = {
  student_type: ['全日制在校本科生', '全日制在校专科生', '全日制在校硕士研究生', '全日制在校博士研究生', '非全日制研究生', '交换生', '旁听生'],
  disciplinary_record: ['none', 'any'],
  poverty_certified: ['yes', 'no'],
  enrollment_status: ['enrolled', 'suspended', 'graduated'],
}
type RuleEditForm = {
  rule_type: RuleRow['rule_type']
  description: string
  target_group: string
  field_key: string
  operator: string
  expected_value: string
  required_information: string
  effective_period: string
}
const editingRuleId = ref('')
const editForm = ref<RuleEditForm | null>(null)
const editInitial = ref('')
const editError = ref('')
const savingRule = ref(false)
const editExpectedOptions = computed(() =>
  editForm.value ? EXPECTED_SUGGESTIONS[editForm.value.field_key] ?? [] : [],
)

function beginEdit(rule: RuleRow) {
  editingRuleId.value = rule.id
  editError.value = ''
  editForm.value = {
    rule_type: rule.rule_type,
    description: rule.description,
    target_group: rule.target_group ?? '',
    field_key: rule.field_key ?? '',
    operator: rule.operator ?? '',
    expected_value: rule.expected_value ?? '',
    required_information: rule.required_information ?? '',
    effective_period: rule.effective_period ?? '',
  }
  editInitial.value = JSON.stringify(editForm.value)
}

function cancelEdit() {
  editingRuleId.value = ''
  editForm.value = null
  editError.value = ''
}

async function saveRule(rule: RuleRow) {
  const f = editForm.value
  if (!f) return
  editError.value = ''
  if (!f.description.trim()) {
    editError.value = '请填写规则说明。'
    return
  }
  if (f.rule_type === 'eligibility' || f.rule_type === 'restriction') {
    if (!f.operator) {
      editError.value = '资格/限制条件必须选择算子，否则通过时后端会拒绝。'
      return
    }
    if (f.operator !== 'manual_review' && !f.field_key) {
      editError.value = '这个算子需要绑定一个画像字段；不自动判定请选「转人工复核」。'
      return
    }
    if (f.operator !== 'manual_review' && !f.expected_value.trim()) {
      editError.value = '这个算子需要填写预期值（阈值、比较值或枚举值）。'
      return
    }
  }
  if (JSON.stringify(f) === editInitial.value) {
    cancelEdit()
    notice.value = '内容没有变化，未提交修改。'
    return
  }
  savingRule.value = true
  try {
    await api.patch<RuleRow>(`/rules/${rule.id}`, {
      rule_type: f.rule_type,
      description: f.description.trim(),
      target_group: f.target_group.trim() || null,
      field_key: f.field_key || null,
      operator: f.operator || null,
      expected_value: f.expected_value.trim() || null,
      required_information: f.required_information.trim() || null,
      effective_period: f.effective_period.trim() || null,
    })
    notice.value = rule.review_status === 'approved'
      ? '规则修改已保存，原「已通过」已撤销并回到「待复核」。核对新配置后请重新点「通过」。'
      : '规则修改已保存。请核对后决定是否通过；未通过不参与匹配。'
    if (rule.review_status === 'approved' && reviewFilter.value === 'approved') {
      reviewFilter.value = ''  // 否则退回待复核的规则会从当前筛选列表中消失，看起来像被删了
    }
    cancelEdit()
    await loadRules({ keepVisible: true })
    await loadDocuments()
  } catch (err) {
    editError.value = err instanceof ApiError
      ? `${err.code} · ${err.message}`
      : (err instanceof Error ? err.message : '保存规则失败')
  } finally {
    savingRule.value = false
  }
}

async function loadDocuments() {
  try {
    const data = await api.get<Paged<DocumentRow>>('/documents?page=1&page_size=100')
    documents.value = data.items
    if (!documentId.value && data.items.length) {
      // 优先选已索引的：没索引就没有片段，抽取无从下手
      const indexed = data.items.find((d) => d.parse_status === 'indexed')
      documentId.value = (indexed ?? data.items[0]).id
      await loadRules()
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : '文档加载失败'
  }
}

async function loadRules(options: { keepVisible?: boolean } = {}) {
  if (!documentId.value) return
  loading.value = true
  error.value = ''
  // 切换文件/复核状态筛选时清掉旧列表，避免短暂把另一份文件的规则挂在新选择下；
  // 复核/保存单条规则则保留当前列表（同时不卸载 DOM），页面高度不变、滚动不跳顶。
  if (!options.keepVisible) rules.value = []
  try {
    const params = new URLSearchParams({ page: '1', page_size: '100' })
    if (reviewFilter.value) params.set('review_status', reviewFilter.value)
    const data = await api.get<Paged<RuleRow>>(`/documents/${documentId.value}/rules?${params}`)
    rules.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = err instanceof Error ? err.message : '规则加载失败'
  } finally {
    loading.value = false
  }
}

async function extract() {
  if (!documentId.value) return
  extracting.value = true
  error.value = ''
  notice.value = ''
  extractResult.value = null
  elapsed.value = 0
  const timer = window.setInterval(() => (elapsed.value += 200), 200)
  try {
    const result = await api.post<ExtractResult>(
      `/documents/${documentId.value}/rules/extract`,
      { max_rules_per_chunk: 8 },
    )
    extractResult.value = result
    await loadRules()
    // 抽取会改变这份文件的准备度（待提取 → 待审核 / 未发现资格条件），
    // 不重拉文档列表的话，界面上那行状态会停在旧值上。
    await loadDocuments()
  } catch (err) {
    error.value = err instanceof ApiError
      ? `${err.code} · ${err.message}`
      : (err instanceof Error ? err.message : '抽取失败')
    // 失败也要刷新：后端记下了"上次失败"，状态条要能显示出来
    await loadDocuments()
  } finally {
    window.clearInterval(timer)
    extracting.value = false
  }
}

async function review(rule: RuleRow, status: 'approved' | 'rejected') {
  busyRule.value = rule.id
  error.value = ''
  // R30：复核后只更新这一条的状态，不要因为 loading 把整张规则列表从 DOM
  // 摘掉、把页面高度压回顶部。记录滚动位置并在刷新完成后兜底恢复。
  const scrollTop = window.scrollY
  try {
    await api.patch<RuleRow>(`/rules/${rule.id}`, { review_status: status })
    await loadRules({ keepVisible: true })
    // 复核通过第一条资格条件，这份文件就从「待审核」变成「已具备匹配条件」
    await loadDocuments()
    await nextTick()
    if (window.scrollY !== scrollTop) window.scrollTo(0, scrollTop)
  } catch (err) {
    error.value = err instanceof ApiError
      ? `${err.code} · ${err.message}`
      : (err instanceof Error ? err.message : '复核失败')
  } finally {
    busyRule.value = ''
  }
}

const counts = computed(() => {
  const out = { needs_review: 0, approved: 0, rejected: 0 }
  for (const r of rules.value) out[r.review_status] += 1
  return out
})

const currentDoc = computed(() => documents.value.find((d) => d.id === documentId.value))
/** R20：当前文件的准备度（随文档列表一起回来，不额外请求）。 */
const currentSummary = computed(() => currentDoc.value?.rule_summary ?? null)

/* 「标记为不适用于资格匹配」——理由必填，后端也会校验。
   做成行内表单而不是 window.prompt：prompt 在无头验收里不可控，
   而且它不显示上下文（看不清这份文件的规则情况就要下结论）。 */
const applicabilityOpen = ref(false)
const applicabilityNote = ref('')
const applicabilityBusy = ref(false)

async function markApplicability(target: 'applicable' | 'not_applicable') {
  if (!documentId.value) return
  applicabilityBusy.value = true
  error.value = ''
  notice.value = ''
  try {
    const res = await api.patch<{ hint: string | null }>(
      `/documents/${documentId.value}/rule-applicability`,
      { applicability: target, note: applicabilityNote.value.trim() || null },
    )
    notice.value = res.hint
      ?? (target === 'not_applicable'
        ? '已标记为「不适用于资格匹配」'
        : '已标记为适用于资格匹配')
    applicabilityOpen.value = false
    applicabilityNote.value = ''
    // 标记会影响文档列表里的 rule_summary，必须重拉，否则界面还显示旧状态
    await loadDocuments()
    await loadRules()
  } catch (err) {
    error.value = err instanceof ApiError
      ? `${err.code} · ${err.message}`
      : (err instanceof Error ? err.message : '标记失败')
  } finally {
    applicabilityBusy.value = false
  }
}

onMounted(loadDocuments)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h2>规则管理</h2>
        <p class="muted small">从政策原文整理条件、材料和时间节点；只有通过人工复核的规则才参与资格匹配。</p>
      </div>
    </header>

    <section class="card">
      <div class="row">
        <label class="field grow">
          <span>政策文件</span>
          <select v-model="documentId" class="select" @change="loadRules()">
            <option value="" disabled>选择文件</option>
            <option v-for="d in documents" :key="d.id" :value="d.id">
              {{ d.title }}
            </option>
          </select>
        </label>
        <label class="field">
          <span>复核状态</span>
          <select v-model="reviewFilter" class="select" @change="loadRules()">
            <option value="">全部</option>
            <option value="needs_review">待复核</option>
            <option value="approved">已通过</option>
            <option value="rejected">已拒绝</option>
          </select>
        </label>
      </div>

      <p v-if="currentDoc" class="muted tiny">
        解析状态 {{ currentDoc.parse_status }} ·
        {{ currentDoc.chunk_count }} 个片段
        <template v-if="currentDoc.parse_status !== 'indexed'">
          —— 该文件没有可用片段，抽取会失败。请先确认它是「已索引」状态。
        </template>
      </p>

      <!-- R20：这份文件到底能不能参与资格匹配，一处说清。
           之前只有"抽取"和"复核"两个动作，没有"这份文件本来就不该参与匹配"的表达方式，
           于是食堂指南也会被塞进匹配下拉，学生选了就是一句 2008。 -->
      <div v-if="currentSummary" class="doc-state" :class="`tone-${RULE_STATE[currentSummary.state]?.tone ?? 'plain'}`">
        <div class="doc-state-head">
          <span :class="['tag', RULE_STATE[currentSummary.state]?.tone ?? 'plain']">
            {{ RULE_STATE[currentSummary.state]?.label ?? currentSummary.state }}
          </span>
          <span class="muted tiny">
            规则 {{ currentSummary.total_rules }} 条 · 资格条件 {{ currentSummary.condition_rules }} 条 ·
            已复核条件 {{ currentSummary.approved_conditions }} 条 · 待复核 {{ currentSummary.pending_review }} 条
          </span>
        </div>
        <p class="doc-state-hint">{{ RULE_STATE[currentSummary.state]?.hint }}</p>
        <p v-if="currentSummary.last_attempt_at" class="muted tiny">
          上次抽取：{{ formatTime(currentSummary.last_attempt_at) }} ·
          {{ currentSummary.last_attempt_status === 'succeeded' ? '成功' : '失败' }}
          <template v-if="currentSummary.last_attempt_status === 'failed'">
            —— {{ currentSummary.last_attempt_message }}
          </template>
          <template v-else-if="currentSummary.last_attempt_rules === 0">
            —— 没有抽到可用规则
          </template>
        </p>
        <p v-if="currentSummary.applicability === 'not_applicable' && currentSummary.applicability_note" class="muted tiny">
          不适用理由：{{ currentSummary.applicability_note }}
        </p>
        <p v-if="currentSummary.conflict" class="err-line tiny">
          已标记「不适用」，但仍有 {{ currentSummary.approved_conditions }} 条已复核资格条件——请修正标记，
          否则学生在匹配页会看到一个自相矛盾的状态。
        </p>

        <div v-if="auth.isAdmin" class="doc-state-actions">
          <template v-if="currentSummary.applicability === 'not_applicable'">
            <button class="btn btn-sm btn-ghost" :disabled="applicabilityBusy" @click="markApplicability('applicable')">
              改判为适用于资格匹配
            </button>
          </template>
          <template v-else>
            <button
              class="btn btn-sm btn-ghost"
              :disabled="applicabilityBusy || currentSummary.approved_conditions > 0"
              :title="currentSummary.approved_conditions > 0 ? '已有已复核资格条件，需先驳回这些规则' : ''"
              @click="applicabilityOpen = !applicabilityOpen"
            >
              标记为不适用于资格匹配
            </button>
            <span v-if="currentSummary.approved_conditions > 0" class="muted tiny">
              已有已复核资格条件，需先在下方驳回，才能标记为不适用。
            </span>
          </template>
        </div>

        <div v-if="applicabilityOpen" class="applicability-form">
          <label class="field">
            <span>判定理由（必填）</span>
            <textarea
              v-model="applicabilityNote"
              class="textarea"
              rows="2"
              maxlength="500"
              placeholder="例如：全文为处分种类、程序与申诉，不含申请资格条件"
            />
          </label>
          <div class="applicability-actions">
            <button
              class="btn btn-sm"
              :disabled="applicabilityBusy || !applicabilityNote.trim()"
              @click="markApplicability('not_applicable')"
            >
              {{ applicabilityBusy ? '提交中…' : '确认标记' }}
            </button>
            <button class="btn btn-sm btn-ghost" @click="applicabilityOpen = false">取消</button>
            <span class="muted tiny">理由会展示给学生和下一个管理员。</span>
          </div>
        </div>
      </div>

      <div v-if="auth.isAdmin" class="actions">
        <button class="btn" :disabled="extracting || !documentId" @click="extract">
          {{ extracting ? `抽取中… ${(elapsed / 1000).toFixed(1)}s` : '运行规则抽取' }}
        </button>
        <span class="muted tiny">
          调用模型，通常 10–40 秒。抽取不会覆盖已复核的规则，只会新增待复核条目。
        </span>
      </div>
    </section>

    <p v-if="error" class="err-line">{{ error }}</p>
    <!-- notice 之前只写不显示：标记"不适用"这类操作的结果必须有回执，
         否则管理员不知道到底生效了没有 -->
    <p v-if="notice" class="ok-line">{{ notice }}</p>

    <section v-if="extractResult" class="card ok-card">
      <h3>抽取完成</h3>
      <p class="muted small">
        模型 {{ extractResult.model }} · 处理 {{ extractResult.chunks }} 个片段 ·
        模型给出 {{ extractResult.extracted }} 条 · 通过契约校验并入 {{ extractResult.stored }} 条
      </p>
      <div v-if="extractResult.dropped.length" class="dropped">
        <p class="muted tiny">被丢弃的条目（原文核对不上、算子不认识、字段不在白名单等）：</p>
        <ul>
          <li v-for="(d, i) in extractResult.dropped" :key="i" class="muted tiny">
            · <span class="mono">{{ d.rule_code ?? '—' }}</span>：{{ d.reason }}
          </li>
        </ul>
      </div>
    </section>

    <section class="card">
      <div class="list-head">
        <h3>规则（{{ total }}）</h3>
        <span class="muted tiny">
          待复核 {{ counts.needs_review }} · 已通过 {{ counts.approved }} · 已拒绝 {{ counts.rejected }}
        </span>
      </div>

      <p v-if="currentSummary?.coverage" class="muted tiny coverage-note">
        覆盖提示：{{ currentSummary.coverage.note }}
        编辑/通过规则不会自动解除这条提示——未覆盖条件仍需业务人员对照原文逐项确认。
      </p>

      <p v-if="loading && !rules.length" class="muted small">加载中…</p>
      <p v-else-if="!rules.length" class="muted small">
        该文件还没有规则。{{ auth.isAdmin ? '点上方「运行规则抽取」生成。' : '请管理员先抽取并复核。' }}
      </p>

      <ul v-else class="rule-list">
        <li v-for="r in rules" :key="r.id">
          <div class="rule-head">
            <span class="mono tiny muted">{{ r.rule_code }}</span>
            <span class="tag plain">{{ RULE_TYPE_LABEL[r.rule_type] ?? r.rule_type }}</span>
            <span
              :class="['tag', r.review_status === 'approved' ? 'met' : r.review_status === 'rejected' ? 'not_met' : 'unknown']"
            >{{ REVIEW_LABEL[r.review_status] ?? r.review_status }}</span>
            <span v-if="!r.quote_verified" class="tag not_met">原文未核对上</span>
            <span v-if="r.confidence" class="muted tiny">置信 {{ r.confidence }}</span>
          </div>

          <p class="desc">{{ r.description }}</p>

          <div class="tuple">
            <span v-if="r.field_key" class="muted tiny">画像字段：{{ RULE_FIELD_LABEL[r.field_key] ?? r.field_key }}</span>
            <span v-if="r.operator" class="muted tiny">判定方式：{{ RULE_OPERATOR_LABEL[r.operator] ?? r.operator }}</span>
            <span v-if="r.expected_value" class="muted tiny">预期值：{{ truncate(r.expected_value, 40) }}</span>
            <span v-if="r.target_group" class="muted tiny">适用：{{ r.target_group }}</span>
            <span v-if="!r.field_key && !r.operator" class="muted tiny">未绑定自动判定字段</span>
          </div>

          <blockquote class="quote">
            <div class="muted tiny">
              {{ evidenceLabel(null, r.page_or_section) }} ·
              抽取于 {{ formatTime(r.created_at) }}
            </div>
            {{ truncate(r.original_quote, 320) }}
          </blockquote>

          <div v-if="auth.isAdmin" class="rule-actions">
            <button
              class="btn btn-ghost small-btn"
              :disabled="savingRule"
              @click="editingRuleId === r.id ? cancelEdit() : beginEdit(r)"
            >{{ editingRuleId === r.id ? '收起编辑' : '编辑规则' }}</button>
            <button
              class="btn btn-ghost small-btn"
              :disabled="busyRule === r.id || r.review_status === 'approved'"
              @click="review(r, 'approved')"
            >通过</button>
            <button
              class="btn btn-ghost small-btn"
              :disabled="busyRule === r.id || r.review_status === 'rejected'"
              @click="review(r, 'rejected')"
            >拒绝</button>
            <span class="muted tiny">
              通过前请核对引用原文；修改已通过规则会先退回待复核。
            </span>
          </div>

          <form
            v-if="auth.isAdmin && editingRuleId === r.id && editForm"
            class="rule-editor"
            @submit.prevent="saveRule(r)"
          >
            <h4>编辑 {{ r.rule_code }} 的结构化判定</h4>
            <p class="muted tiny">
              只修改结构化配置，不改原文引用。保存后请重新核对原文；
              已通过规则一旦修改会自动退回待复核，必须再点「通过」才参与匹配。
            </p>
            <div class="editor-grid">
              <label>
                <span>规则类型</span>
                <select v-model="editForm.rule_type" class="select">
                  <option v-for="[value, label] in RULE_TYPE_OPTIONS" :key="value" :value="value">
                    {{ label }}
                  </option>
                </select>
              </label>
              <label class="wide">
                <span>规则说明（给用户看的条件摘要）</span>
                <input v-model="editForm.description" class="text-field" maxlength="500" required />
              </label>
              <label>
                <span>适用人群 / 奖项（同名才归为同一套条件）</span>
                <input v-model="editForm.target_group" class="text-field" maxlength="64"
                       placeholder="例如：国家励志奖学金申请人" />
              </label>
              <label>
                <span>画像字段（不绑定=人工/材料/流程）</span>
                <select v-model="editForm.field_key" class="select">
                  <option value="">不绑定画像字段</option>
                  <option v-for="[value, label] in RULE_FIELD_OPTIONS" :key="value" :value="value">
                    {{ label }}（{{ value }}）
                  </option>
                </select>
              </label>
              <label>
                <span>判定算子</span>
                <select v-model="editForm.operator" class="select">
                  <option value="">未设置（仅非条件类可留空）</option>
                  <option v-for="[value, label] in RULE_OPERATOR_OPTIONS" :key="value" :value="value">
                    {{ label }}
                  </option>
                </select>
              </label>
              <label>
                <span>预期值（阈值 / 比较值 / 枚举）</span>
                <input v-model="editForm.expected_value" class="text-field" maxlength="200"
                       list="rule-expected-options" placeholder="如：3.0、30、yes、none" />
                <datalist id="rule-expected-options">
                  <option v-for="item in editExpectedOptions" :key="item" :value="item" />
                </datalist>
              </label>
              <label>
                <span>需要补充的信息 / 说明</span>
                <input v-model="editForm.required_information" class="text-field" maxlength="500" />
              </label>
              <label>
                <span>有效时段</span>
                <input v-model="editForm.effective_period" class="text-field" maxlength="64"
                       placeholder="如：每年9月；无依据留空" />
              </label>
            </div>
            <p class="muted tiny">
              枚举参考：学生类型“全日制在校本科生/专科生/硕士研究生/博士研究生/非全日制研究生/交换生/旁听生”；
              家庭经济困难认定 yes=已认定、no=未认定；纪律记录 none=无、any=有；学籍 enrolled/suspended/graduated。
              算子为 manual_review 时不自动判定，也不参与“符合”的自动确认。
            </p>
            <p v-if="editError" class="err-line">{{ editError }}</p>
            <div class="editor-actions">
              <button type="submit" class="btn btn-sm" :disabled="savingRule">
                {{ savingRule ? '保存中…' : '保存修改' }}
              </button>
              <button type="button" class="btn btn-ghost btn-sm" :disabled="savingRule"
                      @click="cancelEdit">取消</button>
            </div>
          </form>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.small {
  font-size: 12px;
}

.tiny {
  font-size: 11px;
}

.row {
  display: flex;
  gap: var(--space-3);
  flex-wrap: wrap;
}

.grow {
  flex: 1;
  min-width: 240px;
}

.select {
  min-height: 40px;
  padding: 0 var(--space-3);
  border: 1px solid var(--c-border);
  border-radius: var(--radius-control);
  background: var(--c-surface-2);
  font-family: inherit;
  font-size: 14px;
  color: var(--c-text);
}

.actions {
  display: flex;
  gap: var(--space-3);
  align-items: center;
  margin-top: var(--space-4);
  flex-wrap: wrap;
}

.list-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: var(--space-3);
  gap: var(--space-3);
}

.rule-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.rule-list li {
  border-bottom: 1px dashed var(--c-border);
  padding-bottom: var(--space-3);
}

.rule-list li:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.rule-head {
  display: flex;
  gap: var(--space-2);
  align-items: center;
  flex-wrap: wrap;
}

.desc {
  margin: var(--space-2) 0;
  font-size: 13px;
}

.tuple {
  display: flex;
  gap: var(--space-3);
  flex-wrap: wrap;
  margin-bottom: var(--space-2);
}

.quote {
  margin: 0 0 var(--space-2);
  padding: var(--space-2) var(--space-3);
  background: var(--c-surface-2);
  border-left: 3px solid var(--c-primary-weak);
  font-size: 12px;
  color: var(--c-text-2);
  line-height: 1.75;
}

.rule-actions {
  display: flex;
  gap: var(--space-2);
  align-items: center;
  flex-wrap: wrap;
}

.rule-editor {
  margin-top: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--c-primary-border);
  border-radius: 10px;
  background: var(--c-surface-2);
}

.rule-editor h4 {
  margin: 0 0 var(--space-2);
  font-size: 16.5px;
}

.editor-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin: var(--space-2) 0;
}

.editor-grid label {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  font-size: 12px;
  color: var(--c-text-2);
}

.editor-grid label.wide { grid-column: span 2; }

.text-field {
  width: 100%;
  min-width: 0;
  border: 1px solid var(--c-border);
  border-radius: var(--radius-control);
  padding: 8px 10px;
  background: var(--c-surface);
  color: var(--c-text);
  font: inherit;
}

.editor-actions {
  display: flex;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

@media (max-width: 800px) {
  .editor-grid { grid-template-columns: 1fr; }
  .editor-grid label.wide { grid-column: auto; }
}

.small-btn {
  min-height: 30px;
  padding: 0 var(--space-3);
  font-size: 12px;
}

.tag {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 12px;
  border: 1px solid var(--c-border);
  white-space: nowrap;
}

.tag.met {
  color: var(--c-met);
  border-color: var(--c-met-border);
  background: var(--c-met-bg);
}

.tag.unknown {
  color: var(--c-unknown);
  border-color: var(--c-warn-border);
  background: var(--c-warn-bg);
}

.tag.not_met {
  color: var(--c-not-met);
  border-color: var(--c-not-met-border);
  background: var(--c-not-met-bg);
}

.tag.plain {
  color: var(--c-text-2);
  background: var(--c-bg);
}

.ok-card {
  border-color: var(--c-met-border);
  background: var(--c-met-bg);
}

.warn-card {
  border-color: var(--c-warn-border);
  background: var(--c-warn-bg);
}

.dropped ul {
  margin: var(--space-1) 0 0;
  padding: 0;
  list-style: none;
}

.err-line {
  color: var(--c-not-met);
  font-size: 13px;
  margin: 0;
}

/* R20：文件准备度条 + 不适用标记表单 */
.doc-state {
  margin: var(--space-3) 0 0;
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--c-border);
  border-left: 3px solid var(--c-border);
  border-radius: var(--radius-control);
  background: var(--c-surface-2);
}
.doc-state.tone-met {
  border-left-color: var(--c-met);
}
.doc-state.tone-unknown {
  border-left-color: var(--c-unknown);
}
.doc-state.tone-not_met {
  border-left-color: var(--c-not-met);
}
.doc-state-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  flex-wrap: wrap;
}
.doc-state-hint {
  margin: var(--space-2) 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--c-text-2);
}
.doc-state-actions {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-top: var(--space-3);
  flex-wrap: wrap;
}
.applicability-form {
  margin-top: var(--space-3);
  padding-top: var(--space-3);
  border-top: 1px dashed var(--c-border);
}
.applicability-actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-2);
  flex-wrap: wrap;
}
</style>
