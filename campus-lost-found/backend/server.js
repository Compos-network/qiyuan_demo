/**
 * 失物招领后端服务
 * 启动：npm run dev --prefix backend
 */
const express = require('express');
const cors = require('cors');
const path = require('path');
const fs = require('fs');
const config = require('./config');
const pool = require('./db');
const postsRouter = require('./routes/posts');
const authRouter = require('./routes/auth');
const messagesRouter = require('./routes/messages');

const app = express();
const UPLOAD_DIR = path.join(__dirname, 'uploads');
fs.mkdirSync(UPLOAD_DIR, { recursive: true });

app.use(cors());
app.use(express.json({ limit: '2mb' }));
app.use('/uploads', express.static(UPLOAD_DIR, { maxAge: '7d' }));

app.get('/api/health', async (req, res) => {
  try {
    await pool.query('SELECT 1');
    res.json({ code: 0, data: { ok: true } });
  } catch (err) {
    res.status(500).json({ code: 1, message: '数据库连接失败：' + err.message });
  }
});

app.get('/api/meta', (req, res) => {
  res.json({
    code: 0,
    data: {
      categories: config.CATEGORIES,
      types: [
        { value: 'lost', label: '我丢了东西' },
        { value: 'found', label: '我捡到东西' }
      ]
    }
  });
});

app.get('/api/stats', async (req, res, next) => {
  try {
    const [rows] = await pool.query(`
      SELECT
        COUNT(*) AS total,
        SUM(status = 'closed') AS closed,
        SUM(status = 'open') AS open,
        SUM(type = 'lost') AS lost,
        SUM(type = 'found') AS found,
        SUM(DATE(created_at) = CURDATE()) AS today
      FROM posts
    `);
    const raw = rows[0];
    res.json({
      code: 0,
      data: {
        total: Number(raw.total || 0),
        closed: Number(raw.closed || 0),
        open: Number(raw.open || 0),
        lost: Number(raw.lost || 0),
        found: Number(raw.found || 0),
        today: Number(raw.today || 0)
      }
    });
  } catch (err) {
    next(err);
  }
});

app.use('/api', authRouter);
app.use('/api/posts', postsRouter);
app.use('/api/messages', messagesRouter);

app.use('/api', (req, res) => {
  res.status(404).json({ code: 1, message: '接口不存在' });
});

// 统一错误出口：上传体积超限、字段校验失败都在这里收口
app.use((err, req, res, next) => {
  if (err && err.code === 'LIMIT_FILE_SIZE') {
    return res.status(400).json({ code: 1, message: '单张图片不能超过 2MB' });
  }
  if (err && err.code === 'LIMIT_UNEXPECTED_FILE') {
    return res.status(400).json({ code: 1, message: '最多上传 3 张图片' });
  }
  console.error(err);
  res.status(500).json({ code: 1, message: err.message || '服务器内部错误' });
});

app.listen(config.PORT, () => {
  console.log(`后端已启动：http://127.0.0.1:${config.PORT}`);
});
