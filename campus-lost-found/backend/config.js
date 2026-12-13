/**
 * 后端配置（可用环境变量覆盖）
 */
module.exports = {
  PORT: Number(process.env.PORT || 3001),
  DATABASE: process.env.DB_NAME || 'lost_found',
  DB: {
    host: process.env.DB_HOST || '127.0.0.1',
    port: Number(process.env.DB_PORT || 3306),
    user: process.env.DB_USER || 'root',
    password: process.env.DB_PASSWORD || '826714',
    charset: 'utf8mb4',
    waitForConnections: true,
    connectionLimit: 10
  },
  // 帖子分类（前后端共用）
  CATEGORIES: ['证件卡类', '电子数码', '书籍文具', '生活用品', '钥匙挂件', '运动户外', '其他']
};
