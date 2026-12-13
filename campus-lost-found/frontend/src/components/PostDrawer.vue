<template>
  <el-drawer
    v-model="visible"
    :with-header="false"
    size="460px"
    class="post-drawer"
    append-to-body
  >
    <div v-if="post" class="drawer-body">
      <header class="drawer-head">
        <span class="type-badge" :class="post.type">
          {{ post.type === 'lost' ? '有人在找' : '有人捡到' }}
        </span>
        <button class="close-btn" type="button" aria-label="关闭" @click="visible = false">
          <el-icon><Close /></el-icon>
        </button>
      </header>

      <div class="title-block">
        <h2 class="drawer-title">{{ post.title }}</h2>
        <p class="byline">
          <span v-if="post.authorName">由 {{ post.authorName }} 发布</span>
          <span v-else>早期示例启事</span>
          <span class="byline-id">#{{ post.id }}</span>
        </p>
      </div>

      <div v-if="post.status === 'closed'" class="resolved-line">
        <span class="stamp">已找回</span>
        <span>这条启事已经解决，东西还给主人了。</span>
      </div>

      <div v-if="post.images && post.images.length" class="photo-grid">
        <el-image
          v-for="(img, i) in post.images"
          :key="img"
          :src="imageUrl(img)"
          :preview-src-list="post.images.map(imageUrl)"
          :initial-index="i"
          fit="cover"
          class="photo"
          preview-teleported
        />
      </div>

      <p class="drawer-desc">{{ post.description }}</p>

      <dl class="detail-list">
        <div>
          <dt>物品分类</dt>
          <dd>{{ post.category }}</dd>
        </div>
        <div>
          <dt>{{ post.type === 'lost' ? '丢失地点' : '捡到地点' }}</dt>
          <dd>{{ post.location }}</dd>
        </div>
        <div>
          <dt>{{ post.type === 'lost' ? '丢失时间' : '捡到时间' }}</dt>
          <dd>{{ post.happenedAt ? formatDateTime(post.happenedAt) : '没写具体时间' }}</dd>
        </div>
        <div>
          <dt>发布时间</dt>
          <dd>{{ formatDateTime(post.createdAt) }}</dd>
        </div>
      </dl>

      <section class="contact-box" :class="{ locked: post.contactLocked }">
        <p class="contact-label">联系方式</p>

        <template v-if="post.contactLocked">
          <div class="locked-body">
            <el-icon class="lock-ico"><Lock /></el-icon>
            <p class="locked-text">登录之后才看得到对方的微信或电话。</p>
          </div>
          <el-button type="primary" size="default" class="lock-btn" @click="goLogin">
            登录后查看
          </el-button>
        </template>

        <template v-else>
          <div class="contact-row">
            <span class="contact-value">{{ post.contact }}</span>
            <el-button text type="primary" @click="copyContact">
              <el-icon><CopyDocument /></el-icon>
              复制
            </el-button>
          </div>
          <p class="contact-tip">联系时提一下启事编号 #{{ post.id }}，对方好认。</p>
        </template>
      </section>

      <section v-if="canMessage" class="msg-box">
        <button v-if="!msgOpen" type="button" class="msg-open" @click="openMsgForm">
          <el-icon><ChatDotRound /></el-icon>
          给 {{ post.authorName }} 发站内私信
        </button>

        <div v-else class="msg-form">
          <textarea
            v-model="msgDraft"
            class="msg-input"
            rows="3"
            maxlength="300"
            placeholder="说说你看到的东西有什么特征，对方才好确认。"
          ></textarea>
          <div class="msg-actions">
            <span class="msg-count">{{ msgDraft.length }}/300</span>
            <button type="button" class="msg-cancel" @click="msgOpen = false">算了</button>
            <button
              type="button"
              class="msg-send"
              :disabled="sendingMsg || !msgDraft.trim()"
              @click="sendMessageToList"
            >
              {{ sendingMsg ? '发送中' : '发出去' }}
            </button>
          </div>
        </div>
      </section>

      <p v-if="!auth.user" class="login-hint">浏览不用登录，但联系人和发私信需要自己的账号。</p>

      <div class="drawer-foot">
        <template v-if="post.isMine">
          <el-button
            v-if="post.status === 'open'"
            type="success"
            size="large"
            :loading="saving"
            class="resolve-btn"
            @click="markResolved"
          >
            {{ post.type === 'lost' ? '东西找回来了' : '失主已经领走了' }}
          </el-button>
          <el-button v-else size="large" class="resolve-btn" :loading="saving" @click="markOpen">
            重新挂回公告栏
          </el-button>
          <el-button text class="del-btn" @click="removeMine">
            <el-icon><Delete /></el-icon>
            删掉这条启事
          </el-button>
          <span class="view-count">{{ post.views }} 次查看 · 这是你发的启事</span>
        </template>

        <template v-else>
          <p v-if="post.status === 'closed'" class="foot-note">这条已归档，不用再处理了。</p>
          <span class="view-count">{{ post.views }} 次查看</span>
        </template>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Close, CopyDocument, Lock, ChatDotRound, Delete } from '@element-plus/icons-vue';
import { updatePostStatus, deletePost, sendMessage, imageUrl } from '../api';
import { auth } from '../stores/auth';
import { formatDateTime } from '../utils/format';

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  post: { type: Object, default: null }
});

const emit = defineEmits(['update:modelValue', 'updated', 'deleted']);

const route = useRoute();
const router = useRouter();

const saving = ref(false);
const msgOpen = ref(false);
const msgDraft = ref('');
const sendingMsg = ref(false);

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
});

// 作者已经存在、不是自己、也登录了，才能发私信
const canMessage = computed(() => {
  const post = props.post;
  return Boolean(post && auth.user && post.authorId && !post.isMine);
});

watch(
  () => props.modelValue,
  (open) => {
    if (!open) {
      saving.value = false;
      msgOpen.value = false;
      msgDraft.value = '';
      sendingMsg.value = false;
    }
  }
);

async function copyContact() {
  if (!props.post || !props.post.contact) return;
  try {
    await navigator.clipboard.writeText(props.post.contact);
    ElMessage.success('联系方式复制好了');
  } catch {
    ElMessage.info(`联系方式：${props.post.contact}`);
  }
}

function goLogin() {
  router.push({ path: '/login', query: { redirect: route.fullPath } });
}

function openMsgForm() {
  if (!auth.user) {
    goLogin();
    return;
  }
  msgOpen.value = true;
}

async function sendMessageToList() {
  const text = msgDraft.value.trim();
  if (!text || !props.post) return;
  sendingMsg.value = true;
  try {
    await sendMessage({ postId: props.post.id, content: text });
    msgDraft.value = '';
    msgOpen.value = false;
    ElMessage.success('私信发出去了，对方在「我的私信」里能看到');
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    sendingMsg.value = false;
  }
}

async function changeStatus(status) {
  if (!props.post) return;
  saving.value = true;
  try {
    const updated = await updatePostStatus(props.post.id, status);
    ElMessage.success(status === 'closed' ? '已标记为找回' : '又挂回公告栏了');
    emit('updated', updated);
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    saving.value = false;
  }
}

function markResolved() {
  changeStatus('closed');
}

function markOpen() {
  changeStatus('open');
}

async function removeMine() {
  if (!props.post) return;
  try {
    await ElMessageBox.confirm('删掉这条启事？相关私信也会一起清掉。', '确认删除', {
      confirmButtonText: '删掉',
      cancelButtonText: '再想想',
      type: 'warning'
    });
  } catch {
    return;
  }
  try {
    const id = props.post.id;
    await deletePost(id);
    ElMessage.success('删好了');
    visible.value = false;
    emit('deleted', id);
  } catch (err) {
    ElMessage.error(err.message);
  }
}
</script>

<style scoped>
.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 4px 2px 12px;
  height: 100%;
  overflow-y: auto;
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.type-badge {
  display: inline-flex;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.type-badge.lost {
  background: var(--lf-brand-soft);
  color: var(--lf-brand-deep);
}

.type-badge.found {
  background: var(--lf-return-soft);
  color: var(--lf-return-deep);
}

.close-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: 1px solid var(--lf-line);
  border-radius: 10px;
  background: transparent;
  color: var(--lf-ink-soft);
  cursor: pointer;
  transition: background 0.2s ease, color 0.2s ease;
}

.close-btn:hover {
  background: var(--lf-paper-deep);
  color: var(--lf-ink);
}

.title-block {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.drawer-title {
  font-size: 23px;
  line-height: 1.35;
}

.byline {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: var(--lf-ink-faint);
}

.byline-id {
  font-variant-numeric: tabular-nums;
}

.resolved-line {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--lf-return-soft);
  color: var(--lf-return-deep);
  font-size: 13px;
}

.photo-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.photo {
  width: 100%;
  aspect-ratio: 1;
  border-radius: 10px;
  overflow: hidden;
  background: var(--lf-paper-deep);
}

.drawer-desc {
  font-size: 14px;
  line-height: 1.85;
  color: var(--lf-ink-soft);
  white-space: pre-wrap;
  word-break: break-word;
}

.detail-list {
  display: grid;
  gap: 0;
  margin: 0;
  border: 1px solid var(--lf-line);
  border-radius: var(--lf-radius);
  overflow: hidden;
  background: var(--lf-surface);
}

.detail-list div {
  display: flex;
  gap: 12px;
  padding: 11px 14px;
  font-size: 13px;
}

.detail-list div + div {
  border-top: 1px dashed var(--lf-line);
}

.detail-list dt {
  flex: 0 0 76px;
  color: var(--lf-ink-faint);
}

.detail-list dd {
  margin: 0;
  color: var(--lf-ink);
  font-weight: 600;
}

.contact-box {
  padding: 16px 18px;
  border-radius: var(--lf-radius);
  background: var(--lf-brand-soft);
  border: 1px dashed #ffc9b3;
}

.contact-box.locked {
  background: var(--lf-paper-deep);
  border-color: #d9d0c1;
}

.contact-label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--lf-brand-deep);
}

.contact-box.locked .contact-label {
  color: #8a7f6d;
}

.contact-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 6px;
}

.contact-value {
  font-size: 17px;
  font-weight: 700;
  color: var(--lf-ink);
  word-break: break-all;
}

.contact-tip {
  margin-top: 8px;
  font-size: 12px;
  color: #a26a52;
}

.locked-body {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 9px;
}

.lock-ico {
  font-size: 17px;
  color: #a0968a;
}

.locked-text {
  font-size: 13px;
  color: #6f6455;
}

.lock-btn {
  width: 100%;
  margin-top: 12px;
}

.msg-box {
  border-top: 1px dashed var(--lf-line);
  padding-top: 16px;
}

.msg-open {
  width: 100%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: 1.5px dashed var(--lf-brand);
  border-radius: 12px;
  padding: 12px 0;
  background: #fff;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--lf-brand-deep);
  cursor: pointer;
  transition: background 0.2s ease, transform 0.18s ease;
}

.msg-open:hover {
  background: var(--lf-brand-soft);
  transform: translateY(-1px);
}

.msg-form {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.msg-input {
  border: 1.5px solid var(--lf-line);
  border-radius: 11px;
  padding: 10px 12px;
  font-family: inherit;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--lf-ink);
  outline: none;
  resize: none;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.msg-input:focus {
  border-color: var(--lf-brand);
  box-shadow: 0 0 0 4px rgba(255, 106, 61, 0.12);
}

.msg-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.msg-count {
  margin-right: auto;
  font-size: 11.5px;
  color: var(--lf-ink-faint);
}

.msg-cancel {
  border: 0;
  background: transparent;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--lf-ink-faint);
  cursor: pointer;
}

.msg-send {
  border: 0;
  border-radius: 9px;
  padding: 8px 18px;
  background: var(--lf-brand);
  color: #fff;
  font-family: inherit;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.2s ease;
}

.msg-send:hover:not(:disabled) {
  background: var(--lf-brand-deep);
}

.msg-send:disabled {
  opacity: 0.55;
  cursor: default;
}

.login-hint {
  margin: 0;
  text-align: center;
  font-size: 12px;
  color: var(--lf-ink-faint);
}

.drawer-foot {
  margin-top: auto;
  padding-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: stretch;
}

.resolve-btn {
  width: 100%;
}

.del-btn {
  color: #c1373c;
  font-size: 12.5px;
}

.foot-note {
  text-align: center;
  font-size: 13px;
  color: var(--lf-ink-faint);
  padding: 8px 0;
}

.view-count {
  text-align: center;
  font-size: 12px;
  color: var(--lf-ink-faint);
}

@media (max-width: 720px) {
  :deep(.post-drawer) {
    width: 92% !important;
  }

  .drawer-title {
    font-size: 20px;
  }
}
</style>

<style>
.post-drawer .el-drawer__body {
  padding: 20px 22px 16px;
  background: var(--lf-paper);
  display: flex;
}
</style>
