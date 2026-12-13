/**
 * 初始化数据库：建库、建表、补字段、灌入示例启事
 * 用法：npm run setup --prefix backend
 * 可重复执行，表已存在不会重建，字段已存在不会重复加。
 */
const mysql = require('mysql2/promise');
const config = require('./config');

const POSTS_SQL = `
CREATE TABLE IF NOT EXISTS posts (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  type VARCHAR(8) NOT NULL COMMENT 'lost 丢了 / found 捡到',
  title VARCHAR(120) NOT NULL,
  category VARCHAR(20) NOT NULL,
  location VARCHAR(80) NOT NULL,
  happened_at DATETIME NULL,
  description TEXT NOT NULL,
  contact VARCHAR(100) NOT NULL,
  images TEXT NULL COMMENT 'JSON 数组，存 uploads 下的文件名',
  status VARCHAR(10) NOT NULL DEFAULT 'open' COMMENT 'open 进行中 / closed 已解决',
  views INT UNSIGNED NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_type (type),
  KEY idx_category (category),
  KEY idx_status (status),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
`;

const USERS_SQL = `
CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username VARCHAR(24) NOT NULL COMMENT '登录名',
  password_hash VARCHAR(255) NOT NULL,
  nickname VARCHAR(30) NOT NULL COMMENT '显示名',
  contact VARCHAR(100) NULL COMMENT '默认联系方式，发帖时预填',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
`;

const MESSAGES_SQL = `
CREATE TABLE IF NOT EXISTS messages (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  post_id INT UNSIGNED NOT NULL,
  from_user_id INT UNSIGNED NOT NULL,
  to_user_id INT UNSIGNED NOT NULL,
  content TEXT NOT NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_post (post_id),
  KEY idx_from (from_user_id),
  KEY idx_to (to_user_id),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
`;

// 示例启事：只在表为空时写入
const SEED_ROWS = [
  {
    type: 'found',
    title: '图书馆三楼捡到一台黑色拍立得',
    category: '电子数码',
    location: '图书馆三楼自习区 靠窗位置',
    happenedHoursAgo: 5,
    description:
      '机器装在米色帆布袋里，袋子上贴了一张手绘的星星贴纸。我已经交到图书馆一楼服务台，失主带校园卡去领就行。',
    contact: '图书馆一楼服务台',
    status: 'open'
  },
  {
    type: 'found',
    title: '二食堂门口捡到校园卡',
    category: '证件卡类',
    location: '第二食堂 东门台阶',
    happenedHoursAgo: 26,
    description: '卡面姓名为王同学，学院是传媒学院。卡已放到二食堂收银台，凭学生证领取。',
    contact: '二食堂收银台',
    status: 'closed'
  },
  {
    type: 'lost',
    title: '丢了一只 AirPods Pro 充电盒',
    category: '电子数码',
    location: '体育馆羽毛球场 3 号场',
    happenedHoursAgo: 30,
    description:
      '盒身外壳有一道浅划痕，里面还剩左耳。大概是周四晚上打球时落在场边的长椅上。捡到的同学麻烦联系我，请你喝奶茶。',
    contact: '微信：airpods_owner',
    status: 'open'
  },
  {
    type: 'found',
    title: '操场看台上捡到一件灰色卫衣',
    category: '生活用品',
    location: '西操场 南侧看台',
    happenedHoursAgo: 48,
    description: '卫衣左胸有校徽刺绣，口袋里有半张电影票。已洗干净叠好，放在宿管阿姨那里。',
    contact: '3 号宿舍楼管室',
    status: 'closed'
  },
  {
    type: 'lost',
    title: '《考研英语真题》丢了，里面全是笔记',
    category: '书籍文具',
    location: '教学楼 B 座 305 教室',
    happenedHoursAgo: 8,
    description:
      '蓝色封皮，书里夹了很多便利贴，扉页写了我的名字和电话。这本对我很重要，捡到的同学万分感谢。',
    contact: '手机：138****6721',
    status: 'open'
  },
  {
    type: 'found',
    title: '南门共享单车区捡到一串钥匙',
    category: '钥匙挂件',
    location: '南门 共享单车停放区',
    happenedHoursAgo: 12,
    description: '钥匙上挂着一个棕色小熊挂件，一共四把。现在放在南门保安亭，失主可以直接去拿。',
    contact: '南门保安亭',
    status: 'open'
  }
];

async function ensureColumn(conn, table, column, definition) {
  const [rows] = await conn.query(
    `SELECT COLUMN_NAME FROM information_schema.COLUMNS
     WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? AND COLUMN_NAME = ?`,
    [config.DATABASE, table, column]
  );
  if (rows.length) return false;
  await conn.query(`ALTER TABLE \`${table}\` ADD COLUMN ${definition}`);
  return true;
}

async function main() {
  const conn = await mysql.createConnection({
    host: config.DB.host,
    port: config.DB.port,
    user: config.DB.user,
    password: config.DB.password,
    charset: 'utf8mb4',
    multipleStatements: true
  });

  await conn.query(
    `CREATE DATABASE IF NOT EXISTS \`${config.DATABASE}\` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`
  );
  await conn.query(`USE \`${config.DATABASE}\``);

  await conn.query(POSTS_SQL);
  await conn.query(USERS_SQL);
  await conn.query(MESSAGES_SQL);
  console.log(`表已就绪：${config.DATABASE}.posts / users / messages`);

  const added = await ensureColumn(
    conn,
    'posts',
    'user_id',
    'user_id INT UNSIGNED NULL COMMENT "发布者，NULL 表示早期示例数据" AFTER id'
  );
  if (added) {
    await conn.query('ALTER TABLE posts ADD KEY idx_user (user_id)');
    console.log('已给 posts 补上 user_id 字段');
  }

  const [rows] = await conn.query('SELECT COUNT(*) AS n FROM posts');
  if (rows[0].n > 0) {
    console.log(`表里已有 ${rows[0].n} 条启事，跳过示例数据`);
    await conn.end();
    return;
  }

  for (const row of SEED_ROWS) {
    await conn.query(
      `INSERT INTO posts
        (type, title, category, location, happened_at, description, contact, images, status, created_at)
       VALUES (?, ?, ?, ?, DATE_SUB(NOW(), INTERVAL ? HOUR), ?, ?, ?, ?, DATE_SUB(NOW(), INTERVAL ? HOUR))`,
      [
        row.type,
        row.title,
        row.category,
        row.location,
        row.happenedHoursAgo,
        row.description,
        row.contact,
        '[]',
        row.status,
        row.happenedHoursAgo
      ]
    );
  }

  console.log(`已写入 ${SEED_ROWS.length} 条示例启事`);
  await conn.end();
}

main().catch((err) => {
  console.error('初始化失败：', err.message);
  process.exit(1);
});
