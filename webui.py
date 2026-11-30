# -*- coding: utf-8 -*-
"""
Web 界面：在浏览器里查看 / 管理 黑名单(成人站) / 白名单(非成人站) / 灰名单(待判断)。

运行：
    pip install fastapi uvicorn
    uvicorn webui:app --reload

访问：http://127.0.0.1:8000
（爬取仍用 `python main.py`，本界面只读写同一个 SQLite 数据库。）
"""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from crawler.storage import init_db, list_domains, count_stats, set_domain_status, list_downloads

app = FastAPI(title="成人网站发现爬虫 - 名单管理")


class StatusUpdate(BaseModel):
    domain: str
    status: str


HTML = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>名单管理</title>
<style>
  body { font-family: -apple-system, "Microsoft YaHei", sans-serif; margin: 0; background: #f5f6f8; color: #222; }
  header { background: #1f2937; color: #fff; padding: 18px 24px; }
  header h1 { margin: 0; font-size: 20px; }
  header .stats { margin-top: 6px; font-size: 14px; color: #cbd5e1; }
  .cols { display: flex; gap: 16px; padding: 20px; align-items: flex-start; flex-wrap: wrap; }
  .col { flex: 1; min-width: 280px; background: #fff; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,.08); overflow: hidden; }
  .col h2 { margin: 0; padding: 12px 16px; font-size: 15px; color: #fff; }
  .black h2 { background: #b91c1c; }
  .white h2 { background: #1d4ed8; }
  .gray h2 { background: #6b7280; }
  .list { max-height: 70vh; overflow-y: auto; }
  .item { padding: 10px 16px; border-bottom: 1px solid #eee; }
  .item .domain { font-weight: 600; word-break: break-all; }
  .item .name { font-size: 12px; color: #6b7280; margin-top: 2px; word-break: break-all; }
  .item .url { font-size: 12px; color: #2563eb; text-decoration: none; word-break: break-all; }
  .actions { margin-top: 6px; }
  .actions button { margin-right: 6px; padding: 3px 10px; font-size: 12px; border: 1px solid #ccc; border-radius: 4px; background: #fff; cursor: pointer; }
  .actions button:hover { background: #eef2ff; }
  .empty { padding: 16px; color: #9ca3af; font-size: 13px; }
</style>
</head>
<body>
<header>
  <h1>链式成人网站发现爬虫 · 名单管理</h1>
  <div class="stats" id="stats">加载中…</div>
</header>
<div class="cols">
  <div class="col black"><h2>黑名单 · 成人站</h2><div class="list" id="black"></div></div>
  <div class="col white"><h2>白名单 · 非成人站</h2><div class="list" id="white"></div></div>
  <div class="col gray"><h2>灰名单 · 待判断</h2><div class="list" id="gray"></div></div>
  <div class="col gray"><h2>下载地址</h2><div class="list" id="downloads"></div></div>
</div>
<script>
const LABEL = {black:'黑名单', white:'白名单', gray:'灰名单'};
function esc(s){return (s||'').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
async function load(){
  const r = await fetch('/api/domains');
  const d = await r.json();
  document.getElementById('stats').textContent =
    `黑 ${d.black.length} · 白 ${d.white.length} · 灰 ${d.gray.length}`;
  render('black', d.black);
  render('white', d.white);
  render('gray', d.gray);
  const dl = await (await fetch('/api/downloads')).json();
  document.getElementById('stats').textContent += ` · 下载 ${dl.length}`;
  document.getElementById('downloads').innerHTML = dl.length
    ? dl.map(x => `<div class="item"><a class="url" href="${esc(x.url)}" target="_blank">${esc(x.url)}</a><div class="name">来源: ${esc(x.domain)}</div></div>`).join('')
    : '<div class="empty">（空）</div>';
}
function buttons(status, domain){
  const targets = status === 'gray' ? ['black','white'] : ['gray'];
  return targets.map(t => `<button onclick="setStatus('${esc(domain)}','${t}')">${status==='gray' ? ('标为'+LABEL[t]) : '改回灰名单'}</button>`).join('');
}
function render(status, items){
  const el = document.getElementById(status);
  if(!items.length){ el.innerHTML = '<div class="empty">（空）</div>'; return; }
  el.innerHTML = items.map(it => `
    <div class="item">
      <div class="domain">${esc(it.domain)}</div>
      ${it.name ? `<div class="name">${esc(it.name)}</div>` : ''}
      ${it.url ? `<a class="url" href="${esc(it.url)}" target="_blank">${esc(it.url)}</a>` : ''}
      <div class="actions">${buttons(status, it.domain)}</div>
    </div>`).join('');
}
async function setStatus(domain, status){
  await fetch('/api/status', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({domain, status})});
  load();
}
load();
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML


@app.get("/api/domains")
def api_domains():
    conn = init_db()
    try:
        return {
            "black": [{"domain": d, "name": n, "url": u} for d, n, u in list_domains(conn, "black")],
            "white": [{"domain": d, "name": n, "url": u} for d, n, u in list_domains(conn, "white")],
            "gray": [{"domain": d, "name": n, "url": u} for d, n, u in list_domains(conn, "gray")],
        }
    finally:
        conn.close()


@app.post("/api/status")
def api_set_status(update: StatusUpdate):
    if update.status not in ("black", "white", "gray"):
        return {"ok": False, "error": "非法状态"}
    conn = init_db()
    try:
        set_domain_status(conn, update.domain, update.status)
        return {"ok": True}
    finally:
        conn.close()


@app.get("/api/stats")
def api_stats():
    conn = init_db()
    try:
        return count_stats(conn)
    finally:
        conn.close()


@app.get("/api/downloads")
def api_downloads():
    conn = init_db()
    try:
        return [{"url": u, "domain": d} for u, d, _ in list_downloads(conn)]
    finally:
        conn.close()
