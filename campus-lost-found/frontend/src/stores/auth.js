import { computed, reactive } from 'vue';
import { fetchMe } from '../api';
import { getToken, saveToken, clearToken } from '../utils/token';

/**
 * 极简登录态：一个 reactive 对象 + localStorage 里的 token。
 * 没有引入 Vuex / Pinia，项目小，这样够用。
 */
export const auth = reactive({
  token: getToken(),
  user: null,
  ready: false
});

export const isLoggedIn = computed(() => Boolean(auth.token && auth.user));

export function setSession(data) {
  auth.token = data.token;
  auth.user = data.user;
  saveToken(data.token);
  auth.ready = true;
}

export function clearSession() {
  auth.token = '';
  auth.user = null;
  clearToken();
  auth.ready = true;
}

let inflight = null;

/** 拿当前用户信息；token 失效会自动清掉登录态 */
export function loadMe(force = false) {
  if (!auth.token) {
    auth.user = null;
    auth.ready = true;
    return Promise.resolve(null);
  }
  if (auth.user && !force) {
    auth.ready = true;
    return Promise.resolve(auth.user);
  }
  if (inflight) return inflight;

  inflight = fetchMe()
    .then((user) => {
      auth.user = user;
      auth.ready = true;
      return user;
    })
    .catch(() => {
      clearSession();
      return null;
    })
    .finally(() => {
      inflight = null;
    });

  return inflight;
}
