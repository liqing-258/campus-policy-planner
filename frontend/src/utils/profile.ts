import type { ProfilePayload } from '../api/client'

/** 与资格匹配页一致的后端字段白名单；空字符串代表未填写，不是 0。 */
export const PROFILE_KEYS = [
  'student_type',
  'grade',
  'gpa',
  'rank_percent',
  'poverty_certified',
  'disciplinary_record',
  'major',
  'credits_earned',
  'enrollment_status',
  'political_status',
  'has_failed_courses',
  'failed_course_count',
] as const

const NUMBER_KEYS = new Set(['grade', 'gpa', 'rank_percent', 'credits_earned', 'failed_course_count'])

export function emptyProfileForm(): Record<string, string> {
  return Object.fromEntries(PROFILE_KEYS.map((k) => [k, '']))
}

export function profileToForm(profile: ProfilePayload | null | undefined): Record<string, string> {
  const out = emptyProfileForm()
  if (!profile) return out
  for (const key of PROFILE_KEYS) {
    const value = profile[key]
    if (value !== null && value !== undefined) out[key] = String(value)
  }
  return out
}

export function formToProfile(form: Record<string, string>): ProfilePayload {
  const out: ProfilePayload = {}
  for (const key of PROFILE_KEYS) {
    const raw = (form[key] ?? '').trim()
    if (!raw) continue
    if (NUMBER_KEYS.has(key)) {
      const n = Number(raw)
      if (Number.isFinite(n)) (out as Record<string, string | number>)[key] = n
    } else {
      (out as Record<string, string | number>)[key] = raw
    }
  }
  return out
}
