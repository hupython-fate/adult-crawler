# 链式成人视频网站发现爬虫（教学项目）

一个**无输入、纯命令行**的链式爬虫：启动后自动用关键词 + 历史结果生成种子网址，
逐层抓取，**识别并只记录成人视频网站**（过滤掉文章页、图片页），把结果写入带时间戳
的 JSON 文件、存入本地 SQLite 数据库，并自动提交到 git。

> 用途说明：本项目为「高级爬虫开发实战」课程作业，仅做**发现、识别、记录**，
> 不下载或存储任何图片、视频或用户数据。请遵守目标网站 robots 约定，礼貌抓取。

## 特点

- **无输入**：无需命令行参数、无需任何人工输入，`python main.py` 一键运行。
- **纯命令行**：非 GUI 程序，全程日志输出到终端。
- **视频站过滤**：目标 = 「成人」且「视频」双信号达标；文章链接、图片链接不记录。
- **链式抓取 + 防循环**：BFS 抓取；成人页外链优先抓。URL 规范化 + 去重集合，避免 A→B→A。
- **默认 5 层 / 可无限层**：默认写死 5 层；`UNLIMITED_DEPTH=True` 即爬到底。
- **种子自进化（双通道）**：
  1. 已发现的网址存入数据库，下一次运行自动作为种子（URL 通道）；
  2. 关键词文件 `keywords.json` 每次运行后回写高频词 top3（词通道）。
- **成果物版本管理**：每次运行的 JSON 带时间戳文件名，并自动 `git commit`。
- **SQL 持久化**：结果写入 SQLite；SQL 与 MySQL 字段对齐，便于日后迁移。

## 目录结构

```
adult-crawler/
├── README.md
├── requirements.txt
├── .gitignore
├── main.py                # 程序入口（编排各模块，python main.py）
├── keywords.json          # 种子关键词（独立文件，运行后自动进化）
├── crawler/               # 核心包
│   ├── __init__.py
│   ├── config.py          # 全局配置（层数/限速/阈值/路径）
│   ├── seeder.py          # 种子生成（搜索引擎）
│   ├── fetcher.py         # HTTP 抓取
│   ├── extractor.py       # 链接提取 + URL 规范化（防循环）
│   ├── classifier.py      # 成人 + 视频双信号识别
│   ├── engine.py          # BFS 主循环
│   ├── storage.py         # JSON + SQLite 持久化 + git 提交
│   └── keywords.py        # 关键词加载 + 自进化
├── sql/
│   └── schema.sql         # 等价的 MySQL 建表语句（迁移用）
└── output/                # 运行产物（JSON 纳入版本管理，DB 忽略）
```

## 安装

```bash
pip install -r requirements.txt
```

依赖：`requests`、`beautifulsoup4`、`jieba`。

## 运行

在项目根目录执行：

```bash
python main.py
```

全程无输入。运行结束后产生：

1. `output/adult_sites_YYYYMMDD_HHMMSS.json` —— 本次结果（含 `run_time`，自动提交到 git）；
2. `output/adult_sites.db` —— SQLite 数据库（每次运行追加 `runs` 与 `sites` 记录，已 gitignore）。

## 输出 JSON 示例

```json
{
  "run_time": "2026-11-30 15:04:05",
  "pages_crawled": 123,
  "adult_count": 45,
  "sites": {
    "某某成人视频网": "https://example.com/play/123",
    "另一个站点": "https://example2.com/vod/456"
  }
}
```

## 识别逻辑：成人 + 视频双重信号

页面只有同时满足两个条件才被记录：

- **成人信号**：URL / 标题 / meta / 标题标签 / 正文密度 加权打分 ≥ `ADULT_THRESHOLD`；
- **视频信号**：URL 路径含视频段（`/play` `/vod` `/detail` 等）、存在 `<video>` 标签、
  播放源指向 `m3u8/mp4`、含「播放 / 在线观看 / 片长 / 高清」等词 ≥ `VIDEO_THRESHOLD`。

因此：讲色情的文章页、图片图集页会被 `[成人·非视频]` 过滤，不计入结果。

## 配置（`crawler/config.py`）

| 配置 | 默认 | 说明 |
|---|---|---|
| `MAX_DEPTH` | `5` | 默认爬取层数（写死） |
| `UNLIMITED_DEPTH` | `False` | 改为 `True` 则无视层数，爬到底 |
| `MAX_PAGES` | `1000` | 总页数安全阀，防无限爬 |
| `SEARCH_ENGINE` | `"bing"` | 可改 `"baidu"` |
| `ADULT_THRESHOLD` | `5` | 成人信号阈值 |
| `VIDEO_THRESHOLD` | `4` | 视频信号阈值 |
| `AUTO_COMMIT` | `True` | 运行结束自动 git 提交成果物 |
| `REQUEST_DELAY` | `1.0` | 请求间隔（秒） |

## 数据库与 MySQL 迁移

SQLite 中两张表：

- `runs`：每次运行一条记录（`run_time`、抓取页数、成人视频站数、JSON 文件路径）；
- `sites`：每个站点一条记录（`run_id` 外键、`adult_score`、`video_score`）。

迁移到 MySQL 只需三步（SQL 逻辑不变，均使用参数化查询）：

1. `pip install pymysql`；
2. 用 `sql/schema.sql` 建表（字段与 SQLite 完全对齐）；
3. 把 `crawler/storage.py` 中的连接替换为 `pymysql.connect(...)`，
   并把 SQL 占位符 `?` 换成 `%s`。

## 种子自进化机制

- **URL 通道**：每次发现的站点 URL 都写入 `sites` 表；下次运行 `load_previous_urls()`
  会读取它们作为种子，继续滚雪球式向外扩展。
- **词通道**：`keywords.py` 用 jieba 对成人视频站标题分词，统计高频词，把 top3
  回写到 `keywords.json`，让下一轮的搜索词更贴合真实站点。

## 防循环机制

- `seen` 集合记录所有已入队 URL 的**规范化形式**，同一页面不会重复入队；
- `normalize_url()` 统一：小写主机名、去默认端口、去锚点、去尾部斜杠、去跟踪参数；
- 因此 `http://A.com`、`http://a.com:80`、`http://A.com/#x` 会被视为同一页面，A→B→A 不死循环。

## 边界

本项目仅用于教学，只发现、识别、记录公开站点，不进行任何数据窃取、绕过验证码或
破坏目标服务器。请遵守当地法律法规与目标网站的访问条款。
