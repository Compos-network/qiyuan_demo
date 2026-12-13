/**
 * 账号接口：注册、登录、当前用户
 */
const express = require('express');
const pool = require('../db');
const {
  hashPassword,
  verifyPassword,
  signToken,
  authOptional
} = require('../lib/auth');

const router = express.Router();
const USERNAME_RE = /^[a-zA-Z0-9_]{3,20}$/;

function toUser(row) {
  return {
    id: row.id,
    username: row.username,
    nickname: row.nickname,
    contact: row.contact,
    createdAt: row.created_at
  };
}

router.post('/auth/register', async (req, res, next) => {
  try {
    const username = String((req.body || {}).username || '').trim();
    const password = String((req.body || {}).password || '');
    const nicknameRaw = String((req.body || {}).nickname || '').trim();
    const nickname = nicknameRaw || username;

    const errors = [];
    if (!USERNAME_RE.test(username)) errors.push('用户名用 3 到 20 位字母、数字或下划线');
    if (password.length < 6 || password.length > 32) errors.push('密码写 6 到 32 位');
    if (nickname.length > 20) errors.push('昵称最多 20 个字');

    if (errors.length) {
      return res.status(400).json({ code: 1, message: errors[0], errors });
    }

    const [exists] = await pool.query('SELECT id FROM users WHERE username = ?', [username]);
    if (exists.length) {
      return res.status(409).json({ code: 1, message: '这个用户名已经被注册了' });
    }

    const [result] = await pool.query(
      'INSERT INTO users (username, password_hash, nickname) VALUES (?, ?, ?)',
      [username, hashPassword(password), nickname]
    );

    const [rows] = await pool.query('SELECT * FROM users WHERE id = ?', [result.insertId]);
    res.status(201).json({
      code: 0,
      data: { token: signToken(result.insertId), user: toUser(rows[0]) }
    });
  } catch (err) {
    next(err);
  }
});

router.post('/auth/login', async (req, res, next) => {
  try {
    const username = String((req.body || {}).username || '').trim();
    const password = String((req.body || {}).password || '');

    if (!username || !password) {
      return res.status(400).json({ code: 1, message: '用户名和密码都要填' });
    }

    const [rows] = await pool.query('SELECT * FROM users WHERE username = ?', [username]);
    if (!rows.length || !verifyPassword(password, rows[0].password_hash)) {
      return res.status(401).json({ code: 1, message: '用户名或密码不对' });
    }

    res.json({
      code: 0,
      data: { token: signToken(rows[0].id), user: toUser(rows[0]) }
    });
  } catch (err) {
    next(err);
  }
});

router.get('/auth/me', authOptional, async (req, res, next) => {
  try {
    if (!req.userId) {
      return res.status(401).json({ code: 1, message: '还没登录' });
    }
    const [rows] = await pool.query('SELECT * FROM users WHERE id = ?', [req.userId]);
    if (!rows.length) {
      return res.status(401).json({ code: 1, message: '账号不在了，重新登录一下' });
    }
    res.json({ code: 0, data: toUser(rows[0]) });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
