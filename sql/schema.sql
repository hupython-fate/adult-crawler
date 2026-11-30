-- 与 crawler/storage.py 中 SQLite 表结构等价的 MySQL 建表语句。
-- 迁移到 MySQL 时：
--   1. pip install pymysql；
--   2. 用本文件建表（字段与 SQLite 完全对齐）；
--   3. 把 crawler/storage.py 的连接替换为 pymysql.connect(...)，
--      并把 SQL 占位符 "?" 换成 "%s"。其余 SQL 逻辑无需改动。

CREATE TABLE IF NOT EXISTS domains (
    domain     VARCHAR(255) PRIMARY KEY,
    name       VARCHAR(512),
    url        VARCHAR(1024),
    status     VARCHAR(16) DEFAULT 'gray',
    first_seen VARCHAR(64),
    last_seen  VARCHAR(64)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS downloads (
    url      VARCHAR(1024) PRIMARY KEY,
    domain   VARCHAR(255),
    found_at VARCHAR(64)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
