<template>
  <div class="msg-page">
    <header class="page-head">
      <p class="eyebrow">MESSAGES · 站内私信</p>
      <h1>有人给你的启事留言。</h1>
      <p class="page-sub">私信只在站内走，对方的真实号码不会直接摊开。</p>
    </header>

    <div class="msg-shell">
      <aside class="conv-pane">
        <div class="conv-head">
          <span>会话</span>
          <span v-if="unreadTotal" class="conv-unread">{{ unreadTotal }} 条未读</span>
        </div>

        <div v-if="loadingConv" class="conv-skeleton">
          <div v-for="n in 3" :key="n" class="sk-line"></div>
        </div>

        <ul v-else-if="conversations.length" class="conv-list">
          <li
            v-for="conv in conversations"
            :key="`${conv.postId}-${conv.peerId}`"
            class="conv-item"
            :class="{ active: isActive(conv), unread: conv.unread > 0 }"
            @click="openConv(conv)"
          >
            <div class="conv-avatar" :class="conv.postType">
              {{ conv.peerName.slice(0, 1) }}
            </div>
            <div class="conv-body">
              <p class="conv-title">
                <strong>{{ conv.peerName }}</strong>
                <span class="conv-time">{{ timeAgo(conv.lastAt) }}</span>
              </p>
              <p class="conv-post">{{ conv.postTitle }}</p>
              <p class="conv-last">{{ conv.lastContent }}</p>
            </div>
            <span v-if="conv.unread" class="conv-badge">{{ conv.unread }}</span>
          </li>
        </ul>

        <div v-else class="conv-empty">
          <p>还没有人给你留言</p>
          <span>等有人对你的启事感兴趣，这里就会有动静。</span>
        </div>
      </aside>

      <section class="chat-pane">
        <template v-if="active">
          <header class="chat-head">
            <div>
              <p class="chat-peer">
                {{ active.peerName }}
                <span class="chat-rel">和你在聊「{{ active.postTitle }}」</span>
              </p>
              <p class="chat-hint">说清楚东西的样子，别一上来就转钱。</p>
            </div>
            <button type="button" class="chat-link" @click="goPost">看看这条启事</button>
          </header>

          <div ref="scroller" class="chat-body">
            <div v-if="loadingThread" class="chat-loading">读消息中…</div>
            <template v-else>
              <p v-for="msg in messages" :key="msg.id" class="bubble-wrap" :class="{ mine: msg.fromUserId === meId }">
                <span class="bubble">{{ msg.content }}</span>
                <span class="bubble-time">{{ timeOnly(msg.createdAt) }}</span>
              </p>
            </template>
          </div>

          <footer class="chat-foot">
            <textarea
              v-model="draft"
              class="chat-input"
              rows="3"
              maxlength="300"
              placeholder="写点什么，按 Ctrl + Enter 发出去"
              @keydown.ctrl.enter.prevent="send"
            ></textarea>
            <div class="chat-send">
              <span class="count">{{ draft.length }}/300</span>
              <button
                type="button"
                class="send-btn"
                :disabled="sending || !draft.trim()"
                @click="send"
              >
                {{ sending ? '发送中' : '发出去' }}
              </button>
            </div>
          </footer>
        </template>

        <div v-else class="chat-empty">
          <div class="empty-sticker" aria-hidden="true">选一个会话</div>
          <p class="empty-title">左边列着所有往来</p>
          <p class="empty-sub">点开一条，就能接着聊。</p>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { fetchConversations, fetchThread, sendMessage } from '../api';
import { auth } from '../stores/auth';
import { timeAgo, timeOnly } from '../utils/format';

const route = useRoute();
const router = useRouter();

const conversations = ref([]);
const loadingConv = ref(true);
const active = ref(null);
const messages = ref([]);
const loadingThread = ref(false);
const draft = ref('');
const sending = ref(false);
const scroller = ref(null);

const meId = computed(() => auth.user && auth.user.id);

const unreadTotal = computed(() =>
  conversations.value.reduce((sum, conv) => sum + (conv.unread || 0), 0)
);

const postFilter = computed(() => Number(route.query.postId) || 0);

function isActive(conv) {
  return active.value && active.value.postId === conv.postId && active.value.peerId === conv.peerId;
}

async function loadConversations({ autoPick = false } = {}) {
  loadingConv.value = true;
  try {
    const data = await fetchConversations();
    let items = data.items;
    if (postFilter.value) {
      items = items.filter((conv) => conv.postId === postFilter.value);
    }
    conversations.value = items;
    if (items.length && (autoPick || !active.value)) {
      openConv(items[0]);
    }
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    loadingConv.value = false;
  }
}

async function openConv(conv) {
  active.value = { ...conv };
  loadingThread.value = true;
  try {
    const data = await fetchThread(conv.postId, conv.peerId);
    messages.value = data.messages;
    if (data.peer && data.peer.nickname) {
      active.value.peerName = data.peer.nickname;
    }
    conv.unread = 0;
    window.dispatchEvent(new Event('lf:refresh-unread'));
    await nextTick();
    scrollToBottom();
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    loadingThread.value = false;
  }
}

function scrollToBottom() {
  if (!scroller.value) return;
  scroller.value.scrollTop = scroller.value.scrollHeight;
}

async function send() {
  const text = draft.value.trim();
  if (!text || !active.value) return;

  sending.value = true;
  try {
    const created = await sendMessage({
      postId: active.value.postId,
      toUserId: active.value.peerId,
      content: text
    });
    messages.value.push(created);
    draft.value = '';
    const conv = conversations.value.find(
      (x) => x.postId === active.value.postId && x.peerId === active.value.peerId
    );
    if (conv) {
      conv.lastContent = text;
      conv.lastAt = created.createdAt;
    }
    await nextTick();
    scrollToBottom();
  } catch (err) {
    ElMessage.error(err.message);
  } finally {
    sending.value = false;
  }
}

function goPost() {
  if (!active.value) return;
  router.push({ path: '/', query: { post: String(active.value.postId) } });
}

onMounted(() => loadConversations({ autoPick: true }));
</script>

<style scoped>
.msg-page {
  max-width: 1080px;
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

.msg-shell {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 20px;
  margin-top: 30px;
  height: 560px;
}

/* ---------- 左：会话列表 ---------- */
.conv-pane {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--lf-surface);
  border: 1px solid var(--lf-line);
  border-radius: var(--lf-radius-lg);
  box-shadow: var(--lf-shadow);
  overflow: hidden;
}

.conv-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 15px 18px;
  border-bottom: 1px solid var(--lf-line);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--lf-ink-soft);
}

.conv-unread {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--lf-brand-deep);
  letter-spacing: 0;
}

.conv-skeleton {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sk-line {
  height: 54px;
  border-radius: 10px;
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

.conv-list {
  flex: 1;
  margin: 0;
  padding: 8px;
  list-style: none;
  overflow-y: auto;
}

.conv-item {
  position: relative;
  display: flex;
  gap: 10px;
  padding: 11px 10px;
  border-radius: 12px;
  cursor: pointer;
  transition: background 0.18s ease, transform 0.18s ease;
}

.conv-item:hover {
  background: var(--lf-paper);
  transform: translateX(2px);
}

.conv-item.active {
  background: var(--lf-brand-soft);
}

.conv-avatar {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 800;
  color: #fff;
  background: var(--lf-brand);
}

.conv-avatar.found {
  background: var(--lf-return);
}

.conv-body {
  flex: 1;
  min-width: 0;
}

.conv-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 13px;
}

.conv-title strong {
  font-weight: 700;
}

.conv-time {
  margin-left: auto;
  font-size: 11px;
  color: var(--lf-ink-faint);
}

.conv-post {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--lf-brand-deep);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conv-last {
  margin-top: 3px;
  font-size: 12px;
  color: var(--lf-ink-faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conv-badge {
  position: absolute;
  right: 10px;
  bottom: 10px;
  min-width: 17px;
  height: 17px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--lf-brand);
  color: #fff;
  font-size: 10.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.conv-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 24px;
  text-align: center;
}

.conv-empty p {
  font-size: 14px;
  font-weight: 700;
}

.conv-empty span {
  font-size: 12.5px;
  color: var(--lf-ink-faint);
  line-height: 1.7;
}

/* ---------- 右：聊天区 ---------- */
.chat-pane {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--lf-surface);
  border: 1px solid var(--lf-line);
  border-radius: var(--lf-radius-lg);
  box-shadow: var(--lf-shadow);
  overflow: hidden;
}

.chat-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 15px 20px;
  border-bottom: 1px solid var(--lf-line);
  background: linear-gradient(180deg, var(--lf-paper), rgba(255, 255, 255, 0));
}

.chat-peer {
  font-size: 15px;
  font-weight: 800;
}

.chat-rel {
  margin-left: 8px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--lf-brand-deep);
}

.chat-hint {
  margin-top: 5px;
  font-size: 11.5px;
  color: var(--lf-ink-faint);
}

.chat-link {
  flex-shrink: 0;
  border: 1px dashed var(--lf-line);
  background: transparent;
  border-radius: 999px;
  padding: 5px 12px;
  font-family: inherit;
  font-size: 12px;
  color: var(--lf-ink-soft);
  cursor: pointer;
  transition: all 0.18s ease;
}

.chat-link:hover {
  border-style: solid;
  border-color: var(--lf-brand);
  color: var(--lf-brand-deep);
  background: var(--lf-brand-soft);
}

.chat-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background-image: radial-gradient(rgba(23, 35, 59, 0.05) 1px, transparent 1px);
  background-size: 18px 18px;
}

.chat-loading {
  margin: auto;
  font-size: 12.5px;
  color: var(--lf-ink-faint);
}

.bubble-wrap {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  max-width: 74%;
}

.bubble-wrap.mine {
  align-self: flex-end;
  align-items: flex-end;
}

.bubble {
  padding: 10px 14px;
  border-radius: 14px;
  border-bottom-left-radius: 4px;
  background: #fff;
  border: 1px solid var(--lf-line);
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--lf-ink);
  word-break: break-word;
  box-shadow: 0 3px 10px -8px rgba(23, 35, 59, 0.6);
}

.bubble-wrap.mine .bubble {
  border: 0;
  border-bottom-left-radius: 14px;
  border-bottom-right-radius: 4px;
  background: var(--lf-brand);
  color: #fff;
}

.bubble-time {
  font-size: 10.5px;
  color: var(--lf-ink-faint);
  padding: 0 4px;
}

.chat-foot {
  border-top: 1px solid var(--lf-line);
  padding: 12px 16px 14px;
  background: var(--lf-paper);
}

.chat-input {
  width: 100%;
  box-sizing: border-box;
  border: 1.5px solid var(--lf-line);
  border-radius: 11px;
  background: #fff;
  padding: 10px 12px;
  font-family: inherit;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--lf-ink);
  outline: none;
  resize: none;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.chat-input:focus {
  border-color: var(--lf-brand);
  box-shadow: 0 0 0 4px rgba(255, 106, 61, 0.12);
}

.chat-send {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 9px;
}

.count {
  font-size: 11.5px;
  color: var(--lf-ink-faint);
  font-variant-numeric: tabular-nums;
}

.send-btn {
  border: 0;
  border-radius: 10px;
  padding: 9px 22px;
  background: var(--lf-brand);
  color: #fff;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.2s ease, transform 0.16s ease;
}

.send-btn:hover:not(:disabled) {
  background: var(--lf-brand-deep);
}

.send-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.send-btn:disabled {
  opacity: 0.55;
  cursor: default;
}

.chat-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  position: relative;
  padding: 30px;
  text-align: center;
}

.empty-sticker {
  padding: 9px 18px;
  border-radius: 8px;
  background: var(--lf-accent);
  color: #6b5530;
  font-size: 13px;
  font-weight: 800;
  transform: rotate(-3deg);
  box-shadow: 0 10px 20px -14px rgba(23, 35, 59, 0.6);
  margin-bottom: 6px;
}

.empty-title {
  font-size: 16px;
  font-weight: 800;
}

.empty-sub {
  font-size: 12.5px;
  color: var(--lf-ink-faint);
}

@media (max-width: 820px) {
  .msg-page {
    padding: 30px 16px 56px;
  }

  .msg-shell {
    grid-template-columns: 1fr;
    height: auto;
  }

  .conv-pane {
    max-height: 280px;
  }

  .chat-pane {
    height: 520px;
  }
}
</style>
