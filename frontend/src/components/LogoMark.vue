<script setup lang="ts">
/**
 * 知校品牌标识（R27 重新设计）。
 *
 * 从“校门 + 册子”的写实组合，改为更轻、更有方向感的「书页 + 启明星」：
 * - 下方两片扬起的白色书页，是正在被读懂的政策原文；
 * - 上方一颗暖金色四芒星，是从原文中找到的那一点答案/方向——
 *   也是“知”的落点与“规划”的起点；
 * - 青碧渐变底板保留系统识别色，右上角加一层极淡的弧形柔光，避免旧版
 *   方框里塞满直线、缩到30px时显闷的问题。
 *
 * 全部使用 SVG，currentColor 仍让无底板模式能跟随所在文字色。
 * 多枚图形同屏时用 useId() 保证渐变 id 唯一，避免互相覆盖。
 */
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    /** 渲染边长（px），宽高一致 */
    size?: number
    /** 是否带圆角底板。false 时只有图形本身，适合放在已有底色的容器里 */
    plate?: boolean
  }>(),
  { size: 28, plate: true },
)

const uid =
  typeof useId === 'function'
    ? useId()
    : `lg${Math.random().toString(36).slice(2, 8)}`

const plateId = computed(() => `logo-plate-${uid}`)
const glowId = computed(() => `logo-glow-${uid}`)
const starId = computed(() => `logo-star-${uid}`)
const ink = computed(() => (props.plate ? '#ffffff' : 'var(--c-primary)'))
const spine = computed(() => (props.plate ? '#087e73' : 'var(--c-surface)'))
const star = computed(() => (props.plate ? `url(#${starId.value})` : 'var(--c-primary)'))
</script>

<template>
  <span class="logo-mark" :class="{ plate }" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg viewBox="0 0 48 48" role="img" aria-label="知校 · 你的校园政策理解助手" focusable="false">
      <defs>
        <linearGradient :id="plateId" x1="4" y1="2" x2="43" y2="46" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#16b6a0" />
          <stop offset="52%" stop-color="#0b9385" />
          <stop offset="100%" stop-color="#08635c" />
        </linearGradient>
        <radialGradient :id="glowId" cx="0" cy="0" r="1" gradientTransform="translate(39 8) rotate(132) scale(23)">
          <stop offset="0%" stop-color="#ffffff" stop-opacity="0.32" />
          <stop offset="100%" stop-color="#ffffff" stop-opacity="0" />
        </radialGradient>
        <linearGradient :id="starId" x1="17" y1="8" x2="31" y2="20" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#fffbe8" />
          <stop offset="100%" stop-color="#ffd67d" />
        </linearGradient>
      </defs>

      <template v-if="plate">
        <rect x="0" y="0" width="48" height="48" rx="14" :fill="`url(#${plateId})`" />
        <rect x="0" y="0" width="48" height="48" rx="14" :fill="`url(#${glowId})`" />
        <rect x="0.65" y="0.65" width="46.7" height="46.7" rx="13.4" fill="none" stroke="#ffffff" stroke-opacity="0.16" />
      </template>

      <!-- 四芒星：读明白、找到方向 -->
      <path
        d="M24 5.8c.86 4.7 2.74 6.58 7.45 7.43-4.71.85-6.59 2.73-7.45 7.43-.86-4.7-2.74-6.58-7.45-7.43 4.71-.85 6.59-2.73 7.45-7.43Z"
        :fill="star"
      />

      <!-- 两页扬起的书页：政策原文是答案的唯一地基 -->
      <path
        d="M11.5 28.4c4.4-2.3 8.6-1.9 12.5 1 3.9-2.9 8.1-3.3 12.5-1v10.8c-4.4-1.6-8.6-1.2-12.5 1.4-3.9-2.6-8.1-3-12.5-1.4V28.4Z"
        :fill="ink"
      />
      <path d="M24 29.6v10.6" :stroke="spine" stroke-width="1.6" stroke-linecap="round" />
      <path d="M14.8 32.1c2.1-.6 4.1-.4 5.9.5M27.3 32.6c1.8-.8 3.8-1 5.9-.5" fill="none" :stroke="spine" stroke-width="1.15" stroke-linecap="round" opacity="0.62" />
    </svg>
  </span>
</template>

<style scoped>
.logo-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  line-height: 0;
}

.logo-mark:not(.plate) svg {
  padding: 2px;
}

svg {
  width: 100%;
  height: 100%;
  display: block;
}
</style>
