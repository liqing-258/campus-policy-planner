/**
 * 展示层格式化。
 *
 * 集中在单独文件里，是因为这些映射一旦分散到各组件，就会出现
 * "同一个状态在两个页面颜色不同"、"同一份文件在两处显示不同大小"这类问题。
 * 这里只有纯函数，不引用任何组件与接口。
 */

/** 解析状态 → 中文 + 语义类名。类名直接对接到三态色（met/unknown/not_met）。 */
export const PARSE_STATUS: Record<string, { label: string; tone: 'met' | 'unknown' | 'not_met' | 'plain' }> = {
  indexed: { label: '已索引', tone: 'met' },
  chunked: { label: '已切分', tone: 'met' },
  parsed: { label: '已解析', tone: 'unknown' },
  parsing: { label: '解析中', tone: 'unknown' },
  pending: { label: '待处理', tone: 'unknown' },
  empty: { label: '无有效文本', tone: 'not_met' },
  failed: { label: '解析失败', tone: 'not_met' },
}

export function parseStatus(status: string) {
  return PARSE_STATUS[status] ?? { label: status, tone: 'plain' as const }
}

export const MATCH_TONE: Record<string, 'met' | 'not_met' | 'unknown'> = {
  met: 'met',
  not_met: 'not_met',
  unknown: 'unknown',
}

export const MATCH_LABEL: Record<string, string> = {
  met: '符合',
  not_met: '不符合',
  unknown: '无法判定',
}

export const UNKNOWN_REASON_LABEL: Record<string, string> = {
  missing_info: '缺少信息',
  ambiguous_rule: '条款主观',
  no_evidence: '缺少依据',
  conflicting_policy: '政策冲突',
}

export const RULE_TYPE_LABEL: Record<string, string> = {
  eligibility: '资格条件',
  restriction: '限制条件',
  material: '申请材料',
  deadline: '时间节点',
  process: '办理流程',
}

export const REVIEW_LABEL: Record<string, string> = {
  needs_review: '待复核',
  approved: '已通过',
  rejected: '已拒绝',
}

/**
 * 资格匹配准备度五态（R20）。
 *
 * `tone` 决定标签配色，`hint` 是给用户的一句话解释——**状态不能只靠颜色区分**，
 * 所以每个状态都带文字标签，颜色只是第二层线索。
 */
export const RULE_STATE: Record<string, { label: string; tone: string; hint: string }> = {
  ready: {
    label: '可开始比对',
    tone: 'met',
    hint: '填写画像后，会逐条核对已复核的政策条件',
  },
  pending_review: {
    label: '条件待确认',
    tone: 'unknown',
    hint: '这份政策的条件还没有确认完，暂时不能匹配',
  },
  pending_extract: {
    label: '尚未准备',
    tone: 'plain',
    hint: '这份政策还没有整理成可匹配的条件',
  },
  extract_failed: {
    label: '条件整理未完成',
    tone: 'not_met',
    hint: '这份政策的条件上次没有整理成功，请管理员重试',
  },
  no_conditions: {
    label: '未发现可判定条件',
    tone: 'unknown',
    hint: '已尝试整理，但未得到可判定的条件，需管理员确认',
  },
  not_applicable: {
    label: '不适用于资格匹配',
    tone: 'plain',
    hint: '这份政策不涉及申请资格，可查看事务指南了解办理方式',
  },
}

export const TASK_STATUS_LABEL: Record<string, string> = {
  todo: '待办',
  doing: '进行中',
  done: '已完成',
  deferred: '已延期',
  cancelled: '已取消',
}

export const PLAN_STATUS_LABEL: Record<string, string> = {
  draft: '草稿',
  confirmed: '已确认',
  archived: '已归档',
  rejected: '已否决',
}

/** 任务状态机的前端镜像。后端仍会校验，这里只用于决定按钮是否可点。 */
export const TASK_NEXT: Record<string, { to: string; label: string }[]> = {
  todo: [
    { to: 'doing', label: '开始' },
    { to: 'done', label: '完成' },
    { to: 'deferred', label: '延期' },
  ],
  doing: [
    { to: 'done', label: '完成' },
    { to: 'deferred', label: '延期' },
  ],
  deferred: [{ to: 'todo', label: '恢复' }],
  done: [{ to: 'todo', label: '撤销完成' }],
  cancelled: [],
}

export function formatBytes(size: number | null | undefined): string {
  if (!size || size < 0) return '—'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

/** ISO 时间 → 本地可读。后端给的是 UTC（带 Z），这里按浏览器时区显示。 */
export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function truncate(text: string | null | undefined, max = 120): string {
  if (!text) return ''
  return text.length > max ? `${text.slice(0, max)}…` : text
}

export function evidenceLabel(page: number | null, section: string | null): string {
  const parts: string[] = []
  if (section) parts.push(section)
  if (page) parts.push(`第 ${page} 页`)
  return parts.join(' · ') || '位置未标注'
}

// ============================================================ M6：工作流
/**
 * 节点状态 → 中文 + 语义色。
 *
 * `skipped` 单独给一个中性色而不是绿色，是这个模块唯一重要的设计决定：
 * 把没执行的节点画成"已完成"，进度条会好看很多，但那是在骗人。
 * 一次问答只走 4 个节点，另外 2 个必须看起来就是"没走"。
 */
export const NODE_STATUS: Record<
  string,
  { label: string; tone: 'met' | 'not_met' | 'unknown' | 'plain' }
> = {
  succeeded: { label: '完成', tone: 'met' },
  degraded: { label: '降级', tone: 'unknown' },
  failed: { label: '失败', tone: 'not_met' },
  skipped: { label: '未执行', tone: 'plain' },
  running: { label: '进行中', tone: 'unknown' },
}

export function nodeStatus(status: string) {
  return NODE_STATUS[status] ?? { label: status, tone: 'plain' as const }
}

export const RUN_OUTCOME_LABEL: Record<string, string> = {
  answered: '正常作答',
  refused: '按规则拒答',
  citation_rejected: '引用无法核验，已拒答',
  degraded: '降级返回原文',
  failed: '链路失败',
}

export const RUN_STATUS_LABEL: Record<string, string> = {
  running: '运行中',
  succeeded: '已完成',
  degraded: '已降级',
  failed: '失败',
}

/** 反馈原因码 → 中文。与后端的 FEEDBACK_REASONS 一一对应。 */
export const FEEDBACK_REASON_LABEL: Record<string, string> = {
  irrelevant: '回答与问题不相关',
  wrong_fact: '政策依据不准确',
  missing_citation: '缺少可核对的引用',
  outdated_policy: '政策信息已经过期',
  too_vague: '回答内容不完整',
  other: '其他问题',
}

/** 反馈处理状态 → 中文。与后端 FEEDBACK_STATUSES 一一对应。 */
export const FEEDBACK_STATUS_LABEL: Record<string, string> = {
  pending: '待处理',
  processing: '处理中',
  resolved: '已解决',
}

/** 纠错反馈指向的对象类型 → 中文。与后端 CORRECTION_TARGETS 一一对应。 */
export const CORRECTION_TARGET_LABEL: Record<string, string> = {
  document: '政策文件',
  guide: '校园事务指南',
  match: '资格匹配结果',
}

/**
 * 有效状态 → 中文 + 色调。
 * R28：unknown 不再向用户展示“效力未核实”；表单中的未标注选项用中性文案，
 * 各文件/指南卡片在 unknown 时直接不渲染状态标签。
 */
export const EFFECTIVE_LABEL: Record<string, string> = {
  active: '标注为现行',
  superseded: '标注为被替代',
  expired: '标注已失效',
  unknown: '暂不标注',
}

/**
 * R28：旧会话/旧回答里可能还留有“效力未核实”标签。展示时换成等义的
 * 中性事实表述，不改数据库里的历史原文，也不改变“不能称现行有效”的判断。
 */
export function normalizeUnverifiedWording(text: string): string {
  return text.replace(/效力未核实/g, '未标注生效依据')
}

/** 收藏对象类型 → 中文。与后端 FAVORITE_TARGETS 一一对应。 */
export const FAVORITE_TARGET_LABEL: Record<string, string> = {
  document: '政策文件',
  guide: '校园事务指南',
  qa: '重要问答',
  plan: '常用办理事项',
}
