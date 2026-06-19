#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微信公众号文章爬虫（全自动版）

两阶段流程：

阶段1 - 批量提取文章列表
  对每个公众号：Tab×2 → 粘贴历史消息URL → Enter → 全选复制 → 解析文章列表 → Cmd+W

阶段2 - 提取文章正文
  对每篇文章：Tab×2 → 粘贴文章URL → Enter → 全选复制 → 提取正文 → Cmd+W

自动化失败时可回退到手动模式
"""

import json
import os
import time
import re
import subprocess
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BIZ_MAP = {
    "竞核": "MzkwMjY0ODI1Mg==",
    "游戏葡萄": "MjM5OTc2ODUxMw==",
    # "游戏新知": "Mzg3MzMzNjM3OQ==",
    # "游戏那点事Gamez": "MjM5MDEwMTk2MA==",
    # "GameRes游资网": "MjM5NTMxNTU0MQ==",
    # "GameLook": "MjM5NzQwMjI4MA==",
    # "游戏陀螺": "MjM5Njc5MjgyMA==",
    # "游戏茶馆": "MjM5OTgzNzkyNA==",
    # "游戏日报": "MjM5NTIzNjA2MA==",
    # "DataEye游戏观察": "MzA4MzE0ODIwNA==",
    # "游戏产业报告": "MjM5NDM5NTg4MQ==",
    # "Sensor Tower": "Mzk4ODE0MzI3NQ==",
    # "罗斯基": "MzIwOTc2MjY2MA==",
    # "游戏研究社": "MzIzNzM3NzE2MA==",
    # "游戏价值论": "Mzg2OTU0MTcyMg=="
}


def get_clipboard_html():
    """读取剪贴板中的 HTML 内容"""
    result = subprocess.run(
        ['osascript', '-e', 'return the clipboard as «class HTML»'],
        capture_output=True, text=True
    )
    raw = result.stdout.strip()
    match = re.search(r'«data HTML([0-9A-Fa-f]+)»', raw)
    if match:
        html = bytes.fromhex(match.group(1)).decode('utf-8', errors='replace')
        return html
    text = subprocess.run(['pbpaste'], capture_output=True, text=True).stdout
    return text


def set_clipboard(text):
    """将文本写入系统剪贴板"""
    p = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
    p.communicate(input=text.encode('utf-8'))
    p.wait()


def activate_wechat():
    """激活微信窗口"""
    subprocess.run(['osascript', '-e', '''
        tell application "System Events"
            set frontmost of first application process whose name contains "WeChat" to true
        end tell
    '''], capture_output=True)
    time.sleep(0.5)


def osa(script_lines):
    """执行 AppleScript 单行命令的辅助函数"""
    subprocess.run(['osascript', '-e', script_lines.strip()],
                   capture_output=True, text=True)


def press_tab(n=2):
    """按 n 次 Tab 键"""
    tab_keys = '\n'.join(['key code 48' for _ in range(n)])
    osa(f'''
        tell application "System Events"
            tell process "WeChat"
                {tab_keys}
            end tell
        end tell
    ''')
    time.sleep(0.3)


def press_enter():
    """按下回车键"""
    osa('tell application "System Events" to keystroke return')
    time.sleep(0.5)


def paste_clipboard():
    """Cmd+V 粘贴剪贴板内容"""
    osa('''
        tell application "System Events"
            keystroke "v" using command down
        end tell
    ''')
    time.sleep(0.3)


def select_all_and_copy():
    """Cmd+A 全选，Cmd+C 复制"""
    osa('''
        tell application "System Events"
            keystroke "a" using command down
            delay 0.5
            keystroke "c" using command down
            delay 0.3
        end tell
    ''')
    time.sleep(0.3)


def close_wechat_browser():
    """关闭微信内置浏览器页面 (Cmd+W)，回到搜一搜主页"""
    osa('''
        tell application "System Events"
            keystroke "w" using command down
        end tell
    ''')
    time.sleep(1.5)


def parse_articles_from_html(html, account_name, biz):
    """从 HTML 解析文章列表"""
    articles = []

    hrefs_list = re.findall(r'hrefs="(http[^"]+?__biz=[^"]+?)"', html)
    seen = set()
    unique_urls = []
    for u in hrefs_list:
        clean_url = u.replace('&amp;', '&')
        if clean_url not in seen:
            seen.add(clean_url)
            unique_urls.append(clean_url)

    titles = re.findall(r'<h4[^>]*class="weui_media_title"[^>]*>(.*?)</h4>', html)
    titles = [re.sub(r'<[^>]+>', '', t).strip() for t in titles]

    dates = re.findall(r'<p class="weui_media_extra_info"[^>]*>(.*?)</p>', html, re.DOTALL)
    publish_times = []
    for d in dates:
        m = re.search(r'(\d{4}年\d{1,2}月\d{1,2}日)', d)
        if m:
            parts = re.split(r'[年月日]', m.group(1))
            dt = f"{parts[0]}-{int(parts[1]):02d}-{int(parts[2]):02d}"
            publish_times.append(dt)
        else:
            publish_times.append('')

    today_str = datetime.now().strftime("%Y-%m-%d")
    yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    n = min(len(titles), len(unique_urls))
    for i in range(n):
        pub_time = publish_times[i] if i < len(publish_times) else ''
        if not pub_time.startswith(today_str) and not pub_time.startswith(yesterday_str):
            continue

        url = unique_urls[i]
        if url.startswith("//"):
            url = "https:" + url
        elif not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
        articles.append({
            "title": titles[i],
            "url": url,
            "publish_time": pub_time,
            "account": account_name,
            "biz": biz,
        })

    return articles


def _parse_wan_num(s):
    """将 '1.2万' 格式转为数值 12000，纯数字直接返回"""
    if not s:
        return 0
    s = s.strip()
    m = re.search(r'([\d.]+)\s*万', s)
    if m:
        return int(float(m.group(1)) * 10000)
    m = re.search(r'\d+', s)
    if m:
        return int(m.group())
    return 0


def parse_metrics_from_rendered_html(html):
    """从渲染后的页面 HTML 中提取互动数据

    在 WeChat 浏览器中，Cmd+A/Cmd+C 复制的是渲染后的 DOM。
    互动数据不在 <script> 标签中，而是以可见文本形式出现在
    页面底部的工具栏区域。

    常见的呈现形式：
      - 阅读 12345  或  阅读 1.2万
      - 留言 5  或  条留言
    """
    metrics = {
        "read_count": 0,
        "comment_count": 0,
    }

    # 1. 搜索中文文本 + 数字的模式（渲染后 DOM 中的可见文本）
    # 注意：数字可能出现在 HTML 标签前后，如 阅读<span>12345</span>
    read_patterns = [
        r'阅读[：:\s]*(?:<[^>]+>)*\s*([\d.,]+\s*万?)',
        r'([\d.,]+\s*万?)\s*次阅读',
        r'阅读</span>[^<]*<span[^>]*>([\d.,]+万?)',
    ]
    for p in read_patterns:
        if metrics["read_count"] == 0:
            m = re.search(p, html)
            if m:
                metrics["read_count"] = _parse_wan_num(m.group(1).strip())

    # 留言/评论
    comment_patterns = [
        r'(?:留言|评论)[：:\s]*(?:<[^>]+>)*\s*([\d.,]+\s*万?)',
        r'([\d.,]+\s*万?)\s*条(?:留言|评论)',
        r'([\d.,]+万?)\s*条(?:留言|评论)',
    ]
    for p in comment_patterns:
        if metrics["comment_count"] == 0:
            m = re.search(p, html)
            if m:
                metrics["comment_count"] = _parse_wan_num(m.group(1).strip())

    # 2. 如果中文文本没找到，尝试在 <script> 中找 JS 变量（源 HTML 备选方案）
    if metrics["read_count"] == 0 and metrics["comment_count"] == 0:
        script_patterns = [
            ("read_count", r'var\s+readNum\s*=\s*["\']?([^"\';]+)'),
            ("comment_count", r'var\s+(?:commentNum|comment_count)\s*=\s*["\']?([^"\';]+)'),
        ]
        # 跳过 var readNum = 0 占位符，使用后续有效赋值
        for key, pattern in script_patterns:
            matches = re.findall(pattern, html)
            for m in reversed(matches):
                raw = m.strip()
                if raw in ("0", "''", '""', "null", "undefined", "false"):
                    continue
                val = _parse_wan_num(raw)
                if val > 0:
                    metrics[key] = val
                    break

    # 3. 备选：从 JSON 对象中提取
    if metrics["read_count"] == 0 and metrics["comment_count"] == 0:
        json_patterns = [
            ("read_count", r'"read_num"\s*:\s*(\d+)'),
            ("comment_count", r'"comment_count"\s*:\s*(\d+)'),
        ]
        for key, pattern in json_patterns:
            if metrics[key] == 0:
                for m in re.finditer(pattern, html):
                    val = int(m.group(1))
                    if val > 0:
                        metrics[key] = val
                        break

        # 备选：appmsg_bar_data 对象
        if metrics["read_count"] == 0 or metrics["comment_count"] == 0:
            bar_match = re.search(r'appmsg_bar_data\s*=\s*\{', html)
            if bar_match:
                section = html[bar_match.end():bar_match.end()+2000]
                for key, pat in [("read_count", r'read_num[^:]*:\s*["\']?(\d+)'),
                                 ("comment_count", r'comment_count[^:]*:\s*["\']?(\d+)')]:
                    if metrics[key] == 0:
                        m = re.search(pat, section)
                        if m and int(m.group(1)) > 0:
                            metrics[key] = int(m.group(1))

    return metrics


def parse_content_from_html(html):
    """从文章页面 HTML 中提取正文内容和标题"""
    result = {"text": "", "html": "", "title": ""}

    # 正文: 尝试多种模式
    m = re.search(r'id="js_content"[^>]*>(.*?)</div>', html, re.DOTALL)
    if not m:
        m = re.search(r'class="rich_media_content[^"]*"[^>]*>(.*?)</div>', html, re.DOTALL)
    if not m:
        m = re.search(r'(?:id|class)\s*=\s*["\'][^"\']*(?:js_content|rich_media_content)[^"\']*["\'][^>]*>(.*?)</(?:div|section)>', html, re.DOTALL)
    if m:
        inner = m.group(1)
        text = re.sub(r'<[^>]+>', '', inner)
        text = re.sub(r'\s+', ' ', text).strip()
        result["text"] = text
        result["html"] = inner.strip()

    # 标题
    m = re.search(r'id="activity-name"[^>]*>(.*?)</h', html)
    if m:
        result["title"] = re.sub(r'<[^>]+>', '', m.group(1)).strip()

    return result


def fetch_article_via_wechat(article):
    """通过微信搜一搜打开单篇文章页面，提取正文

    流程：Tab×2 → 粘贴URL → Enter → 等待加载 → 全选复制 → 解析 → Cmd+W
    """
    url = article["url"]

    print(f"  [内容] 通过微信打开文章 (Tab×2 → 粘贴 → Enter)...")

    set_clipboard(url)
    time.sleep(0.3)

    activate_wechat()
    press_tab(2)
    paste_clipboard()
    press_enter()

    print(f"  [内容] 等待文章页面加载 (15s)...")
    time.sleep(15.0)

    print(f"  [内容] 全选复制页面内容...")
    select_all_and_copy()

    html = get_clipboard_html()
    if not html or len(html) < 200:
        print(f"  [内容] 页面内容不足，等待后重试一次...")
        time.sleep(5.0)
        select_all_and_copy()
        html = get_clipboard_html()

    result = {
        "text": "",
        "html": "",
        "error": None,
    }

    if html and len(html) > 200:
        content = parse_content_from_html(html)
        result["text"] = content["text"]
        result["html"] = content["html"]
        if content["title"]:
            article["title"] = content["title"]

        # 提取互动数据 (阅读量、点赞量等) — 从渲染后的 HTML 中提取
        print(f"  [互动] 提取互动数据...")
        metrics = parse_metrics_from_rendered_html(html)
        article["read_count"] = metrics["read_count"]
        article["comment_count"] = metrics["comment_count"]
        print(f"  [内容] {len(result['text'])} 字符 | 阅读:{metrics['read_count']} 留言:{metrics['comment_count']}")

        # 当以下环境变量设置时保存 HTML 到文件用于调试
        if os.environ.get("SAVE_DEBUG_HTML"):
            debug_dir = os.path.join(BASE_DIR, "debug_html")
            os.makedirs(debug_dir, exist_ok=True)
            safe_name = re.sub(r'[\\/:*?"<>|]', '', article['title'])[:30]
            with open(os.path.join(debug_dir, f"{article['account']}_{safe_name}.html"), "w", encoding="utf-8") as f:
                f.write(html)
    else:
        result["error"] = "页面内容获取失败"
        article["read_count"] = 0
        article["comment_count"] = 0
        print(f"  [内容] 失败: 页面内容为空")

    # 关闭页面
    close_wechat_browser()

    return result


def crawl_via_wechat_clipboard(account_name, biz):
    """
    通过微信搜一搜自动提取公众号历史消息

    流程（循环处理每个公众号）：
    1. 切到微信搜一搜主页 → Tab×2 触发网址输入框
    2. 粘贴 URL → Enter 直接跳转历史消息页面
    3. 等待加载 → Cmd+A 全选 → Cmd+C 复制
    4. 读取剪贴板，解析文章列表
    5. Cmd+W 关闭页面，回到搜一搜主页
    """
    url = f"https://mp.weixin.qq.com/mp/profile_ext?action=home&__biz={biz}&scene=124"

    print(f"\n{'='*60}")
    print(f"[开始] {account_name}")
    print(f"链接: {url}")
    print(f"{'='*60}")

    # ---- 步骤1: 写入剪贴板 ----
    set_clipboard(url)
    time.sleep(0.3)

    # ---- 步骤2: 自动化操作微信 ----
    print("[自动] 切到微信 → Tab×2 触发网址输入框...")
    activate_wechat()
    press_tab(2)

    print("[自动] 粘贴 URL + 回车跳转...")
    paste_clipboard()
    press_enter()

    print("[自动] 等待历史消息页面加载 (5s)...")
    time.sleep(5.0)

    print("[自动] 全选复制页面内容...")
    select_all_and_copy()

    # ---- 步骤3: 读取剪贴板 ----
    html = get_clipboard_html()

    if not html or len(html) < 100:
        print(f"\n[手动] 自动流程未获取到内容，请手动操作")
        print(f"  1. 当前应已跳转到 {account_name} 的历史消息页面")
        print(f"  2. Cmd+A 全选，Cmd+C 复制")
        input("  > 完成后按 Enter 键继续...")
        html = get_clipboard_html()
        if not html or len(html) < 100:
            print("[错误] 剪贴板内容仍为空，跳过")
            return []

    # ---- 步骤4: 解析文章 ----
    print(f"[解析] 剪贴板内容长度: {len(html)} 字符")
    articles = parse_articles_from_html(html, account_name, biz)
    print(f"[结果] 解析到 {len(articles)} 篇文章")

    if articles:
        for a in articles[:3]:
            print(f"  - {a['publish_time']} {a['title'][:40]}")
        if len(articles) > 3:
            print(f"  ... 还有 {len(articles)-3} 篇")

    # ---- 步骤5: 关闭页面，回到搜一搜主页 ----
    print("[关闭] 关闭当前页面，回到搜一搜主页...")
    close_wechat_browser()

    return articles


def crawl_all_accounts():
    """主流程——两阶段"""
    all_articles = []

    # ========== 阶段1: 从各公众号历史消息页提取文章列表 ==========
    print("【阶段1】批量提取公众号文章列表")
    print("-" * 60)

    for name, biz in BIZ_MAP.items():
        if not biz:
            print(f"[跳过] {name}: __biz 为空")
            continue
        articles = crawl_via_wechat_clipboard(name, biz)
        all_articles.extend(articles)

    if not all_articles:
        print("[错误] 没有获取到任何文章")
        return []

    # ========== 阶段2: 逐一打开文章提取正文 + 互动数据 ==========
    print(f"\n{'='*60}")
    print(f"【阶段2】获取文章正文 ({len(all_articles)} 篇)")
    print("=" * 60)
    print("将通过微信搜一搜逐一打开以下文章：")
    for i, a in enumerate(all_articles):
        print(f"  #{i+1} [{a['account']}] {a['title'][:45]}")
    print()

    enriched = []
    for i, article in enumerate(all_articles):
        print(f"\n[{i+1}/{len(all_articles)}] {article['account']}: {article['title'][:45]}")
        result = fetch_article_via_wechat(article)
        article["content_text"] = result.get("text", "")
        article["content_html"] = result.get("html", "")

        article["error"] = result.get("error")
        enriched.append(article.copy())

        # 短停顿让界面稳定
        time.sleep(0.5)

    return enriched


def main():
    print("=" * 60)
    print("微信公众号文章爬虫（自动版）")
    print(f"目标: {', '.join(BIZ_MAP.keys())}")
    print("=" * 60)
    print()
    print("准备工作：")
    print("  1. 打开 Mac 微信客户端")
    print("  2. 切换到「搜一搜」页面（光标应在搜索框内闪烁）")
    print("  3. 准备好后程序将自动逐个搜索公众号历史消息")
    print()
    input("> 准备好后按 Enter 键开始自动化流程...")

    start = time.time()
    articles = crawl_all_accounts()
    elapsed = time.time() - start

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(BASE_DIR, f"game_news_{ts}.json")
    json.dump({
        "crawl_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_articles": len(articles),
        "accounts": list(BIZ_MAP.keys()),
        "articles": articles,
    }, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"\n{'='*60}")
    print(f"[完成] {elapsed:.1f}s | {len(articles)} 篇 | {out}")
    if articles:
        print(f"\n文章列表:")
        for i, a in enumerate(articles[:10]):
            print(f"#{i+1} {a['account']}: {a['title'][:50]}")
            print(f"    正文:{len(a.get('content_text',''))}字符")
    return out


if __name__ == "__main__":
    main()