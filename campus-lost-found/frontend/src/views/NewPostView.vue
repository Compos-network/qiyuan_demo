<template>
  <div class="new-page">
    <header class="page-head">
      <p class="eyebrow">NEW NOTICE · 贴启事</p>
      <h1>把线索写清楚，<br />找到的可能就大一点。</h1>
      <p class="page-sub">一两分钟就能贴好。贴完别人在首页搜关键词，就能看到你这条。</p>
    </header>

    <div v-if="auth.user" class="identity-bar">
      <span class="id-avatar">{{ initial }}</span>
      <p class="id-text">
        以 <strong>{{ auth.user.nickname }}</strong> 的身份贴启事
        <em>别人会在启事上看到这个名字，私信也发到这个账号</em>
      </p>
      <button type="button" class="id-link" @click="goMine">去我的启事</button>
    </div>

    <section v-if="!submitted" class="form-card">
      <div class="type-cards" role="radiogroup" aria-label="启事类型">
        <button
          type="button"
          role="radio"
          class="type-card lost"
          :class="{ active: form.type === 'lost' }"
          :aria-checked="form.type === 'lost'"
          @click="form.type = 'lost'"
        >
          <span class="type-ico"><el-icon><QuestionFilled /></el-icon></span>
          <span class="type-text">
            <strong>我丢了东西</strong>
            <em>写清楚在哪丢的，等捡到的人联系你</em>
          </span>
        </button>

        <button
          type="button"
          role="radio"
          class="type-card found"
          :class="{ active: form.type === 'found' }"
          :aria-checked="form.type === 'found'"
          @click="form.type = 'found'"
        >
          <span class="type-ico"><el-icon><Box /></el-icon></span>
          <span class="type-text">
            <strong>我捡到了东西</strong>
            <em>留个存放位置，方便失主来认领</em>
          </span>
        </button>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="notice-form"
      >
        <div class="form-grid">
          <el-form-item label="启事标题" prop="title" class="span-2">
            <el-input
              v-model="form.title"
              maxlength="60"
              show-word-limit
              placeholder="例如：图书馆三楼捡到一台黑色拍立得"
            />
          </el-form-item>

          <el-form-item label="物品分类" prop="category">
            <el-select v-model="form.category" placeholder="选一个分类" style="width: 100%">
              <el-option v-for="item in categories" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>

          <el-form-item :label="form.type === 'lost' ? '丢失地点' : '捡到地点'" prop="location">
            <el-input
              v-model="form.location"
              maxlength="80"
              placeholder="越具体越好，比如「二食堂东门台阶」"
            />
          </el-form-item>

          <el-form-item :label="form.type === 'lost' ? '丢失时间' : '捡到时间'" prop="happenedAt">
            <el-date-picker
              v-model="form.happenedAt"
              type="datetime"
              placeholder="大概什么时候？选填"
              format="YYYY-MM-DD HH:mm"
              value-format="YYYY-MM-DD HH:mm:ss"
              style="width: 100%"
            />
          </el-form-item>

          <el-form-item label="联系方式" prop="contact" class="span-2">
            <el-input
              v-model="form.contact"
              maxlength="100"
              placeholder="微信、手机号，或者「放在图书馆服务台」这类位置"
            />
          </el-form-item>

          <el-form-item label="详细描述" prop="description" class="span-2">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="5"
              maxlength="400"
              show-word-limit
              placeholder="写清楚颜色、特征、有什么标记，越具体越容易被认出来"
            />
          </el-form-item>

          <el-form-item label="照片（选填，最多 3 张）" class="span-2">
            <el-upload
              v-model:file-list="fileList"
              list-type="picture-card"
              :auto-upload="false"
              :limit="3"
              accept="image/jpeg,image/png,image/webp"
              :on-change="handleFileChange"
              :on-exceed="handleExceed"
              class="photo-upload"
            >
              <el-icon><Plus /></el-icon>
            </el-upload>
          </el-form-item>
        </div>

        <div class="submit-bar">
          <p class="submit-tip">图片单张不超过 2MB，支持 JPG、PNG、WebP。</p>
          <el-button type="primary" size="large" :loading="saving" @click="submit">
            把启事贴上去
          </el-button>
        </div>
      </el-form>
    </section>

    <section v-else class="success-card">
      <p class="success-eyebrow">贴好了</p>
      <h2>{{ submitted.type === 'lost' ? '已经帮你广播出去了' : '谢谢你，失主会看到的' }}</h2>
      <p class="success-title">
        <span class="num">#{{ submitted.id }}</span>
        {{ submitted.title }}
      </p>
      <p class="success-sub">
        别人在首页输入「{{ submitted.category }}」或物品名称，就能搜到这一条。有人给你发私信，会出现在「我的私信」里。
      </p>
      <div class="success-actions">
        <el-button size="large" @click="writeAnother">再贴一条</el-button>
        <el-button size="large" @click="goMine">去我的启事</el-button>
        <el-button type="primary" size="large" @click="goHome">去公告栏看看</el-button>
      </div>
    </section>

    <ConfettiBurst ref="confetti" />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, computed } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { Plus, QuestionFilled, Box } from '@element-plus/icons-vue';
import ConfettiBurst from '../components/ConfettiBurst.vue';
import { createPost, fetchMeta } from '../api';
import { auth } from '../stores/auth';

const router = useRouter();
const formRef = ref(null);
const confetti = ref(null);
const saving = ref(false);
const categories = ref([]);
const fileList = ref([]);
const submitted = ref(null);

const initial = computed(() => {
  const name = (auth.user && auth.user.nickname) || '?';
  return name.slice(0, 1).toUpperCase();
});

const form = reactive({
  type: 'lost',
  title: '',
  category: '',
  location: '',
  happenedAt: '',
  description: '',
  contact: ''
});

const rules = {
  title: [
    { required: true, message: '先给启事起个标题', trigger: 'blur' },
    { min: 2, max: 60, message: '标题写 2 到 60 个字', trigger: 'blur' }
  ],
  category: [{ required: true, message: '选一个物品分类', trigger: 'change' }],
  location: [{ required: true, message: '写清楚地点，别人好找', trigger: 'blur' }],
  contact: [{ required: true, message: '留个联系方式，不然没法联系你', trigger: 'blur' }],
  description: [
    { required: true, message: '描述一下东西的样子', trigger: 'blur' },
    { min: 6, max: 400, message: '描述写 6 到 400 个字', trigger: 'blur' }
  ]
};

function handleFileChange(file) {
  const size = file.size || 0;
  if (size > 2 * 1024 * 1024) {
    ElMessage.warning('这张图超过 2MB 了，换一张小一点的');
    fileList.value = fileList.value.filter((item) => item.uid !== file.uid);
  }
}

function handleExceed() {
  ElMessage.warning('最多放 3 张图片');
}

async function submit() {
  if (!formRef.value) return;
  try {
    await formRef.value.validate();
  } catch {
    return;
  }

  saving.value = true;
  try {
    const created = await createPost(
      {
        type: form.type,
        title: form.title,
        category: form.category,
        location: form.location,
        happenedAt: form.happenedAt || '',
        description: form.description,
        contact: form.contact
      },
      fileList.value
    );
    submitted.value = created;
    if (confetti.value) confetti.value.burst();
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    saving.value = false;
  }
}

function writeAnother() {
  submitted.value = null;
  fileList.value = [];
  formRef.value.resetFields();
  form.type = 'lost';
  form.happenedAt = '';
}

function goHome() {
  router.push('/');
}

function goMine() {
  router.push('/mine');
}

onMounted(async () => {
  try {
    const meta = await fetchMeta();
    categories.value = meta.categories;
  } catch (err) {
    ElMessage.error(err.message);
  }
});
</script>

<style scoped>
.new-page {
  max-width: 940px;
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
  font-size: clamp(26px, 3.4vw, 38px);
  line-height: 1.32;
}

.page-sub {
  margin-top: 12px;
  font-size: 14px;
  line-height: 1.8;
  color: var(--lf-ink-soft);
}

.identity-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 26px;
  padding: 12px 16px;
  border-radius: 14px;
  background: var(--lf-brand-soft);
  border: 1px dashed #ffc9b3;
}

.id-avatar {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--lf-brand);
  color: #fff;
  font-size: 14px;
  font-weight: 800;
}

.id-text {
  flex: 1;
  min-width: 0;
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--lf-ink-soft);
}

.id-text strong {
  color: var(--lf-ink);
  font-weight: 700;
}

.id-text em {
  display: block;
  font-style: normal;
  font-size: 11.5px;
  color: #a26a52;
}

.id-link {
  flex-shrink: 0;
  border: 1px solid #ffc9b3;
  background: #fff;
  border-radius: 999px;
  padding: 6px 13px;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--lf-brand-deep);
  cursor: pointer;
  transition: background 0.18s ease;
  white-space: nowrap;
}

.id-link:hover {
  background: #fff6f0;
}

.form-card {
  margin-top: 18px;
  padding: 26px 28px 28px;
  background: var(--lf-surface);
  border: 1px solid var(--lf-line);
  border-radius: var(--lf-radius-lg);
  box-shadow: var(--lf-shadow);
}

.type-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-bottom: 28px;
}

.type-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
  text-align: left;
  border: 1.5px solid var(--lf-line);
  border-radius: 14px;
  background: var(--lf-paper);
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.22s ease, background 0.22s ease, transform 0.22s ease,
    box-shadow 0.22s ease;
}

.type-card:hover {
  transform: translateY(-2px);
}

.type-ico {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  flex-shrink: 0;
  border-radius: 12px;
  background: #fff;
  font-size: 20px;
  color: var(--lf-ink-faint);
  transition: color 0.22s ease, background 0.22s ease;
}

.type-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.type-text strong {
  font-size: 15px;
  font-weight: 700;
  color: var(--lf-ink);
}

.type-text em {
  font-style: normal;
  font-size: 12px;
  line-height: 1.5;
  color: var(--lf-ink-faint);
}

.type-card.lost.active {
  border-color: var(--lf-brand);
  background: var(--lf-brand-soft);
  box-shadow: 0 0 0 4px rgba(255, 106, 61, 0.1);
}

.type-card.lost.active .type-ico {
  background: var(--lf-brand);
  color: #fff;
}

.type-card.found.active {
  border-color: var(--lf-return);
  background: var(--lf-return-soft);
  box-shadow: 0 0 0 4px rgba(15, 174, 134, 0.1);
}

.type-card.found.active .type-ico {
  background: var(--lf-return);
  color: #fff;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 20px;
}

.span-2 {
  grid-column: 1 / -1;
}

.notice-form :deep(.el-form-item__label) {
  padding-bottom: 5px;
  font-size: 13px;
  font-weight: 600;
  color: var(--lf-ink);
}

.notice-form :deep(.el-form-item) {
  margin-bottom: 18px;
}

.photo-upload :deep(.el-upload--picture-card) {
  border-radius: 12px;
  border-color: var(--lf-line);
  background: var(--lf-paper);
}

.photo-upload :deep(.el-upload-list--picture-card .el-upload-list__item) {
  border-radius: 12px;
}

.submit-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 8px;
  padding-top: 20px;
  border-top: 1px dashed var(--lf-line);
}

.submit-tip {
  font-size: 12px;
  color: var(--lf-ink-faint);
}

.success-card {
  position: relative;
  margin-top: 34px;
  padding: 40px 40px 34px;
  background: var(--lf-surface);
  border: 1px solid var(--lf-line);
  border-radius: var(--lf-radius-lg);
  box-shadow: var(--lf-shadow-lift);
  animation: pop-in 0.42s cubic-bezier(0.2, 0.9, 0.3, 1.2) both;
}

.success-card::before {
  content: '';
  position: absolute;
  top: -12px;
  left: 48px;
  width: 96px;
  height: 26px;
  background: var(--lf-tape);
  transform: rotate(-2.5deg);
  border-left: 1px dashed rgba(255, 255, 255, 0.7);
  border-right: 1px dashed rgba(255, 255, 255, 0.7);
}

@keyframes pop-in {
  from {
    transform: scale(0.94) translateY(12px);
  }
  to {
    transform: scale(1) translateY(0);
  }
}

.success-eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.22em;
  color: var(--lf-return-deep);
}

.success-card h2 {
  margin-top: 10px;
  font-size: 24px;
}

.success-title {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 18px;
  padding: 14px 16px;
  background: var(--lf-paper);
  border-radius: 10px;
  font-size: 15px;
  font-weight: 700;
}

.success-title .num {
  font-size: 12px;
  font-weight: 700;
  color: var(--lf-brand-deep);
  font-variant-numeric: tabular-nums;
}

.success-sub {
  margin-top: 12px;
  font-size: 13.5px;
  color: var(--lf-ink-soft);
}

.success-actions {
  display: flex;
  gap: 12px;
  margin-top: 26px;
}

@media (max-width: 700px) {
  .new-page {
    padding: 30px 16px 56px;
  }

  .form-card {
    padding: 20px 18px 22px;
  }

  .type-cards,
  .form-grid {
    grid-template-columns: 1fr;
  }

  .span-2 {
    grid-column: auto;
  }

  .submit-bar {
    flex-direction: column;
    align-items: stretch;
  }

  .submit-bar .el-button {
    width: 100%;
  }
}
</style>
