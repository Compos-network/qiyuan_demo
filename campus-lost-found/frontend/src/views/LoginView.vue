<template>
  <div class="auth-page">
    <section class="auth-board">
      <span class="sticker s1" aria-hidden="true">捡到东西</span>
      <span class="sticker s2" aria-hidden="true">丢了东西</span>
      <span class="sticker s3" aria-hidden="true">谢谢你还回来</span>
      <span class="sticker s4" aria-hidden="true">#0426</span>

      <p class="eyebrow">SIGN IN · 留个账号</p>
      <h1>留个账号，<br /><span class="hl">东西才找得回来。</span></h1>
      <p class="board-sub">
        不登录也能逛公告栏。但要贴启事、要看联系方式、要给捡到的人发消息，得先有个自己的账号。
      </p>

      <ul class="perk-list">
        <li>
          <span class="perk-dot"></span>
          启事挂在你的名下，谁发的写得清清楚楚
        </li>
        <li>
          <span class="perk-dot"></span>
          联系方式只给登录的人看，不用满校园传手机号
        </li>
        <li>
          <span class="perk-dot"></span>
          站内私信直接聊，不用先加好友
        </li>
      </ul>
    </section>

    <section class="auth-card">
      <span class="card-tape" aria-hidden="true"></span>

      <div class="mode-switch" role="tablist">
        <span class="switch-pill" :class="mode" aria-hidden="true"></span>
        <button
          type="button"
          role="tab"
          class="mode-btn"
          :class="{ active: mode === 'login' }"
          :aria-selected="mode === 'login'"
          @click="mode = 'login'"
        >
          登录
        </button>
        <button
          type="button"
          role="tab"
          class="mode-btn"
          :class="{ active: mode === 'register' }"
          :aria-selected="mode === 'register'"
          @click="mode = 'register'"
        >
          注册
        </button>
      </div>

      <form class="auth-form" @submit.prevent="submit">
        <label class="field">
          <span class="field-label">用户名</span>
          <input
            v-model="form.username"
            class="field-input"
            type="text"
            autocomplete="username"
            placeholder="3 到 20 位字母、数字或下划线"
            maxlength="20"
          />
        </label>

        <label v-if="mode === 'register'" class="field">
          <span class="field-label">昵称</span>
          <input
            v-model="form.nickname"
            class="field-input"
            type="text"
            placeholder="别人看到的名字，比如「图书馆小王」"
            maxlength="20"
          />
        </label>

        <label class="field">
          <span class="field-label">密码</span>
          <input
            v-model="form.password"
            class="field-input"
            type="password"
            :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
            placeholder="6 到 32 位，别写太简单"
            maxlength="32"
          />
        </label>

        <p v-if="errorText" class="form-error">{{ errorText }}</p>

        <button class="submit-btn" type="submit" :disabled="submitting">
          <span v-if="!submitting">{{ mode === 'login' ? '进去看看' : '开个账号' }}</span>
          <span v-else class="btn-loading">正在处理…</span>
        </button>
      </form>

      <p class="card-foot">
        {{ mode === 'login' ? '还没有账号？' : '已经有账号了？' }}
        <button type="button" class="link-btn" @click="toggleMode">
          {{ mode === 'login' ? '去注册' : '去登录' }}
        </button>
      </p>

      <p v-if="showRedirectTip" class="redirect-tip">登录成功后会回到刚才那个页面</p>
    </section>

    <ConfettiBurst ref="confetti" />
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import ConfettiBurst from '../components/ConfettiBurst.vue';
import { login, register } from '../api';
import { setSession } from '../stores/auth';

const route = useRoute();
const router = useRouter();

const mode = ref('login');
const submitting = ref(false);
const errorText = ref('');
const confetti = ref(null);

const form = reactive({ username: '', password: '', nickname: '' });

const showRedirectTip = computed(() => {
  const to = String(route.query.redirect || '');
  return Boolean(to && to !== '/');
});

function toggleMode() {
  mode.value = mode.value === 'login' ? 'register' : 'login';
  errorText.value = '';
}

function validate() {
  const username = form.username.trim();
  if (!/^[a-zA-Z0-9_]{3,20}$/.test(username)) {
    return '用户名要 3 到 20 位，只能是字母、数字或下划线';
  }
  if (form.password.length < 6 || form.password.length > 32) {
    return '密码写 6 到 32 位';
  }
  if (mode.value === 'register' && form.nickname.trim().length > 20) {
    return '昵称最多 20 个字';
  }
  return '';
}

async function submit() {
  const invalid = validate();
  if (invalid) {
    errorText.value = invalid;
    return;
  }

  errorText.value = '';
  submitting.value = true;
  try {
    const payload = {
      username: form.username.trim(),
      password: form.password
    };
    if (mode.value === 'register') {
      payload.nickname = form.nickname.trim();
    }

    const data = mode.value === 'login' ? await login(payload) : await register(payload);
    setSession(data);

    if (mode.value === 'register') {
      ElMessage.success(`账号建好了，欢迎你，${data.user.nickname}`);
      if (confetti.value) confetti.value.burst();
    } else {
      ElMessage.success(`回来了，${data.user.nickname}`);
    }

    const target = String(route.query.redirect || '/');
    router.replace(target.startsWith('/') ? target : '/');
  } catch (err) {
    errorText.value = err.message;
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.auth-page {
  position: relative;
  max-width: 1080px;
  margin: 0 auto;
  padding: 56px 24px 80px;
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  gap: 44px;
  align-items: center;
}

/* ---------- 左边贴纸区 ---------- */
.auth-board {
  position: relative;
  padding: 6px 0;
}

.auth-board::before {
  content: '';
  position: absolute;
  inset: -30px -40px -30px -30px;
  background-image: repeating-linear-gradient(
    -45deg,
    rgba(255, 210, 63, 0.16) 0 10px,
    transparent 10px 26px
  );
  border-radius: var(--lf-radius-lg);
  z-index: -1;
}

.sticker {
  position: absolute;
  padding: 7px 13px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 700;
  color: #6b5530;
  background: var(--lf-accent);
  box-shadow: 0 6px 14px -8px rgba(23, 35, 59, 0.6);
  animation: drift 6s ease-in-out infinite;
  pointer-events: none;
}

.s1 {
  top: 26px;
  right: 4px;
  --rot: 5deg;
  background: #ffe27a;
  animation-delay: -1s;
}

.s2 {
  top: 128px;
  right: 96px;
  --rot: -6deg;
  background: #b7ecd8;
  color: #10664f;
  animation-delay: -2.6s;
}

.s3 {
  bottom: 96px;
  right: 12px;
  --rot: 3deg;
  background: #ffd9cb;
  color: #a8421f;
  animation-delay: -3.8s;
}

.s4 {
  bottom: 24px;
  left: 8px;
  --rot: -4deg;
  background: #d7e5ff;
  color: #2c4b83;
  animation-delay: -0.6s;
}

@keyframes drift {
  0%,
  100% {
    transform: translateY(0) rotate(var(--rot, 0deg));
  }
  50% {
    transform: translateY(-9px) rotate(calc(var(--rot, 0deg) + 2deg));
  }
}

.eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.2em;
  color: var(--lf-ink-faint);
}

h1 {
  margin-top: 14px;
  font-size: clamp(28px, 3.6vw, 40px);
  line-height: 1.28;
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
  bottom: 3px;
  height: 38%;
  background: rgba(255, 210, 63, 0.66);
  transform: rotate(-0.8deg);
  z-index: -1;
}

.board-sub {
  margin-top: 16px;
  max-width: 420px;
  font-size: 14px;
  line-height: 1.85;
  color: var(--lf-ink-soft);
}

.perk-list {
  margin: 26px 0 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 13px;
  max-width: 440px;
}

.perk-list li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--lf-ink-soft);
}

.perk-dot {
  flex-shrink: 0;
  width: 8px;
  height: 8px;
  margin-top: 6px;
  border-radius: 50%;
  background: var(--lf-brand);
  box-shadow: 0 0 0 3px rgba(255, 106, 61, 0.14);
}

/* ---------- 右边表单 ---------- */
.auth-card {
  position: relative;
  padding: 26px 28px 22px;
  background: var(--lf-surface);
  border: 1px solid var(--lf-line);
  border-radius: var(--lf-radius-lg);
  box-shadow: var(--lf-shadow-lift);
  animation: card-in 0.5s cubic-bezier(0.2, 0.8, 0.3, 1) both;
}

@keyframes card-in {
  from {
    transform: translateY(18px) rotate(-1.2deg);
  }
  to {
    transform: translateY(0) rotate(0);
  }
}

.card-tape {
  position: absolute;
  top: -11px;
  left: 34px;
  width: 86px;
  height: 24px;
  background: var(--lf-tape);
  transform: rotate(-3deg);
  border-left: 1px dashed rgba(255, 255, 255, 0.7);
  border-right: 1px dashed rgba(255, 255, 255, 0.7);
}

.mode-switch {
  position: relative;
  display: grid;
  grid-template-columns: 1fr 1fr;
  padding: 4px;
  background: var(--lf-paper-deep);
  border-radius: 12px;
  gap: 2px;
}

.switch-pill {
  position: absolute;
  top: 4px;
  left: 4px;
  width: calc(50% - 5px);
  height: calc(100% - 8px);
  border-radius: 9px;
  background: var(--lf-surface);
  box-shadow: 0 2px 10px -5px rgba(23, 35, 59, 0.45);
  transition: transform 0.32s cubic-bezier(0.3, 0.9, 0.3, 1);
  pointer-events: none;
}

.switch-pill.register {
  transform: translateX(calc(100% + 2px));
}

.mode-btn {
  position: relative;
  z-index: 1;
  border: 0;
  background: transparent;
  padding: 10px 0;
  font-family: inherit;
  font-size: 14px;
  font-weight: 700;
  color: var(--lf-ink-faint);
  cursor: pointer;
  transition: color 0.24s ease;
}

.mode-btn.active {
  color: var(--lf-ink);
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 22px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.field-label {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--lf-ink);
  letter-spacing: 0.04em;
}

.field-input {
  border: 1.5px solid var(--lf-line);
  border-radius: 11px;
  background: var(--lf-paper);
  padding: 12px 14px;
  font-family: inherit;
  font-size: 14px;
  color: var(--lf-ink);
  outline: none;
  transition: border-color 0.22s ease, box-shadow 0.22s ease, background 0.22s ease;
}

.field-input::placeholder {
  color: #a9afbd;
  font-size: 13px;
}

.field-input:focus {
  border-color: var(--lf-brand);
  background: #fff;
  box-shadow: 0 0 0 4px rgba(255, 106, 61, 0.13);
}

.form-error {
  margin: 0;
  padding: 9px 12px;
  border-radius: 9px;
  background: #fff0f0;
  border: 1px solid #ffd6d6;
  font-size: 12.5px;
  color: #c1373c;
  animation: shake 0.34s ease;
}

@keyframes shake {
  0%,
  100% {
    transform: translateX(0);
  }
  25% {
    transform: translateX(-5px);
  }
  55% {
    transform: translateX(5px);
  }
  80% {
    transform: translateX(-2px);
  }
}

.submit-btn {
  margin-top: 4px;
  border: 0;
  border-radius: 12px;
  padding: 14px 0;
  background: var(--lf-brand);
  color: #fff;
  font-family: inherit;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.02em;
  cursor: pointer;
  transition: background 0.2s ease, transform 0.16s ease, box-shadow 0.2s ease;
  box-shadow: 0 12px 24px -16px rgba(255, 106, 61, 0.9);
}

.submit-btn:hover:not(:disabled) {
  background: var(--lf-brand-deep);
  transform: translateY(-1px);
}

.submit-btn:active:not(:disabled) {
  transform: scale(0.98);
}

.submit-btn:disabled {
  opacity: 0.7;
  cursor: default;
}

.btn-loading {
  font-weight: 600;
  letter-spacing: 0.08em;
  font-size: 13.5px;
}

.card-foot {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--lf-line);
  text-align: center;
  font-size: 13px;
  color: var(--lf-ink-soft);
}

.link-btn {
  border: 0;
  background: transparent;
  font-family: inherit;
  font-size: 13px;
  font-weight: 700;
  color: var(--lf-brand-deep);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.redirect-tip {
  margin: 10px 0 0;
  text-align: center;
  font-size: 12px;
  color: var(--lf-ink-faint);
}

@media (max-width: 860px) {
  .auth-page {
    grid-template-columns: 1fr;
    gap: 32px;
    padding: 36px 20px 60px;
  }

  .auth-board::before {
    inset: -18px -14px;
  }

  .sticker.s2,
  .sticker.s3,
  .sticker.s4 {
    display: none;
  }

  .perk-list {
    margin-top: 20px;
  }
}
</style>
