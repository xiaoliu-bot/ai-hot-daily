# -*- coding: utf-8 -*-
"""
AI HOT 日报 -> 单文件 HTML 仪表盘生成器
- 自行通过 API 拉取当日日报（含回退逻辑）
- 输出到 docs/index.html（GitHub Pages 默认源目录）
- 仅用标准库，可在本地与 GitHub Actions 中直接运行
用法:  python generate.py
可选环境变量:  OUTPUT=docs/index.html  FALLBACK_DATE=2026-07-20
"""
import json
import os
import datetime
import urllib.request
import urllib.error

BASE = "https://aihot.virxact.com"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

CANON = ["模型发布/更新", "产品发布/更新", "行业动态", "论文研究", "技巧与观点"]
COLORS = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#ec4899"]

OUTPUT = os.environ.get("OUTPUT", "docs/index.html")


# ---------- 网络 ----------
def fetch(path):
    url = BASE + path
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_daily(date=None):
    """返回日报 dict；404(当日未生成) 返回 None。"""
    try:
        return fetch(f"/api/public/daily/{date}" if date else "/api/public/daily")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def beijing_today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date().isoformat()


# ---------- 时间工具 ----------
def to_beijing(dt_utc):
    if not dt_utc:
        return None
    dt = datetime.datetime.fromisoformat(dt_utc.replace("Z", "+00:00"))
    return dt + datetime.timedelta(hours=8)


def trunc(s, n=60):
    s = (s or "").strip()
    return s[:n] + "…" if len(s) > n else s


# ---------- 主流程 ----------
def build_report():
    today = beijing_today()
    raw = fetch_daily()
    if raw is None:
        # 完全没有日报：取归档里最近一期
        arch = fetch("/api/public/dailies?take=1")
        raw = fetch_daily(arch["items"][0]["date"])
    is_fallback = raw["date"] != today

    sec_map = {s["label"]: s for s in raw.get("sections", [])}
    sections = []
    for i, label in enumerate(CANON):
        s = sec_map.get(label, {"label": label, "items": []})
        sections.append({"label": label, "color": COLORS[i], "items": s.get("items", [])})

    num = 0
    for s in sections:
        for it in s["items"]:
            num += 1
            it["_num"] = num
            it["_url"] = it.get("sourceUrl") or it.get("permalink") or "#"
            it["_source"] = it.get("sourceName") or "AI HOT"
            it["_summary"] = it.get("summary") or ""

    wd = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    d = datetime.date.fromisoformat(raw["date"])
    date_human = f"{d.year}年{d.month}月{d.day}日 {wd[d.weekday()]}"

    gen = to_beijing(raw.get("generatedAt"))
    gen_human = f"{gen.year}年{gen.month}月{gen.day}日 {gen.hour:02d}:{gen.minute:02d}（北京时间）" if gen else ""
    ws, we = to_beijing(raw.get("windowStart")), to_beijing(raw.get("windowEnd"))
    window_human = f"{ws.year}年{ws.month}月{ws.day}日 — {we.year}年{we.month}月{we.day}日（北京时间）" if ws and we else ""

    report = {
        "date": raw["date"],
        "dateHuman": date_human,
        "isFallback": is_fallback,
        "fallbackDateHuman": date_human if is_fallback else "",
        "total": num,
        "stats": [{"label": s["label"], "count": len(s["items"]), "color": s["color"]} for s in sections],
        "sections": [
            {
                "label": s["label"], "color": s["color"],
                "items": [
                    {"num": it["_num"], "title": it.get("title", ""),
                     "summary": trunc(it["_summary"]), "source": it["_source"], "url": it["_url"]}
                    for it in s["items"]
                ],
            } for s in sections
        ],
        "generatedAtHuman": gen_human,
        "windowHuman": window_human,
        "source": raw.get("attribution", {}).get("source", "AI HOT"),
        "canonical": raw.get("attribution", {}).get("canonical", "https://aihot.virxact.com"),
    }
    return report


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>AI HOT 日报仪表盘</title>
<style>
  :root{
    --bg:#f4f6fb; --card:#ffffff; --ink:#1f2937; --sub:#6b7280;
    --line:#e5e7eb; --brand:#4f46e5;
  }
  *{box-sizing:border-box;}
  html{scroll-behavior:smooth;}
  body{
    margin:0; background:var(--bg); color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei","Hiragino Sans GB",sans-serif;
    line-height:1.6;
  }
  a{color:inherit;}
  .wrap{max-width:1180px; margin:0 auto; padding:0 18px;}

  .hero{
    background:linear-gradient(135deg,#4f46e5 0%,#7c3aed 55%,#9333ea 100%);
    color:#fff; padding:38px 0 30px;
  }
  .hero .kicker{font-size:13px; letter-spacing:2px; opacity:.85; margin:0 0 8px;}
  .hero h1{margin:0; font-size:30px; font-weight:800; letter-spacing:.5px;}
  .hero .date{margin:6px 0 0; font-size:16px; opacity:.95;}
  .hero .total{margin:18px 0 20px; font-size:15px; opacity:.95;}
  .hero .total b{font-size:26px; font-weight:800; margin-right:4px;}
  .stats{display:flex; flex-wrap:wrap; gap:10px;}
  .stat{
    background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.25);
    border-radius:12px; padding:10px 14px; min-width:118px; backdrop-filter:blur(4px);
  }
  .stat .n{font-size:22px; font-weight:800; line-height:1.1;}
  .stat .l{font-size:12.5px; opacity:.92; margin-top:2px;}

  .fallback{
    max-width:1180px; margin:14px auto 0; padding:10px 14px;
    background:#fff7ed; border:1px solid #fed7aa; color:#9a3412;
    border-radius:10px; font-size:14px;
  }

  nav.toc{
    position:sticky; top:0; z-index:20; background:rgba(255,255,255,.92);
    backdrop-filter:blur(8px); border-bottom:1px solid var(--line);
    box-shadow:0 2px 10px rgba(15,23,42,.05);
  }
  nav.toc .wrap{display:flex; flex-wrap:wrap; gap:8px; padding:10px 18px;}
  nav.toc a{
    text-decoration:none; font-size:13.5px; color:var(--ink);
    padding:6px 12px; border-radius:999px; border:1px solid var(--line);
    background:#fff; display:inline-flex; align-items:center; gap:6px; transition:.15s;
  }
  nav.toc a:hover{border-color:var(--brand); color:var(--brand);}
  nav.toc a .dot{width:8px; height:8px; border-radius:50%; display:inline-block;}
  nav.toc a .cnt{font-size:11px; color:var(--sub);}

  main{padding:26px 0 10px;}
  .section{margin:0 0 34px; scroll-margin-top:64px;}
  .sec-head{display:flex; align-items:center; gap:12px; margin:0 0 16px;}
  .sec-bar{width:6px; height:26px; border-radius:4px;}
  .sec-head h2{margin:0; font-size:20px; font-weight:800;}
  .sec-head .badge{
    font-size:12px; color:#fff; padding:2px 10px; border-radius:999px; font-weight:700;
  }
  .grid{
    display:grid; gap:16px;
    grid-template-columns:repeat(auto-fill,minmax(300px,1fr));
  }
  .card{
    background:var(--card); border:1px solid var(--line); border-radius:16px;
    padding:18px 18px 16px; display:flex; flex-direction:column; gap:10px;
    transition:.18s; position:relative;
  }
  .card:hover{transform:translateY(-3px); box-shadow:0 10px 26px rgba(15,23,42,.10); border-color:#c7d2fe;}
  .card .top{display:flex; align-items:center; gap:10px;}
  .num{
    flex:0 0 auto; width:30px; height:30px; border-radius:9px;
    color:#fff; font-weight:800; font-size:14px;
    display:flex; align-items:center; justify-content:center;
  }
  .chip{
    font-size:12px; color:var(--sub); background:#f3f4f6;
    border:1px solid var(--line); padding:3px 10px; border-radius:999px;
    white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:100%;
  }
  .card h3{margin:0; font-size:16px; font-weight:700; line-height:1.45;}
  .card p{margin:0; font-size:14px; color:#374151;}
  .card .more{
    margin-top:auto; font-size:13.5px; font-weight:700; text-decoration:none;
    color:var(--brand); display:inline-flex; align-items:center; gap:4px;
  }
  .card .more:hover{text-decoration:underline;}

  footer{
    border-top:1px solid var(--line); margin-top:14px; padding:22px 0 40px;
    color:var(--sub); font-size:13.5px; text-align:center;
  }
  footer a{color:var(--brand); text-decoration:none;}
  @media (max-width:560px){
    .hero h1{font-size:24px;}
    .grid{grid-template-columns:1fr;}
    .stat{min-width:calc(50% - 5px);}
  }
</style>
</head>
<body>
  <header class="hero">
    <div class="wrap">
      <p class="kicker">AI HOT · 每日 AI 晨报</p>
      <h1>AI 日报仪表盘</h1>
      <p class="date" id="heroDate"></p>
      <p class="total">本期共收录 <b id="heroTotal">0</b> 条 AI 动态</p>
      <div class="stats" id="heroStats"></div>
    </div>
  </header>

  <div id="fallbackBox"></div>

  <nav class="toc">
    <div class="wrap" id="toc"></div>
  </nav>

  <main class="wrap" id="main"></main>

  <footer>
    <div class="wrap" id="foot"></div>
  </footer>

<script>
const REPORT = __REPORT_JSON__;

function esc(s){
  return String(s).replace(/[&<>"']/g, c => ({
    '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
  })[c]);
}

document.getElementById('heroDate').textContent = REPORT.dateHuman;
document.getElementById('heroTotal').textContent = REPORT.total;

const hs = document.getElementById('heroStats');
REPORT.stats.forEach(s=>{
  const d = document.createElement('div');
  d.className = 'stat';
  d.innerHTML = `<div class="n" style="color:${s.color}">${s.count}</div><div class="l">${esc(s.label)}</div>`;
  hs.appendChild(d);
});

if(REPORT.isFallback){
  document.getElementById('fallbackBox').innerHTML =
    `<div class="fallback">当日日报尚未生成，已回退展示最近一期（${esc(REPORT.fallbackDateHuman)}）。</div>`;
}

const toc = document.getElementById('toc');
REPORT.sections.forEach((s,i)=>{
  const a = document.createElement('a');
  a.href = '#sec-'+i;
  a.innerHTML = `<span class="dot" style="background:${s.color}"></span>${esc(s.label)} <span class="cnt">${s.items.length}</span>`;
  toc.appendChild(a);
});

const main = document.getElementById('main');
REPORT.sections.forEach((s,i)=>{
  const sec = document.createElement('section');
  sec.className = 'section';
  sec.id = 'sec-'+i;

  const head = document.createElement('div');
  head.className = 'sec-head';
  head.innerHTML =
    `<span class="sec-bar" style="background:${s.color}"></span>`+
    `<h2>${esc(s.label)}</h2>`+
    `<span class="badge" style="background:${s.color}">${s.items.length} 条</span>`;
  sec.appendChild(head);

  const grid = document.createElement('div');
  grid.className = 'grid';

  if(s.items.length === 0){
    const empty = document.createElement('p');
    empty.style.color = 'var(--sub)';
    empty.style.fontSize = '14px';
    empty.textContent = '本版块本期暂无条目。';
    grid.appendChild(empty);
  }

  s.items.forEach(it=>{
    const card = document.createElement('article');
    card.className = 'card';
    card.innerHTML =
      `<div class="top">`+
        `<span class="num" style="background:${s.color}">${it.num}</span>`+
        `<span class="chip" title="${esc(it.source)}">${esc(it.source)}</span>`+
      `</div>`+
      `<h3>${esc(it.title)}</h3>`+
      `<p>${esc(it.summary)}</p>`+
      `<a class="more" href="${esc(it.url)}" target="_blank" rel="noopener noreferrer">阅读原文 →</a>`;
    grid.appendChild(card);
  });

  sec.appendChild(grid);
  main.appendChild(sec);
});

document.getElementById('foot').innerHTML =
  `本期共 <b style="color:var(--ink)">${REPORT.total}</b> 条 · `+
  `数据来源：${esc(REPORT.source)}（<a href="${esc(REPORT.canonical)}" target="_blank" rel="noopener noreferrer">${esc(REPORT.canonical)}</a>）`+
  (REPORT.generatedAtHuman ? ` · 生成于 ${esc(REPORT.generatedAtHuman)}` : '')+
  (REPORT.windowHuman ? `<br>覆盖区间：${esc(REPORT.windowHuman)}` : '');
</script>
</body>
</html>
"""


def main():
    report = build_report()
    html = HTML.replace("__REPORT_JSON__", json.dumps(report, ensure_ascii=False))
    out = OUTPUT
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"written: {out}")
    print("date:", report["dateHuman"], "| total:", report["total"], "| isFallback:", report["isFallback"])


if __name__ == "__main__":
    main()
