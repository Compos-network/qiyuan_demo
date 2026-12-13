/**
 * 启事相关接口：搜索列表、详情、发布、状态变更、删除、我的启事
 */
const express = require('express');
const multer = require('multer');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const config = require('../config');
const pool = require('../db');
const { authOptional, authRequired } = require('../lib/auth');

const router = express.Router();
const UPLOAD_DIR = path.join(__dirname, '..', 'uploads');
fs.mkdirSync(UPLOAD_DIR, { recursive: true });

const ALLOWED_MIME = {
  'image/jpeg': 'jpg',
  'image/png': 'png',
  'image/webp': 'webp'
};

const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, UPLOAD_DIR),
  filename: (req, file, cb) => {
    const ext = ALLOWED_MIME[file.mimetype] || 'jpg';
    cb(null, `${Date.now()}-${crypto.randomBytes(8).toString('hex')}.${ext}`);
  }
});

const upload = multer({
  storage,
  limits: { fileSize: 2 * 1024 * 1024, files: 3 },
  fileFilter: (req, file, cb) => {
    if (ALLOWED_MIME[file.mimetype]) return cb(null, true);
    cb(new Error('只支持 JPG / PNG / WebP 图片'));
  }
});

function parseImages(value) {
  if (!value) return [];
  try {
    const arr = JSON.parse(value);
    return Array.isArray(arr) ? arr : [];
  } catch {
    return [];
  }
}

function toPost(row, viewerId, includeContact) {
  return {
    id: row.id,
    type: row.type,
    title: row.title,
    category: row.category,
    location: row.location,
    happenedAt: row.happened_at,
    description: row.description,
    contact: includeContact ? row.contact : null,
    contactLocked: !includeContact,
    images: parseImages(row.images),
    status: row.status,
    views: row.views,
    createdAt: row.created_at,
    authorId: row.user_id || null,
    authorName: row.author_name || null,
    isMine: Boolean(viewerId && row.user_id && row.user_id === viewerId)
  };
}

function normalizeDateTime(value) {
  if (!value) return null;
  const text = String(value).trim().replace('T', ' ');
  const m = text.match(/^(\d{4})-(\d{2})-(\d{2})(?:\s(\d{2}):(\d{2}))?/);
  if (!m) return null;
  const d = new Date(
    Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4] || 0), Number(m[5] || 0)
  );
  if (Number.isNaN(d.getTime())) return null;
  return `${m[1]}-${m[2]}-${m[3]} ${String(m[4] || '00').padStart(2, '0')}:${String(
    m[5] || '00'
  ).padStart(2, '0')}:00`;
}

function removeFiles(files) {
  (files || []).forEach((f) => fs.unlink(f.path, () => {}));
}

/**
 * GET /api/posts
 * 关键词命中按字段加权：标题 30、地点 15、描述 8、分类 5
 */
router.get('/', authOptional, async (req, res, next) => {
  try {
    const page = Math.max(1, Number(req.query.page) || 1);
    const pageSize = Math.min(24, Math.max(4, Number(req.query.pageSize) || 9));
    const offset = (page - 1) * pageSize;

    const keyword = String(req.query.keyword || '').trim().slice(0, 40);
    const type = ['lost', 'found'].includes(req.query.type) ? req.query.type : '';
    const status = ['open', 'closed'].includes(req.query.status) ? req.query.status : '';
    const category = config.CATEGORIES.includes(req.query.category) ? req.query.category : '';

    const where = [];
    const whereParams = [];

    if (type) {
      where.push('p.type = ?');
      whereParams.push(type);
    }
    if (status) {
      where.push('p.status = ?');
      whereParams.push(status);
    }
    if (category) {
      where.push('p.category = ?');
      whereParams.push(category);
    }

    let scoreSql = '0 AS score';
    const selectParams = [];

    if (keyword) {
      const like = `%${keyword}%`;
      scoreSql = `(
        CASE WHEN p.title LIKE ? THEN 30 ELSE 0 END +
        CASE WHEN p.location LIKE ? THEN 15 ELSE 0 END +
        CASE WHEN p.description LIKE ? THEN 8 ELSE 0 END +
        CASE WHEN p.category LIKE ? THEN 5 ELSE 0 END
      ) AS score`;
      selectParams.push(like, like, like, like);
      where.push(
        '(p.title LIKE ? OR p.description LIKE ? OR p.location LIKE ? OR p.category LIKE ?)'
      );
      whereParams.push(like, like, like, like);
    }

    const whereSql = where.length ? `WHERE ${where.join(' AND ')}` : '';
    const orderSql = keyword
      ? 'ORDER BY score DESC, p.created_at DESC'
      : "ORDER BY (p.status = 'open') DESC, p.created_at DESC";

    const [rows] = await pool.query(
      `SELECT p.id, p.type, p.title, p.category, p.location, p.happened_at, p.description,
              p.contact, p.images, p.status, p.views, p.created_at, p.user_id,
              u.nickname AS author_name, ${scoreSql}
       FROM posts p
       LEFT JOIN users u ON u.id = p.user_id
       ${whereSql} ${orderSql}
       LIMIT ? OFFSET ?`,
      [...selectParams, ...whereParams, pageSize, offset]
    );

    const [countRows] = await pool.query(
      `SELECT COUNT(*) AS total FROM posts p ${whereSql}`,
      whereParams
    );

    res.json({
      code: 0,
      data: {
        items: rows.map((row) => toPost(row, req.userId, false)),
        total: Number(countRows[0].total),
        page,
        pageSize,
        keyword
      }
    });
  } catch (err) {
    next(err);
  }
});

/** GET /api/posts/mine —— 我发过的启事，附带每个帖子的私信数 */
router.get('/mine', authRequired, async (req, res, next) => {
  try {
    const [rows] = await pool.query(
      `SELECT p.*, u.nickname AS author_name,
         (SELECT COUNT(*) FROM messages m WHERE m.post_id = p.id) AS msg_total,
         (SELECT COUNT(*) FROM messages m WHERE m.post_id = p.id AND m.to_user_id = p.user_id AND m.is_read = 0) AS msg_unread
       FROM posts p
       LEFT JOIN users u ON u.id = p.user_id
       WHERE p.user_id = ?
       ORDER BY p.created_at DESC`,
      [req.userId]
    );

    res.json({
      code: 0,
      data: {
        items: rows.map((row) => ({
          ...toPost(row, req.userId, true),
          messageTotal: Number(row.msg_total || 0),
          messageUnread: Number(row.msg_unread || 0)
        })),
        total: rows.length
      }
    });
  } catch (err) {
    next(err);
  }
});

router.get('/:id', authOptional, async (req, res, next) => {
  try {
    if (!/^\d+$/.test(req.params.id)) {
      return res.status(400).json({ code: 1, message: '启事编号不正确' });
    }
    const [rows] = await pool.query(
      `SELECT p.*, u.nickname AS author_name
       FROM posts p LEFT JOIN users u ON u.id = p.user_id
       WHERE p.id = ?`,
      [req.params.id]
    );
    if (!rows.length) {
      return res.status(404).json({ code: 1, message: '这条启事不在了' });
    }

    await pool.query('UPDATE posts SET views = views + 1 WHERE id = ?', [req.params.id]);

    const post = toPost(rows[0], req.userId, Boolean(req.userId));
    post.views += 1;
    res.json({ code: 0, data: post });
  } catch (err) {
    next(err);
  }
});

router.post('/', authRequired, upload.array('images', 3), async (req, res, next) => {
  const files = req.files || [];
  try {
    const body = req.body || {};
    const errors = [];

    const type = String(body.type || '').trim();
    const title = String(body.title || '').trim();
    const category = String(body.category || '').trim();
    const location = String(body.location || '').trim();
    const description = String(body.description || '').trim();
    const contact = String(body.contact || '').trim();
    const happenedAt = normalizeDateTime(body.happenedAt);

    if (!['lost', 'found'].includes(type)) errors.push('请选择这是丢失还是捡到');
    if (title.length < 2 || title.length > 60) errors.push('标题写 2 到 60 个字');
    if (!config.CATEGORIES.includes(category)) errors.push('请选择一个物品分类');
    if (!location || location.length > 80) errors.push('写清楚丢失或捡到的地点');
    if (description.length < 6 || description.length > 400) {
      errors.push('描述写 6 到 400 个字，方便别人认出东西');
    }
    if (!contact || contact.length > 100) errors.push('留一个能找到你的联系方式');

    if (errors.length) {
      removeFiles(files);
      return res.status(400).json({ code: 1, message: errors[0], errors });
    }

    const images = JSON.stringify(files.map((f) => f.filename));

    const [result] = await pool.query(
      `INSERT INTO posts (user_id, type, title, category, location, happened_at, description, contact, images, status)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'open')`,
      [req.userId, type, title, category, location, happenedAt, description, contact, images]
    );

    const [rows] = await pool.query(
      `SELECT p.*, u.nickname AS author_name FROM posts p
       LEFT JOIN users u ON u.id = p.user_id WHERE p.id = ?`,
      [result.insertId]
    );
    res.status(201).json({ code: 0, data: toPost(rows[0], req.userId, true) });
  } catch (err) {
    removeFiles(files);
    next(err);
  }
});

router.patch('/:id/status', authRequired, async (req, res, next) => {
  try {
    if (!/^\d+$/.test(req.params.id)) {
      return res.status(400).json({ code: 1, message: '启事编号不正确' });
    }
    const status = String((req.body || {}).status || '');
    if (!['open', 'closed'].includes(status)) {
      return res.status(400).json({ code: 1, message: '状态只能是 open 或 closed' });
    }

    const [rows] = await pool.query('SELECT user_id FROM posts WHERE id = ?', [req.params.id]);
    if (!rows.length) {
      return res.status(404).json({ code: 1, message: '这条启事不在了' });
    }
    if (Number(rows[0].user_id) !== Number(req.userId)) {
      return res.status(403).json({ code: 1, message: '只有发布者才能改状态' });
    }

    await pool.query('UPDATE posts SET status = ? WHERE id = ?', [status, req.params.id]);

    const [updated] = await pool.query(
      `SELECT p.*, u.nickname AS author_name FROM posts p
       LEFT JOIN users u ON u.id = p.user_id WHERE p.id = ?`,
      [req.params.id]
    );
    res.json({ code: 0, data: toPost(updated[0], req.userId, true) });
  } catch (err) {
    next(err);
  }
});

router.delete('/:id', authRequired, async (req, res, next) => {
  try {
    if (!/^\d+$/.test(req.params.id)) {
      return res.status(400).json({ code: 1, message: '启事编号不正确' });
    }
    const [rows] = await pool.query('SELECT user_id, images FROM posts WHERE id = ?', [
      req.params.id
    ]);
    if (!rows.length) {
      return res.status(404).json({ code: 1, message: '这条启事不在了' });
    }
    if (Number(rows[0].user_id) !== Number(req.userId)) {
      return res.status(403).json({ code: 1, message: '只有发布者才能删这条启事' });
    }

    await pool.query('DELETE FROM posts WHERE id = ?', [req.params.id]);
    await pool.query('DELETE FROM messages WHERE post_id = ?', [req.params.id]);

    parseImages(rows[0].images).forEach((name) => {
      fs.unlink(path.join(UPLOAD_DIR, name), () => {});
    });

    res.json({ code: 0, data: { id: Number(req.params.id) } });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
