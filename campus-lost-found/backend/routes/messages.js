/**
 * 站内私信：按「帖子 + 对方」聚合会话
 */
const express = require('express');
const pool = require('../db');
const { authRequired } = require('../lib/auth');

const router = express.Router();

router.use(authRequired);

function toMessage(row) {
  return {
    id: row.id,
    postId: row.post_id,
    fromUserId: row.from_user_id,
    toUserId: row.to_user_id,
    content: row.content,
    isRead: Boolean(row.is_read),
    createdAt: row.created_at
  };
}

/** POST /api/messages —— 给某条启事的作者发一条消息 */
router.post('/', async (req, res, next) => {
  try {
    const body = req.body || {};
    const postId = Number(body.postId);
    const content = String(body.content || '').trim();

    if (!Number.isInteger(postId) || postId <= 0) {
      return res.status(400).json({ code: 1, message: '启事编号不正确' });
    }
    if (content.length < 1 || content.length > 300) {
      return res.status(400).json({ code: 1, message: '消息写 1 到 300 个字' });
    }

    const [rows] = await pool.query('SELECT id, user_id, title FROM posts WHERE id = ?', [postId]);
    if (!rows.length) {
      return res.status(404).json({ code: 1, message: '这条启事不在了' });
    }
    if (!rows[0].user_id) {
      return res
        .status(400)
        .json({ code: 1, message: '这条启事是早期示例数据，没有绑定账号，直接看联系方式联系吧' });
    }

    const postAuthorId = Number(rows[0].user_id);
    let toUserId = postAuthorId;

    if (postAuthorId === Number(req.userId)) {
      // 作者回复：收件人由前端指定，必须已经在这条启事下聊过
      toUserId = Number(body.toUserId);
      if (!Number.isInteger(toUserId) || toUserId <= 0 || toUserId === postAuthorId) {
        return res.status(400).json({ code: 1, message: '收件人不对' });
      }
      const [linked] = await pool.query(
        `SELECT 1 FROM messages
         WHERE post_id = ?
           AND ((from_user_id = ? AND to_user_id = ?) OR (from_user_id = ? AND to_user_id = ?))
         LIMIT 1`,
        [postId, req.userId, toUserId, toUserId, req.userId]
      );
      if (!linked.length) {
        return res.status(400).json({ code: 1, message: '你们在这条启事下还没有对话' });
      }
    }

    const [result] = await pool.query(
      'INSERT INTO messages (post_id, from_user_id, to_user_id, content) VALUES (?, ?, ?, ?)',
      [postId, req.userId, toUserId, content]
    );

    const [created] = await pool.query('SELECT * FROM messages WHERE id = ?', [result.insertId]);
    res.status(201).json({ code: 0, data: toMessage(created[0]) });
  } catch (err) {
    next(err);
  }
});

/** GET /api/messages/thread?postId=1&peerId=2 —— 我和某人在某条启事下的来回 */
router.get('/thread', async (req, res, next) => {
  try {
    const postId = Number(req.query.postId);
    const peerId = Number(req.query.peerId);

    if (!Number.isInteger(postId) || postId <= 0 || !Number.isInteger(peerId) || peerId <= 0) {
      return res.status(400).json({ code: 1, message: '参数不对' });
    }

    await pool.query(
      'UPDATE messages SET is_read = 1 WHERE post_id = ? AND from_user_id = ? AND to_user_id = ?',
      [postId, peerId, req.userId]
    );

    const [rows] = await pool.query(
      `SELECT * FROM messages
       WHERE post_id = ?
         AND ((from_user_id = ? AND to_user_id = ?) OR (from_user_id = ? AND to_user_id = ?))
       ORDER BY created_at ASC, id ASC`,
      [postId, req.userId, peerId, peerId, req.userId]
    );

    const [peerRows] = await pool.query('SELECT id, nickname FROM users WHERE id = ?', [peerId]);
    const [postRows] = await pool.query('SELECT id, title, type FROM posts WHERE id = ?', [postId]);

    res.json({
      code: 0,
      data: {
        messages: rows.map(toMessage),
        peer: peerRows.length
          ? { id: peerRows[0].id, nickname: peerRows[0].nickname }
          : { id: peerId, nickname: '对方' },
        post: postRows.length
          ? { id: postRows[0].id, title: postRows[0].title, type: postRows[0].type }
          : null
      }
    });
  } catch (err) {
    next(err);
  }
});

/** GET /api/messages/conversations —— 我参与的所有会话 */
router.get('/conversations', async (req, res, next) => {
  try {
    const uid = req.userId;
    const [rows] = await pool.query(
      `SELECT t.post_id, t.peer_id, p.title, p.type, p.status, u.nickname AS peer_name,
          (SELECT x.content FROM messages x
            WHERE x.post_id = t.post_id
              AND ((x.from_user_id = ? AND x.to_user_id = t.peer_id)
                OR (x.from_user_id = t.peer_id AND x.to_user_id = ?))
            ORDER BY x.created_at DESC, x.id DESC LIMIT 1) AS last_content,
          MAX(t.created_at) AS last_at,
          SUM(CASE WHEN t.to_user_id = ? AND t.is_read = 0 THEN 1 ELSE 0 END) AS unread
       FROM (
         SELECT post_id, created_at, is_read, to_user_id,
           CASE WHEN from_user_id = ? THEN to_user_id ELSE from_user_id END AS peer_id
         FROM messages
         WHERE from_user_id = ? OR to_user_id = ?
       ) t
       JOIN posts p ON p.id = t.post_id
       JOIN users u ON u.id = t.peer_id
       GROUP BY t.post_id, t.peer_id, p.title, p.type, p.status, u.nickname
       ORDER BY last_at DESC`,
      [uid, uid, uid, uid, uid, uid]
    );

    res.json({
      code: 0,
      data: {
        items: rows.map((row) => ({
          postId: row.post_id,
          postTitle: row.title,
          postType: row.type,
          postStatus: row.status,
          peerId: row.peer_id,
          peerName: row.peer_name,
          lastContent: row.last_content,
          lastAt: row.last_at,
          unread: Number(row.unread || 0)
        }))
      }
    });
  } catch (err) {
    next(err);
  }
});

/** GET /api/messages/unread —— 顶栏角标用 */
router.get('/unread', async (req, res, next) => {
  try {
    const [rows] = await pool.query(
      'SELECT COUNT(*) AS n FROM messages WHERE to_user_id = ? AND is_read = 0',
      [req.userId]
    );
    res.json({ code: 0, data: { count: Number(rows[0].n) } });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
