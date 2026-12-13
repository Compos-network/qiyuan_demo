const mysql = require('mysql2/promise');
const config = require('./config');

// 连接池（dateStrings 让 DATE/DATETIME 直接返回字符串，JSON 序列化更省心）
const pool = mysql.createPool({
  ...config.DB,
  database: config.DATABASE,
  dateStrings: true
});

module.exports = pool;
