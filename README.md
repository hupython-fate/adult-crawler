# 链式成人网站发现爬虫（教学项目）

一个**域名级**的链式爬虫：从关键词出发链式抓取，**只收集域名（不判断内容）**，按可注册域名
去重后，交人工判断成 **黑 / 白 / 灰** 三类。附带 Web 管理界面、动态渲染、下载地址收集、
Java 复核工具。

> 用途说明：本项目仅做「发现、收集、记录」公开站点的域名与下载地址，不下载或存储任何
> 图片、视频或用户数据。请遵守目标网站 robots 约定，礼貌抓取。

---

## 快速开始（运行命令）

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2.（可选）开启动态渲染

默认关闭（因为慢）。要渲染 JS/广告后提取链接，先下载浏览器内核：

```bash
playwright install chromium
```

然后把 `crawler/config.py` 里的 `USE_DYNAMIC` 改成 `True`。

### 3. 运行爬虫（核心命令）

```bash
python main.py
```

启动后会依次询问：

1. **递归层数**（回车默认 5，范围自动钳制到 2~1000）；
2. 若检测到**上次未完成的断点**，询问是否续爬（`n` 则删除断点重来）；
3. 爬取结束后进入**交互菜单**：人工判断、查看名单、管理名单等。

### 4.（可选）启动 Web 管理界面

```bash
uvicorn webui:app --reload
```

浏览器打开 <http://127.0.0.1:8000>（API 文档见 <http://127.0.0.1:8000/docs>）。
Web 界面与命令行读写同一个 SQLite 数据库，可随时切换。

### 5.（可选）运行 Java 复核工具

```bash
javac tools/UrlChecker.java
java -cp tools UrlChecker
```

用 Java 的独立 HTTP 栈对爬到的网址做二次校验（交叉验证）。

---

## 工作原理（完整流程）

```
python main.py
  ↓ ① 问递归层数（默认 5，2~1000）
  ↓ ② 加载黑名单（成人站，作种子）与白名单（非成人站，跳过）
  ↓ ③ 生成种子：搜索引擎关键词 + 黑名单域名
  ↓ ④ 异步链式抓取【只收集域名 + 下载地址，不做任何内容判断】
  ↓ ⑤ 按可注册域名去重（www.x.com / news.x.com 合并为 x.com）
  ↓ ⑥ 白名单已有的跳过，其余写入灰名单（待判断）
  ↓ ⑦ 人工判断：灰名单 → 黑名单（成人站）/ 白名单（非成人站）
  ↓ ⑧ 从黑名单标题提取高频词 → 更新 keywords.json
  ↓ ⑨ 统计汇总
```

核心思想：**收集与判断彻底分离**。爬虫只负责"找新域名"，是否真是成人站由人判断，
因此不会出现"把 200 篇 18 禁游戏新闻误判成 200 个站点"这类问题。

## 三种名单（域名级，一张表一个枚举字段）

| 名单 | 状态值 | 含义 | 用途 |
|---|---|---|---|
| 黑名单 | `black` | 已确认的成人站 | 作为下次种子继续滚雪球 |
| 白名单 | `white` | 已确认的非成人站 | 爬取时直接跳过 |
| 灰名单 | `gray` | 待人工判断 | 新收集、还没分类的域名 |

数据库中只有一张 `domains` 表，`status` 字段就是上面的枚举。

## 交互菜单（CLI）

```
1. 查看黑名单（成人站）
2. 查看白名单（非成人站）
3. 查看灰名单（待判断）
4. 人工判断（灰名单 -> 黑/白）
5. 管理名单（黑/白改回灰，纠正误判）
6. 查看下载地址
7. 统计概览
0. 退出
```

## 目录结构

```
adult-crawler/
├── main.py                # 爬虫入口（命令行）
├── webui.py               # Web 管理界面（FastAPI）
├── requirements.txt
├── keywords.json          # 种子关键词（可手编辑，运行后自动进化）
├── crawler/               # 核心包
│   ├── config.py          # 全局配置
│   ├── engine.py          # 异步爬取引擎（收集域名 + 下载地址）
│   ├── fetcher.py         # 异步 HTTP 抓取（aiohttp）
│   ├── renderer.py        # 动态渲染（Playwright，可选）
│   ├── extractor.py       # 链接提取 / URL 规范化 / 可注册域名
│   ├── seeder.py          # 搜索引擎种子生成
│   ├── storage.py         # SQLite 持久化（domains / downloads 表）
│   ├── keywords.py        # 关键词加载 + 自进化（jieba）
│   ├── query.py           # 交互式查询 / 人工判断 / 管理
│   ├── checkpoint.py      # 断点续爬
│   └── logger.py          # 日志子系统
├── tools/
│   └── UrlChecker.java    # Java 复核工具（独立 HTTP 栈）
├── sql/
│   └── schema.sql         # 等价的 MySQL 建表语句（迁移用）
└── output/                # 运行产物（db / 日志 / 断点，已 gitignore）
```

## 配置（`crawler/config.py`）

| 配置 | 默认 | 说明 |
|---|---|---|
| `DEFAULT_DEPTH` | `5` | 默认递归层数 |
| `MIN_DEPTH` / `MAX_DEPTH_CAP` | `2` / `1000` | 层数钳制范围 |
| `MAX_PAGES` | `5000` | 单次运行最多抓取的页面总数 |
| `MAX_PAGES_PER_DOMAIN` | `3` | 同一域名最多抓取的页数 |
| `CONCURRENCY` | `64` | 异步并发连接数 |
| `REQUEST_DELAY` / `REQUEST_TIMEOUT` | `0.15` / `8` | 批间隔 / 单请求超时（秒） |
| `USE_DYNAMIC` | `False` | 是否用 Playwright 动态渲染 |
| `DYNAMIC_CONCURRENCY` | `8` | 动态渲染并发页数 |
| `SEARCH_ENGINE` | `"bing"` | 搜索引擎（可改 `"baidu"`） |
| `MAX_RETRIES` | `3` | 瞬时网络失败重试次数 |
| `MAX_CONSECUTIVE_FAILURES` | `10` | 连续失败达该值判定断网 |
| `NETWORK_PAUSE` | `30` | 断网后暂停等待秒数 |
| `CHECKPOINT_INTERVAL` | `100` | 每抓取这么多页保存一次断点 |
| `LOG_LEVEL` | `INFO` | 日志级别（`DEBUG` 显示每页细节） |
| `AUTO_COMMIT` | `True` | 运行结束自动 git 提交 |

## 数据库

SQLite 文件：`output/adult_sites.db`，两张表：

- **`domains`**：域名（可注册域名，主键去重）+ `status`（`gray`/`black`/`white`）+ 标题、示例 URL、时间戳；
- **`downloads`**：下载地址（URL 主键去重）+ 来源域名。

MySQL 迁移：见 `sql/schema.sql`（字段与 SQLite 对齐，逻辑不变，只需换连接与占位符 `?`→`%s`）。

## 去重机制（可注册域名）

使用 `tldextract`（内置公共后缀表）提取 **eTLD+1 可注册域名**：

- `www.3dmgame.com`、`news.3dmgame.com`、`ol.3dmgame.com` → 都归为 `3dmgame.com`；
- `news.sina.com.cn` → `sina.com.cn`（正确识别 `.com.cn` 等二级后缀）。

同一域名只保留一行；已有数据会在启动时自动迁移合并（重复时按 黑 > 白 > 灰 优先级保留分类）。

## 动态渲染（Playwright）

默认关闭。开启后，用无头 Chromium 渲染 JS（含广告位动态加载的链接）再提取，能发现静态抓取
看不到的网址，但速度会明显变慢。Playwright 不可用时自动回退到静态抓取，不会崩溃。

## 断点续爬与鲁棒性

- **重试退避**：超时 / 连接错误 / 5xx 自动重试，间隔指数增长；
- **断网看门狗**：连续失败判定断网，暂停重试，多次仍断则保存断点后退出；
- **断点续爬**：每 100 页把队列、去重集合、已收集域名写入 `output/checkpoint.json`，
  Ctrl+C 或断网中断后，下次运行询问是否续爬，不丢结果；
- **Ctrl+C 优雅退出**：不报错，保存断点后退出。

## 多语言

- **核心**用 Python（网络 I/O + 解析最合适）；
- **`tools/UrlChecker.java`**：用 Java 独立 HTTP 栈对网址做二次校验（交叉验证）；
- 未使用 C/C++：本机无编译器，且当前规模网络 I/O 占主导，C/C++ 热点无感知收益；
- 未做 Android：需 Android SDK，属另一个项目。

## 边界

本项目仅用于教学，只发现、收集、记录公开站点的域名与下载地址，不进行任何数据窃取、
绕过验证码或破坏目标服务器。请遵守当地法律法规与目标网站的访问条款。
