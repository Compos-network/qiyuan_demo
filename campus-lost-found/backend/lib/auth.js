/**
 * 登录相关的基础能力：密码哈希、token 签发校验、鉴权中间件
 * 全部用 Node 内置 crypto，不额外装依赖
 */
const crypto = require('crypto');

const SECRET = process.env.TOKEN_SECRET || 'campus-lost-found-local-secret-2026';
const TOKEN_DAYS = 30;
const KEY_LEN = 64;

function hashPassword(plain) {
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(plain, salt, KEY_LEN).toString('hex');
  return `scrypt:${salt}:${hash}`;
}

function verifyPassword(plain, stored) {
  if (!stored) return false;
  const parts = String(stored).split(':');
  if (parts.length !== 3 || parts[0] !== 'scrypt') return false;
  const [, salt, hash] = parts;
  const test = crypto.scryptSync(plain, salt, KEY_LEN);
  const known = Buffer.from(hash, 'hex');
  if (known.length !== test.length) return false;
  return crypto.timingSafeEqual(known, test);
}

function base64url(input) {
  return Buffer.from(input).toString('base64url');
}

function signToken(userId) {
  const header = base64url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const body = base64url(
    JSON.stringify({ uid: userId, exp: Date.now() + TOKEN_DAYS * 24 * 60 * 60 * 1000 })
  );
  const signature = crypto
    .createHmac('sha256', SECRET)
    .update(`${header}.${body}`)
    .digest('base64url');
  return `${header}.${body}.${signature}`;
}

function readToken(token) {
  if (!token) return null;
  const parts = String(token).split('.');
  if (parts.length !== 3) return null;
  const [header, body, signature] = parts;
  const expected = crypto
    .createHmac('sha256', SECRET)
    .update(`${header}.${body}`)
    .digest('base64url');

  const a = Buffer.from(signature);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;

  try {
    const payload = JSON.parse(Buffer.from(body, 'base64url').toString('utf8'));
    if (!payload.exp || payload.exp < Date.now()) return null;
    return payload;
  } catch {
    return null;
  }
}

function readBearer(req) {
  const header = req.headers.authorization || '';
  if (!header.startsWith('Bearer ')) return '';
  return header.slice(7).trim();
}

/** 解析登录态但不强制，未登录时 req.userId 为 null */
function authOptional(req, res, next) {
  req.userId = null;
  const payload = readToken(readBearer(req));
  if (payload && payload.uid) req.userId = payload.uid;
  next();
}

/** 必须登录 */
function authRequired(req, res, next) {
  if (!req.userId) {
    const payload = readToken(readBearer(req));
    if (payload && payload.uid) req.userId = payload.uid;
  }
  if (!req.userId) {
    return res.status(401).json({ code: 1, message: '请先登录再操作' });
  }
  next();
}

module.exports = {
  hashPassword,
  verifyPassword,
  signToken,
  readToken,
  authOptional,
  authRequired
};
