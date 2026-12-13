<template>
  <aside class="stat-notes" aria-label="公告栏数据">
    <div class="note note-main">
      <span class="note-tape" aria-hidden="true"></span>
      <p class="note-label">正在寻找</p>
      <p class="note-value">{{ display.open }}</p>
      <p class="note-unit">件东西等人认领</p>
    </div>

    <div class="note note-return">
      <p class="note-label">已经找回</p>
      <p class="note-value">{{ display.closed }}</p>
      <p class="note-unit">件物归原主</p>
    </div>

    <div class="note note-today">
      <p class="note-label">今天新贴</p>
      <p class="note-value">{{ display.today }}</p>
      <p class="note-unit">条启事</p>
    </div>
  </aside>
</template>

<script setup>
import { onMounted, reactive, watch } from 'vue';

const props = defineProps({
  stats: {
    type: Object,
    default: () => ({ open: 0, closed: 0, today: 0, total: 0, lost: 0, found: 0 })
  }
});

const display = reactive({ open: 0, closed: 0, today: 0 });

function countTo(key, end) {
  const start = display[key] || 0;
  const target = Number(end || 0);
  const duration = 720;
  const begin = performance.now();
  let finished = false;

  function tick(now) {
    const progress = Math.min(1, (now - begin) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    display[key] = Math.round(start + (target - start) * eased);
    if (progress < 1) {
      requestAnimationFrame(tick);
    } else {
      finished = true;
    }
  }

  requestAnimationFrame(tick);

  // 窗口在后台时 rAF 会被挂起，兜底把真实数字落上去
  setTimeout(() => {
    if (!finished) display[key] = target;
  }, 900);
}

function runAll() {
  countTo('open', props.stats.open);
  countTo('closed', props.stats.closed);
  countTo('today', props.stats.today);
}

watch(() => props.stats, runAll, { deep: true });
onMounted(runAll);
</script>

<style scoped>
.stat-notes {
  position: relative;
  width: 300px;
  min-height: 300px;
  flex-shrink: 0;
}

.note {
  position: absolute;
  border-radius: 4px 4px 14px 4px;
  padding: 18px 20px 20px;
  box-shadow: 0 16px 30px -22px rgba(23, 35, 59, 0.6);
  transition: transform 0.3s cubic-bezier(0.2, 0.8, 0.3, 1);
}

.note-main {
  top: 0;
  left: 12px;
  width: 190px;
  background: var(--lf-accent);
  transform: rotate(-4deg);
  z-index: 3;
}

.note-return {
  top: 96px;
  left: 132px;
  width: 168px;
  background: #ffffff;
  border: 1px solid var(--lf-line);
  transform: rotate(4deg);
  z-index: 2;
}

.note-today {
  top: 196px;
  left: 40px;
  width: 158px;
  background: #d9f5ec;
  transform: rotate(-2.5deg);
  z-index: 1;
}

.stat-notes:hover .note-main {
  transform: rotate(-1.5deg) translateY(-3px);
}

.stat-notes:hover .note-return {
  transform: rotate(1.5deg) translateY(-3px);
}

.stat-notes:hover .note-today {
  transform: rotate(0deg) translateY(-3px);
}

.note-tape {
  position: absolute;
  top: -9px;
  left: 50%;
  width: 66px;
  height: 18px;
  margin-left: -33px;
  background: rgba(255, 255, 255, 0.6);
  border-left: 1px dashed rgba(23, 35, 59, 0.15);
  border-right: 1px dashed rgba(23, 35, 59, 0.15);
  transform: rotate(-2deg);
}

.note-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: rgba(23, 35, 59, 0.62);
}

.note-value {
  margin-top: 2px;
  font-size: 40px;
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
  color: var(--lf-ink);
}

.note-unit {
  margin-top: 6px;
  font-size: 12px;
  color: rgba(23, 35, 59, 0.66);
}

.note-return .note-value {
  font-size: 32px;
  color: var(--lf-return-deep);
}

.note-today .note-value {
  font-size: 28px;
}

@media (max-width: 900px) {
  .stat-notes {
    display: none;
  }
}
</style>
