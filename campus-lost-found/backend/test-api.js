/**
 * 接口自测脚本（开发用）
 * 跑法：node backend/test-api.js（后端要在跑）
 *
 * 注意：脚本会往库里写测试账号（acc_a_xxx / acc_b_xxx）和一条测试启事，
 * 跑完想清干净，可以用：
 *   DELETE FROM messages; DELETE FROM posts WHERE user_id IS NOT NULL; DELETE FROM users;
 */
const BASE = 'http://127.0.0.1:3001/api';

async function call(method, path, { token, json, form } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let body;
  if (json) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(json);
  } else if (form) body = form;
  const res = await fetch(BASE + path, { method, headers, body });
  let data;
  try {
    data = await res.json();
  } catch {
    data = { parseError: true };
  }
  return { status: res.status, body: data };
}

function log(name, ok, extra = '') {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
  if (!ok) process.exitCode = 1;
}

(async () => {
  const stamp = Date.now().toString().slice(-6);
  const u1 = `acc_a_${stamp}`;
  const u2 = `acc_b_${stamp}`;

  // 1 注册
  const r1 = await call('POST', '/auth/register', {
    json: { username: u1, password: 'abc123456', nickname: '小明' }
  });
  log('注册账号A', r1.status === 201 && r1.body.data.token, `status=${r1.status}`);
  const t1 = r1.body.data.token;

  // 2 重名注册
  const r2 = await call('POST', '/auth/register', {
    json: { username: u1, password: 'abc123456', nickname: '小明2' }
  });
  log('重名被拒', r2.status === 409, r2.body.message);

  // 3 密码太短
  const r3 = await call('POST', '/auth/register', {
    json: { username: `x${stamp}`, password: '123' }
  });
  log('短密码被拒', r3.status === 400, r3.body.message);

  // 4 登录
  const r4 = await call('POST', '/auth/login', { json: { username: u1, password: 'abc123456' } });
  log('正确密码登录', r4.status === 200 && r4.body.data.token);
  const token = r4.body.data.token;

  // 5 错误密码
  const r5 = await call('POST', '/auth/login', { json: { username: u1, password: 'wrong' } });
  log('错误密码被拒', r5.status === 401, r5.body.message);

  // 6 me
  const r6 = await call('GET', '/auth/me', { token });
  log('获取当前用户', r6.status === 200 && r6.body.data.nickname === '小明');

  const r6b = await call('GET', '/auth/me');
  log('未登录 me 返回 401', r6b.status === 401);

  // 7 未登录发帖
  const noTokenForm = new FormData();
  noTokenForm.append('type', 'lost');
  noTokenForm.append('title', '测试标题');
  noTokenForm.append('category', '其他');
  noTokenForm.append('location', '教学楼');
  noTokenForm.append('description', '这是一段测试描述');
  noTokenForm.append('contact', '微信 test');
  const r7 = await call('POST', '/posts', { form: noTokenForm });
  log('未登录发帖被拒', r7.status === 401, r7.body.message);

  // 8 登录发帖
  const form = new FormData();
  form.append('type', 'lost');
  form.append('title', `测试丢了一把蓝色雨伞 ${stamp}`);
  form.append('category', '生活用品');
  form.append('location', '图书馆二楼');
  form.append('description', '伞柄是木头的，上面刻了一个字，捡到请联系我，谢谢。');
  form.append('contact', '微信：tester_ok');
  const r8 = await call('POST', '/posts', { token, form });
  log('登录发帖成功', r8.status === 201 && r8.body.data.isMine === true, `status=${r8.status}`);
  const postId = r8.body.data.id;

  // 9 列表带作者名
  const r9 = await call('GET', '/posts?keyword=' + encodeURIComponent('雨伞'));
  const hit = r9.body.data.items.find((x) => x.id === postId);
  log('列表能搜到，且带作者名', Boolean(hit) && hit.authorName === '小明', `authorName=${hit && hit.authorName}`);

  // 10 未登录看详情
  const r10 = await call('GET', `/posts/${postId}`);
  log(
    '未登录看详情：联系方式被锁',
    r10.status === 200 && r10.body.data.contact === null && r10.body.data.contactLocked === true,
    `contact=${r10.body.data.contact}`
  );

  // 11 登录看详情
  const r11 = await call('GET', `/posts/${postId}`, { token });
  log('登录看详情：联系方式可见', r11.body.data.contact === '微信：tester_ok');

  // 12 第二个账号注册
  const r12 = await call('POST', '/auth/register', {
    json: { username: u2, password: 'abc123456', nickname: '小红' }
  });
  const t2 = r12.body.data.token;
  log('注册账号B', r12.status === 201);

  // 13 B 改 A 的帖子状态
  const r13 = await call('PATCH', `/posts/${postId}/status`, { token: t2, json: { status: 'closed' } });
  log('非作者改状态被拒', r13.status === 403, r13.body.message);

  // 14 A 自己改状态
  const r14 = await call('PATCH', `/posts/${postId}/status`, { token, json: { status: 'closed' } });
  log('作者改状态成功', r14.status === 200 && r14.body.data.status === 'closed');

  // 15 B 发私信
  const r15 = await call('POST', '/messages', {
    token: t2,
    json: { postId, content: '你好，我好像在图书馆见过这把伞，可以聊聊吗？' }
  });
  log('B 给 A 发私信', r15.status === 201, `status=${r15.status}`);

  // 16 A 给自己发私信
  const r16 = await call('POST', '/messages', { token, json: { postId, content: '自己发' } });
  log('不能给自己发', r16.status === 400, r16.body.message);

  // 17 A 的会话列表
  const r17 = await call('GET', '/messages/conversations', { token });
  const conv = r17.body.data.items[0];
  log(
    'A 的会话列表有这条',
    r17.status === 200 && conv && conv.peerName === '小红' && conv.unread === 1,
    `unread=${conv && conv.unread}`
  );

  // 18 A 的未读角标
  const r18 = await call('GET', '/messages/unread', { token });
  log('A 未读数是 1', r18.body.data.count === 1, `count=${r18.body.data.count}`);

  // 19 读会话
  const r19 = await call('GET', `/messages/thread?postId=${postId}&peerId=${r15.body.data.fromUserId}`, {
    token
  });
  log('会话消息读出来', r19.status === 200 && r19.body.data.messages.length === 1);

  // 20 读之后未读清零
  const r20 = await call('GET', '/messages/unread', { token });
  log('读过后未读归零', r20.body.data.count === 0, `count=${r20.body.data.count}`);

  // 21 A 回一条
  const r21 = await call('POST', '/messages', {
    token,
    json: { postId, toUserId: r12.body.data.user.id, content: '太好了，麻烦你帮我收着，我明天来找你。' }
  });
  log('A 回私信', r21.status === 201);

  // 22 B 的会话列表看到 2 条
  const r22 = await call('GET', '/messages/conversations', { token: t2 });
  log(
    'B 会话里最后一条是 A 的回复',
    r22.body.data.items[0].lastContent.includes('帮我收着'),
    r22.body.data.items[0].lastContent
  );

  // 23 我的启事
  const r23 = await call('GET', '/posts/mine', { token });
  const mine = r23.body.data.items[0];
  log(
    '我的启事包含这条，私信数 2',
    r23.status === 200 && mine && mine.id === postId && mine.messageTotal === 2,
    `msgTotal=${mine && mine.messageTotal}`
  );

  // 24 B 删 A 的帖子
  const r24 = await call('DELETE', `/posts/${postId}`, { token: t2 });
  log('非作者删帖被拒', r24.status === 403, r24.body.message);

  // 25 A 删帖
  const r25 = await call('DELETE', `/posts/${postId}`, { token });
  log('作者删帖成功', r25.status === 200);

  // 26 删后 404
  const r26 = await call('GET', `/posts/${postId}`);
  log('删后详情 404', r26.status === 404);

  // 27 示例数据（无作者）不能私信
  const r27 = await call('POST', '/messages', { token, json: { postId: 1, content: '试试' } });
  log('无作者帖子私信给出提示', r27.status === 400, r27.body.message);

  console.log('---测试结束---');
})();
