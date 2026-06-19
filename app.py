#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
游戏圈热点排行 Web 服务器
从爬虫输出的 JSON 文件中读取数据并展示在动态仪表盘上
"""

import json
import os
import glob
from datetime import datetime
from flask import Flask, jsonify, render_template, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)

cache = {
    "articles": [],
    "last_update": "暂无数据",
    "total_articles": 0,
}


def load_latest_data():
    """加载最新的 game_news_*.json 文件"""
    files = sorted(
        glob.glob(os.path.join(BASE_DIR, "game_news_*.json")),
        key=os.path.getmtime,
        reverse=True,
    )
    if files:
        latest = files[0]
        try:
            with open(latest, "r", encoding="utf-8") as f:
                data = json.load(f)
            cache["articles"] = data.get("articles", [])
            cache["total_articles"] = data.get("total_articles", 0)
            cache["last_update"] = data.get("crawl_time", "未知")
            print(f"[数据] 已加载: {latest} ({cache['total_articles']} 篇)")
            return True
        except Exception as e:
            print(f"[数据] 加载失败: {e}")
    return False


@app.route("/")
def index():
    return render_template("index.html",
                           last_update=cache["last_update"],
                           total=cache["total_articles"],
                           is_crawling=False)


@app.route("/api/articles")
def api_articles():
    articles = cache["articles"]

    sort_by = request.args.get("sort", "publish_time")
    order = request.args.get("order", "desc")

    if sort_by in ["read_count", "comment_count", "publish_time"]:
        reverse = (order == "desc")
        if sort_by == "publish_time":
            articles = sorted(articles, key=lambda x: x.get(sort_by, ""), reverse=reverse)
        else:
            articles = sorted(articles, key=lambda x: x.get(sort_by, 0), reverse=reverse)

    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    start = (page - 1) * per_page
    end = start + per_page

    return jsonify({
        "success": True,
        "articles": articles[start:end],
        "total": len(articles),
        "page": page,
        "per_page": per_page,
        "last_update": cache["last_update"],
        "is_crawling": False,
        "accounts": sorted(set(a.get("account", "") for a in articles)),
    })


@app.route("/api/reload")
@app.route("/api/refresh", methods=["GET", "POST"])
def api_reload():
    """重新加载最新的数据文件"""
    success = load_latest_data()
    return jsonify({
        "success": success,
        "total_articles": cache["total_articles"],
        "last_update": cache["last_update"],
    })


@app.route("/api/status")
def api_status():
    """返回当前状态（非爬取中）"""
    return jsonify({
        "is_crawling": False,
        "last_update": cache["last_update"],
        "total_articles": cache["total_articles"],
    })


if __name__ == "__main__":
    load_latest_data()

    port = 5000
    import socket
    while port < 5010:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                break
        port += 1

    print(f"\n{'='*60}")
    print("🔥 游戏圈热点排行系统")
    print(f"   数据: {cache['total_articles']} 篇文章")
    print(f"   更新: {cache['last_update']}")
    print(f"   Web: http://localhost:{port}")
    print("=" * 60)
    print("使用方法: 运行爬虫后刷新本页面即可")
    print("  python3 crawl_public_accounts.py")
    print(f"{'='*60}\n")

    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
