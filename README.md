# 艾欧泽亚瓜田 · FF14 玩家事件记录站

**一个不需要服务器的静态站。** 内容写在 Markdown，一条命令生成网页，拖到 Cloudflare Pages 就上线。

## 快速开始

```bash
cd ff14-gua
python build.py            # 生成 dist/
```

生成后，**双击 `dist/index.html`** 就能在浏览器里看效果。

想看带本地服务器（推荐，搜索结果更接近线上）：

```bash
python build.py --serve    # 打开 http://127.0.0.1:8080
```

## 怎么加一条新瓜

1. 在 `data/` 里新建文件，如 `003-标题.md`
2. 按 `data/README.md` 的模板写（有完整字段说明）
3. 运行 `python build.py`
4. 刷新浏览器看效果

**文件名就是网址**（`data/003-xxx.md` → `dist/gua/003-xxx.html`）。

## 目录结构

```
ff14-gua/
├── build.py            ← 生成器（不用改，除非加标签）
├── data/               ← 你写内容的地方（每个 .md 一条瓜）
│   ├── README.md       ← 写作规范
│   ├── 001-example.md
│   └── 002-example.md
├── static/
│   └── style.css       ← 样式（改颜色/字体在这里）
└── dist/               ← 生成的网站（部署这个目录）
```

## 部署到 Cloudflare Pages（免费，无服务器）

### 方法一：直接上传（最简单，3 分钟）

1. 打开 https://dash.cloudflare.com/ → 左侧 **Workers & Pages** → **Create** → **Pages** → **Upload assets**
2. 把 `dist/` 整个文件夹拖进去
3. 点 **Deploy**
4. 得到一个网址：`https://你的项目名.pages.dev`

**更新内容**：改完 markdown → `python build.py` → 重新拖一次 `dist/`。

### 方法二：连 GitHub 自动部署（推荐长期用）

1. 在 GitHub 建仓库，把 `ff14-gua` 整个目录推上去
2. Cloudflare Pages → **Connect to Git** → 选仓库
3. **构建命令**：`python build.py`
4. **输出目录**：`dist`
5. 以后每次 `git push`，网站自动更新

> 注意：Cloudflare Pages 的构建环境默认带 Python 3，`build.py` 只用标准库，无需 `requirements.txt`。

## 内容红线（写之前读一遍）

| # | 规则 | 为什么 |
|---|---|---|
| 1 | **不写真实姓名、手机号、QQ 号、住址** | 隐私侵权 |
| 2 | **不写无证据的定性**（「骗子」→「收款未发货，附记录」） | 诽谤风险：转发 500 / 浏览 5000 可入刑 |
| 3 | **对方回应要登**，同等篇幅 | 公平原则，也是免责基础 |
| 4 | **必须有申诉/删除通道** | `about.html` 已写好，保持可用 |

**本站的定位：记事实，不判人品。**

## 已实现的功能

- 首页：卡片列表 + **关键词搜索**（纯前端，无需后端）
- **标签筛选**（绝本 / 零式 / 团队矛盾 / 代练 / RMT …）
- 详情页：时间线、证据来源、当事人回应、状态标签
- 状态四档：未回应 / 已回应 / 已解决 / 存疑
- 免责与申诉页（`about.html`）
- 响应式（手机上单列）
- 暗色主题

## 想改哪里

| 想改 | 改哪 |
|---|---|
| 站点名字、副标题 | `build.py` 顶部 `SITE_TITLE` / `SITE_SUB` |
| 标签列表 | `build.py` 顶部 `TAGS` |
| 配色 | `static/style.css` 顶部 `:root` 变量 |
| 页面结构 | `build.py` 里的 `PAGE` / `CARD` 模板 |

## 后续可以加（按需）

- **全文搜索**（现在只搜标题+摘要，可换 Pagefind 索引正文）
- **时间轴视图**（按月份分组）
- **角色聚合页**（同一个 ID 的所有瓜）
- **RSS 订阅**
- **投稿表单**（腾讯文档 / 飞书表单，像参考站那样）
