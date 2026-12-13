<template>
  <article
    class="post-card"
    :class="[post.type, { closed: post.status === 'closed' }]"
    :style="{ animationDelay: `${Math.min(index, 12) * 55}ms` }"
    role="button"
    tabindex="0"
    :aria-label="`查看启事：${post.title}`"
    @click="$emit('open', post)"
    @keydown.enter.prevent="$emit('open', post)"
    @keydown.space.prevent="$emit('open', post)"
  >
    <span class="tape" aria-hidden="true"></span>

    <header class="card-top">
      <span class="type-badge">{{ post.type === 'lost' ? '有人在找' : '有人捡到' }}</span>
      <span v-if="post.status === 'closed'" class="stamp">已找回</span>
    </header>

    <h3 class="card-title">{{ post.title }}</h3>
    <p class="card-desc">{{ shortText(post.description, 62) }}</p>

    <dl class="card-meta">
      <div>
        <el-icon><Location /></el-icon>
        <dt class="sr-only">地点</dt>
        <dd>{{ post.location }}</dd>
      </div>
      <div>
        <el-icon><Clock /></el-icon>
        <dt class="sr-only">时间</dt>
        <dd>{{ post.happenedAt ? formatDay(post.happenedAt) : timeAgo(post.createdAt) }}</dd>
      </div>
    </dl>

    <footer class="card-foot">
      <span class="card-left">
        <span class="category">{{ post.category }}</span>
        <span v-if="post.authorName" class="author">by {{ post.authorName }}</span>
      </span>
      <span class="foot-right">
        <span v-if="post.images.length" class="has-photo">有照片</span>
        <span class="views">{{ post.views }} 次查看</span>
      </span>
    </footer>
  </article>
</template>

<script setup>
import { Location, Clock } from '@element-plus/icons-vue';
import { shortText, formatDay, timeAgo } from '../utils/format';

defineProps({
  post: { type: Object, required: true },
  index: { type: Number, default: 0 }
});

defineEmits(['open']);
</script>

<style scoped>
.post-card {
  position: relative;
  padding: 26px 22px 18px;
  border-radius: var(--lf-radius);
  border: 1px solid var(--lf-line);
  background: var(--lf-surface);
  box-shadow: var(--lf-shadow);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 10px;
  animation: card-in 0.5s cubic-bezier(0.2, 0.8, 0.3, 1) both;
  transition: transform 0.24s cubic-bezier(0.2, 0.8, 0.3, 1), box-shadow 0.24s ease,
    border-color 0.24s ease;
}

.post-card:hover,
.post-card:focus-visible {
  transform: translateY(-6px) rotate(-0.6deg);
  box-shadow: var(--lf-shadow-lift);
  border-color: #dcd2c2;
}

.post-card.closed {
  background: #fbfaf7;
}

.post-card.closed .card-title {
  color: var(--lf-ink-soft);
}

.post-card.closed .card-desc {
  color: var(--lf-ink-faint);
}

@keyframes card-in {
  from {
    transform: translateY(16px) rotate(-2deg);
  }
  to {
    transform: translateY(0) rotate(0);
  }
}

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 24px;
}

.type-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.lost .type-badge {
  background: var(--lf-brand-soft);
  color: var(--lf-brand-deep);
}

.found .type-badge {
  background: var(--lf-return-soft);
  color: var(--lf-return-deep);
}

.stamp {
  color: var(--lf-return-deep);
}

.card-title {
  font-size: 17px;
  line-height: 1.4;
  font-weight: 700;
}

.card-desc {
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--lf-ink-soft);
  min-height: 46px;
}

.card-meta {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12.5px;
  color: var(--lf-ink-faint);
}

.card-meta div {
  display: flex;
  align-items: center;
  gap: 6px;
}

.card-meta dd {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-meta .el-icon {
  font-size: 13px;
  color: #b3a99a;
}

.card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px dashed var(--lf-line);
  font-size: 12px;
  color: var(--lf-ink-faint);
}

.card-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.author {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #9a9186;
  max-width: 96px;
}

.category {
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--lf-paper-deep);
  color: #7a6a56;
  font-weight: 600;
}

.foot-right {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.has-photo {
  color: var(--lf-ink-soft);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
