<template>
  <div class="home">
    <section class="hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <p class="eyebrow">CAMPUS LOST &amp; FOUND · 校园失物招领</p>
          <h1>
            东西不见了？<br />
            <span class="hl">先搜一下。</span>
          </h1>
          <p class="hero-sub">校园里的启事都贴在下面。有人捡到，就有人能找回来。</p>

          <div class="search-wrap" :class="{ focused }">
            <el-icon class="search-icon"><Search /></el-icon>
            <input
              v-model="keywordInput"
              class="search-input"
              type="search"
              placeholder="搜物品名称或地点，比如「校园卡」"
              aria-label="搜索失物招领启事"
              @focus="focused = true"
              @blur="focused = false"
              @keyup.enter="applySearch"
            />
            <button class="search-btn" type="button" @click="applySearch">搜一下</button>
          </div>

          <div class="quick-words">
            <span class="quick-label">大家在搜</span>
            <button
              v-for="word in quickWords"
              :key="word"
              type="button"
              class="quick-item"
              @click="quickSearch(word)"
            >
              {{ word }}
            </button>
          </div>
        </div>

        <StatNotes :stats="stats" />
      </div>
    </section>

    <section class="board">
      <div class="filter-bar">
        <div class="type-tabs" role="tablist" aria-label="启事类型">
          <button
            v-for="tab in typeTabs"
            :key="tab.label"
            type="button"
            role="tab"
            class="type-tab"
            :class="{ active: filters.type === tab.value }"
            :aria-selected="filters.type === tab.value"
            @click="setType(tab.value)"
          >
            {{ tab.label }}
          </button>
        </div>

        <div class="filter-selects">
          <el-select
            v-model="filters.category"
            placeholder="全部分类"
            clearable
            size="default"
            class="filter-select"
            @change="reload"
          >
            <el-option v-for="item in categories" :key="item" :label="item" :value="item" />
          </el-select>

          <el-select
            v-model="filters.status"
            placeholder="全部状态"
            clearable
            size="default"
            class="filter-select"
            @change="reload"
          >
            <el-option label="进行中" value="open" />
            <el-option label="已找回" value="closed" />
          </el-select>
        </div>
      </div>

      <div class="board-head">
        <p class="result-line">
          <template v-if="keyword">
            「<em>{{ keyword }}</em>」相关启事 <strong>{{ total }}</strong> 条
          </template>
          <template v-else> 公告栏上挂着 <strong>{{ total }}</strong> 条启事 </template>
        </p>
        <button v-if="hasFilter" type="button" class="reset-btn" @click="resetFilters">
          清掉筛选
        </button>
      </div>

      <div v-if="loading" class="card-grid" aria-busy="true">
        <div v-for="n in pageSize" :key="n" class="skeleton"></div>
      </div>

      <div v-else-if="posts.length" class="card-grid">
        <PostCard
          v-for="(post, index) in posts"
          :key="post.id"
          :post="post"
          :index="index"
          @open="openPost"
        />
      </div>

      <div v-else class="empty-wrap">
        <p class="empty-title">这一栏还是空的</p>
        <p class="empty-sub">
          {{ keyword ? `暂时没有和「${keyword}」有关的启事` : '这个筛选条件下还没有启事' }}
        </p>
        <div class="empty-actions">
          <el-button v-if="hasFilter" @click="resetFilters">看全部启事</el-button>
          <el-button type="primary" @click="goPublish">我去贴一条</el-button>
        </div>
      </div>

      <div v-if="total > pageSize" class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          background
          @current-change="loadPosts"
        />
      </div>
    </section>

    <PostDrawer v-model="drawerOpen" :post="selected" @updated="handleUpdated" />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { Search } from '@element-plus/icons-vue';
import PostCard from '../components/PostCard.vue';
import PostDrawer from '../components/PostDrawer.vue';
import StatNotes from '../components/StatNotes.vue';
import { fetchPosts, fetchMeta, fetchStats, fetchPost } from '../api';

const router = useRouter();
const route = useRoute();

const pageSize = 9;
const loading = ref(true);
const posts = ref([]);
const total = ref(0);
const page = ref(1);
const keyword = ref('');
const keywordInput = ref('');
const focused = ref(false);
const categories = ref([]);
const filters = reactive({ type: '', category: '', status: '' });
const stats = ref({ open: 0, closed: 0, today: 0 });
const drawerOpen = ref(false);
const selected = ref(null);

const quickWords = ['校园卡', '钥匙', 'AirPods', '保温杯', '卫衣'];

const typeTabs = [
  { value: '', label: '全部' },
  { value: 'lost', label: '我丢了' },
  { value: 'found', label: '我捡到了' }
];

const hasFilter = computed(
() => Boolean(keyword.value || filters.type || filters.category || filters.status));

async function loadPosts() {
  loading.value = true;
  try {
    const data = await fetchPosts({
      keyword: keyword.value,
      type: filters.type,
      category: filters.category,
      status: filters.status,
      page: page.value,
      pageSize
    });
    posts.value = data.items;
    total.value = data.total;
  } catch (err) {
    ElMessage.error(err.message);
    posts.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

function refreshStats() {
  fetchStats()
    .then((data) => {
      stats.value = data;
    })
    .catch(() => {});
}

function applySearch() {
  keyword.value = keywordInput.value.trim();
  page.value = 1;
  loadPosts();
}

function quickSearch(word) {
  keywordInput.value = word;
  applySearch();
}

function setType(value) {
  filters.type = value;
  reload();
}

function reload() {
  page.value = 1;
  loadPosts();
}

function resetFilters() {
  keywordInput.value = '';
  keyword.value = '';
  filters.type = '';
  filters.category = '';
  filters.status = '';
  page.value = 1;
  loadPosts();
}

function goPublish() {
  router.push('/new');
}

function openPost(post) {
  selected.value = post;
  drawerOpen.value = true;
  fetchPost(post.id)
    .then((detail) => {
      selected.value = detail;
      const index = posts.value.findIndex((item) => item.id === detail.id);
      if (index > -1) {
        posts.value[index] = { ...posts.value[index], views: detail.views };
      }
    })
    .catch(() => {});
}

/** 从私信页点「看看这条启事」过来时，直接打开对应抽屉 */
function openFromQuery() {
  const id = Number(route.query.post);
  if (!id) return;
  fetchPost(id)
    .then((detail) => {
      selected.value = detail;
      drawerOpen.value = true;
    })
    .catch(() => {});
}

function handleUpdated(updated) {
  selected.value = updated;
  const index = posts.value.findIndex((item) => item.id === updated.id);
  if (index > -1) posts.value[index] = { ...posts.value[index], status: updated.status };
  refreshStats();
}

let searchTimer = null;
watch(keywordInput, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    if (keywordInput.value.trim() === keyword.value) return;
    applySearch();
  }, 400);
});

onMounted(async () => {
  try {
    const meta = await fetchMeta();
    categories.value = meta.categories;
  } catch (err) {
    ElMessage.error(err.message);
  }
  refreshStats();
  loadPosts().then(openFromQuery);
});
</script>

<style scoped>
.home {
  max-width: 1180px;
  margin: 0 auto;
  padding: 0 24px 64px;
}

/* ---------- Hero ---------- */
.hero {
  position: relative;
  padding: 54px 0 44px;
  overflow: hidden;
}

.hero::before {
  content: '';
  position: absolute;
  top: -140px;
  right: -60px;
  width: 420px;
  height: 420px;
  background: radial-gradient(circle, rgba(255, 210, 63, 0.34), transparent 66%);
  pointer-events: none;
}

.hero-inner {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 48px;
}

.hero-copy {
  max-width: 640px;
}

.eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.2em;
  color: var(--lf-ink-faint);
}

h1 {
  margin-top: 14px;
  font-size: clamp(30px, 4.2vw, 46px);
  line-height: 1.24;
}

.hl {
  position: relative;
  display: inline-block;
  z-index: 0;
}

.hl::after {
  content: '';
  position: absolute;
  left: -4px;
  right: -4px;
  bottom: 4px;
  height: 40%;
  background: rgba(255, 210, 63, 0.62);
  transform: rotate(-0.7deg);
  z-index: -1;
}

.hero-sub {
  margin-top: 14px;
  font-size: 15px;
  line-height: 1.8;
  color: var(--lf-ink-soft);
}

.search-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 26px;
  padding: 6px 6px 6px 16px;
  background: var(--lf-surface);
  border: 1.5px solid var(--lf-line);
  border-radius: 16px;
  transition: border-color 0.22s ease, box-shadow 0.22s ease, transform 0.22s ease;
}

.search-wrap.focused {
  border-color: var(--lf-brand);
  box-shadow: 0 0 0 4px rgba(255, 106, 61, 0.14), 0 18px 32px -24px rgba(255, 106, 61, 0.7);
}

.search-icon {
  font-size: 19px;
  color: var(--lf-ink-faint);
}

.search-input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  font-family: inherit;
  font-size: 15px;
  color: var(--lf-ink);
  padding: 10px 0;
}

.search-input::placeholder {
  color: #a9afbd;
}

.search-input::-webkit-search-cancel-button {
  appearance: none;
}

.search-btn {
  flex-shrink: 0;
  border: 0;
  border-radius: 12px;
  padding: 12px 26px;
  background: var(--lf-brand);
  color: #fff;
  font-family: inherit;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.02em;
  cursor: pointer;
  transition: background 0.2s ease, transform 0.2s ease;
}

.search-btn:hover {
  background: var(--lf-brand-deep);
}

.search-btn:active {
  transform: scale(0.97);
}

.quick-words {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.quick-label {
  font-size: 12px;
  color: var(--lf-ink-faint);
}

.quick-item {
  border: 1px dashed var(--lf-line);
  background: transparent;
  border-radius: 999px;
  padding: 4px 12px;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--lf-ink-soft);
  cursor: pointer;
  transition: all 0.18s ease;
}

.quick-item:hover {
  border-color: var(--lf-brand);
  border-style: solid;
  color: var(--lf-brand-deep);
  background: var(--lf-brand-soft);
}

/* ---------- 筛选 ---------- */
.board {
  padding-top: 8px;
}

.filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 10px 0 16px;
  border-bottom: 1px solid var(--lf-line);
}

.type-tabs {
  display: inline-flex;
  padding: 4px;
  gap: 2px;
  background: var(--lf-paper-deep);
  border-radius: 12px;
}

.type-tab {
  border: 0;
  background: transparent;
  border-radius: 9px;
  padding: 8px 18px;
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  color: var(--lf-ink-soft);
  cursor: pointer;
  transition: background 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.type-tab.active {
  background: var(--lf-surface);
  color: var(--lf-ink);
  box-shadow: 0 2px 8px -4px rgba(23, 35, 59, 0.4);
}

.filter-selects {
  display: flex;
  gap: 10px;
}

.filter-select {
  width: 140px;
}

.board-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin: 20px 0 16px;
}

.result-line {
  font-size: 14px;
  color: var(--lf-ink-soft);
}

.result-line em {
  font-style: normal;
  color: var(--lf-brand-deep);
  font-weight: 700;
}

.result-line strong {
  font-size: 19px;
  color: var(--lf-ink);
  font-variant-numeric: tabular-nums;
  margin: 0 2px;
}

.reset-btn {
  border: 0;
  background: transparent;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--lf-ink-faint);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.reset-btn:hover {
  color: var(--lf-brand-deep);
}

/* ---------- 卡片区 ---------- */
.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: 26px 22px;
}

.skeleton {
  height: 218px;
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

.empty-wrap {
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
  margin-top: 8px;
  font-size: 13.5px;
  color: var(--lf-ink-soft);
}

.empty-actions {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 22px;
}

.pager {
  display: flex;
  justify-content: center;
  margin-top: 40px;
}

@media (max-width: 900px) {
  .hero {
    padding: 34px 0 30px;
  }

  .hero-inner {
    gap: 20px;
  }
}

@media (max-width: 640px) {
  .home {
    padding: 0 16px 48px;
  }

  h1 {
    font-size: 27px;
  }

  .search-btn {
    padding: 12px 16px;
  }

  .filter-selects {
    width: 100%;
  }

  .filter-select {
    flex: 1;
  }

  .type-tab {
    padding: 8px 12px;
  }
}
</style>
