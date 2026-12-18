<script setup lang="ts">
/** 学生画像编辑字段（个人页与管理员画像管理共用）。空值 = 未填写，不等于不符合。 */
const model = defineModel<Record<string, string>>({ required: true })

const fields = [
  { key: 'student_type', label: '学生类型', options: ['全日制在校本科生', '全日制在校专科生', '全日制在校硕士研究生', '全日制在校博士研究生', '非全日制研究生', '交换生', '旁听生'] },
  { key: 'grade', label: '年级（1–8）', placeholder: '如：2' },
  { key: 'gpa', label: '平均学分绩点（0–5）', placeholder: '如：3.2' },
  { key: 'rank_percent', label: '专业排名百分比（0–100）', placeholder: '越小越靠前，如：20' },
  { key: 'poverty_certified', label: '家庭经济困难认定', options: ['yes', 'no'], optionLabels: ['已认定', '未认定'] },
  { key: 'disciplinary_record', label: '纪律处分记录', options: ['none', 'any'], optionLabels: ['无', '有'] },
  { key: 'major', label: '专业', placeholder: '如：计算机科学与技术' },
  { key: 'credits_earned', label: '已修学分（0–300）', placeholder: '如：120' },
  { key: 'enrollment_status', label: '学籍状态', options: ['enrolled', 'suspended', 'graduated'], optionLabels: ['在籍在读', '休学', '已毕业'] },
]
</script>

<template>
  <div class="profile-fields">
    <label v-for="f in fields" :key="f.key" class="pf-field">
      <span>{{ f.label }}</span>
      <select v-if="f.options" v-model="model[f.key]">
        <option value="">未填写</option>
        <option v-for="(opt, i) in f.options" :key="opt" :value="opt">{{ f.optionLabels?.[i] ?? opt }}</option>
      </select>
      <input v-else v-model="model[f.key]" type="text" inputmode="decimal" :placeholder="f.placeholder" />
    </label>
  </div>
</template>

<style scoped>
.profile-fields {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.pf-field { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--c-text-2); }
.pf-field input, .pf-field select {
  width: 100%; border: 1px solid var(--c-border); border-radius: 8px;
  padding: 8px 10px; background: var(--c-surface); color: var(--c-text); font: inherit;
}
@media (max-width: 820px) { .profile-fields { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .profile-fields { grid-template-columns: 1fr; } }
</style>
