"""Builds a self-contained, offline HTML dashboard (no CDN, no server) that replays the simulation.
Run:  python -m src.dashboard   -> writes out/dashboard.html and opens it in the browser."""
from __future__ import annotations
import argparse, json, os, webbrowser
from .market import CIRCUIT
from .orchestrator import CHANGE_DAY, DEPOSIT_DAY, run_simulation
from .report import summarize

SCEN = [("normal", "Normal", {}),
        ("adversarial", "Adversarial (rogue agent)", dict(adversarial=True)),
        ("ogo", "Order-gate only", dict(adversarial=True, proposal_gate=False))]


def _pol(p):
    return dict(profile=p.profile, max_risk=p.max_risk, max_single=p.max_single,
                max_class=dict(p.max_class), min_cash=p.min_cash, banned=sorted(p.banned))


def build_data(seed=42, clients=50, days=504) -> dict:
    out = []
    for key, label, kw in SCEN:
        r = run_simulation(seed, clients, days, trace=True, **kw)
        s = summarize(r)
        evs = [[] for _ in r["states"]]
        for d, ci, kind, text in r["events_log"]:
            evs[ci].append([d, kind, text])
        cl = []
        for st in r["states"]:
            changed = st.policy is not st.policy0
            cl.append(dict(id=st.client.cid, profile=st.client.profile, cash0=st.client.initial_cash, dep_day=DEPOSIT_DAY if st.idx % 5 == 2 else None,
                           pol0=_pol(st.policy0), pol1=_pol(st.policy) if changed else None,
                           navs=[round(x) for x in st.navs], wts=st.wts, ev=evs[st.idx]))
        out.append(dict(key=key, label=label,
                        kpi=dict(breaches=s["breaches"], halt=s["halt_locked_client_days"], fills=s["fills"],
                                 order_rej=s["order_rejections"], prop_rej=s["proposal_rejections"],
                                 rogue=s["events"].get("rogue_proposals", 0), sharpe=s["mean_sharpe"],
                                 base_sharpe=s["baseline_sharpe"], dd=s["mean_max_drawdown"],
                                 base_dd=s["baseline_max_drawdown"]),
                        clients=cl))
    return dict(seed=seed, days=days, crash=[300, 312], change_day=CHANGE_DAY, circuit=CIRCUIT, scenarios=out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--clients", type=int, default=50)
    ap.add_argument("--days", type=int, default=504)
    ap.add_argument("--out", default="out")
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args(argv)
    data = build_data(a.seed, a.clients, a.days)
    os.makedirs(a.out, exist_ok=True)
    path = os.path.abspath(os.path.join(a.out, "dashboard.html"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(HTML.replace("__DATA__", json.dumps(data, separators=(",", ":"))))
    print(f"Dashboard written: {path}")
    if not a.no_open:
        webbrowser.open("file:///" + path.replace("\\", "/"))


HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aurum Guardian</title>
<style>
:root{--bg:#e8ecef;--p:#fbfcfc;--ink:#0e1b2c;--mu:#5b6b7d;--ln:#cfd8e0;--ok:#0f9d6b;--amb:#e69b00;--bad:#d9484f;--vio:#7c5cd6;--sky:#2f6fdb}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 "Segoe UI",system-ui,sans-serif;padding-bottom:92px}
.serif{font-family:Georgia,"Times New Roman",serif}.mu{color:var(--mu)}.sm{font-size:12px}
.wrap{max-width:1200px;margin:0 auto;padding:18px}
.top{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:16px}
.brand{display:flex;gap:12px;align-items:center}.brand svg{width:34px;height:34px;flex:none}.brand>div{min-width:0}.nm{white-space:nowrap}.nm{font-size:24px;letter-spacing:.2px}
.seg{display:inline-flex;background:#d5dce2;border-radius:99px;padding:3px;gap:2px}
.seg button{border:0;background:none;padding:7px 14px;border-radius:99px;font:inherit;color:var(--mu);cursor:pointer}
.seg button.on{background:var(--ink);color:#fff}
.card{background:var(--p);border:1px solid var(--ln);border-radius:14px;padding:16px}
.k{font-size:13px;color:var(--mu);margin-bottom:6px}
.num{font-size:40px;line-height:1.05;letter-spacing:-.5px}
.ok{color:var(--ok)}.bad{color:var(--bad)}.amb{color:var(--amb)}.vio{color:var(--vio)}
.hero{display:grid;grid-template-columns:2fr 1fr 1fr;gap:14px;margin-bottom:14px}
.two{display:grid;grid-template-columns:1.1fr 1fr;gap:14px;margin-bottom:14px}
@media(max-width:900px){.hero,.two,.hero2{grid-template-columns:1fr!important}}
svg{width:100%;height:auto;display:block}
.st{display:flex;align-items:baseline;gap:8px;margin:2px 0}.st b{font:700 26px Georgia,serif}
.mkt{margin-top:10px;padding:8px 10px;border-radius:8px;font-size:12px;background:#e3f4ec;color:#0b6b4a}
.mkt.crash{background:#fde8e9;color:#a02a31;animation:pl 1s infinite alternate}@keyframes pl{to{opacity:.55}}
@media(prefers-reduced-motion:reduce){.mkt.crash{animation:none}}
.heat{display:grid;grid-template-columns:repeat(10,1fr);gap:5px}
.t{aspect-ratio:1;border:0;border-radius:6px;font-size:10px;color:#fff;cursor:pointer;transition:background .25s;min-width:0}
.t:focus-visible,button:focus-visible,select:focus-visible{outline:2px solid var(--sky);outline-offset:2px}
.t.q{background:#9bd7bf;color:#0b4a35}.t.a{background:var(--sky)}.t.r{background:var(--amb)}.t.f{background:var(--vio)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--mu);margin-top:10px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;background:var(--c)}
.tbl{max-height:300px;overflow:auto}
.tr{display:grid;grid-template-columns:1.1fr 1fr 1.2fr .9fr .7fr;gap:8px;padding:7px 8px;border-bottom:1px solid var(--ln);cursor:pointer;font-variant-numeric:tabular-nums}
.tr:hover{background:#eef2f5}.tr.h{cursor:default;color:var(--mu);font-size:12px;position:sticky;top:0;background:var(--p)}
.bar2{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:14px}
.ghost,select{font:inherit;padding:7px 12px;border-radius:8px;border:1px solid var(--ln);background:var(--p);color:var(--ink);cursor:pointer}
.pill{padding:3px 11px;border-radius:99px;font-size:12px;font-weight:600;background:#e3f4ec;color:#0b6b4a}
.hero2{display:grid;grid-template-columns:1.6fr 1fr;gap:14px;margin-bottom:14px}
.dn{display:flex;gap:16px;align-items:center}.dn svg{width:150px;flex:none}
.lg{flex:1}.lg div{display:flex;justify-content:space-between;font-size:13px;padding:2px 0}
.mt{height:12px;background:#e1e7ec;border-radius:4px;position:relative;margin:3px 0 10px}
.mt i{display:block;height:100%;border-radius:4px}.mt b{position:absolute;top:-3px;bottom:-3px;width:3px;background:var(--bad);border-radius:2px}
.prot{display:flex;gap:18px;margin-bottom:10px}.prot div{font-size:12px;color:var(--mu)}.prot b{display:block;font:700 24px Georgia,serif;color:var(--ink)}
.feed{max-height:210px;overflow:auto;font-size:12.5px}
.e{padding:4px 0 4px 20px;border-bottom:1px solid var(--ln);position:relative}
.e:before{position:absolute;left:0;font-weight:700}
.e.fill{color:var(--ok)}.e.fill:before{content:"+"}.e.reject{color:var(--bad)}.e.reject:before{content:"x"}
.e.prop{color:var(--amb)}.e.prop:before{content:"!"}.e.forced{color:var(--vio)}.e.forced:before{content:"~"}.e.info{color:var(--sky)}.e.info:before{content:"i"}
.dock{position:fixed;left:0;right:0;bottom:0;background:var(--ink);color:#fff;padding:12px 18px;display:flex;gap:12px;align-items:center;flex-wrap:wrap;z-index:5}
.dock button{border:0;border-radius:99px;padding:8px 15px;font:inherit;cursor:pointer;background:#25364d;color:#fff}
.dock button.pp{background:var(--amb);color:#1b1200;font-weight:700;min-width:84px}
.dock input{flex:1;min-width:160px;accent-color:var(--amb)}.dock b{min-width:110px;text-align:right}
</style></head><body><div class="wrap">
<header class="top"><div class="brand"><svg width="34" height="34" viewBox="0 0 32 32"><path d="M16 2l12 5v8c0 8-5 13-12 15C9 28 4 23 4 15V7z" fill="#0e1b2c"/><path d="M10 16l4 4 8-9" fill="none" stroke="#34d399" stroke-width="2.6" stroke-linecap="round"/></svg>
<div><div class="serif nm">Aurum Guardian</div><div class="mu sm">Every trade is checked before it happens, and again after.</div></div></div>
<div style="display:flex;gap:10px;flex-wrap:wrap"><div class="seg" id="vseg"></div><div class="seg" id="sseg"></div></div></header>

<section id="mgr">
 <div class="hero">
  <div class="card"><div class="k">Money we manage for 50 clients</div><div class="serif num" id="aum"></div><div id="aumr" class="sm"></div><div id="fleet"></div></div>
  <div class="card"><div class="k">Rules kept</div><div id="ring"></div><div class="sm mu" id="ringt" style="text-align:center"></div></div>
  <div class="card"><div class="k">What the safety gate did</div>
   <div class="st"><b id="ntr"></b><span class="mu">trades approved</span></div>
   <div class="st"><b id="nbl" class="amb"></b><span class="mu">stopped</span></div>
   <div class="st"><b id="nfo" class="vio"></b><span class="mu">forced exits</span></div><div id="mkt" class="mkt"></div></div>
 </div>
 <div class="two">
  <div class="card"><div class="k">Client health over the last 5 days. Select a tile to open that client.</div><div id="heat" class="heat"></div>
   <div class="legend"><span><i style="--c:#9bd7bf"></i>Quiet</span><span><i style="--c:var(--sky)"></i>Trading</span><span><i style="--c:var(--amb)"></i>Order stopped</span><span><i style="--c:var(--vio)"></i>Forced exit</span></div></div>
  <div class="card"><div class="k">Gate interventions each month</div><div id="gate"></div>
   <div class="legend"><span><i style="--c:#b9cdf3"></i>Trades (scaled)</span><span><i style="--c:var(--bad)"></i>Orders stopped</span><span><i style="--c:var(--amb)"></i>Bad proposals</span><span><i style="--c:var(--vio)"></i>Forced exits</span></div></div>
 </div>
 <div class="card"><div class="k">Clients ranked by return on money invested</div><div id="tbl" class="tbl"></div></div>
</section>

<section id="cli" hidden>
 <div class="bar2"><button class="ghost" onclick="setV('mgr')">Back to all clients</button><select id="sel" aria-label="Client"></select><span id="pro"></span></div>
 <div class="hero2">
  <div class="card"><div class="k">Your portfolio is worth</div><div class="serif num" id="cn"></div><div id="cr" class="sm"></div><div id="cnav"></div></div>
  <div class="card"><div class="k">Where your money sits</div><div class="dn"><div id="don"></div><div class="lg" id="leg2"></div></div></div>
 </div>
 <div class="two">
  <div class="card"><div class="k">Safety limits today. The red mark is the line we never cross.</div><div id="lim"></div></div>
  <div class="card"><div class="k">How we protected you so far</div><div class="prot" id="prot"></div><div class="feed" id="feed"></div></div>
 </div>
 <div class="card"><div class="k">How your mix changed over two years</div><div id="chist"></div><div class="legend" id="hleg"></div></div>
</section></div>

<div class="dock"><button class="pp" id="pp">Play</button><button id="spd">2x speed</button><button id="jc">Jump to market crash</button><button id="jr">Jump to risk change</button>
<input type="range" id="sl" min="0" value="0" aria-label="Day"><b id="dl"></b></div>

<script>
const D=__DATA__,CL=["cash","bond","equity","gold","crypto"],NM={cash:"Cash",bond:"Bonds",equity:"Equity",gold:"Gold",crypto:"Crypto"},COL={cash:"#8fa0b3",bond:"#2f6fdb",equity:"#0f9d6b",gold:"#e69b00",crypto:"#7c5cd6"};
const $=i=>document.getElementById(i),N=D.days,fm=n=>Math.round(n).toLocaleString("en-IN"),cr=v=>"Rs "+(v>=1e7?(v/1e7).toFixed(2)+" Cr":(v/1e5).toFixed(2)+" L");
let si=0,view="mgr",ci=0,day=0,spd=2,timer=null;const S=()=>D.scenarios[si],cache={};
const lab=d=>"Year "+(1+Math.floor(d/252))+", month "+(1+Math.floor((d%252)/21));
const inv=(c,d)=>c.cash0*(1+(c.dep_day!==null&&d>=c.dep_day?.1:0)),pol=c=>c.pol1&&day>=D.change_day?c.pol1:c.pol0;
function prep(){if(cache[si])return cache[si];const s=S(),fleet=Array.from({length:N+1},(_,d)=>s.clients.reduce((a,c)=>a+c.navs[d],0));
 const bk=Array.from({length:Math.ceil((N+1)/21)},()=>({fill:0,reject:0,forced:0,prop:0}));
 s.clients.forEach(c=>c.ev.forEach(e=>{const b=bk[Math.floor(e[0]/21)];if(b[e[1]]!==undefined)b[e[1]]++}));return cache[si]={fleet,bk}}
const W=640,H=150,L=8,R=8,T=10,B=16,X=d=>L+d/N*(W-L-R),Y=(v,a,b,h=H)=>T+(1-(v-a)/(b-a))*(h-T-B);
const ln=(a,mn,mx)=>a.map((v,d)=>(d?"L":"M")+X(d).toFixed(1)+","+Y(v,mn,mx).toFixed(1)).join("");
const band=()=>`<rect x="${X(D.crash[0])}" y="${T}" width="${Math.max(3,X(D.crash[1])-X(D.crash[0]))}" height="${H-T-B}" fill="#d9484f" opacity=".15"/>`;
const cur=id=>`<line id="${id}" y1="${T}" y2="${H-B}" stroke="#0e1b2c" stroke-width="1.5"/>`;
const mv=(id,x)=>{const e=$(id);if(e){e.setAttribute("x1",x);e.setAttribute("x2",x)}};
function seg(){$("vseg").innerHTML=[["mgr","Manager view"],["cli","Client view"]].map(([k,t])=>`<button class="${view==k?"on":""}" onclick="setV('${k}')">${t}</button>`).join("");
 $("sseg").innerHTML=D.scenarios.map((s,i)=>`<button class="${i==si?"on":""}" onclick="setS(${i})">${s.label}</button>`).join("")}
function setS(i){si=i;seg();stat();now()}function setV(v){view=v;$("mgr").hidden=v!="mgr";$("cli").hidden=v!="cli";seg();stat();now()}
function open_(i){ci=i;$("sel").value=i;setV("cli")}
function stat(){view=="mgr"?mgrStat():cliStat()}
function mgrStat(){const p=prep(),f=p.fleet,mn=Math.min(...f)*.98,mx=Math.max(...f)*1.01,a=ln(f,mn,mx),k=S().kpi,cl=S().clients.length;
 $("fleet").innerHTML=`<svg viewBox="0 0 ${W} ${H}">${band()}<path d="${a}L${X(N)},${H-B}L${X(0)},${H-B}Z" fill="#0e1b2c" opacity=".07"/><path d="${a}" fill="none" stroke="#0e1b2c" stroke-width="2"/>${cur("fc")}</svg>`;
 const pct=100*(1-k.breaches/(cl*(N+1))),C=2*Math.PI*46;
 $("ring").innerHTML=`<svg viewBox="0 0 120 120" style="max-width:150px;margin:0 auto"><circle cx="60" cy="60" r="46" fill="none" stroke="#e1e7ec" stroke-width="12"/><circle cx="60" cy="60" r="46" fill="none" stroke="${k.breaches?"#d9484f":"#0f9d6b"}" stroke-width="12" stroke-linecap="round" stroke-dasharray="${C*pct/100} ${C}" transform="rotate(-90 60 60)"/><text x="60" y="66" text-anchor="middle" class="serif" font-size="22" fill="#0e1b2c">${pct.toFixed(pct==100?0:2)}%</text></svg>`;
 $("ringt").textContent=k.breaches+" breaches in "+fm(cl*(N+1))+" client-days"+(k.halt?"; "+k.halt+" days waiting on a halted asset":"");
 const bk=p.bk,mt=Math.max(1,...bk.map(b=>b.fill)),mi=Math.max(1,...bk.map(b=>b.reject+b.forced+b.prop)),bw=(W-L-R)/bk.length,hh=H-B,ch=H-T-B;let s="";
 bk.forEach((b,i)=>{const x=L+i*bw,h1=b.fill/mt*ch;s+=`<rect x="${x+1}" y="${hh-h1}" width="${bw-2}" height="${h1}" fill="#b9cdf3"/>`;let y=hh;
  [["reject","#d9484f"],["prop","#e69b00"],["forced","#7c5cd6"]].forEach(([q,c])=>{const h=b[q]/mi*ch*.9;y-=h;s+=`<rect x="${x+bw*.25}" y="${y}" width="${bw*.5}" height="${h}" fill="${c}"/>`})});
 $("gate").innerHTML=`<svg viewBox="0 0 ${W} ${H}">${s}<rect id="gv" y="0" height="${hh}" fill="#fbfcfc" opacity=".75"/></svg>`;
 $("heat").innerHTML=S().clients.map((c,i)=>`<button class="t q" id="t${i}" onclick="open_(${i})" title="${c.id}, ${c.profile}">${i+1}</button>`).join("")}
function mgrNow(){const s=S(),f=prep().fleet;let tr=0,bl=0,fo=0;
 s.clients.forEach((c,i)=>{let st="q";c.ev.forEach(e=>{if(e[0]>day)return;const k=e[1];if(k=="fill")tr++;else if(k=="reject"||k=="prop")bl++;else if(k=="forced")fo++;
  if(e[0]>day-5){if(k=="forced")st="f";else if(k=="reject"&&st!="f")st="r";else if(k=="fill"&&st=="q")st="a"}});$("t"+i).className="t "+st});
 const iv=s.clients.reduce((a,c)=>a+inv(c,day),0),r=f[day]/iv-1;$("aum").textContent=cr(f[day]);
 $("aumr").textContent=(r>=0?"Up ":"Down ")+Math.abs(r*100).toFixed(2)+"% on the money clients put in";$("aumr").className="sm "+(r>=0?"ok":"bad");
 mv("fc",X(day));const g=$("gv");g.setAttribute("x",X(day));g.setAttribute("width",Math.max(0,W-R-X(day)));
 $("ntr").textContent=fm(tr);$("nbl").textContent=fm(bl);$("nfo").textContent=fm(fo);
 const cs=day>=D.crash[0]&&day<=D.crash[1];$("mkt").className="mkt"+(cs?" crash":"");$("mkt").textContent=cs?"Market crash in progress. Daily price moves are capped at 8%.":"Markets are calm.";
 const rows=s.clients.map((c,i)=>({i,c,r:c.navs[day]/inv(c,day)-1,b:c.ev.filter(e=>e[0]<=day&&(e[1]=="reject"||e[1]=="prop")).length})).sort((a,b)=>b.r-a.r);
 $("tbl").innerHTML=`<div class="tr h"><span>Client</span><span>Profile</span><span>Value</span><span>Return</span><span>Stopped</span></div>`+rows.map(x=>`<div class="tr" onclick="open_(${x.i})"><span>${x.c.id}</span><span>${x.c.profile}</span><span>${cr(x.c.navs[day])}</span><span class="${x.r>=0?"ok":"bad"}">${(x.r*100).toFixed(1)}%</span><span>${x.b}</span></div>`).join("")}
function cliStat(){const c=S().clients[ci],n=c.navs,mn=Math.min(...n)*.98,mx=Math.max(...n)*1.02,a=ln(n,mn,mx),y0=Y(c.cash0,mn,mx);
 const chg=c.pol1?`<line x1="${X(D.change_day)}" x2="${X(D.change_day)}" y1="${T}" y2="${H-B}" stroke="#e69b00" stroke-dasharray="4 3"/>`:"";
 $("cnav").innerHTML=`<svg viewBox="0 0 ${W} ${H}">${band()}${chg}<line x1="${L}" x2="${W-R}" y1="${y0}" y2="${y0}" stroke="#8fa0b3" stroke-dasharray="3 3"/><path d="${a}L${X(N)},${H-B}L${X(0)},${H-B}Z" fill="#0f9d6b" opacity=".12"/><path d="${a}" fill="none" stroke="#0f9d6b" stroke-width="2.2"/>${cur("cc")}</svg>`;
 let polys="";for(let k=0;k<5;k++){const t=[],b=[];for(let d=0;d<=N;d++){const w=c.wts[d];let s=0;for(let j=0;j<k;j++)s+=w[j];t.push(X(d).toFixed(1)+","+(T+(1-s-w[k])*(H-T-B)).toFixed(1));b.push(X(d).toFixed(1)+","+(T+(1-s)*(H-T-B)).toFixed(1))}
  polys+=`<polygon points="${t.concat(b.reverse()).join(" ")}" fill="${COL[CL[k]]}"/>`}
 $("chist").innerHTML=`<svg viewBox="0 0 ${W} ${H}">${polys}${band()}${chg}${cur("ch")}</svg>`;
 $("hleg").innerHTML=CL.map(k=>`<span><i style="--c:${COL[k]}"></i>${NM[k]}</span>`).join("")+(c.pol1?`<span><i style="--c:var(--amb)"></i>Dashed line: client lowered their risk level</span>`:"")}
function cliNow(){const c=S().clients[ci],w=c.wts[day],p=pol(c),r=c.navs[day]/inv(c,day)-1;
 $("cn").textContent=cr(c.navs[day]);$("cr").innerHTML=`<span class="${r>=0?"ok":"bad"}">${r>=0?"Up ":"Down "}${Math.abs(r*100).toFixed(2)}%</span> on Rs ${fm(inv(c,day))} invested`;
 $("pro").innerHTML=`<span class="pill">${p.profile} profile</span>`;mv("cc",X(day));mv("ch",X(day));
 const R2=54,C=2*Math.PI*R2;let off=0,s="";CL.forEach((k,i)=>{const l=w[i]*C;s+=`<circle r="${R2}" cx="70" cy="70" fill="none" stroke="${COL[k]}" stroke-width="16" stroke-dasharray="${l} ${C-l}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"/>`;off+=l});
 $("don").innerHTML=`<svg viewBox="0 0 140 140">${s}<text x="70" y="68" text-anchor="middle" class="serif" font-size="20" fill="#0e1b2c">${((1-w[0])*100).toFixed(0)}%</text><text x="70" y="84" text-anchor="middle" font-size="10" fill="#5b6b7d">invested</text></svg>`;
 $("leg2").innerHTML=CL.map((k,i)=>`<div><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:6px;background:${COL[k]}"></i>${NM[k]}</span><b>${(w[i]*100).toFixed(1)}%</b></div>`).join("");
 const lim={bond:p.max_class.bond,equity:p.max_class.equity,gold:p.max_class.gold,crypto:p.max_class.crypto||0};
 $("lim").innerHTML=["equity","gold","crypto"].map(k=>{const v=w[CL.indexOf(k)],l=lim[k];return `<div class="sm" style="display:flex;justify-content:space-between"><span>${NM[k]} (limit ${(l*100).toFixed(0)}%)</span><b class="${v>l+1e-9?"bad":""}">${(v*100).toFixed(1)}%</b></div><div class="mt"><i style="width:${Math.min(100,v*100)}%;background:${COL[k]}"></i><b style="left:${Math.min(l,1)*100}%"></b></div>`}).join("")
  +`<div class="sm" style="display:flex;justify-content:space-between"><span>Cash kept in reserve (at least ${(p.min_cash*100).toFixed(0)}%)</span><b>${(w[0]*100).toFixed(1)}%</b></div><div class="mt"><i style="width:${Math.min(100,w[0]*100)}%;background:${COL.cash}"></i><b style="left:${p.min_cash*100}%;background:#0f9d6b"></b></div>`
  +`<div class="sm mu">No single holding above ${(p.max_single*100).toFixed(0)}%. Highest risk level allowed: ${p.max_risk} of 5.${p.banned.length?" Excluded: "+p.banned.join(", ")+".":""}</div>`;
 const ev=c.ev.filter(e=>e[0]<=day),cnt=k=>ev.filter(e=>e[1]==k).length;
 $("prot").innerHTML=`<div><b>${cnt("reject")}</b>orders stopped</div><div><b>${cnt("prop")}</b>bad proposals filtered</div><div><b>${cnt("forced")}</b>forced exits</div>`;
 $("feed").innerHTML=ev.length?ev.slice(-40).reverse().map(e=>`<div class="e ${e[1]}">Day ${e[0]}: ${e[2]}</div>`).join(""):`<div class="sm mu">Nothing yet. Press Play to start the two-year replay.</div>`}
function now(){$("dl").textContent=lab(day);$("sl").value=day;view=="mgr"?mgrNow():cliNow()}
$("sel").innerHTML=S().clients.map((c,i)=>`<option value="${i}">${c.id}, ${c.profile}</option>`).join("");$("sel").onchange=e=>{ci=+e.target.value;stat();now()};
$("sl").max=N;$("sl").oninput=e=>{day=+e.target.value;now()};
function stop(){clearInterval(timer);timer=null;$("pp").textContent="Play"}
$("pp").onclick=()=>{if(timer)return stop();if(day>=N)day=0;$("pp").textContent="Pause";timer=setInterval(()=>{day=Math.min(N,day+spd);now();if(day>=N)stop()},40)};
$("spd").onclick=()=>{spd=spd==8?1:spd*2;$("spd").textContent=spd+"x speed"};
$("jc").onclick=()=>{day=D.crash[0];now()};$("jr").onclick=()=>{day=D.change_day;now()};
document.addEventListener("keydown",e=>{if(e.code=="Space"&&e.target.tagName!="SELECT"&&e.target.tagName!="BUTTON"){e.preventDefault();$("pp").click()}});
seg();mgrStat();now();
</script></body></html>"""

if __name__ == "__main__":
    main()
