"""Build a self-contained, offline review from the three recorded verifier runs."""

import base64
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNS = {"starter": "起始代码", "reference": "参考解", "trial": "试做提交"}
MODES = ("render", "depth", "difference")


def read_run(folder, label):
    source = ROOT / "evidence" / folder
    grade = json.loads((source / "grade.json").read_text(encoding="utf-8"))
    run = {k: grade[k] for k in ("points", "reward", "summary", "scores", "blockers")}
    run["label"] = label
    run["scenes"] = {s["name"]: s for s in grade["scenes"]}
    if len(run["scenes"]) != grade["summary"]["scenes_run"]:
        raise ValueError(f"{folder}: inconsistent scene names or count")
    if run["points"] != sum(run["scores"].values()):
        raise ValueError(f"{folder}: inconsistent total")
    run["suites"] = {k: {f: grade[k][f] for f in ("ok", "count")}
                     for k in ("public", "regressions") if k in grade}
    run["images"] = {}
    for key in MODES:
        path = source / (key + ".png")
        if path.exists():
            data = path.read_bytes()
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError(f"Invalid image {path.name}")
            run["images"][key] = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
    return run


PAGE = r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>裁剪空间光栅化 · 离线验收报告</title>
<style>
:root{--ink:#182835;--muted:#536475;--line:#d8e0e4;--ok:#006c57;--bad:#993d26;--sky:#eaf2f6}
*{box-sizing:border-box}
body{margin:0;background:#f6f8f9;color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;
 font-variant-numeric:tabular-nums}
main{max-width:1160px;margin:auto;padding:44px 28px}
h1,h2,p{margin:0}
h1{font-size:clamp(26px,4.8vw,42px);line-height:1.3;margin:8px 0 10px;letter-spacing:-.035em}
h2{font-size:22px;line-height:1.4}
header p,small,footer,.hint{color:var(--muted)}
small,.hint,footer{font-size:13px}
header{border-top:3px solid var(--ink);padding-top:18px}
.over{letter-spacing:.12em;font-size:12px;font-weight:750;color:var(--ok)}
section{margin-top:34px}
.bar,.row,.modes,.controls,.legend{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.bar,.row{justify-content:space-between}
.bar{margin-bottom:12px;gap:12px}
.modes{gap:2px;padding:3px;border-radius:9px;background:#e4eaee}
button,input,select{font:inherit;color:inherit}
button,select,summary,label{cursor:pointer}
button{border:none;background:none;padding:7px 14px;border-radius:7px;font-size:14px}
button[aria-pressed=true]{background:var(--ink);color:white}
:focus-visible{outline:3px solid #287baf;outline-offset:3px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.card,.sheet{border:1px solid var(--line);border-radius:12px;background:white;overflow:hidden}
.card{min-width:0}
.card>.row,.values{padding:14px 16px}
.card strong{font-size:17px}
.badge{font-weight:600;font-size:12px;padding:3px 8px;border-radius:5px;display:inline-block}
.good{background:#e3f5ee;color:var(--ok)}
.bad{background:#fff0e7;color:var(--bad)}
.image{background:#10182a;color:white;aspect-ratio:8/5;display:grid;place-items:center;grid-template-columns:minmax(0,1fr)}
img{display:block;width:100%;min-width:0;image-rendering:pixelated}
.score{font-size:32px;line-height:1.15;font-weight:700;margin-right:6px}
.values .row{align-items:baseline;margin-bottom:8px}
progress{display:block;width:100%;height:6px;margin:10px 0 14px;appearance:none;border:none;background:#e6eaee}
progress::-webkit-progress-bar{background:#e6eaee}
progress::-webkit-progress-value{background:var(--ok)}
progress::-moz-progress-bar{background:var(--ok)}
.metrics{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.metrics b{display:block;font-size:16px}
.legend{gap:15px;margin-top:9px}
.dot{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
.card details{border-top:1px solid var(--line);font-size:13px}
.card details summary,.diagnosis{padding:10px 16px}
.diagnosis{padding-top:0;overflow-wrap:anywhere}
ul{padding-left:20px;margin:6px 0}
table{border-collapse:collapse;width:100%;text-align:right;table-layout:fixed}
th,td{padding:9px 18px;border-bottom:1px solid #e5eaed}
th:first-child,td:first-child{text-align:left;width:34%}
thead, tfoot{background:var(--sky);font-weight:650}
tbody th{font-weight:500}
tr:last-child>td,tr:last-child>th{border-bottom:none}
tbody tr:hover,.scene:hover{background:#f3f8f9}
td small{display:inline-block;min-width:68px;margin-left:10px}
.jump{color:var(--ok);padding:0;text-decoration:underline;text-underline-offset:4px;text-decoration-color:#9acbbb}
.controls{margin-bottom:14px}
input[type=search],select{min-width:0;max-width:100%;border:1px solid #becbd2;border-radius:7px;padding:8px 10px;
 background:white;font-size:14px}
input[type=search]{width:230px}
input[type=checkbox]{accent-color:var(--ok)}
label{font-size:14px}
#checks{scroll-margin-top:16px}
.scene{display:grid;grid-template-columns:minmax(0,2.4fr) repeat(3,minmax(0,1fr));text-align:center;
 align-items:center;gap:5px;padding:12px 16px}
.scene>span:first-child{text-align:left;overflow-wrap:anywhere}
.scene.head{font-weight:600;background:var(--sky);font-size:14px}
.scene small{display:block;font-size:12px}
summary::-webkit-details-marker{display:none}
summary.scene>span:first-child{padding-left:19px;position:relative}
summary.scene>span:first-child:before{content:"›";position:absolute;left:1px;font-size:20px;line-height:1.1}
details[open]>summary.scene>span:first-child:before{transform:rotate(90deg)}
#list details{border-top:1px solid var(--line)}
.details{padding:5px 16px 15px}
.detail{background:#f4f7f9;padding:12px;border-radius:6px;font-size:14px;overflow-wrap:anywhere}
.detail strong{display:block;margin-bottom:5px}
.detail p{margin-top:6px}
.empty{padding:24px;text-align:center}
footer{margin-top:28px;border-top:1px solid var(--line);padding-top:14px}
@media(max-width:760px){
 main{padding:22px 14px}.grid{grid-template-columns:1fr;gap:10px}
 .card{display:grid;grid-template-columns:42% 1fr;align-items:center}
 .card>.row,.card details{grid-column:1/-1}
 .card>.row,.values{padding:10px 12px}.image{margin-left:12px;border-radius:4px;overflow:hidden}
 .score{font-size:25px}.values .row{margin:0;gap:4px}.metrics{gap:4px}.metrics b{font-size:13px}
 .metrics small{font-size:11px}progress{margin:6px 0 8px}
 td small{display:block;margin:0;min-width:0;font-size:11px}th,td{padding:8px 6px;font-size:13px}
 .scene{padding:10px 7px;grid-template-columns:minmax(0,2fr) repeat(3,minmax(0,1fr));gap:2px;font-size:12px}
 .scene.head,.badge{font-size:12px}.badge{padding:3px 5px}.details{padding:4px 9px 12px}
 .controls input[type=search]{flex:1;min-width:125px}.legend{gap:7px}button{padding:7px 11px}
}
@media print{body{background:white}main{padding:0}.controls,.modes{display:none}.card,details,tr{break-inside:avoid}}
</style>
<main>
<header>
 <div class="over">CPU RASTERIZATION　/　离线验收报告</div>
 <h1>裁剪空间光栅化</h1>
 <p>逐项对照起始代码、参考解和试做提交。自动评分只反映留存的评测结果，最终验收由买方确认。</p>
</header>
<noscript>请在支持 JavaScript 的浏览器中打开本地文件，无需联网。</noscript>
<section>
 <div class="bar"><h2>同场景对照</h2>
 <div class="modes" role="group" aria-label="图像类别">
  <button data-mode="render" aria-pressed="true">渲染图</button>
  <button data-mode="difference" aria-pressed="false">差异热图</button>
  <button data-mode="depth" aria-pressed="false">深度图</button>
 </div></div>
 <div id="cards" class="grid"></div>
 <div id="legend" class="hint legend" aria-live="polite"></div>
</section>
<section>
 <div class="bar"><h2>分项评分</h2><small>粗体数字为得分，右侧为通过场景数与该组总数。选择组名可查看明细。</small></div>
 <div class="sheet"><table aria-label="各版本分项得分" id="scores"></table></div>
</section>
<section id="checks">
 <div class="bar"><h2>逐场景核对</h2><small id="count" aria-live="polite"></small></div>
 <div class="controls">
  <select id="group" aria-label="场景组"><option value="">全部组别</option></select>
  <input id="search" type="search" aria-label="搜索场景" placeholder="输入场景名或组名">
  <label><input type="checkbox" id="failed"> 任一版本未通过</label>
  <button id="reset">重置</button>
 </div>
 <div class="sheet"><div class="scene head" id="head"></div><div id="list"></div></div>
</section>
<footer>
 数据来自 evidence 目录各版本的 grade.json、render.png、difference.png 与 depth.png。图像仅展示同一合成场景，
 统计覆盖各版本的全部已测场景。一个像素可能同时存在多项误差。独立样点另计，未设置样点的场景仍会逐像素检查。
 本页内嵌数据和图像，可离线打开。复现步骤见 README.md，人工核验条件见 RUBRIC.md。
</footer>
</main>
<script id="records" type="application/json">__DATA__</script>
<script>
"use strict";
const $ = id => document.getElementById(id);
const runs = JSON.parse($("records").textContent);
const esc = s => String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = n => n==null ? "—" : n.toLocaleString("zh-CN");
const groups = {near:"齐次裁剪",edges:"边界覆盖",uv:"纹理采样",depth:"深度决胜",robust:"极端输入",
                scope:"修改范围",quality:"代码质量",style:"编码规范",tests:"回归测试"};
const label = g => esc(groups[g] || g);
const names = [...new Set(runs.flatMap(r=>Object.keys(r.scenes)))];
const scores = [...new Set(runs.flatMap(r=>Object.keys(r.scores)))];
const groupOf = n => runs.find(r=>r.scenes[n]).scenes[n].group;
const kinds = [...new Set(names.map(groupOf))];
const badge = (ok,prefix="") => '<span class="badge '+(ok?"good":"bad")+'">'+prefix+(ok?"通过":"未通过")+'</span>';
const msgs = {"nonfinite or out-of-range covered depth":"前景深度非有限或越界",
 "order or repeat dependence":"逆序或复测结果不同","public tests":"公开测试未通过","regression suite":"回归测试未通过",
 "invalid background":"背景值错误","mutated input":"修改了输入","shared output storage":"复用了结果缓冲",
 "texture or ID remapping":"纹理或编号变换后结果不符"};
function issue(s){
 const match = /^no passing (\w+) scene$/.exec(s);
 return match ? label(match[1])+"组无通过场景" : esc(msgs[s] || s);
}
function card(r,i){
 const s=r.summary, checks=Object.entries(r.suites).map(([k,v])=>
  (k==="public"?"公开测试":"回归测试")+" "+num(v.count)+" 项 · "+(v.ok?"通过":"未通过"));
 const warnings = r.blockers.length ? "<ul>"+r.blockers.map(b=>"<li>"+issue(b)+"</li>").join("")+"</ul>" : "";
 return '<article class="card"><div class="row"><strong>'+esc(r.label)+'</strong>'+badge(r.reward===1,"自动评测")+
  '</div><div class="image" id="image'+i+'"></div><div class="values"><div class="row"><span><b class="score">'+
  num(r.points)+'</b><small>分</small></span><small>通过 '+num(s.scenes_passed)+' / '+num(s.scenes_run)+' 场</small></div>'+
  (s.scenes_run?'<progress aria-label="通过场景比例" max="'+s.scenes_run+'" value="'+s.scenes_passed+'"></progress>':"")+
  '<div class="metrics"><div><small>误差像素 / 总数</small><b>'+num(s.wrong_pixels)+' / '+num(s.pixels)+
  '</b></div><div><small>漏检样点 / 总数</small><b>'+num(s.missed_probes)+' / '+num(s.probes)+'</b></div></div></div>'+
  '<details><summary>测试记录 · '+num(r.blockers.length)+' 项阻断</summary><div class="diagnosis">'+
  checks.join("<br>")+warnings+"</div></details></article>";
}
$("cards").innerHTML = runs.map(card).join("");
const modes = [...document.querySelectorAll("[data-mode]")];
function show(mode){
 modes.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===mode)));
 const title = modes.find(b=>b.dataset.mode===mode).textContent;
 runs.forEach((r,i)=>{
  const src=r.images[mode];
  $("image"+i).innerHTML = src?'<img alt="'+esc(r.label+" · "+title)+'" src="'+src+'">':"无留存图像";
 });
 const colors=[["#ff3f4d","归属错误"],["#ffbf32","深度错误"],["#19d2e6","仅颜色错误"],["#10182a","匹配"]];
 $("legend").innerHTML = mode==="difference" ? colors.map(([c,v])=>
  '<span><i class="dot" style="background:'+c+'"></i>'+v+'</span>').join("")+" 多项错误按图例顺序标色。" :
  mode==="depth" ? "深度越近，灰度越亮。背景和最远处均为黑色。" :
  "同一视角下比较纹理与遮挡。切换到差异热图，可定位与标准帧不一致的像素。";
}
modes.forEach(b=>b.onclick=()=>show(b.dataset.mode));
show("render");
const headings = runs.map(r=>"<th scope=col>"+esc(r.label)+"</th>").join("");
function scoreRow(g){
 const key=kinds.indexOf(g);
 const title=key<0 ? label(g) : '<button class="jump" data-index="'+key+'">'+label(g)+'</button>';
 return '<tr><th scope=row>'+title+'</th>'+runs.map(r=>{
  const cases=Object.values(r.scenes).filter(s=>s.group===g);
  const rate=cases.length?"<small>"+cases.filter(s=>s.pass).length+" / "+cases.length+"</small>":"";
  return "<td><b>"+num(r.scores[g])+"</b>"+rate+"</td>";
 }).join("")+"</tr>";
}
$("scores").innerHTML="<thead><tr><th>检查项</th>"+headings+"</tr></thead><tbody>"+scores.map(scoreRow).join("")+
 "</tbody><tfoot><tr><th>自动评分</th>"+runs.map(r=>"<td>"+num(r.points)+"</td>").join("")+"</tr></tfoot>";
$("head").innerHTML="<span>展开场景查看细节</span>"+runs.map(r=>"<span>"+esc(r.label)+"</span>").join("");
$("group").innerHTML+=kinds.map(g=>'<option value="'+esc(g)+'">'+label(g)+'</option>').join("");
function detail(r,n){
 const s=r.scenes[n];
 let body="<strong>"+esc(r.label)+"</strong>";
 if(!s) return '<div class="detail">'+body+"无记录</div>";
 body+="误差像素 "+num(s.wrong_pixels)+" / "+num(s.pixels)+"<br>颜色 "+num(s.wrong_rgb)+" · 深度 "+num(s.wrong_depth)+
       " · 归属 "+num(s.wrong_owner)+"<br>"+(s.probes?"漏检样点 "+num(s.missed_probes.length)+" / "+num(s.probes):
       (s.probes===0?"无独立样点":"样点记录缺失"));
 if(s.first_bad_xy) body+="<p>首个误差坐标 ("+esc(s.first_bad_xy.join(", "))+")</p>";
 if(s.issues.length) body+="<p>"+s.issues.map(issue).join(" · ")+"</p>";
 return '<div class="detail">'+body+"</div>";
}
function draw(){
 const g=$("group").value,q=$("search").value.trim().toLowerCase(),fail=$("failed").checked;
 const selected=names.filter(n=>(!g||groupOf(n)===g) && (n+" "+groupOf(n)+" "+label(groupOf(n))).toLowerCase().includes(q)
  && (!fail||runs.some(r=>!r.scenes[n]?.pass)));
 $("count").textContent="显示 "+selected.length+" / "+names.length+" 场";
 $("list").innerHTML=selected.map(n=>'<details><summary class="scene"><span>'+esc(n)+"<small>"+label(groupOf(n))+
  "</small></span>"+runs.map(r=>"<span>"+(r.scenes[n]?badge(r.scenes[n].pass):"无记录")+"</span>").join("")+
  '</summary><div class="grid details">'+runs.map(r=>detail(r,n)).join("")+"</div></details>").join("") ||
  '<div class="empty">没有符合当前筛选条件的场景。</div>';
}
function selectGroup(g){
 $("group").value=g;$("search").value="";$("failed").checked=false;draw();
}
document.querySelectorAll("[data-index]").forEach(b=>b.onclick=()=>{
 selectGroup(kinds[Number(b.dataset.index)]);$("checks").scrollIntoView();$("group").focus({preventScroll:true});
});
["group","search","failed"].forEach(k=>$(k).oninput=draw);
$("reset").onclick=()=>selectGroup("");
draw();
</script>
</html>
"""


def main():
    runs = [read_run(name, label) for name, label in RUNS.items()]
    payload = json.dumps(runs, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    target = ROOT / "REVIEW.html"
    target.write_text(PAGE.replace("__DATA__", payload.replace("<", r"\u003c")), encoding="utf-8", newline="\n")
    print(target.name, target.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
