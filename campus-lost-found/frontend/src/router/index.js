import { createRouter, createWebHistory } from 'vue-router';
import HomeView from '../views/HomeView.vue';
import NewPostView from '../views/NewPostView.vue';
import LoginView from '../views/LoginView.vue';
import MyPostsView from '../views/MyPostsView.vue';
import MessageView from '../views/MessageView.vue';
import { auth, loadMe } from '../stores/auth';

const routes = [
  { path: '/', name: 'home', component: HomeView, meta: { nav: '搜启事' } },
  {
    path: '/new',
    name: 'new-post',
    component: NewPostView,
    meta: { nav: '贴启事', requiresAuth: true }
  },
  { path: '/login', name: 'login', component: LoginView, meta: { nav: '登录' } },
  {
    path: '/mine',
    name: 'my-posts',
    component: MyPostsView,
    meta: { nav: '我的启事', requiresAuth: true }
  },
  {
    path: '/messages',
    name: 'messages',
    component: MessageView,
    meta: { nav: '私信', requiresAuth: true }
  },
  { path: '/:pathMatch(.*)*', redirect: '/' }
];

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition;
    return { top: 0 };
  }
});

// 只有贴启事、我的启事、私信要登录；浏览公告栏随便看
router.beforeEach(async (to) => {
  if (!to.meta.requiresAuth) return true;
  if (!auth.token) {
    return { path: '/login', query: { redirect: to.fullPath } };
  }
  if (!auth.user) await loadMe();
  if (!auth.user) {
    return { path: '/login', query: { redirect: to.fullPath } };
  }
  return true;
});

export default router;
