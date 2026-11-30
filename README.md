# 链式成人网站发现爬虫（教学项目）

一个**无输入、纯命令行**的链式爬虫：启动后自动用关键词 + 历史结果生成种子网址，
逐层抓取，**第一层筛选出成人内容作为成果，第二层给成果打「是否视频站」标签**，
把结果写入带时间戳的 JSON、存入本地 SQLite 数据库，并自动提交到 git。

> 用途说明：本项目为「高级爬虫开发实战」课程作业，仅做**发现、识别、记录**，
> 不下载或存储任何图片、视频或用户数据。请遵守目标网站 robots 约定，礼貌抓取。

## 特点

- **无输入**：无需命令行参数、无需任何人工输入，`python main.py` 一键运行。
- **纯命令行**：非 GUI 程序，全程日志输出到终端。
- **两层筛选**：
  1. 第一层：成人信号达标 → 记录为「成果」（成人内容，含导航站 / 图集 / 文章等）；
  2. 第二层：视频信号达标 → 给成果打「视频站」标签，供二次筛选，不剔除成果。
- **链式抓取 + 防循环**：BFS 抓取；成人页外链优先抓。URL 规范化 + 去重集合，避免 A→B→A。
- **默认 5 层 / 可无限层**：默认写死 5 层；`UNLIMITED_DEPTH=True` 即爬到底。
- **异步并发**：asyncio + aiohttp 高并发抓取，轻松支撑上百并发连接，比线程版更快。
- **多端 UA 轮换 + 快速解析**：PC / iPhone / Android 的 User-Agent 随机轮换，命中移动端站点；lxml 解析器提速 2~5 倍。
- **日志子系统**：logging 分级输出到控制台 + 滚动文件（`output/crawler.log`）。
- **网络鲁棒性**：瞬时失败自动重试退避；连续失败判定断网后暂停重试；断点续爬，断网/崩溃不丢结果。
- **算法去重**：站内页面上限、种子域名去重、死链清理，逐步减少无效抓取。
- **多语言扩展**：核心用 Python；另附独立 Java 复核工具，用不同 HTTP 栈交叉校验成果 URL。
- **种子自进化（双通道）**：
  1. 已发现的网址存入数据库，下一次运行自动作为种子（URL 通道）；
  2. 关键词文件 `keywords.json` 每次运行后回写高频词 top3（词通道）。
- **排除名单（只增不减）**：记录「多次出现且明显非成人」的站点域名，下次运行直接跳过，减少无效抓取。
- **成果物版本管理**：每次运行的 JSON 带时间戳文件名，并自动 `git commit`。
- **数据库中心**：站点、排除名单、死链统一写入 SQLite（按 URL 去重）；SQL 与 MySQL 字段对齐，便于日后迁移。
- **交互式查询**：爬完后可选进入查询菜单，查看站点库 / 排除名单 / 死链 / 统计，并可人工筛查「成人但非视频」的站点。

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
│   ├── blocklist.py       # 排除名单（数据库）
│   ├── logger.py          # 日志子系统（控制台 + 滚动文件）
│   ├── checkpoint.py      # 断点续爬（状态落盘 / 恢复）
│   ├── dead.py            # 死链清理（数据库）
│   ├── query.py           # 交互式数据查询
│   ├── seeder.py          # 种子生成（搜索引擎）
│   ├── fetcher.py         # 异步 HTTP 抓取（aiohttp）
│   ├── extractor.py       # 链接提取 + URL 规范化（防循环）
│   ├── classifier.py      # 两层识别（成人 + 视频）
│   ├── engine.py          # BFS 主循环
│   ├── storage.py         # SQLite 去重持久化 + JSON + git 提交
│   └── keywords.py        # 关键词加载 + 自进化
├── sql/
│   └── schema.sql         # 等价的 MySQL 建表语句（迁移用）
├── tools/
│   └── UrlChecker.java    # Java 复核工具（独立 HTTP 栈交叉校验 URL）
└── output/                # 运行产物（JSON 纳入版本管理，DB 忽略）
```

## 安装

```bash
pip install -r requirements.txt
```

依赖：`requests`、`beautifulsoup4`、`jieba`、`lxml`、`aiohttp`。

## 运行

在项目根目录执行：

```bash
python main.py
```

爬取全程无输入。运行结束后产生：

1. `output/adult_sites_YYYYMMDD_HHMMSS.json` —— 本次结果（含 `run_time`，自动提交到 git）；
2. `output/adult_sites.db` —— SQLite 数据库（站点按 URL 去重，含排除名单 / 死链，已 gitignore）。

随后命令行会询问「是否进入数据查询？」，输入 `y` 进入交互式查询菜单。

运行日志同时写入 `output/crawler.log`（2MB 自动切割，保留 5 份）。默认 `LOG_LEVEL=INFO`
只显示关键信息与进度；想看到每一页的 `[普通]`/`[跳过]` 细节，把 `config.py` 的
`LOG_LEVEL` 改为 `DEBUG`。

## 输出 JSON 示例

```json
{
  "run_time": "2026-11-30 15:04:05",
  "pages_crawled": 123,
  "adult_count": 45,
  "video_count": 30,
  "sites": {
    "某某成人导航": "https://nav.example.com",
    "某某成人视频网": "https://video.example.com/vod/1"
  },
  "video_sites": {
    "某某成人视频网": "https://video.example.com/vod/1"
  }
}
```

- `sites`：第一层成果，所有成人内容（含导航站 / 图集 / 视频站等）；
- `video_sites`：第二层筛选出的视频站子集。

## 识别逻辑（两层）

页面先过**成人信号**（URL / 标题 / meta / 标题标签 / 正文密度 加权打分 ≥ `ADULT_THRESHOLD`），
达标即为成果；再对成果过**视频信号**（URL 路径含 `/play` `/vod` `/detail` 等、存在
`<video>` 标签、播放源指向 `m3u8/mp4`、含「播放 / 在线观看 / 片长 / 高清」等词 ≥
`VIDEO_THRESHOLD`），达标即打「视频站」标签。

因此：讲色情的文章、图集、导航站都会作为成果被记录，只是「是否视频站」标签不同；
运行日志分别标注 `[成人·视频]` / `[成人·非视频]`。

## 配置（`crawler/config.py`）

| 配置 | 默认 | 说明 |
|---|---|---|
| `MAX_DEPTH` | `5` | 默认爬取层数（写死） |
| `UNLIMITED_DEPTH` | `False` | 改为 `True` 则无视层数，爬到底 |
| `MAX_PAGES` | `1000` | 总页数安全阀，防无限爬 |
| `SEARCH_ENGINE` | `"bing"` | 可改 `"baidu"` |
| `ADULT_THRESHOLD` | `5` | 第一层：成人内容阈值 |
| `VIDEO_THRESHOLD` | `4` | 第二层：视频站标签阈值 |
| `AUTO_COMMIT` | `True` | 运行结束自动 git 提交成果物 |
| `CONCURRENCY` | `64` | 异步并发连接数（越高越快，也越伤服务器） |
| `REQUEST_DELAY` | `0.15` | 每批抓取间隔（秒） |
| `SEARCH_CONCURRENCY` | `6` | 种子搜索并发数 |
| `MIN_BLOCK_OCCURRENCE` | `3` | 域名抓取次数达该值且始终无成人信号，则加入排除名单 |
| `PROGRESS_INTERVAL` | `50` | 每抓取这么多页打印一次进度 |
| `HTML_PARSER` | `lxml` | HTML 解析器（比 html.parser 快） |
| `LOG_LEVEL` | `INFO` | 日志级别；`DEBUG` 显示每一页抓取细节 |
| `MAX_RETRIES` | `3` | 瞬时网络失败重试次数 |
| `MAX_CONSECUTIVE_FAILURES` | `10` | 连续失败达该值判定断网 |
| `NETWORK_PAUSE` | `30` | 断网后暂停等待秒数 |
| `CHECKPOINT_INTERVAL` | `100` | 每抓取这么多页保存断点 |
| `MAX_PAGES_PER_DOMAIN` | `5` | 单次运行内非成人域名最多抓取页数 |
| `MAX_DEAD_FAILURES` | `3` | 历史站点连续失败达该次数视为死链 |

## 数据库与 MySQL 迁移

SQLite 中四张表：

- `runs`：每次运行一条记录（`run_time`、抓取页数、`adult_count`、`video_count`、JSON 路径）；
- `sites`：站点库，按 `url` 唯一去重（`name`、`adult_score`、`video_score`、`is_video`、`first_seen`、`last_seen`、`confirmed_count`）；
- `blocklist`：排除名单（非目标站点域名，只增不减）；
- `dead`：死链名单（域名 + 连续失败次数）。

迁移到 MySQL 只需三步（SQL 逻辑不变，均使用参数化查询）：

1. `pip install pymysql`；
2. 用 `sql/schema.sql` 建表（字段与 SQLite 完全对齐）；
3. 把 `crawler/storage.py` 中的连接替换为 `pymysql.connect(...)`，
   并把 SQL 占位符 `?` 换成 `%s`。

## 种子自进化机制

- **URL 通道**：每次发现的站点 URL 都写入 `sites` 表；下次运行 `load_previous_urls()`
  会读取它们作为种子，继续滚雪球式向外扩展。
- **词通道**：`keywords.py` 用 jieba 对成果标题分词，统计高频词，把 top3 回写到
  `keywords.json`，让下一轮的搜索词更贴合真实站点。

## 排除名单（非目标站点）

爬取时对每个域名做统计：被抓取次数、其中成人内容页数、完全无成人信号的页数。
每次运行结束后，满足「抓取 ≥ `MIN_BLOCK_OCCURRENCE` 次，且所有页面成人信号都为 0」的域名
（典型如新闻站、门户站）会被写入数据库的 `blocklist` 表。该名单**只增不减**，下次运行直接跳过，
从算法层面减少对同一非目标服务器的重复抓取。

## 交互式数据查询

运行结束后，命令行会询问是否进入数据查询。查询菜单提供：

1. **站点库**：查看所有发现的成人内容，可按「全部 / 视频 / 非视频」筛选；
2. **排除名单**：查看非目标站点域名；
3. **死链名单**：查看已判死的域名及其连续失败次数；
4. **统计概览**：站点 / 运行 / 排除 / 死链 的数量汇总；
5. **人工筛查**：把「成人但非视频」的站点逐个呈现，可标记为视频站或删除。

## 算法去重

- **站内页面上限**：单次运行内，同一域名的页面若「全部无成人信号」，抓到 `MAX_PAGES_PER_DOMAIN`
  页后就不再入队，避免对同一非目标服务器反复抓取；一旦该域名出现成人信号则不受限。
- **种子域名去重**：历史成果按域名去重（每个域名只留一个代表 URL），避免把同一站的几十个页面都当种子。
- **死链清理**：历史种子域名连续 `MAX_DEAD_FAILURES` 次「尝试了却全部失败」则标记为死链，
  从种子中排除；成功抓到内容则自动复活。

## 网络鲁棒性与断点续爬

- **重试退避**：超时 / 连接错误 / 5xx 等瞬时失败会重试 `MAX_RETRIES` 次，间隔指数增长；
- **断网看门狗**：连续 `MAX_CONSECUTIVE_FAILURES` 次网络失败判定断网，暂停 `NETWORK_PAUSE` 秒后重试，
  超过 `MAX_NETWORK_PAUSES` 次则放弃本次运行并保存断点；
- **断点续爬**：每抓取 `CHECKPOINT_INTERVAL` 页把队列、去重集合、已有成果写入 `output/checkpoint.json`。
  断网或 Ctrl+C 中断后，下次运行 `python main.py` 会**自动从断点续爬**，不丢结果。
  正常运行结束会自动清理断点文件。

## 防循环机制

- `seen` 集合记录所有已入队 URL 的**规范化形式**，同一页面不会重复入队；
- `normalize_url()` 统一：小写主机名、去默认端口、去锚点、去尾部斜杠、去跟踪参数；
- 因此 `http://A.com`、`http://a.com:80`、`http://A.com/#x` 会被视为同一页面，A→B→A 不死循环。

## 多语言：Java 复核工具（tools/UrlChecker.java）

核心爬虫用 Python（网络 I/O + 解析，最合适）；另提供一个**独立实现的 Java 复核工具**，
用完全不同的 HTTP 栈（JDK 内置 `HttpClient`）对爬虫产出的 URL 做二次校验：

- 自动读取 `output/*.json` 里记录的所有网址（或传入 URL 列表文件）；
- 以 Android 移动端 User-Agent 并发请求，跟随重定向，报告最终落地 URL、HTTP 状态；
- 用于交叉验证：有些站点会屏蔽 Python 的请求头/UA，却对 Java 的请求放行。

编译运行（在项目根目录，需 JDK，无第三方依赖）：

```bash
javac tools/UrlChecker.java
java -cp tools UrlChecker           # 自动扫 output/*.json
java -cp tools UrlChecker urls.txt  # 或指定「每行一个 URL」的列表文件
```

> 关于 C/C++：本机未安装 C/C++ 编译器；且本爬虫的瓶颈是网络 I/O（占 99%），
> 当前规模（约 15 个关键词、千页级）下 C/C++ 热点（如 Aho-Corasick、Bloom filter）
> 不会带来可感知的提速，故不为了「看起来多语言」而硬塞无用组件。
> Android 应用需 Android SDK，属另一个项目，此处不展开。

## 边界

本项目仅用于教学，只发现、识别、记录公开站点，不进行任何数据窃取、绕过验证码或
破坏目标服务器。请遵守当地法律法规与目标网站的访问条款。
