<template>
  <div class="app-shell">
    <header class="site-header">
      <div class="header-inner">
        <RouterLink to="/" class="brand" aria-label="回到首页">
          <span class="brand-mark" aria-hidden="true"><i class="mark-tape"></i></span>
          <span class="brand-text">
            <strong>失物招领</strong>
            <em>校园公告栏</em>
          </span>
        </RouterLink>

        <nav class="nav" aria-label="主导航">
          <RouterLink
            v-for="item in navItems"
            :key="item.name"
            :to="item.to"
            class="nav-link"
            :class="{ active: route.name === item.name }"
          >
            {{ item.label }}
            <i v-if="item.badge && unread" class="nav-badge">{{ unread > 99 ? '99+' : unread }}</i>
          </RouterLink>
        </nav>

        <div class="user-zone">
          <el-dropdown v-if="auth.user" trigger="click" @command="onCommand">
            <button type="button" class="user-btn">
              <span class="avatar" :style="avatarStyle">{{ initial }}</span>
              <span class="user-name">{{ auth.user.nickname }}</span>
              <el-icon class="caret"><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="mine">我的启事</el-dropdown-item>
                <el-dropdown-item command="messages">
                  我的私信
                  <span v-if="unread" class="menu-badge">{{ unread }}</span>
                </el-dropdown-item>
                <el-dropdown-item command="new">贴一条启事</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>

          <button v-else type="button" class="login-btn" @click="goLogin">登录 / 注册</button>
        </div>
      </div>
    </header>

    <main class="site-main">
      <RouterView />
    </main>

    <footer class="site-footer">
      <p>东西丢了会着急，捡到了记得说一声。</p>
      <p class="footer-meta">数据存在这台电脑的 MySQL 里 · 本地运行</p>
    </footer>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { ArrowDown } from '@element-plus/icons-vue';
import { auth, clearSession, loadMe } from './stores/auth';
import { fetchUnreadCount } from './api';

const route = useRoute();
const router = useRouter();
const unread = ref(0);
let pollTimer = null;

const baseNav = [
  { to: '/', name: 'home', label: '搜启事' },
  { to: '/new', name: 'new-post', label: '贴启事' }
];

const navItems = computed(() => {
  if (!auth.user) return baseNav;
  return [
    ...baseNav,
    { to: '/mine', name: 'my-posts', label: '我的启事' },
    { to: '/messages', name: 'messages', label: '私信', badge: true }
  ];
});

const initial = computed(() => {
  const name = (auth.user && auth.user.nickname) || '?';
  return name.slice(0, 1).toUpperCase();
});

// 用昵称哈希挑一个稳定颜色，头像不会每次刷新就变
const avatarStyle = computed(() => {
  const name = (auth.user && auth.user.nickname) || '';
  let hash = 0;
  for (let i = 0; i < name.length; i += 1) {
    hash = (hash * 31 + name.charCodeAt(i)) % 360;
  }
  const palettes = [
    ['#ff6a3d', '#ffb295'],
    ['#0fae86', '#7fe3c8'],
    ['#4571e6', '#a5bcf7'],
    ['#b05bd6', '#e2b2f5'],
    ['#e0891c', '#ffd08a']
  ];
  const pick = palettes[hash % palettes.length];
  return { background: `linear-gradient(140deg, ${pick[0]}, ${pick[1]})` };
});

async function refreshUnread() {
  if (!auth.user) {
    unread.value = 0;
    return;
  }
  try {
    const data = await fetchUnreadCount();
    unread.value = data.count;
  } catch {
    /* 拉不到就算了，不打扰 */
  }
}

function goLogin() {
  router.push({ path: '/login', query: { redirect: route.fullPath } });
}

function onCommand(command) {
  if (command === 'logout') {
    clearSession();
    unread.value = 0;
    ElMessage.success('已经退出了');
    router.push('/');
    return;
  }
  if (command === 'mine') router.push('/mine');
  if (command === 'messages') router.push('/messages');
  if (command === 'new') router.push('/new');
}

watch(
  () => [route.fullPath, auth.user && auth.user.id],
  () => refreshUnread()
);

// 私信页读完一条会话后，通知顶栏把角标更新掉
function onUnreadEvent() {
  refreshUnread();
}

onMounted(async () => {
  await loadMe();
  refreshUnread();
  pollTimer = setInterval(refreshUnread, 25000);
  window.addEventListener('lf:refresh-unread', onUnreadEvent);
});

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer);
  window.removeEventListener('lf:refresh-unread', onUnreadEvent);
});
</script>

<style scoped>
.app-shell {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.site-header {
  position: sticky;
  top: 0;
  z-index: 30;
  background: rgba(252, 248, 242, 0.88);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--lf-line);
}

.header-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 14px 24px;
  display: flex;
  align-items: center;
  gap: 16px;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.brand-mark {
  position: relative;
  width: 30px;
  height: 30px;
  border-radius: 5px;
  background: var(--lf-accent);
  transform: rotate(-7deg);
  box-shadow: 0 3px 8px -5px rgba(23, 35, 59, 0.6);
  transition: transform 0.25s ease;
}

.brand:hover .brand-mark {
  transform: rotate(3deg) scale(1.04);
}

.mark-tape {
  position: absolute;
  top: -5px;
  left: 7px;
  width: 16px;
  height: 8px;
  background: rgba(255, 255, 255, 0.65);
  border-left: 1px dashed rgba(23, 35, 59, 0.12);
  border-right: 1px dashed rgba(23, 35, 59, 0.12);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.1;
}

.brand-text strong {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.brand-text em {
  font-style: normal;
  font-size: 11px;
  color: var(--lf-ink-faint);
  letter-spacing: 0.14em;
}

.nav {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: 8px;
}

.nav-link {
  position: relative;
  padding: 8px 13px;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 600;
  color: var(--lf-ink-soft);
  white-space: nowrap;
  transition: color 0.2s ease, background 0.2s ease;
}

.nav-link:hover {
  color: var(--lf-ink);
  background: rgba(255, 255, 255, 0.6);
}

.nav-link.active {
  color: var(--lf-brand-deep);
  background: var(--lf-brand-soft);
}

.nav-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 16px;
  margin-left: 4px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--lf-brand);
  color: #fff;
  font-size: 10px;
  font-style: normal;
  font-weight: 700;
  vertical-align: 1px;
}

.user-zone {
  margin-left: auto;
  flex-shrink: 0;
  display: flex;
  align-items: center;
}

.user-btn {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 5px 12px 5px 5px;
  border: 1px solid var(--lf-line);
  border-radius: 999px;
  background: var(--lf-surface);
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.user-btn:hover {
  border-color: #d8cdbb;
  transform: translateY(-1px);
  box-shadow: 0 8px 18px -14px rgba(23, 35, 59, 0.7);
}

.avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 13px;
  font-weight: 800;
}

.user-name {
  max-width: 96px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
  color: var(--lf-ink);
}

.caret {
  font-size: 12px;
  color: var(--lf-ink-faint);
}

.menu-badge {
  margin-left: 6px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--lf-brand);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
}

.login-btn {
  border: 1px solid transparent;
  border-radius: 999px;
  padding: 9px 18px;
  background: var(--lf-ink);
  color: #fff;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.2s ease, transform 0.16s ease;
  white-space: nowrap;
}

.login-btn:hover {
  background: #24334f;
  transform: translateY(-1px);
}

.site-main {
  flex: 1;
  width: 100%;
}

.site-footer {
  border-top: 1px solid var(--lf-line);
  padding: 30px 24px 40px;
  text-align: center;
  color: var(--lf-ink-soft);
  font-size: 13px;
}

.site-footer p + p {
  margin-top: 6px;
}

.footer-meta {
  color: var(--lf-ink-faint);
  font-size: 12px;
}

@media (max-width: 820px) {
  .header-inner {
    padding: 11px 16px;
    gap: 10px;
    flex-wrap: wrap;
  }

  .brand-text em {
    display: none;
  }

  .nav {
    order: 3;
    width: 100%;
    margin-left: 0;
    overflow-x: auto;
    padding-bottom: 2px;
  }

  .nav-link {
    padding: 6px 10px;
    font-size: 13px;
  }

  .user-name {
    display: none;
  }

  .user-btn {
    padding: 4px;
    border: 0;
    background: transparent;
  }

  .caret {
    display: none;
  }

  .login-btn {
    padding: 8px 14px;
    font-size: 13px;
  }
}
</style>
