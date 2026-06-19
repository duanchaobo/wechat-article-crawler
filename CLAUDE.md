# CLAUDE.md

本文件为 Claude Code（claude.ai/code）在此仓库中工作时提供指引。

## 项目概述

基于 Flask + Playwright 的微信公众号文章爬虫。通过浏览器自动化登录 mp.weixin.qq.com，从指定公众号抓取文章列表，提取文章元数据（标题、URL、摘要、封面图），并存储在内存中。结果通过 Bootstrap 前端模板展示。

## 常用命令

```bash
# 安装依赖
pip install -r requirements.txt

# 首次安装 Playwright 浏览器
playwright install chromium

# 启动 Flask 应用
python app.py
# 然后打开 http://localhost:5000
```

## 代码架构

### `app.py` — Flask Web 服务
- 路由：`/`（首页）、`/crawl`（开始抓取）、`/results`（JSON 格式查看结果）
- 维护一个内存中的抓取结果列表 `crawl_results`
- 调用 `crawl_public_accounts.py` 中的爬虫执行抓取

### `crawl_public_accounts.py` — 爬虫逻辑
- `WeChatPublicAccountCrawler` 类：协调完整的抓取流程
  - `login()` / `check_login()`：使用 Playwright 导航到 mp.weixin.qq.com，加载 `wechat_cookies.json` 中的 cookie，验证登录状态
  - `search_account()`：通过平台搜索界面查找公众号
  - `get_articles()`：滚动文章列表页面并提取文章卡片
  - `crawl()`：高层方法，串联 login → search → get_articles

### `templates/index.html` — Flask 模板
- 基于 Bootstrap 5 的 UI，提供输入公众号名称的表单
- 以响应式卡片布局展示抓取结果

### `wechat_cookies.json` — 认证 Cookie
- mp.weixin.qq.com 的预存 cookie，避免每次手动扫码登录
- cookie 过期后需要刷新

### `项目需求.md` — 项目需求文档（中文）

## 关键设计细节

- 爬虫使用 Playwright（Chromium）的非无头模式 — 初始登录流程需要可见的浏览器窗口
- Cookie 保存/加载自 `wechat_cookies.json`；登录失败时，用户需在浏览器窗口中手动重新扫码
- 文章数据仅存储在内存中（Flask 进程内存）— 无数据库
- 爬虫目标为 `mp.weixin.qq.com` 并解析其 DOM 结构，微信前端改版后可能失效
- 抓取过程为同步 — `/crawl` 端点会阻塞直到抓取完成
- 底层使用 `playwright.async_api`（Playwright 的异步 API），但 Flask 路由通过 `asyncio.run()` 运行