-- 与 crawler/storage.py 中 SQLite 表结构等价的 MySQL 建表语句。
-- 迁移到 MySQL 时：
--   1. pip install pymysql；
--   2. 用本文件建表（字段与 SQLite 完全对齐）；
--   3. 把 crawler/storage.py 的连接替换为 pymysql.connect(...)，
--      并把 SQL 占位符 "?" 换成 "%s"。其余 SQL 逻辑无需改动。

CREATE TABLE IF NOT EXISTS runs (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    run_time      VARCHAR(64)  NOT NULL,
    pages_crawled INT,
    adult_count   INT,
    video_count   INT,
    json_file     VARCHAR(255)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS sites (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    run_id      INT           NOT NULL,
    name        VARCHAR(255),
    url         VARCHAR(512)  NOT NULL,
    adult_score INT,
    video_score INT,
    is_video    TINYINT(1),
    INDEX idx_run_id (run_id),
    CONSTRAINT fk_sites_run FOREIGN KEY (run_id)
        REFERENCES runs (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
