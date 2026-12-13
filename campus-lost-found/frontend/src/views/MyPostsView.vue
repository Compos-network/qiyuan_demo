<template>
  <div class="mine-page">
    <header class="page-head">
      <p class="eyebrow">MY NOTICES · 我的启事</p>
      <h1>你贴过的每一条。</h1>
      <p class="page-sub">东西找回来了记得点一下「已找回」，别人就不用再白跑一趟。</p>
    </header>

    <div v-if="loading" class="row-list" aria-busy="true">
      <div v-for="n in 3" :key="n" class="skeleton-row"></div>
    </div>

    <div v-else-if="items.length" class="row-list">
      <article
        v-for="(item, index) in items"
        :key="item.id"
        class="mine-row"
        :class="[item.type, { closed: item.status === 'closed' }]"
        :style="{ animationDelay: `${Math.min(index, 10) * 50}ms` }"
      >
        <span class="row-tape" aria-hidden="true"></span>

        <div class="row-main" @click="openDetail(item)">
          <div class="row-top">
            <span class="type-badge">{{ item.type === 'lost' ? '有人在找' : '有人捡到' }}</span>
            <span v-if="item.status === 'closed'" class="stamp">已找回</span>
            <span class="row-id">#{{ item.id }}</span>
          </div>
          <h3 class="row-title">{{ item.title }}</h3>
          <p class="row-meta">
            <span>{{ item.category }}</span>
            <span class="dot">·</span>
            <span>{{ item.location }}</span>
            <span class="dot">·</span>
            <span>{{ formatDay(item.createdAt) }} 发的</span>
          </p>
        </div>

        <div class="row-side">
          <div class="row-stats">
            <span class="mini-stat">
              <el-icon><View /></el-icon>
              {{ item.views }}
            </span>
            <span class="mini-stat" :class="{ hot: item.messageUnread > 0 }">
              <el-icon><ChatDotRound /></el-icon>
              {{ item.messageTotal }}
              <i v-if="item.messageUnread" class="unread-dot">{{ item.messageUnread }}</i>
            </span>
          </div>

          <div class="row-actions">
            <button type="button" class="act-btn" @click="openMessages(item)">看私信</button>
            <button
              v-if="item.status === 'open'"
              type="button"
              class="act-btn solid"
              @click="changeStatus(item, 'closed')"
            >
              已找回
            </button>
            <button
              v-else
              type="button"
              class="act-btn"
              @click="changeStatus(item, 'open')"
            >
              重新挂上
            </button>
            <button type="button" class="act-btn danger" @click="removePost(item)">删掉</button>
          </div>
        </div>
      </article>
    </div>

    <div v-else class="empty-wrap">
      <p class="empty-title">还没贴过启事</p>
      <p class="empty-sub">丢了东西或者捡到东西，都可以在这里留一条。</p>
      <el-button type="primary" size="large" @click="router.push('/new')">去贴一条</el-button>
    </div>

    <PostDrawer v-model="drawerOpen" :post="selected" @updated="handleUpdated" @deleted="removeLocal" />
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { View, ChatDotRound } from '@element-plus/icons-vue';
import PostDrawer from '../components/PostDrawer.vue';
import { fetchMyPosts, updatePostStatus, deletePost, fetchPost } from '../api';
import { formatDay } from '../utils/format';

const router = useRouter();
const items = ref([]);
const loading = ref(true);
const drawerOpen = ref(false);
const selected = ref(null);

async function load() {
  loading.value = true;
  try {
    const data = await fetchMyPosts();
    items.value = data.items;
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    loading.value = false;
  }
}

async function changeStatus(item, status) {
  try {
    const updated = await updatePostStatus(item.id, status);
    Object.assign(item, updated, {
      messageTotal: item.messageTotal,
      messageUnread: item.messageUnread
    });
    ElMessage.success(status === 'closed' ? '已经标成找回了' : '又挂回公告栏了');
  } catch (err) {
    ElMessage.error(err.message);
  }
}

async function removePost(item) {
  try {
    await ElMessageBox.confirm(
      `删掉「${item.title}」？删了之后这条和它的私信都没了。`,
      '确认删除',
      { confirmButtonText: '删掉', cancelButtonText: '先留着', type: 'warning' }
    );
  } catch {
    return;
  }
  try {
    await deletePost(item.id);
    items.value = items.value.filter((x) => x.id !== item.id);
    ElMessage.success('删好了');
  } catch (err) {
    ElMessage.error(err.message);
  }
}

function openDetail(item) {
  selected.value = item;
  drawerOpen.value = true;
  fetchPost(item.id)
    .then((detail) => {
      selected.value = detail;
    })
    .catch(() => {});
}

function openMessages(item) {
  router.push({ path: '/messages', query: { postId: String(item.id) } });
}

function handleUpdated(updated) {
  selected.value = updated;
  const target = items.value.find((x) => x.id === updated.id);
  if (target) target.status = updated.status;
}

function removeLocal(id) {
  items.value = items.value.filter((x) => x.id !== id);
}

onMounted(load);
</script>

<style scoped>
.mine-page {
  max-width: 1000px;
  margin: 0 auto;
  padding: 46px 24px 76px;
}

.eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.2em;
  color: var(--lf-ink-faint);
}

.page-head h1 {
  margin-top: 14px;
  font-size: clamp(26px, 3.4vw, 36px);
  line-height: 1.3;
}

.page-sub {
  margin-top: 12px;
  font-size: 14px;
  line-height: 1.8;
  color: var(--lf-ink-soft);
}

.row-list {
  margin-top: 30px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.skeleton-row {
  height: 96px;
  border-radius: var(--lf-radius);
  background: linear-gradient(100deg, #f1eade 30%, #f8f3ea 48%, #f1eade 66%);
  background-size: 240% 100%;
  animation: shimmer 1.3s ease-in-out infinite;
}

@keyframes shimmer {
  from {
    background-position: 130% 0;
  }
  to {
    background-position: -30% 0;
  }
}

.mine-row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 20px 22px;
  background: var(--lf-surface);
  border: 1px solid var(--lf-line);
  border-left: 4px solid var(--lf-brand);
  border-radius: var(--lf-radius);
  box-shadow: var(--lf-shadow);
  animation: row-in 0.44s cubic-bezier(0.2, 0.8, 0.3, 1) both;
  transition: transform 0.22s ease, box-shadow 0.22s ease;
}

.mine-row.found {
  border-left-color: var(--lf-return);
}

.mine-row:hover {
  transform: translateY(-3px);
  box-shadow: var(--lf-shadow-lift);
}

.mine-row.closed {
  background: #fbfaf7;
  border-left-color: #cdc4b6;
}

@keyframes row-in {
  from {
    transform: translateX(-14px);
  }
  to {
    transform: translateX(0);
  }
}

.row-tape {
  position: absolute;
  top: -8px;
  right: 46px;
  width: 54px;
  height: 17px;
  background: var(--lf-tape);
  transform: rotate(4deg);
}

.row-main {
  flex: 1;
  min-width: 0;
  cursor: pointer;
}

.row-top {
  display: flex;
  align-items: center;
  gap: 10px;
}

.type-badge {
  display: inline-flex;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 700;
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
  font-size: 11.5px;
}

.row-id {
  margin-left: auto;
  font-size: 11.5px;
  color: var(--lf-ink-faint);
  font-variant-numeric: tabular-nums;
}

.row-title {
  margin-top: 7px;
  font-size: 16px;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-meta {
  margin-top: 6px;
  font-size: 12.5px;
  color: var(--lf-ink-faint);
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.dot {
  color: #c9c0b1;
}

.row-side {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 12px;
}

.row-stats {
  display: flex;
  gap: 14px;
  font-size: 12.5px;
  color: var(--lf-ink-faint);
}

.mini-stat {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-variant-numeric: tabular-nums;
}

.mini-stat.hot {
  color: var(--lf-brand-deep);
  font-weight: 700;
}

.unread-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--lf-brand);
  color: #fff;
  font-size: 10.5px;
  font-style: normal;
  font-weight: 700;
}

.row-actions {
  display: flex;
  gap: 8px;
}

.act-btn {
  border: 1px solid var(--lf-line);
  background: #fff;
  border-radius: 999px;
  padding: 6px 13px;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--lf-ink-soft);
  cursor: pointer;
  transition: all 0.18s ease;
  white-space: nowrap;
}

.act-btn:hover {
  border-color: var(--lf-brand);
  color: var(--lf-brand-deep);
  background: var(--lf-brand-soft);
}

.act-btn.solid {
  border-color: transparent;
  background: var(--lf-return);
  color: #fff;
}

.act-btn.solid:hover {
  background: var(--lf-return-deep);
  color: #fff;
}

.act-btn.danger:hover {
  border-color: #f1b6b8;
  color: #c1373c;
  background: #fff2f2;
}

.empty-wrap {
  margin-top: 30px;
  padding: 66px 20px 72px;
  text-align: center;
  border: 1px dashed var(--lf-line);
  border-radius: var(--lf-radius-lg);
  background: rgba(255, 255, 255, 0.5);
}

.empty-title {
  font-size: 19px;
  font-weight: 800;
}

.empty-sub {
  margin: 8px 0 20px;
  font-size: 13.5px;
  color: var(--lf-ink-soft);
}

@media (max-width: 760px) {
  .mine-page {
    padding: 30px 16px 56px;
  }

  .mine-row {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
    padding: 16px;
  }

  .row-side {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    border-top: 1px dashed var(--lf-line);
    padding-top: 12px;
  }

  .row-actions {
    flex-wrap: wrap;
    justify-content: flex-end;
  }
}
</style>
