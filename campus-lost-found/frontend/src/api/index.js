import axios from 'axios';
import { getToken } from '../utils/token';

const http = axios.create({
  baseURL: '/api',
  timeout: 12000
});

// 每次请求自动带上登录凭证，没登录就什么都不带（浏览不受影响）
http.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => {
    const body = response.data;
    if (body && body.code === 0) return body.data;
    return Promise.reject(new Error((body && body.message) || '请求没有成功'));
  },
  (error) => {
    const message =
      (error.response && error.response.data && error.response.data.message) ||
      error.message ||
      '网络连接不上，检查一下后端有没有启动';
    const err = new Error(message);
    err.status = error.response && error.response.status;
    return Promise.reject(err);
  }
);

/* ---------- 基础信息 ---------- */
export function fetchMeta() {
  return http.get('/meta');
}

export function fetchStats() {
  return http.get('/stats');
}

/* ---------- 启事 ---------- */
export function fetchPosts(params) {
  return http.get('/posts', { params });
}

export function fetchPost(id) {
  return http.get(`/posts/${id}`);
}

export function fetchMyPosts() {
  return http.get('/posts/mine');
}

export function createPost(payload, files = []) {
  const form = new FormData();
  Object.keys(payload).forEach((key) => {
    if (payload[key] !== undefined && payload[key] !== null) {
      form.append(key, payload[key]);
    }
  });
  files.forEach((file) => {
    const raw = file.raw || file;
    if (raw) form.append('images', raw);
  });
  return http.post('/posts', form, {
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

export function updatePostStatus(id, status) {
  return http.patch(`/posts/${id}/status`, { status });
}

export function deletePost(id) {
  return http.delete(`/posts/${id}`);
}

export function imageUrl(filename) {
  return `/uploads/${filename}`;
}

/* ---------- 账号 ---------- */
export function register(payload) {
  return http.post('/auth/register', payload);
}

export function login(payload) {
  return http.post('/auth/login', payload);
}

export function fetchMe() {
  return http.get('/auth/me');
}

/* ---------- 私信 ---------- */
export function sendMessage(payload) {
  return http.post('/messages', payload);
}

export function fetchThread(postId, peerId) {
  return http.get('/messages/thread', { params: { postId, peerId } });
}

export function fetchConversations() {
  return http.get('/messages/conversations');
}

export function fetchUnreadCount() {
  return http.get('/messages/unread');
}
