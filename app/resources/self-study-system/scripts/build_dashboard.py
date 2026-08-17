#!/usr/bin/env python3
"""生成自学系统家长看板 dashboard.html（自包含、离线可开）。

用法:
  python3 build_dashboard.py --records ~/.workbuddy/self-study/records \
                             --output ~/.workbuddy/self-study/dashboard.html

读取记录库（profile.json / plans/ / records/YYYY-MM-DD/*.json / reports/*.md），
渲染为孩子状况总览，数据内嵌进 HTML，无需服务器即可打开。
"""
import argparse
import html
import json
import os
import re
from datetime import datetime

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[warn] 跳过无法解析的 JSON: {path} ({e})")
        return None


def read_text(path, limit=8000):
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        return text if len(text) <= limit else text[:limit] + "\n…（内容过长已截断）"
    except Exception as e:
        print(f"[warn] 读取失败: {path} ({e})")
        return ""


def collect_records(records_dir):
    records = []
    day_dir = os.path.join(records_dir, "records")
    if os.path.isdir(day_dir):
        for day in sorted(os.listdir(day_dir), reverse=True):
            full = os.path.join(day_dir, day)
            if not os.path.isdir(full) or not DATE_RE.match(day):
                continue
            for name in sorted(os.listdir(full)):
                if not name.endswith(".json"):
                    continue
                path = os.path.join(full, name)
                data = load_json(path)
                if not data:
                    continue
                kind = "evidence" if name.startswith("evidence") else "learning_unit"
                records.append({"date": day, "file": name, "kind": kind, "data": data})
    return records


def collect_plans(plans_dir):
    out = []
    if os.path.isdir(plans_dir):
        for name in sorted(os.listdir(plans_dir), reverse=True):
            if name.endswith(".md"):
                out.append({"file": name, "content": read_text(os.path.join(plans_dir, name))})
    return out


def collect_reports(reports_dir):
    out = []
    if os.path.isdir(reports_dir):
        for name in sorted(os.listdir(reports_dir), reverse=True):
            if name.endswith(".md"):
                out.append({"file": name, "content": read_text(os.path.join(reports_dir, name))})
    return out


def level_distribution(records):
    dist = {"L1": 0, "L2": 0, "L3": 0, "L4": 0, "未判定": 0}
    for r in records:
        if r["kind"] != "learning_unit":
            continue
        d = r["data"]
        if d.get("assessment_type") == "knowledge":
            lv = d.get("mastery_level")
            if lv in dist:
                dist[lv] += 1
            else:
                dist["未判定"] += 1
    return dist


def build_dashboard(records_dir, output):
    profile = load_json(os.path.join(records_dir, "profile.json")) or {}
    records = collect_records(records_dir)
    plans = collect_plans(os.path.join(records_dir, "plans"))
    reports = collect_reports(os.path.join(records_dir, "reports"))
    dist = level_distribution(records)

    data = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "profile": profile,
        "records": records,
        "plans": plans,
        "reports": reports,
        "level_dist": dist,
    }
    payload = json.dumps(data, ensure_ascii=False)

    html_doc = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>自学陪学 · 家长看板</title>
<style>
:root { --bg:#17191c; --card:#22252a; --card2:#2a2e34; --line:#33383f; --text:#e6e6e6; --muted:#9aa0a6; --accent:#2dd4bf; --warn:#f0a35e; }
* { box-sizing:border-box; margin:0; padding:0; }
body { background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif; padding:24px 16px 48px; line-height:1.6; }
.wrap { max-width:900px; margin:0 auto; }
h1 { font-size:20px; font-weight:600; }
h2 { font-size:15px; font-weight:600; margin:28px 0 12px; color:var(--accent); }
.sub { color:var(--muted); font-size:13px; margin-top:4px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; margin-bottom:12px; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; }
.f { background:var(--card2); border-radius:8px; padding:10px 12px; }
.f .k { color:var(--muted); font-size:12px; }
.f .v { font-size:14px; margin-top:2px; }
.badge { display:inline-block; padding:1px 8px; border-radius:10px; font-size:12px; background:var(--card2); border:1px solid var(--line); margin-right:6px; }
.badge.knowledge { border-color:#2dd4bf; color:#2dd4bf; }
.badge.writing, .badge.habit, .badge.reading_process { border-color:#7aa2f7; color:#7aa2f7; }
.badge.lv { border-color:#f0a35e; color:#f0a35e; }
.item { border-bottom:1px solid var(--line); padding:10px 0; }
.item:last-child { border-bottom:none; }
.time { color:var(--muted); font-size:12px; }
details { margin-top:6px; }
summary { cursor:pointer; color:var(--muted); font-size:13px; }
details pre, details .md { background:var(--card2); border-radius:8px; padding:12px; margin-top:8px; font-size:13px; white-space:pre-wrap; word-break:break-word; }
.bar-row { display:flex; align-items:center; gap:10px; margin-bottom:8px; font-size:13px; }
.bar { flex:1; background:var(--card2); border-radius:6px; height:18px; overflow:hidden; }
.bar i { display:block; height:100%; background:var(--accent); border-radius:6px; }
.empty { color:var(--muted); padding:24px; text-align:center; }
.empty b { color:var(--text); display:block; margin-bottom:6px; }
</style>
</head>
<body>
<div class="wrap">
  <h1>自学陪学 · 家长看板</h1>
  <div class="sub" id="sub"></div>
  <div id="app"></div>
</div>
<script>
const DATA = __PAYLOAD__;

function esc(s){ return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function fmtDate(s){ return s ? String(s).slice(0,10) : ''; }

function profileCard(p){
  const fields = [
    ['昵称', p.nickname], ['年级', p.grade], ['学段', p.stage],
    ['学科', Array.isArray(p.subjects) ? p.subjects.join('、') : p.subjects],
    ['学习风格', typeof p.learning_style === 'object' && p.learning_style ? JSON.stringify(p.learning_style) : p.learning_style],
    ['备注', p.notes]
  ].filter(f => f[1]);
  if(!fields.length) return '<div class="card empty">尚未完成画像采集。<br>在专家会话中说「开始采集学习画像」即可录入孩子信息。</div>';
  return '<div class="card grid">' + fields.map(f => '<div class="f"><div class="k">'+esc(f[0])+'</div><div class="v">'+esc(f[1])+'</div></div>').join('') + '</div>';
}

function plansBlock(plans){
  if(!plans.length) return '<div class="card empty">还没有学习计划。<br>让专家「制定本周/本月自学计划」后自动归档到这里。</div>';
  return '<div class="card">' + plans.map(p =>
    '<div class="item"><span class="time">'+esc(p.file)+'</span><details><summary>查看计划全文</summary><pre>'+esc(p.content)+'</pre></details></div>'
  ).join('') + '</div>';
}

function levelBlock(dist){
  const total = Object.values(dist).reduce((a,b)=>a+b,0);
  if(!total) return '';
  const max = Math.max(...Object.values(dist), 1);
  const order = [['L4','已掌握'],['L3','熟练'],['L2','推进中'],['L1','起步'],['未判定','待判定']];
  return '<div class="card">' + order.map(([k,label]) =>
    '<div class="bar-row"><span style="width:64px">'+label+'</span><span style="width:28px">'+dist[k]+'</span>' +
    '<div class="bar"><i style="width:'+Math.round(dist[k]/max*100)+'%"></i></div></div>'
  ).join('') + '<div class="sub">按知识型单元掌握等级统计（共 '+total+' 条）</div></div>';
}

function assessmentBadge(a){
  const map = {knowledge:'知识', writing:'书写', habit:'习惯', reading_process:'阅读过程'};
  return '<span class="badge '+esc(a)+'">'+esc(map[a]||a)+'</span>';
}

function unitBlock(r){
  const d = r.data;
  const parts = [];
  const time = d.observed_at || d.created_at || r.date;
  if(time) parts.push('<span class="time">'+esc(fmtDate(time))+' '+esc(String(time).slice(11,16))+'</span>');
  parts.push(assessmentBadge(d.assessment_type));
  if(d.assessment_type === 'knowledge' && d.mastery_level) parts.push('<span class="badge lv">'+esc(d.mastery_level)+'</span>');
  if(d.process_state && d.process_state.stage) parts.push('<span class="badge">'+esc(d.process_state.stage)+'</span>');
  if(d.suggested_path) parts.push('<span class="badge">建议 '+esc(d.suggested_path)+'</span>');
  const evs = Array.isArray(d.evidence_events) ? d.evidence_events : [];
  return '<div class="item"><div>' + parts.join('') + '</div>' +
    '<div style="margin-top:4px">'+esc(d.learning_object_id || d.unit_id || r.file)+'</div>' +
    (evs.length ? '<details><summary>'+evs.length+' 条证据</summary><pre>'+esc(evs.map(e => '['+(e.evidence_kind||e.event_type||'evidence')+'] '+(e.content||'')).join('\\n\\n'))+'</pre></details>' : '') +
    '</div>';
}

function timelineBlock(records){
  const units = records.filter(r => r.kind === 'learning_unit');
  if(!units.length) return '<div class="card empty">还没有学习记录。<br>专家每完成一次学习单元收尾，记录会自动出现在这里。</div>';
  return '<div class="card">' + units.map(unitBlock).join('') + '</div>';
}

function reportsBlock(reports){
  if(!reports.length) return '<div class="card empty">还没有每日反馈。<br>每天学习收尾后，专家会生成家长反馈归档到这里。</div>';
  return '<div class="card">' + reports.map(rep =>
    '<div class="item"><span class="time">'+esc(rep.file)+'</span><details><summary>查看反馈全文</summary><div class="md">'+esc(rep.content)+'</div></details></div>'
  ).join('') + '</div>';
}

function render(){
  const p = DATA.profile || {};
  document.getElementById('sub').textContent =
    (p.nickname ? p.nickname + ' · ' : '') + (p.grade ? p.grade + ' · ' : '') +
    '共 ' + DATA.records.filter(r=>r.kind==='learning_unit').length + ' 条学习记录 · ' +
    DATA.plans.length + ' 份计划 · ' + DATA.reports.length + ' 份反馈 · 更新于 ' + DATA.generated_at;
  document.getElementById('app').innerHTML =
    '<h2>孩子画像</h2>' + profileCard(p) +
    '<h2>学习计划</h2>' + plansBlock(DATA.plans) +
    '<h2>掌握等级分布</h2>' + levelBlock(DATA.level_dist) +
    '<h2>学习记录</h2>' + timelineBlock(DATA.records) +
    '<h2>每日家长反馈</h2>' + reportsBlock(DATA.reports);
}
render();
</script>
</body>
</html>
"""
    html_doc = html_doc.replace("__PAYLOAD__", payload)
    with open(output, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"✅ 家长看板已生成: {output}")
    print(f"   画像={'有' if profile.get('nickname') or profile.get('grade') else '空'} · 记录 {len(records)} 条 · 计划 {len(plans)} 份 · 反馈 {len(reports)} 份")


def load_config():
    """读取记录库固定配置（init_records_dir.py 写入）；未初始化返回 None。"""
    cfg_path = os.path.expanduser("~/.workbuddy/self-study/config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def default_records_dir():
    cfg = load_config()
    if cfg and cfg.get("records_dir"):
        return cfg["records_dir"]
    return os.path.expanduser("~/.workbuddy/self-study/records")


def default_dashboard_output():
    cfg = load_config()
    if cfg and cfg.get("records_dir"):
        return os.path.join(os.path.dirname(cfg["records_dir"]), "dashboard.html")
    return os.path.expanduser("~/.workbuddy/self-study/dashboard.html")


def main():
    ap = argparse.ArgumentParser(description="生成自学系统家长看板")
    ap.add_argument("--records", default=default_records_dir(),
                    help="记录库目录（默认取固定配置 config.json 的 records_dir）")
    ap.add_argument("--output", default=default_dashboard_output(),
                    help="看板输出路径（默认在记录库同级目录）")
    args = ap.parse_args()
    build_dashboard(args.records, args.output)


if __name__ == "__main__":
    main()
