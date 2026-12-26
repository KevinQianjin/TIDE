import{r as E,j as c,c as Vo}from"./react-PlBbhAq-.js";import{G as Qs,a as Es,b as jt,R as Uo,c as Ho,t as Go,d as Ko,e as ya,f as Xo,g as $o}from"./glass-CF-VoyUJ.js";import{M as je,W as Yo,L as gs,C as Zo,a as _e,V as G,T as $a,G as Pe,b as ne,c as ee,E as ea,Q as St,d as xe,D as Ce,e as ae,P as de,f as dt,g as ba,B as zt,I as Jo,h as Qo,S as it,i as Se,j as fe,k as en,l as Ya,m as De,F as ze,n as bt,o as X,p as ta,q as Ze,r as ce,s as Za,t as tn,R as qt,u as nt,v as Ja,A as He,N as Qa,O as sa,w as Vt,x as Ut,y as Ge,z as Te,H as eo,J as aa,K as sn,U as to,X as so,Y as ao,Z as Ht,_ as an,$ as on,a0 as nn,a1 as rn,a2 as oa,a3 as Fs,a4 as qs,a5 as na,a6 as cn,a7 as oo,a8 as ln,a9 as Ws,aa as no,ab as io,ac as dn,ad as ro,ae as hn,af as fn,ag as un}from"./three-D0jZyjoI.js";(function(){const e=document.createElement("link").relList;if(e&&e.supports&&e.supports("modulepreload"))return;for(const a of document.querySelectorAll('link[rel="modulepreload"]'))o(a);new MutationObserver(a=>{for(const i of a)if(i.type==="childList")for(const r of i.addedNodes)r.tagName==="LINK"&&r.rel==="modulepreload"&&o(r)}).observe(document,{childList:!0,subtree:!0});function t(a){const i={};return a.integrity&&(i.integrity=a.integrity),a.referrerPolicy&&(i.referrerPolicy=a.referrerPolicy),a.crossOrigin==="use-credentials"?i.credentials="include":a.crossOrigin==="anonymous"?i.credentials="omit":i.credentials="same-origin",i}function o(a){if(a.ep)return;a.ep=!0;const i=t(a);fetch(a.href,i)}})();const wt=()=>new URLSearchParams(location.search).get("lang")!=="en",pn={"Inconsistent phone observations":"這組讀數與先前的評審測量不一致。","The reveal conflicts with the observations":"選擇的真值與測量不符，請確認評審端的情境。","Unknown hidden scenario":"找不到這個情境，請重新選擇。","Forecast already committed, station unavailable or run closed":"預測已鎖定、測點不可用或檢查已結束。","Commit a forecast first":"請先鎖定預測。","No phone observation requested":"主畫面尚未請求測量。","Unsupported sensor reading":"讀數與這個測點的模型不符。","Change is allowed only between local observations":"請在兩次本機測量之間變更故障。","Measure before another change":"請先完成下一次測量。","Choose a different state":"請改選另一個故障或負載。","Finish a measurement before revealing":"請先完成測量再揭曉。","Reveal on the paired phone":"請在已配對的評審裝置上揭曉。","Local judge already selected":"已指定本機情境。","Operate from the local screen":"請在主畫面上操作。","Pair first":"請先配對。","Invalid pairing code":"配對碼失效，請在主畫面的設定中重新取得。","Pair this device first":"請先將這個裝置配對。","The session has moved on":"檢查狀態已更新，請確認最新畫面。","Choose a local case":"請選擇本機情境。","Unsupported action in this mode":"此模式不支援這個操作。","Use this server's own address":"請使用本機服務顯示的網址。","A request is in progress":"請等待上一項操作完成。","The observer chooses each visit":"請讓 AI 選擇測點。","Finish the inspection before checking the repair":"請先完成檢查。","Choose leak locations and demand":"請選擇漏水位置和用水量。","Check your settings and try again":"請檢查參數後重試。","Failed to fetch":"本機連線中斷，請確認伺服器仍在運行。","This request timed out":"請求逾時，請確認本機服務狀態。"},vs=(s,e)=>e?pn[s]||"操作未完成，請檢查連線或重新整理。":s,mn=(s,e)=>{const t=new URL(s,location.href);return t.searchParams.set("lang",e?"zh-Hant":"en"),t.href};function co(){const[s,e]=E.useState(wt),t=E.useCallback((o,a)=>s?o:a,[s]);return E.useLayoutEffect(()=>{document.documentElement.lang=s?"zh-Hant":"en",document.title="BLACK BOX · "+(location.pathname==="/field"?t("評審控制台","Judge device"):t("海隅灣","Victoria Reach"));const o=mn(location.href,s);location.href!==o&&history.replaceState(history.state,"",o)},[s,t]),{cn:s,language:e,t}}const lo=location.pathname==="/field",ls=lo?location.hash.slice(1):"";async function vt(s,e){const t=await fetch("/api/"+s,{cache:"no-store",headers:{...ls?{"X-Field-Key":ls}:{},...e?{"Content-Type":"application/json"}:{}},...e?{method:"POST",body:JSON.stringify(e)}:{}});if(!t.ok){const o=(await t.json().catch(()=>null))?.detail;throw Error(typeof o=="string"?o:"Check your settings and try again")}return t.json()}function gn(){const[s,e]=E.useState(null),[t,o]=E.useState(null),[a,i]=E.useState(""),[r,h]=E.useState(!1),[d,l]=E.useState(!1),f=E.useRef(-1),u=E.useRef(-1),n=E.useRef(!1),m=E.useCallback((b,k=!1)=>{(b.revision>f.current||k)&&(f.current=b.revision,e(b))},[]);E.useEffect(()=>{let b=!1,k=0,x;const M=async y=>{try{const g=f.current,p=await vt("state");b||(m(p,y&&!n.current&&f.current===g),i(""))}catch(g){i(g.message)}};function z(){b||(x=new WebSocket(location.origin.replace("http","ws")+"/events"),x.onopen=()=>{ls&&x?.send(ls),l(!0),M(!0)},x.onmessage=({data:y})=>{u.current=JSON.parse(y).revision,u.current>f.current&&!n.current&&M(!1)},x.onclose=()=>{l(!1),b||(k=window.setTimeout(z,2100))})}return vt("network").then(o).catch(y=>i(y.message)),M(!1),z(),()=>{b=!0,window.clearTimeout(k),x?.close()}},[m]);const v=E.useCallback(async b=>{if(n.current)throw Error("A request is in progress");n.current=!0,h(!0);try{const{forRevision:k,...x}=b,M=await vt("op",{...x,expected:k??f.current});return m(M),i(""),M}catch(k){throw i(k.message),await vt("state").then(x=>m(x,!0)).catch(()=>{}),k}finally{n.current=!1,h(!1),u.current>f.current&&vt("state").then(k=>m(k)).catch(()=>{})}},[m]);return{state:s,net:t,error:a,busy:r,live:d,send:v,clear:()=>i("")}}const vn=s=>s.replace(/([a-z0-9])([A-Z])/g,"$1-$2").toLowerCase(),xn=s=>s.replace(/^([A-Z])|[\s-_]+(\w)/g,(e,t,o)=>o?o.toUpperCase():t.toLowerCase()),wa=s=>{const e=xn(s);return e.charAt(0).toUpperCase()+e.slice(1)},ho=(...s)=>s.filter((e,t,o)=>!!e&&e.trim()!==""&&o.indexOf(e)===t).join(" ").trim(),yn=s=>{for(const e in s)if(e.startsWith("aria-")||e==="role"||e==="title")return!0};var bn={xmlns:"http://www.w3.org/2000/svg",width:24,height:24,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:2,strokeLinecap:"round",strokeLinejoin:"round"};const wn=E.forwardRef(({color:s="currentColor",size:e=24,strokeWidth:t=2,absoluteStrokeWidth:o,className:a="",children:i,iconNode:r,...h},d)=>E.createElement("svg",{ref:d,...bn,width:e,height:e,stroke:s,strokeWidth:o?Number(t)*24/Number(e):t,className:ho("lucide",a),...!i&&!yn(h)&&{"aria-hidden":"true"},...h},[...r.map(([l,f])=>E.createElement(l,f)),...Array.isArray(i)?i:[i]]));const $=(s,e)=>{const t=E.forwardRef(({className:o,...a},i)=>E.createElement(wn,{ref:i,iconNode:e,className:ho(`lucide-${vn(wa(s))}`,`lucide-${s}`,o),...a}));return t.displayName=wa(s),t};const kn=[["path",{d:"M12 5v14",key:"s699le"}],["path",{d:"m19 12-7 7-7-7",key:"1idqje"}]],Mn=$("arrow-down",kn);const jn=[["path",{d:"m12 19-7-7 7-7",key:"1l729n"}],["path",{d:"M19 12H5",key:"x3x0zl"}]],Sn=$("arrow-left",jn);const zn=[["path",{d:"M5 12h14",key:"1ays0h"}],["path",{d:"m12 5 7 7-7 7",key:"xquz4c"}]],is=$("arrow-right",zn);const Cn=[["path",{d:"m5 12 7-7 7 7",key:"hav0vg"}],["path",{d:"M12 19V5",key:"x0mq9r"}]],Nn=$("arrow-up",Cn);const Pn=[["path",{d:"M4 6 2 7",key:"1mqr15"}],["path",{d:"M10 6h4",key:"1itunk"}],["path",{d:"m22 7-2-1",key:"1umjhc"}],["rect",{width:"16",height:"16",x:"4",y:"3",rx:"2",key:"1wxw4b"}],["path",{d:"M4 11h16",key:"mpoxn0"}],["path",{d:"M8 15h.01",key:"a7atzg"}],["path",{d:"M16 15h.01",key:"rnfrdf"}],["path",{d:"M6 19v2",key:"1loha6"}],["path",{d:"M18 21v-2",key:"sqyl04"}]],An=$("bus-front",Pn);const Rn=[["path",{d:"M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z",key:"18u6gg"}],["circle",{cx:"12",cy:"13",r:"3",key:"1vg3eu"}]],fo=$("camera",Rn);const _n=[["path",{d:"M20 6 9 17l-5-5",key:"1gmf2c"}]],kt=$("check",_n);const In=[["path",{d:"m6 9 6 6 6-6",key:"qrunsl"}]],Dn=$("chevron-down",In);const Ln=[["path",{d:"m15 18-6-6 6-6",key:"1wnfg3"}]],xs=$("chevron-left",Ln);const Tn=[["path",{d:"m9 18 6-6-6-6",key:"mthhwq"}]],ia=$("chevron-right",Tn);const En=[["path",{d:"m18 15-6-6-6 6",key:"153udz"}]],Fn=$("chevron-up",En);const qn=[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"m9 12 2 2 4-4",key:"dzmm74"}]],Wn=$("circle-check",qn);const Bn=[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3",key:"1u773s"}],["path",{d:"M12 17h.01",key:"p32p05"}]],On=$("circle-question-mark",Bn);const Vn=[["path",{d:"M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z",key:"1tn4o7"}],["path",{d:"m6.2 5.3 3.1 3.9",key:"iuk76l"}],["path",{d:"m12.4 3.4 3.1 4",key:"6hsd6n"}],["path",{d:"M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z",key:"ltgou9"}]],Un=$("clapperboard",Vn);const Hn=[["path",{d:"M12 6v6h4",key:"135r8i"}],["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}]],Gn=$("clock-3",Hn);const Kn=[["path",{d:"M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242",key:"1pljnt"}],["path",{d:"M16 14v6",key:"1j4efv"}],["path",{d:"M8 14v6",key:"17c4r9"}],["path",{d:"M12 16v6",key:"c8a4gj"}]],Ct=$("cloud-rain",Kn);const Xn=[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["line",{x1:"22",x2:"18",y1:"12",y2:"12",key:"l9bcsi"}],["line",{x1:"6",x2:"2",y1:"12",y2:"12",key:"13hhkx"}],["line",{x1:"12",x2:"12",y1:"6",y2:"2",key:"10w3f3"}],["line",{x1:"12",x2:"12",y1:"22",y2:"18",key:"15g9kq"}]],$n=$("crosshair",Xn);const Yn=[["path",{d:"M7 16.3c2.2 0 4-1.83 4-4.05 0-1.16-.57-2.26-1.71-3.19S7.29 6.75 7 5.3c-.29 1.45-1.14 2.84-2.29 3.76S3 11.1 3 12.25c0 2.22 1.8 4.05 4 4.05z",key:"1ptgy4"}],["path",{d:"M12.56 6.6A10.97 10.97 0 0 0 14 3.02c.5 2.5 2 4.9 4 6.5s3 3.5 3 5.5a6.98 6.98 0 0 1-11.91 4.97",key:"1sl1rz"}]],uo=$("droplets",Yn);const Zn=[["circle",{cx:"12",cy:"12",r:"1",key:"41hilf"}],["circle",{cx:"19",cy:"12",r:"1",key:"1wjl8i"}],["circle",{cx:"5",cy:"12",r:"1",key:"1pcz8c"}]],Jn=$("ellipsis",Zn);const Qn=[["path",{d:"M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528",key:"1jaruq"}]],po=$("flag",Qn);const ei=[["path",{d:"M4 16v-2.38C4 11.5 2.97 10.5 3 8c.03-2.72 1.49-6 4.5-6C9.37 2 10 3.8 10 5.5c0 3.11-2 5.66-2 8.68V16a2 2 0 1 1-4 0Z",key:"1dudjm"}],["path",{d:"M20 20v-2.38c0-2.12 1.03-3.12 1-5.62-.03-2.72-1.49-6-4.5-6C14.63 6 14 7.8 14 9.5c0 3.11 2 5.66 2 8.68V20a2 2 0 1 0 4 0Z",key:"l2t8xc"}],["path",{d:"M16 17h4",key:"1dejxt"}],["path",{d:"M4 13h4",key:"1bwh8b"}]],ti=$("footprints",ei);const si=[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"M12 16v-4",key:"1dtifu"}],["path",{d:"M12 8h.01",key:"e9boi3"}]],ai=$("info",si);const oi=[["path",{d:"M13 13.74a2 2 0 0 1-2 0L2.5 8.87a1 1 0 0 1 0-1.74L11 2.26a2 2 0 0 1 2 0l8.5 4.87a1 1 0 0 1 0 1.74z",key:"15q6uc"}],["path",{d:"m20 14.285 1.5.845a1 1 0 0 1 0 1.74L13 21.74a2 2 0 0 1-2 0l-8.5-4.87a1 1 0 0 1 0-1.74l1.5-.845",key:"byia6g"}]],mo=$("layers-2",oi);const ni=[["line",{x1:"2",x2:"5",y1:"12",y2:"12",key:"bvdh0s"}],["line",{x1:"19",x2:"22",y1:"12",y2:"12",key:"1tbv5k"}],["line",{x1:"12",x2:"12",y1:"2",y2:"5",key:"11lu5j"}],["line",{x1:"12",x2:"12",y1:"19",y2:"22",key:"x3vr5v"}],["circle",{cx:"12",cy:"12",r:"7",key:"fim9np"}],["circle",{cx:"12",cy:"12",r:"3",key:"1v7zrd"}]],ii=$("locate-fixed",ni);const ri=[["path",{d:"M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0",key:"1r0f0z"}],["circle",{cx:"12",cy:"10",r:"3",key:"ilqhr7"}]],ci=$("map-pin",ri);const li=[["path",{d:"M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z",key:"169xi5"}],["path",{d:"M15 5.764v15",key:"1pn4in"}],["path",{d:"M9 3.236v15",key:"1uimfh"}]],di=$("map",li);const hi=[["path",{d:"M15 3h6v6",key:"1q9fwt"}],["path",{d:"m21 3-7 7",key:"1l2asr"}],["path",{d:"m3 21 7-7",key:"tjx5ai"}],["path",{d:"M9 21H3v-6",key:"wtvkvv"}]],go=$("maximize-2",hi);const fi=[["path",{d:"m14 10 7-7",key:"oa77jy"}],["path",{d:"M20 10h-6V4",key:"mjg0md"}],["path",{d:"m3 21 7-7",key:"tjx5ai"}],["path",{d:"M4 14h6v6",key:"rmj7iw"}]],ra=$("minimize-2",fi);const ui=[["path",{d:"M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401",key:"kfwtm"}]],vo=$("moon",ui);const pi=[["path",{d:"M5 3v16h16",key:"1mqmf9"}],["path",{d:"m5 19 6-6",key:"jh6hbb"}],["path",{d:"m2 6 3-3 3 3",key:"tkyvxa"}],["path",{d:"m18 16 3 3-3 3",key:"1d4glt"}]],mi=$("move-3d",pi);const gi=[["path",{d:"M18 8L22 12L18 16",key:"1r0oui"}],["path",{d:"M2 12H22",key:"1m8cig"}]],vi=$("move-right",gi);const xi=[["rect",{x:"14",y:"3",width:"5",height:"18",rx:"1",key:"kaeet6"}],["rect",{x:"5",y:"3",width:"5",height:"18",rx:"1",key:"1wsw3u"}]],ca=$("pause",xi);const yi=[["path",{d:"m12 9-8.414 8.414A2 2 0 0 0 3 18.828v1.344a2 2 0 0 1-.586 1.414A2 2 0 0 1 3.828 21h1.344a2 2 0 0 0 1.414-.586L15 12",key:"1y3wsu"}],["path",{d:"m18 9 .4.4a1 1 0 1 1-3 3l-3.8-3.8a1 1 0 1 1 3-3l.4.4 3.4-3.4a1 1 0 1 1 3 3z",key:"110lr1"}],["path",{d:"m2 22 .414-.414",key:"jhxm08"}]],bi=$("pipette",yi);const wi=[["path",{d:"M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z",key:"10ikf1"}]],ds=$("play",wi);const ki=[["path",{d:"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8",key:"1357e3"}],["path",{d:"M3 3v5h5",key:"1xhq8a"}]],la=$("rotate-ccw",ki);const Mi=[["path",{d:"M3 7V5a2 2 0 0 1 2-2h2",key:"aa7l1z"}],["path",{d:"M17 3h2a2 2 0 0 1 2 2v2",key:"4qcy5o"}],["path",{d:"M21 17v2a2 2 0 0 1-2 2h-2",key:"6vwrx8"}],["path",{d:"M7 21H5a2 2 0 0 1-2-2v-2",key:"ioqczr"}],["circle",{cx:"12",cy:"12",r:"3",key:"1v7zrd"}],["path",{d:"m16 16-1.9-1.9",key:"1dq9hf"}]],ji=$("scan-search",Mi);const Si=[["path",{d:"M3 7V5a2 2 0 0 1 2-2h2",key:"aa7l1z"}],["path",{d:"M17 3h2a2 2 0 0 1 2 2v2",key:"4qcy5o"}],["path",{d:"M21 17v2a2 2 0 0 1-2 2h-2",key:"6vwrx8"}],["path",{d:"M7 21H5a2 2 0 0 1-2-2v-2",key:"ioqczr"}],["path",{d:"M7 12h10",key:"b7w52i"}]],ft=$("scan-line",Si);const zi=[["path",{d:"M3 7V5a2 2 0 0 1 2-2h2",key:"aa7l1z"}],["path",{d:"M17 3h2a2 2 0 0 1 2 2v2",key:"4qcy5o"}],["path",{d:"M21 17v2a2 2 0 0 1-2 2h-2",key:"6vwrx8"}],["path",{d:"M7 21H5a2 2 0 0 1-2-2v-2",key:"ioqczr"}]],Ci=$("scan",zi);const Ni=[["path",{d:"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z",key:"oel41y"}],["path",{d:"m9 12 2 2 4-4",key:"dzmm74"}]],Pi=$("shield-check",Ni);const Ai=[["path",{d:"M12 10.189V14",key:"1p8cqu"}],["path",{d:"M12 2v3",key:"qbqxhf"}],["path",{d:"M19 13V7a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v6",key:"qpkstq"}],["path",{d:"M19.38 20A11.6 11.6 0 0 0 21 14l-8.188-3.639a2 2 0 0 0-1.624 0L3 14a11.6 11.6 0 0 0 2.81 7.76",key:"7tigtc"}],["path",{d:"M2 21c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1s1.2 1 2.5 1c2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1",key:"1924j5"}]],Ri=$("ship",Ai);const _i=[["circle",{cx:"12",cy:"12",r:"4",key:"4exip2"}],["path",{d:"M12 2v2",key:"tus03m"}],["path",{d:"M12 20v2",key:"1lh1kg"}],["path",{d:"m4.93 4.93 1.41 1.41",key:"149t6j"}],["path",{d:"m17.66 17.66 1.41 1.41",key:"ptbguv"}],["path",{d:"M2 12h2",key:"1t8f8n"}],["path",{d:"M20 12h2",key:"1q8mjw"}],["path",{d:"m6.34 17.66-1.41 1.41",key:"1m8zz5"}],["path",{d:"m19.07 4.93-1.41 1.41",key:"1shlcs"}]],xo=$("sun",_i);const Ii=[["path",{d:"M12 2v8",key:"1q4o3n"}],["path",{d:"m4.93 10.93 1.41 1.41",key:"2a7f42"}],["path",{d:"M2 18h2",key:"j10viu"}],["path",{d:"M20 18h2",key:"wocana"}],["path",{d:"m19.07 10.93-1.41 1.41",key:"15zs5n"}],["path",{d:"M22 22H2",key:"19qnx5"}],["path",{d:"m8 6 4-4 4 4",key:"ybng9g"}],["path",{d:"M16 18a4 4 0 0 0-8 0",key:"1lzouq"}]],Di=$("sunrise",Ii);const Li=[["path",{d:"M12 10V2",key:"16sf7g"}],["path",{d:"m4.93 10.93 1.41 1.41",key:"2a7f42"}],["path",{d:"M2 18h2",key:"j10viu"}],["path",{d:"M20 18h2",key:"wocana"}],["path",{d:"m19.07 10.93-1.41 1.41",key:"15zs5n"}],["path",{d:"M22 22H2",key:"19qnx5"}],["path",{d:"m16 6-4 4-4-4",key:"6wukr"}],["path",{d:"M16 18a4 4 0 0 0-8 0",key:"1lzouq"}]],Ti=$("sunset",Li);const Ei=[["path",{d:"M2 6c.6.5 1.2 1 2.5 1C7 7 7 5 9.5 5c2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1",key:"knzxuh"}],["path",{d:"M2 12c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1",key:"2jd2cc"}],["path",{d:"M2 18c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1",key:"rd2r6e"}]],ka=$("waves",Ei);const Fi=[["path",{d:"M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z",key:"1ngwbx"}]],qi=$("wrench",Fi);const Wi=[["path",{d:"M18 6 6 18",key:"1bl5f8"}],["path",{d:"m6 6 12 12",key:"d8bk6v"}]],Gt=$("x",Wi),Bi={bendMode:"bezel",bendDepth:.48,refraction:1.75,zoom:1.032,dispersion:.16,frostMix:.72,frostEdge:.28,saturation:1.32,light:.75,rimShine:.78,fresnel:.73,reflection:.72,rim:.91,bevel:1.08,mirror:.73,borderColor:"#f2fcff",borderAlpha:.32,borderWidth:.88,outlineColor:"#062948",outlineAlpha:.18,cursorLight:!0,pointerLight:!0,tintColor:"#06233d",dark:{tintColor:"#06233d"}};function Oi(s){if(s.pointerType==="touch")return;const e=s.currentTarget.getBoundingClientRect();s.currentTarget.style.setProperty("--gx",s.clientX-e.x+"px"),s.currentTarget.style.setProperty("--gy",s.clientY-e.y+"px")}function ut({className:s,children:e,label:t}){return c.jsx(Qs,{className:"harbourGlass "+s,surface:"liquid",tint:.24,blur:6.5,optics:Bi,onPointerMove:Oi,onPointerLeave:o=>{o.currentTarget.style.removeProperty("--gx"),o.currentTarget.style.removeProperty("--gy")},role:t?"group":void 0,"aria-label":t,children:e})}function Vi(s){E.useEffect(()=>{const e=()=>{if(document.hidden)return;(document.querySelector("dialog[open]")??document).querySelectorAll(".harbourGlass").forEach(a=>a.dispatchEvent(new Event("glass-measure")))},t=window.setInterval(e,s?250:680);return()=>window.clearInterval(t)},[s])}function Ui({t:s,route:e,explore:t}){return c.jsx("nav",{className:"launchStrip harbourDock","aria-label":s("選擇場景","Choose a scene"),children:c.jsx("div",{className:"launchItems",children:["supply","drains","city"].map((o,a)=>{const i=[uo,Ct,fo][a],r=[s("供水","Supply"),s("雨水渠","Drains"),s("漫遊","Explore")][a];return c.jsx("button",{className:a===0?"cityStart":void 0,"data-dock":o,"data-drains-start":a===1||void 0,"data-explore":a===2||void 0,onClick:()=>a===2?t():e(o),children:c.jsx(ut,{className:"launchGlass",children:c.jsxs("span",{className:"dockTitle",children:[c.jsx(i,{"aria-hidden":"true"}),r]})})},o)})})})}function Hi({t:s,close:e,network:t,motion:o,flow:a,reset:i,play:r,animate:h,full:d,fullscreen:l,help:f}){const u=E.useRef(null);E.useEffect(()=>{const m=u.current;return m.showModal(),()=>m.close()},[]);const n=m=>()=>{e(),m()};return c.jsx("dialog",{id:"moreMenu","aria-label":s("檢視選項","View options"),className:"moreMenu sceneMenu",ref:u,onClick:m=>{m.target===u.current&&e()},onCancel:m=>{m.preventDefault(),e()},children:c.jsx(ut,{className:"menuFace",children:c.jsxs("div",{className:"sceneRows",children:[c.jsxs("button",{"data-reset-view":!0,onClick:n(i),children:[c.jsx(Ci,{}),s("回到全景","Reset view")]}),document.fullscreenEnabled&&c.jsxs("button",{"data-full":!0,onClick:n(l),children:[d?c.jsx(ra,{}):c.jsx(go,{}),d?s("退出全螢幕","Exit full screen"):s("全螢幕","Full screen")]}),c.jsx("hr",{}),c.jsxs("button",{"data-motion":!0,role:"switch","aria-checked":o,onClick:r,children:[c.jsx(Un,{}),s("動態效果","Motion"),o&&c.jsx(kt,{})]}),t&&c.jsxs("button",{"data-flow":!0,role:"switch","aria-checked":a,onClick:h,children:[c.jsx(vi,{}),s("顯示流向","Flow arrows"),a&&c.jsx(kt,{})]}),c.jsxs("button",{"data-help":!0,onClick:n(f),children:[c.jsx(On,{}),s("操作提示","Controls")]})]})})})}const Gi=1350,yo=3150,Ki=2050,bo=660,Xi=1810;function wo({motion:s,enabled:e,busy:t,current:o,read:a,onResume:i}){const[r,h]=E.useState(null),[d,l]=E.useState(null),[f,u]=E.useState(!1),n=E.useRef(!1),m=E.useRef(0),v=E.useRef(0),b=E.useRef({key:"",elapsed:0}),k=E.useRef({read:a,onResume:i});E.useLayoutEffect(()=>{k.current={read:a,onResume:i}});const x=E.useCallback(()=>{m.current++,h(null)},[]),M=f||t,z=o?.revision,y=o?.episode,g=o?.count??0,p=e&&o?.phase==="checking",w=r!==null&&r.episode===y&&r.revision===z&&r.count===g,S=p&&!!r&&(w||n.current),j=g===0?"city":g===1?"readings":"network",N=p?d?.episode===y&&d?.count===g?d.shot:j:"network",C=o?o.phase!=="checking"?o.phase:S?"checking":"paused":"setup";E.useLayoutEffect(()=>{(!e||r&&!n.current&&(!w||!p))&&x()},[e,w,r,p,x]),E.useEffect(()=>{const _=()=>{document.hidden&&x()};return document.addEventListener("visibilitychange",_),window.addEventListener("pagehide",x),()=>{document.removeEventListener("visibilitychange",_),window.removeEventListener("pagehide",x),m.current++,window.clearTimeout(v.current)}},[x]);const P=E.useCallback(async(_,R)=>{if(n.current||document.hidden)return!1;const T=m.current;n.current=!0,u(!0),window.clearTimeout(v.current);try{const A=await _();return A?(m.current!==T||document.hidden||((R?A.episode===R.episode&&A.revision===R.revision+1&&A.count===R.count+1:A.count===0)&&A.phase==="checking"?h(A):x()),!0):(x(),!1)}catch{return x(),!1}finally{n.current=!1,v.current=window.setTimeout(()=>u(!1),360)}},[x]),L=E.useCallback(_=>!e||o||M||n.current||document.hidden?Promise.resolve(!1):(m.current++,P(_,null)),[e,o,M,P]),I=E.useCallback(()=>{if(r){x();return}!p||!o||M||n.current||document.hidden||(k.current.onResume?.(),m.current++,h(o))},[r,p,o,M,x]);return E.useEffect(()=>{if(!S||!w||t||!r||n.current)return;const _=m.current,R=[r.episode,r.revision,g,N].join("/"),T=b.current.key===R?b.current.elapsed:0,A=performance.now();let D=null,q=s?Xi:580;N==="city"&&(D="sweep",q=s?Gi:350),N==="sweep"&&(q=s?yo:1e3),N==="readings"&&(D=s?"expand":"network",q=s?Ki:1180),N==="expand"&&(D="network",q=s?bo:0);const W=window.setTimeout(()=>{_!==m.current||document.hidden||(D?l({episode:r.episode,count:g,shot:D}):P(k.current.read,r))},Math.max(0,q-T));return()=>{window.clearTimeout(W),b.current={key:R,elapsed:T+Math.max(0,performance.now()-A)}}},[S,w,r,t,P,s,g,N]),{phase:C,shot:N,auto:S,launch:L,toggle:I,stop:x,locked:M}}const $i=[-105,-35,35,105],Yi=[-64,0,64],Zi=[35,109,3.16],Ji=1.55,Qi=.33,er=[0,.35,.7,.35],tr=[4,5,6,7,8,9,10,11,9,10,12,10],sr=[.32,.32,.32,.32,.41,.41,.41,.41,.51,.65,.87,.51],ar=[4400,4100,4300,4190,4320,4220,4350,4130,4500,4470,4390,4230],or=[.79,.77,.83,.75,.78,.62,.85,.68,.83,.73,.84,.81],nr=.013,ir=1.35,Le={x:$i,z:Yi,outfall:Zi,depthBase:Ji,depthStep:Qi,offsets:er,to:tr,diameters:sr,catchments:ar,coefficients:or,roughness:nr,shaftArea:ir},ko=480,Ye=900,rr=Le.roughness,Bs=Le.shaftArea,{to:cr,diameters:lr,catchments:dr,coefficients:hr}=Le,Z=Array.from({length:13},(s,e)=>{if(e===12)return{id:e,code:"OUT",x:Le.outfall[0],z:Le.outfall[1],depth:Le.outfall[2]};const t=Le.x[e%4],o=Le.z[Math.floor(e/4)],a=Le.depthBase+Math.floor(e/4)*Le.depthStep+Le.offsets[e%4];return{id:e,code:"D"+String(e+1).padStart(2,"0"),x:t,z:o,depth:a}});function Os(s,e,t){const o=2*Math.acos(1-2*Math.max(0,Math.min(1,e))),a=s*s*(o-Math.sin(o))/8,i=o*s/2,r=i>0?a/i:0,h=a*Math.pow(r,2/3)*Math.sqrt(t)/rr;return{area:a,q:h}}const ue=cr.map((s,e)=>{const t=Z[e],o=Z[s],a=Math.hypot(o.x-t.x,o.z-t.z),i=(o.depth-t.depth)/a,r=lr[e],h=Os(r,1,i).q,d=Array.from({length:101},(m,v)=>{const b=r*v/100,{area:k,q:x}=Os(r,v/100,i);return{volume:k*a+Bs*b,q:Math.min(h,x)}}),l=d[100].volume,f=l+Bs*(t.depth-r),u=dr[e],n=hr[e];return{a:e,b:s,diameter:r,length:a,slope:i,full:h,rating:d,pipeVolume:l,max:f,area:u,factor:n}}),At=s=>s.cells?.length?s.cells:s.centre===void 0||s.centre===12?[]:[{site:s.centre,rain:s.rain}],hs=s=>s.gauges?Math.max(...s.gauges):Math.max(s.rain,...(s.cells??[]).map(e=>e.rain));function ys(s,e,t){if(s.gauges){const a=Math.min(3,Math.max(0,(e+105)/70)),i=Math.min(2,Math.max(0,(t+64)/64)),r=Math.min(2,Math.floor(a)),h=Math.min(1,Math.floor(i)),d=s.gauges,l=f=>d[4*f+r]*(1-a+r)+d[4*f+r+1]*(a-r);return l(h)*(1-i+h)+l(h+1)*(i-h)}if(!s.cells?.length)return s.rain*Ma(s.centre,e,t);let o=0;for(const a of s.cells)o=Math.max(o,a.rain*Ma(a.site,e,t,a.at));return o}function Mo(s,e){return{...s,rain:e,cells:s.cells?.map(t=>t.site===s.centre?{...t,rain:e}:t)}}function Bt(s,e,t){const o=At(s),a=o.find(r=>r.site===e);if(e===12)return{...s,centre:12,cells:void 0};if(a&&t!=="toggle")return{...s,rain:a.rain,centre:e};if(t==="pick")return s;if(a){const r=o.filter(d=>d.site!==e),h=r.find(d=>d.site===s.centre)??r[0];return{...s,centre:h?.site??12,rain:h?.rain??s.rain,cells:r.length?r:void 0}}const i=t==="toggle"?o:o.filter(r=>r.site!==s.centre);return{...s,centre:e,cells:[...i,{site:e,rain:s.rain}].sort((r,h)=>r.site-h.site)}}const ht=s=>s.points??(s.clog?[{site:s.site,clog:s.clog}]:[]),Ee=(s,e)=>s.points?.find(t=>t.site===e)?.clog??(s.site===e?s.clog:0);function Vs(s,e,t){const o=ht(s).filter(a=>a.site!==e);return t&&o.push({site:e,clog:t}),{...s,site:e,clog:t,points:o.sort((a,i)=>a.site-i.site)}}function jo(s,e){let t=1/0,o=0;for(let a=0;a<12;a++){const i=(s-Z[a].x)**2+(e-Z[a].z)**2;i<t&&(o=a,t=i)}return o}function fr(s,e,t){const o=jo(e,t),a=At(s),i=a.find(h=>h.site===o)?.rain??s.rain,r={site:o,rain:i,at:[e,t]};return{...s,centre:o,rain:i,cells:[...a.filter(h=>h.site!==o),r].sort((h,d)=>h.site-d.site)}}function Ma(s,e,t,o){if(s===void 0||s===12)return 1;const a=o?{x:o[0],z:o[1]}:Z[s];return .12+.88*Math.exp(-((e-a.x)**2+(t-a.z)**2)/(2*65**2))}const Zt={rain:90,clog:0,site:10,points:[]};function ja(s,e,t){const o=ue[s],{diameter:a,pipeVolume:i,rating:r,full:h}=o,d=h*(1-t/100);if(e>=i)return{depth:a+(e-i)/Bs,ratio:1,flow:d,capacity:d};let l=0,f=100;for(;f-l>1;){const k=f+l>>1;r[k].volume<=e?l=k:f=k}const u=r[l],n=r[f],m=(e-u.volume)/(n.volume-u.volume),v=(l+m)*.01,b=u.q+m*(n.q-u.q);return{depth:a*v,ratio:v,flow:b*(1-t/100),capacity:d}}function Sa(s){const{rain:e,clog:t,site:o}=s;if(!Number.isFinite(e)||!Number.isFinite(t)||e<0||e>180||t<0||t>100||!Number.isInteger(o)||o<0||o>=ue.length)throw Error("Invalid storm boundary");const a=ht(s);if(a.some(v=>!Number.isInteger(v.site)||v.site<0||v.site>=12||!Number.isFinite(v.clog)||v.clog<=0||v.clog>100)||new Set(a.map(v=>v.site)).size!==a.length||s.centre!==void 0&&(!Number.isInteger(s.centre)||s.centre<0||s.centre>12)||s.points&&t!==(s.points.find(v=>v.site===o)?.clog??0))throw Error("Invalid storm points");const i=s.cells;if(i?.length&&(!i.some(v=>v.site===s.centre&&v.rain===e)||i.some(v=>!Number.isInteger(v.site)||v.site<0||v.site>=12||!Number.isInteger(v.rain)||v.rain<0||v.rain>180)||i.some(v=>v.at&&(v.at.length!==2||!v.at.every(Number.isInteger)||Math.abs(v.at[0])>140||Math.abs(v.at[1])>96||jo(...v.at)!==v.site))||new Set(i.map(v=>v.site)).size!==i.length))throw Error("Invalid storm cells");const r=hs(s),h=ue.map((v,b)=>ys(s,Z[b].x,Z[b].z)*v.area*v.factor/36e5),d=ue.map(()=>0),l=ue.map((v,b)=>Ee(s,b)),f=[];let u=0,n=0,m=0;for(let v=0;v<=Ye;v++){const b=v>0&&v<=ko,k=h.map(w=>b?w:0),x=k.reduce((w,S)=>w+S,0);u+=x;const M=d.map((w,S)=>Math.min(w,ja(S,w,l[S]).flow));let z=0,y=0,g=0;for(const{a:w,b:S}of ue)S===12?z+=M[w]:k[S]+=M[w];const p=ue.map((w,S)=>{const j=d[S]-M[S]+k[S],N=Math.max(0,j-w.max);return d[S]=Math.min(w.max,j),g+=N,y+=d[S],{...ja(S,d[S],l[S]),flow:M[S],spill:N,stored:d[S]}});n+=z,m+=g,f.push({second:v,rain:b?r:0,inflow:x,outflow:z,input:u,output:n,stored:y,spill:g,spilled:m,items:p})}return f}const Us=s=>String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0"),Ve=(s,e=1)=>s>=.99995?">99.99%":s>1-.005*10**-e?">"+(100-10**-e).toFixed(e)+"%":(s*100).toFixed(e)+"%",V=(s,e=1)=>s.toLocaleString("en-US",{maximumFractionDigits:e,minimumFractionDigits:e}),fs=(s,e)=>s.name[e?1:0],Nt=(s,e)=>[e("輕微","Small"),e("中等","Medium"),e("嚴重","Large")][s]??e("無","None"),ur={mode:"demo",strategy:"adaptive",seed:0,budget:8,noise:1,monitor:!0},Ue=({edge:s,id:e})=>(s?"e":"n")+e;function pr(s){const[e,t]=E.useState(null),[o,a]=E.useState({}),i=o[s]??[],r=()=>t(null);return E.useEffect(r,[s]),{target:e,show:t,close:r,marked:i,toggle:l=>a(f=>{const u=f[s]??[],n=u.some(v=>Ue(v)===Ue(l))?u.filter(v=>Ue(v)!==Ue(l)):[...u,l],m={...f,[s]:n};return Object.keys(m).length>20&&delete m[Object.keys(m)[0]],m}),clearMarks:()=>{r(),a(l=>({...l,[s]:[]}))}}}function mr({actions:s,d:e,net:t,t:o,go:a}){if(!s.enabled||e.following)return null;const i=e.storm,r=i?ue:t.edges,h=i?Z:t.nodes,d=n=>{const m=r[n.id];return n.edge?h[m.a].code+" – "+h[m.b].code:h[n.id].code},l=s.target,f=n=>({"data-annotation":Ue(n),"data-node":n.edge?r[n.id].a:n.id,"data-end":n.edge?r[n.id].b:void 0}),u=l&&s.marked.some(n=>Ue(n)===Ue(l));return c.jsxs(c.Fragment,{children:[s.marked.map(n=>n.edge&&!r[n.id]||!n.edge&&!h[n.id]?null:c.jsxs("div",{...f(n),className:"flagAnchor","data-priority":"6",children:[n.edge&&c.jsx("i",{className:"markedPipe"}),c.jsx("button",{className:"flagPin","data-flag":Ue(n),"aria-label":o("我的標記 ","My flag ")+d(n),title:d(n),onClick:()=>s.choose(n),children:c.jsx(po,{fill:"currentColor",size:14})})]},Ue(n))),l&&(!l.edge||r[l.id])&&c.jsxs("div",{...f(l),"data-priority":"7",className:"noteAnchor",children:[l.edge&&c.jsx("i",{className:"pickedPipe"}),c.jsx(gr,{target:l,name:d(l),marked:!!u,d:e,net:t,t:o,go:a,actions:s})]},"target-"+Ue(l))]})}function gr({actions:s,d:e,net:t,t:o,go:a,target:i,name:r,marked:h}){const{state:d,storm:l}=e,f=i.edge?(l?ue:t.edges)[i.id]:null,u=f?f.a:i.id,n=f&&!l?[f.a,f.b].filter(P=>P<t.probes.length):[u],[m,v]=E.useState(0),b=n[m]??u,k=(l?Z:t.nodes)[b].code,x=!l&&s.draft&&b<t.probes.length,M=!!s.draft?.includes(b),z=l?(u===12?l.frame.outflow:l.frame.items[u].flow)*1e3:0,y=e.reveal&&d.result?e.repaired?d.result.repair:d.result.truth:e.summary,g=l?V(z,1)+" L/s"+(u===12?"":" · "+V(l.frame.items[u].depth*100,1)+" cm"):f?"Ø "+f.diameter+" mm · "+V(Math.abs(y.flow[i.id]),2)+" L/s":b>=t.probes.length?o("入水口","Inlet"):V(y.pressure[b],1)+" kPa",p=l?At(l.event):[],w=p.some(P=>P.site===u),S=l&&u<12&&(p.length||l.event.gauges)?ys(l.event,Z[u].x,Z[u].z):null,j=w?p.length>1?o("移除雨心","Remove rain"):o("全區降雨","All areas"):p.length?o("新增雨心","Add rain"):o("設為雨心","Rain centre"),N=h?o("取消標記","Unflag"):o("標記疑點","Flag issue"),C=s.close;return c.jsxs("div",{role:"group","data-map-note":!0,"aria-label":r,className:"mapNote",onKeyDown:P=>{P.key==="Escape"&&(P.preventDefault(),C())},children:[c.jsxs("div",{className:"mapHead",children:[c.jsxs("button",{onClick:()=>a(String(b)),"aria-label":o("定位 ","Focus ")+k,children:[c.jsx("span",{children:r}),c.jsx(ii,{size:14})]}),c.jsx("button",{"data-note-close":!0,onClick:C,"aria-label":o("關閉","Close"),children:c.jsx(Gt,{size:17})})]}),c.jsxs("p",{children:[s.draft&&f?"Ø "+f.diameter+" mm":g,S!==null&&c.jsxs("span",{className:"localRate","data-local-rain":S,title:o("此處雨量取重疊雨區中較強的雨勢","Local rainfall uses the strongest overlapping cell"),children:[" · ",V(S,0)," mm/h"]})]}),c.jsxs("div",{className:"noteActions",children:[c.jsxs("button",{"data-mark":!0,"aria-pressed":h,onClick:()=>s.toggle(i),children:[c.jsx(po,{size:14,fill:h?"currentColor":"none"}),N]}),x&&c.jsxs("button",{"data-set-leak":!0,"aria-pressed":M,onClick:()=>s.leak(b),children:[c.jsx(uo,{size:15}),M?o("移除漏點","Remove leak"):o("設為漏點","Set leak")]}),l&&u<12&&s.editing&&c.jsxs("button",{"data-scan-here":!0,onClick:()=>{C(),s.scan(u)},children:[c.jsx(ft,{size:15}),o("管內掃描","Inside")]})]}),l&&u<12&&s.editing&&c.jsxs("div",{className:"noteActions mapRain",children:[c.jsxs("button",{"data-centre-here":!0,"aria-pressed":w,onClick:()=>s.rainfall(u),children:[c.jsx(Ct,{size:14}),j]}),c.jsx("button",{"data-clog-here":!0,onClick:()=>s.clog(u),children:s.blocked(u)?o("清除此處","Remove clog"):o("堵塞 75%","Block 75%")})]}),!l&&n.length===2&&x&&c.jsx("div",{className:"pipeEnds",children:n.map((P,L)=>c.jsx("button",{"data-endpoint":t.nodes[P].code,"aria-pressed":L===m,onClick:()=>v(L),children:t.nodes[P].code},P))})]})}function vr({home:s,t:e}){return c.jsx("button",{"data-home":!0,className:"islandKey","aria-label":e("返回城市","Back to city"),title:e("城市 (1)","City (1)"),onClick:s,children:c.jsx(xs,{})})}function xr({children:s,drain:e=!1}){return c.jsx(ut,{className:"island serviceCard"+(e?" floodCard":" quickCard"),children:s})}function Tt({action:s,name:e,disabled:t=!1,icon:o,children:a}){return c.jsx("div",{className:"quickActions",children:c.jsx(Es,{size:"lg",material:"tinted",className:"strongAction bg-blue-600 text-white","data-job-action":e,disabled:t,icon:o,iconPosition:"start",onClick:s,children:c.jsx("span",{className:"actionText",children:a})},e)})}function yr({head:s,sub:e,more:t,warn:o=!1,choices:a=!1,proposal:i}){const r=c.jsxs("span",{"aria-live":"polite","aria-atomic":"true",children:[c.jsx("strong",{"data-finding":!0,children:s}),c.jsx("small",{children:e}),i&&c.jsx("small",{"data-recommendation":!0,children:i})]});return t?c.jsxs("button",{className:"readout estimate","data-details":!0,"data-methods":a||void 0,"data-warning":o||void 0,onClick:t,children:[r,a?c.jsx(Dn,{}):c.jsx(ai,{})]}):c.jsx("div",{className:"readout staticSummary","data-warning":o||void 0,children:r})}const Mt=(s,e,t="leak")=>s.length>3?s.length+(t==="leak"?e(" 處漏水"," leaks"):e(" 處堵塞"," clogs")):s.join(" · ");function Hs(s,e,t){return s("已檢查 ","")+e+s(" 次",e===1?" visit":" visits")+(t===void 0?"":" · "+Ve(t))}function So(s,e,t=!1){const o=e.length;return o?{head:s("已選 ","")+o+(t?s(" 處堵塞",o===1?" clog site":" clog sites"):s(" 處漏水",o===1?" leak site":" leak sites")),sub:o>4?s("再點一次可移除","Tap again to remove"):e.join(" · ")}:{head:t?s("點選堵塞位置","Tap clog sites"):s("點選漏水位置","Tap leak sites"),sub:t?s("可多選 · 點空地放雨心","Tap open ground for rain"):s("可多選測點或水管","Select one or more pipes")}}function zo({t:s,system:e,check:t,count:o,busy:a,head:i,sub:r,warn:h,proposal:d,verifyOnly:l,canStart:f,home:u,details:n,start:m,repair:v,restart:b,comparison:k,tools:x,children:M,onError:z}){const y=e==="drains",{auto:g,phase:p,locked:w}=t;return c.jsx("section",{className:"floatingInspector "+(y?"floodPanel":"quickPanel"),"data-phase":p,"data-mode":e,"data-running":g?"yes":"no","data-usage":o,"aria-label":y?s("雨水渠檢查","Drain inspection"):s("供水檢查","Supply inspection"),children:c.jsxs(xr,{drain:y,children:[M,c.jsxs("div",{className:"islandRow",children:[c.jsx(vr,{home:u,t:s}),c.jsx(yr,{head:i,sub:r,warn:h,proposal:d,choices:!!d,more:p!=="setup"?n:void 0}),p==="verified"&&k?c.jsxs("button",{"data-before":!0,"data-compare":y||void 0,className:"islandKey switchGround","aria-pressed":k.before,onClick:k.toggle,children:[c.jsx(la,{}),k.before?s("複查","After"):s(y?"疏通前":"修復前","Before")]}):x,z?c.jsx(Tt,{name:"sync",action:z,disabled:a,children:s("同步","Sync")}):p==="setup"?c.jsx(Tt,{name:"start",action:m,disabled:a||w||!f,icon:c.jsx(ds,{}),children:a?s("準備中","Preparing"):s("開始 AI 檢查","Start AI check")}):p==="verified"?c.jsx(Tt,{name:"restart",action:b,disabled:a,children:s("重新設定","Set up again")}):p==="located"?c.jsx(Tt,{name:"repair",action:v,disabled:a||w,icon:l?c.jsx(kt,{}):c.jsx(qi,{}),children:a?s("複查中","Checking"):l?s("複查","Verify"):y?s("疏通並複查","Clear & verify"):s("修復並複查","Fix & verify")}):c.jsx(Tt,{name:g?"pause":"resume",disabled:!g&&w,action:t.toggle,icon:g?c.jsx(ca,{}):c.jsx(ds,{}),children:g?s("暫停","Pause"):s("繼續檢查","Resume")})]})]})})}function Gs({title:s,t:e,close:t,children:o,small:a=!1}){const i=E.useRef(null);return E.useEffect(()=>{const r=i.current;return r.showModal(),()=>r.close()},[]),c.jsx("dialog",{ref:i,className:"sheet jobSheet"+(a?" timeWindow":""),"aria-label":s,onCancel:r=>{r.preventDefault(),t()},onClick:r=>{r.target===i.current&&t()},children:c.jsx(ut,{className:"sheetFace",children:c.jsxs("div",{className:"sheetBody",children:[c.jsxs("header",{children:[c.jsx("h2",{children:s}),c.jsx("button",{className:"miniIcon","data-close":!0,onClick:t,"aria-label":e("關閉","Close"),children:c.jsx(Gt,{})})]}),o]})})})}function br(s,e){const t={...s.levels};if(s.sites.includes(e)){delete t[e];const o=s.sites.filter(a=>a!==e);return{...s,sites:o,levels:t,editing:s.editing===e?o.at(-1)??null:s.editing}}return t[e]=s.severity,{...s,sites:[...s.sites,e],levels:t,editing:e}}function wr({draft:s,net:e,t,pending:o,customize:a}){const{editing:i,levels:r,sites:h}=s,d=i===null&&new Set(Object.values(r)).size>1,l=i!==null?r[i]:d?"mixed":h.length?r[h[0]]:s.severity,f=n=>a(i===null?{...s,severity:n,levels:Object.fromEntries(h.map(m=>[m,n]))}:{...s,levels:{...r,[i]:n}}),u=i===null?t("全部","All"):e.nodes[i].code;return c.jsxs("div",{className:"setupDefaults","data-location":i===null?"all":u,children:[c.jsxs("div",{className:"leakPicker",children:[h.length===0?c.jsx("strong",{children:t("漏水程度","Leak size")}):c.jsxs("select",{"data-severity-target":!0,"aria-label":t("調整漏水程度的位置","Adjust leak size for"),value:i??e.probes.length,disabled:o,onChange:n=>{const m=+n.currentTarget.value;a({...s,editing:m===e.probes.length?null:m})},children:[c.jsx("option",{value:e.probes.length,children:t("全部","All")}),h.map(n=>c.jsx("option",{value:n,children:e.nodes[n].code},n))]}),c.jsxs("select",{"data-severity":!0,"aria-label":(h.length?u+" ":"")+t("漏水程度","Leak size"),value:l,disabled:o,onChange:n=>f(+n.currentTarget.value),children:[d&&c.jsx("option",{value:"mixed",disabled:!0,children:t("混合","Mixed")}),[0,1,2].map(n=>c.jsx("option",{value:n,children:Nt(n,t)},n))]})]}),c.jsxs("label",{children:[t("用水量","Demand"),c.jsx("select",{"data-load":!0,value:s.load,disabled:o,onChange:n=>a({...s,load:+n.currentTarget.value}),children:e.loads.map(n=>c.jsxs("option",{value:n,children:[Math.round(n*100),"%"]},n))})]})]})}function kr({d:s,net:e,t,check:o,draft:a,customize:i,start:r,pending:h,details:d,repair:l,home:f,lens:u,restart:n,before:m}){const{state:v,summary:b}=s,{auto:k}=o,x=!a&&!v.recommended,M=a?.sites.map(R=>e.nodes[R].code)??[],z=a?0:v.records.length,y=v.records.at(-1),g=b.choice==="OK"?t("未見漏水","No leak"):Mt(b.choice.split("+"),t),p=v.result,w=p?.verification,S=!!w&&!a,j=o.shot!=="network",N=v.recommended&&e.nodes[v.recommended.probe].code,C=x&&!b.stop,P=So(t,M),L=a?P.head:w?s.repaired?w.remaining.length?t("仍有 ","")+w.remaining.length+t(" 處漏水"," still leaking"):w.restored?t("複查正常","Repair verified"):t("複查讀數異常","Check readings"):t("修復前","Before repair"):x?C?t("位置未確定","Inconclusive"):g:j&&k?t("區域初查","District sweep"):k?(N||"")+t(" · AI 檢查中"," · Checking"):t("檢查已暫停","Check paused"),I=a?P.sub:w?s.repaired?w.remaining.length?Mt(w.remaining.map(R=>e.nodes[R].code),t):t("節水 ","Saved ")+V(p.saved)+t(" m³/日"," m³/d"):Mt((p?.truth.key??"").split("+"),t):x?Hs(t,z,b.confidence):j?z?t("雙點合計流量 · L/s","Shared flow · L/s"):t("7 組流量計 · J06","7 meters · J06"):b.ambiguous?t("加測碼頭支線","Checking quay branch"):y?t("已檢查 ","")+z+t(" 次 · "," visits · ")+V(y.reading[0])+" kPa":t("讀取水壓與流量","Pressure and flow"),_=x?c.jsxs("button",{"data-switch-ground":!0,onClick:u,className:"islandKey switchGround",title:t("切換地面與地下 (R)","Street or below (R)"),children:[c.jsx(mo,{}),s.layer==="surface"?t("地下","Below"):t("地面","Street")]}):!k&&!j&&c.jsx("button",{"data-layer":s.layer==="lens"?"scan":"lens",onClick:u,className:"islandKey lensKey","aria-label":s.layer==="lens"?t("全網","Network"):t("透視鏡","Lens"),title:t("透視鏡 (L)","Lens (L)"),children:s.layer==="lens"?c.jsx(ft,{}):c.jsx(ji,{})});return c.jsx(zo,{t,check:o,home:f,details:d,start:r,repair:l,restart:n,count:z,head:L,sub:I,tools:_,system:"supply",busy:h,canStart:!!M.length,warn:C||!!(S&&w?.remaining.length),verifyOnly:C||b.choice==="OK",comparison:{before:!s.repaired,toggle:m},children:a&&c.jsx(wr,{draft:a,net:e,t,pending:h,customize:i})})}function Mr({d:s,net:e,t}){const{state:o}=s,a=o.summary,i=o.result?.verification,r=o.result?.truth.levels,h=e.nodes.filter(l=>(a.location[l.id]??0)>.1||r?.[l.code]!=null),d=l=>l.indexOf(Math.max(...l));return c.jsxs("div",{className:"jobDetails",children:[c.jsxs("div",{className:"finding",children:[c.jsx("strong",{children:a.stop?a.choice==="OK"?t("未見漏水","No leak"):a.choice.replaceAll("+"," · "):t("位置未確定","Inconclusive")}),c.jsxs("p",{children:[t("整組信心 ","Set confidence "),Ve(a.confidence)," · ",o.records.length," ",t("次檢查","visits")," · ",V(o.cost)," ",t("點","credits")]})]}),a.siteGrades&&a.loads&&o.records.length>0&&c.jsxs("div",{className:"finding","data-estimates":!0,children:[c.jsx("h3",{children:t("AI 推斷","AI estimates")}),c.jsxs("p",{children:[t("用水量","Demand"),"　",Math.round(100*e.loads[d(a.loads)]),"% · ",Ve(Math.max(...a.loads))," ",t("信心","confidence")]}),o.result&&c.jsxs("p",{children:[t("複查後揭示用水量","Demand revealed after verification"),"　",Math.round(100*o.result.truth.load),"%"]}),h.length>0&&c.jsxs("table",{"data-site-estimates":!0,children:[c.jsx("thead",{children:c.jsxs("tr",{children:[c.jsx("th",{children:t("測點","Site")}),c.jsx("th",{children:t("估計程度","Est. size")}),c.jsx("th",{children:t("信心","Certainty")}),r&&c.jsx("th",{children:t("原設定","Set size")})]})}),c.jsx("tbody",{children:h.map(l=>{const f=a.siteGrades[l.id],u=d(f);return c.jsxs("tr",{"data-estimate":l.code,children:[c.jsx("td",{children:l.code}),c.jsx("td",{children:Nt(u-1,t)}),c.jsx("td",{children:Ve(f[u],0)}),r&&c.jsx("td",{"data-actual-level":r[l.code]??-1,children:Nt(r[l.code]??-1,t)})]},l.code)})})]})]}),i&&c.jsxs("div",{className:"finding","data-repair-check":!0,children:[c.jsx("h3",{children:t("維修後複查","After repair")}),c.jsxs("p",{children:[t("已修復","Repaired"),"　",i.fixed.map(l=>e.nodes[l].code).join(" · ")||"—"]}),c.jsxs("p",{children:[t("仍漏水","Still leaking"),"　",i.remaining.map(l=>e.nodes[l].code).join(" · ")||"—"]}),c.jsxs("p",{children:[t("入口流量","Inlet"),"　",V(i.beforeFlow,2)," → ",V(i.afterFlow,2)," L/s"]}),c.jsxs("p",{children:[t("最低水壓","Min pressure"),"　",V(i.beforePressure)," → ",V(i.afterPressure)," kPa"]}),c.jsxs("p",{children:[t("新增三次量測的平均值","Three new readings averaged"),"　",V(i.readings.reduce((l,f)=>l+f[0],0)/3)," kPa · ",V(i.readings.reduce((l,f)=>l+f[1],0)/3,2)," L/s"]}),c.jsx("p",{children:i.restored?t("複查讀數在容許範圍內","Readings within tolerance"):t("複查讀數偏離基線","Readings outside tolerance")})]}),o.records[0]?.district&&c.jsxs("details",{className:"logger","data-zone-flows":!0,children:[c.jsxs("summary",{children:[t("J06 分區流量","J06 district meters")," · L/s"]}),o.records[0].district.map((l,f)=>c.jsxs("p",{children:[e.nodes[2*f].code," + ",e.nodes[2*f+1].code,"　",V(l,2)]},f)),c.jsx("p",{className:"muted",children:t("分區測試在每兩個測點共用的穩壓旁路量測總流量。單憑這個讀數無法分辨哪一端漏水。","Each regulated bypass measures the combined flow of two sites. This alone cannot distinguish the leaking side.")})]}),c.jsx("h3",{children:t("量測紀錄","Inspection log")}),c.jsxs("table",{"data-local-readings":!0,children:[c.jsx("thead",{children:c.jsxs("tr",{children:[c.jsx("th",{children:t("測點","Site")}),c.jsx("th",{children:"kPa"}),c.jsx("th",{children:"L/s"}),c.jsx("th",{children:"Δ kPa"})]})}),c.jsx("tbody",{children:o.records.map(l=>c.jsxs("tr",{children:[c.jsx("td",{children:e.nodes[l.probe].code}),l.reading.slice(0,3).map((f,u)=>c.jsx("td",{title:t("量測前預測 ","Prior forecast ")+V(l.mean[u],2),children:V(f,2)},u))]},l.step))})]}),o.recommended&&c.jsxs("p",{children:[t("下個測點","Next meter"),"　",e.nodes[o.recommended.probe].code," · ",V(o.recommended.bits,2)," bit"]}),c.jsx("p",{className:"muted",children:t("AI 只接收帶誤差的分區流量、水壓、管段流量和壓差。用水量、漏點及各點程度都由讀數推斷。所有數據為合成模擬。","The AI infers demand, sites and each leak size from noisy district flows, pressure, pipe flow and pressure change. All readings are synthetic.")})]})}const za=()=>{const s=new Date;return s.getHours()*60+s.getMinutes()},Ks=s=>String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0");function jr(){const[s,e]=E.useState(null),[t,o]=E.useState(za),[a,i]=E.useState(!1);return E.useEffect(()=>{const r=()=>o(za()),h=window.setInterval(r,1e3);return document.addEventListener("visibilitychange",r),()=>{window.clearInterval(h),document.removeEventListener("visibilitychange",r)}},[]),{manual:s,setManual:e,minutes:s??t,showers:a,rain:i}}function Sr({t:s,clock:e,open:t,projected:o}){const a=e.manual===null;return c.jsxs(jt,{"aria-label":s("城市時間","City time"),title:o!==void 0?s("預測時刻 · 修改起始時間","Forecast time · edit start time"):a?s("跟隨本機時間","Device time"):s("手動指定時間","Manual time"),className:"cityClock",onClick:t,children:[a?c.jsx(Gn,{}):e.minutes<360||e.minutes>1100?c.jsx(vo,{}):c.jsx(xo,{}),c.jsx("span",{children:Ks(o??e.minutes)})]})}function zr({t:s,clock:e,weather:t}){const{manual:o,setManual:a,minutes:i}=e,r=o===null,h=[{minute:388,icon:c.jsx(Di,{}),name:s("日出","Dawn")},{minute:716,icon:c.jsx(xo,{}),name:s("日間","Day")},{minute:1075,icon:c.jsx(Ti,{}),name:s("黃昏","Dusk")},{minute:1235,icon:c.jsx(vo,{}),name:s("夜景","Night")}];return c.jsxs("div",{className:"timeControl",children:[c.jsxs("label",{className:"clockRead",children:[c.jsx("input",{"aria-label":s("指定時間","Set a time"),type:"time",step:"60",value:Ks(i),onChange:d=>{const[l,f]=d.target.value.split(":").map(Number);Number.isFinite(l+f)&&a(l*60+f)}}),c.jsx("span",{className:r?"good":"",children:r?s("本機即時","Device time"):s("手動","Manual")})]}),c.jsx("div",{className:"dayChoices",children:h.map(({minute:d,icon:l,name:f})=>c.jsxs("button",{"aria-pressed":o===d,onClick:()=>a(d),children:[l,c.jsx("b",{children:f}),c.jsx("small",{children:Ks(d)})]},d))}),c.jsx(Uo,{label:s("一天中的時間","Time of day"),value:i,onChange:d=>a(Math.round(d)),min:0,max:1439,step:1,startIcon:"none",endIcon:"none",theme:"dark",showValue:!1}),!r&&c.jsxs("button",{className:"uiBtn",onClick:()=>a(null),children:[c.jsx(la,{size:16}),s("跟隨本機時間","Use device time")]}),t&&c.jsxs("button",{className:"rainToggle",type:"button",role:"switch","aria-checked":e.showers,"data-showers":!0,onClick:()=>e.rain(!e.showers),children:[c.jsx(Ct,{size:17}),s("城市陣雨","City showers"),c.jsx("span",{})]}),c.jsx("p",{className:"hint",children:t?s("手動時間會固定光照。城市陣雨與排水設定互相獨立。","City showers and drainage rainfall are independent."):s("光照跟隨城市時間，降雨由排水模型控制。","Lighting follows the city clock. The drainage model sets the rain.")})]})}const us=new URLSearchParams(location.search).get("glass")==="hybrid",Cr=us?"hybrid":"liquid",Ss=s=>window.dispatchEvent(new CustomEvent("bbx-notice",{detail:s})),Nr=us?Go:{warning:Ss,error:Ss,info:Ss};function Pr(){const[s,e]=E.useState("");return E.useEffect(()=>{if(us)return;let t=0;function o(a){e(a.detail),window.clearTimeout(t),t=window.setTimeout(()=>e(""),3600)}return window.addEventListener("bbx-notice",o),()=>{window.removeEventListener("bbx-notice",o),window.clearTimeout(t)}},[]),us?c.jsx(Ho,{gather:!1,side:"top",align:"center",offset:82}):c.jsx("div",{"aria-live":"polite",role:"status",className:"notices",children:s&&c.jsx(Qs,{tint:.91,blur:12,className:"notice",children:s})})}const Ar=["#44bfff","#ffe064","#ff933e","#ff464e","#c390ff"],Co=(s,e=!1)=>e?4:s>=.8?3:s>=.45?2:s>=.06?1:0;function da(s,e,t){if(!s)return 0;const o=s.dx*.5,a=s.dz*.5;return(s.sample(e-o,t-a)+s.sample(e-o,t+a)+s.sample(e+o,t-a)+s.sample(e+o,t+a))/4}function Rr(s){const e=Uint8Array.from(atob(s.scene.depths),a=>a.charCodeAt(0)),t=new DataView(e.buffer),o=s.geometry.cells.length;if(e.length!==2*o*s.scene.frames.length)throw Error("Incomplete surface grid");return a=>t.getUint16(2*a,!0)/1e3}function _r(s,e,t){const{step:o,frames:a}=s.scene,i=o?Math.min(a.length-1,Math.max(0,t/o)):0,r=Math.floor(i),h=Math.ceil(i),d=i-r,l=(S,j)=>S+(j-S)*d,f=a[r],u=a[h],{nx:n,nz:m,dx:v,dz:b,cells:k,closed:x,affected:M,wet:z}=s.geometry,y=new Float32Array(n*m),g=k.length;for(let S=0;S<g;S++)y[k[S]]=l(e(r*g+S),e(h*g+S));const p={nx:n,nz:m,dx:v,dz:b,depth:y,closed:x,affected:M,wet:z,sample:(S,j)=>{const N=Math.floor(S/v+n/2),C=Math.floor(j/b+m/2);return C<0||C>=m||N<0||N>=n?0:y[C*n+N]}};if(r===h)return{frame:f,field:p};const w={...f,second:t,rain:f.rain,items:f.items.map((S,j)=>{const N=u.items[j];return{capacity:l(S.capacity,N.capacity),depth:l(S.depth,N.depth),flow:l(S.flow,N.flow),ratio:l(S.ratio,N.ratio),spill:l(S.spill,N.spill),stored:l(S.stored,N.stored)}})};for(const S of["stored","input","output","outflow","spill","spilled","maxDepth","wetArea","roadWater"])w[S]=l(f[S],u[S]);return{frame:w,field:p}}const Ir={focus:-1,event:{site:-1,clog:0,rain:0},frame:{second:0,rain:0,inflow:0,outflow:0,input:0,output:0,stored:0,spill:0,spilled:0,items:Array.from({length:12},()=>({flow:0,capacity:0,stored:0,spill:0,ratio:0,depth:0}))}};function Dr(s,e){const{frames:t,step:o}=s.scene,a=r=>Math.min(1,r/96);let i=a(t[0].rain);if(o)for(let r=1;r<t.length&&(r-1)*o<e;r++){const h=a(t[r].rain),d=Math.min(o,e-o*(r-1));i=h+(i-h)*Math.exp(-d/(h>i?56:610))}return i}const Ca=s=>({episode:s.episode,revision:s.revision,service:!!s.service}),zs=s=>s&&{episode:s.episode,revision:s.revision,phase:s.phase,count:s.agent.count};function Lr(s,e,t,o){const[a,i]=E.useState(null),[r,h]=E.useState(0),[d,l]=E.useState(-1),[f,u]=E.useState(!1),[n,m]=E.useState(null),[v,b]=E.useState(null),[k,x]=E.useState(!1),[M,z]=E.useState(!1),[y,g]=E.useState(!1),p=E.useRef(!1),w=E.useRef(null),S=E.useCallback((K=!1,ie=0)=>{x(!1),h(ie),l(-1),u(K),z(!1),g(!1)},[]),j=E.useCallback(async(K,ie,se)=>{if(p.current)return null;p.current=!0,m(K),b(null);try{if(K==="ready"||K==="sync"||!w.current){const be=await fetch("/api/flood/ready",{cache:"no-store"});if(!be.ok)throw Error("load");const he=await be.json();if(w.current=Ca(he),(K==="ready"||K==="sync")&&!he.service)return i(null),S(),null}const Q=w.current,ke=K==="sync"||K==="ready",Y=await fetch("/api/flood",ke?{cache:"no-store"}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({op:K,expected:Q.revision,episode:Q.episode,option:ie,settings:se})});if(!Y.ok)throw Error(Y.status===409?"stale":"load");const oe=await Y.json();if(!oe.service||oe.exercise||K!=="drains"&&oe.episode!==Q.episode||!ke&&oe.revision!==Q.revision+1)throw Error("stale");return w.current=Ca(oe),i(oe),K==="preview"?(x(!1),z(!1)):(K!=="inspect"||oe.phase!=="checking")&&S(!!oe.forecast,oe.validation?oe.forecast?.horizon:0),oe}catch(Q){return x(!1),b(Q.message==="stale"?"stale":"load"),null}finally{m(null),p.current=!1}},[S]),N=wo({motion:t,current:zs(a),enabled:s&&e&&!v,busy:!!n,read:async()=>zs(await j("inspect")),onResume:()=>{o(),S()}}),C=E.useCallback(()=>{N.stop(),x(!1)},[N.stop]);E.useEffect(()=>{s&&!w.current&&!p.current&&!v&&j("ready"),(!s||!e)&&x(!1);const K=()=>{document.hidden&&x(!1)};return document.addEventListener("visibilitychange",K),window.addEventListener("pagehide",K),()=>{document.removeEventListener("visibilitychange",K),window.removeEventListener("pagehide",K)}},[s,e,j,v]);const P=N.auto,L=a?.forecast?.horizon??1800;E.useEffect(()=>{if(!s||!e||!k||!a?.forecast)return;const K=performance.now(),ie=r>=L?0:r,se=window.setInterval(()=>{const Q=Math.min(L,ie+Math.round((performance.now()-K)*.09));h(Q),Q>=L&&x(!1)},100);return()=>window.clearInterval(se)},[s,e,k,a,L]);const I=E.useMemo(()=>a&&M&&a.comparison?{...a,scene:a.comparison}:a,[a,M]),_=E.useMemo(()=>I?Rr(I):null,[I]),R=E.useMemo(()=>I&&_?_r(I,_,r):null,[I,_,r]),T=a?.forecast?.options.find(K=>K.id===a.selected),A=P&&N.shot==="network"&&s&&e&&a?.pending?a.pending.site:-1,D=E.useMemo(()=>{if(!a?.forecast)return;const K=a.agent.status==="located"?a.agent.points??[]:[],ie=a.validation?.points?.map(se=>se.site)??[];return[...new Set([...K,...ie])].sort((se,Q)=>se-Q)},[a]),q=E.useMemo(()=>{if(!s||!a||!I||!R)return;const{frame:K,field:ie}=R,se=y&&!M&&T&&T.kind!=="wait"?T.site:void 0,Q=a.validation,ke=a.agent.count===0,Y=a.agent.history.filter(pe=>pe.site>=0).map(pe=>pe.site);let oe=ke?Array(13).fill(0):a.agent.posterior;const be=Q?.points?.map(pe=>pe.site)??[];Q&&(oe=oe.map((pe,Ie)=>+(M||y?be:Q.remaining).includes(Ie))),se!==void 0&&T&&r>T.delay&&(oe=oe.map((pe,Ie)=>Q?+Q.remaining.includes(Ie):(T.sites??[se]).includes(Ie)?+(T.id==="jet"&&a.agent.losses[Ie]>65):pe));const he=ke?Array(12).fill(0):Q?.actualRain??a.agent.rainRates;return{frame:K,focus:A>=0?A:d,surface:f,event:{rain:Math.max(...he),clog:0,site:-1,gauges:he},analysis:{wait:ke,tested:Y,sites:D,risk:oe,active:A,field:ie,film:Dr(I,r),current:r,episode:a.episode,target:se,before:M,forecasting:y,located:a.agent.status==="located",actual:be,remaining:Q?.remaining,pumping:y&&!M&&T?.kind==="pump"&&r>=T.pumpDelay,outcome:!!Q}}},[s,a,R,I,d,f,A,M,T,r,D,y]);function W(K){return N.launch(async()=>zs(await j("drains",void 0,K)))}function B(){N.phase!=="located"||N.locked||!T||v||document.hidden||(o(),C(),j("repair"))}function O(){p.current||(C(),S(),i(null),b(null))}function F(K=-1){o(),g(!0),u(!0),l(K)}function H(){o(),C(),f?(u(!1),l(-1)):F()}function te(K){y||F(),x(!1),h(K)}function J(){y||F(),x(!k)}function ge(){o(),x(!1),z(!M)}return{state:a,busy:n,error:v,auto:P,stop:C,playing:k,check:N,chosen:T,sites:D,inspecting:A,focus:d,select:l,surface:f,layer:q,second:r,horizon:L,frame:R?.frame,field:R?.field,request:j,repair:B,reset:O,before:M,start:W,street:F,ground:H,scrub:te,playback:J,flip:ge,forecasting:y,network:S}}const Na=(s,e,t)=>Math.min(t,Math.max(e,s));function Tr(s,e,t,o){for(const{node:r,open:h}of e)r.style.display&&(r.style.display=""),r.hasAttribute("data-away")===h&&r.toggleAttribute("data-away",!h);const a=[];for(const r of s.querySelectorAll('.brand,.topActions,.incidentWindow,.floatingInspector .island,.rainSpot:not([style*="hidden"]) button')){const h=r.getBoundingClientRect();h.width&&h.height&&a.push({cx:h.x+h.width*.5,cy:h.y+h.height*.5,w:h.width+4,h:h.height+6})}const i=e.filter(r=>r.open).map(r=>{const h=r.node.firstElementChild;return{...r,w:h.offsetWidth,h:h.offsetHeight}}).sort((r,h)=>h.priority-r.priority||r.index-h.index);for(const r of i){let h=function(w,S){const j=Na(Math.round(w),f*.5+6,t-f*.5-6),N=Na(Math.round(S),u*.5+7,o-u*.5-7);let C=(j-d)**2+1.25*(N-l)**2+(N>l?145:0);if(m&&(j>=d||N!==l)&&(C+=960),!(C>=M)&&!a.some(P=>Math.abs(j-P.cx)<(f+P.w)*.5+5&&Math.abs(N-P.cy)<(u+P.h)*.5+5)){for(const P of i)Math.abs(j-P.x)<f*.5+6&&Math.abs(N-P.y)<u*.5+6&&(C+=P===r?900:2700);C<M&&(k=j,x=N,M=C)}};const{x:d,y:l,w:f,h:u,node:n}=r,m=o<=360&&t>o&&n.classList.contains("drainPin"),v=u*.5+10,b=l-v;let k=d,x=b,M=1/0;if(h(d,b),m||k!==d||x!==Math.round(b)||M>v*v*1.4){for(const w of[-1,1]){const S=d+w*(f*.5+10);h(d,l+w*v),h(S,l);for(const j of[-v,v])h(d+w*f*.34,l+j),h(S,l+j)}if(M>1250){const w=Math.ceil(f*.48)+4,S=u+6;for(let j=-4;j<=4;j++)for(let N=-4;N<=4;N++)h(d+j*w,b+N*S);if(!Number.isFinite(M))for(let j=6+f/2;j<t-f/2;j+=16)for(let N=7+u/2;N<o-u/2;N+=12)h(j,N)}}a.push({cx:k,cy:x,w:f,h:u});const z=k-d,y=x-l,g="translate3d("+d+"px,"+l+"px,0)";n.style.transform!==g&&(n.style.transform=g);const p={"--site-x":z+"px","--site-y":y+"px","--stick":Math.hypot(z,y)+"px","--lean":Math.atan2(z,-y)+"rad"};for(const[w,S]of Object.entries(p))n.style.getPropertyValue(w)!==S&&n.style.setProperty(w,S)}}function Pa(s,e=!1){const t=new je({specular:3225149,shininess:26,polygonOffset:e,polygonOffsetFactor:e?-1:0,polygonOffsetUnits:e?-2:0}),o=s.surfaces,a={baseRoad:{value:o.get("asphalt")},bitumen:{value:o.get("fine")},aggregate:{value:o.get("normal")},roughnessMapRoad:{value:o.get("rough")}};return t.customProgramCacheKey=()=>e?"worn-lines":"bitumen",t.onBeforeCompile=i=>{Object.assign(i.uniforms,s.u,a),i.vertexShader=`varying vec3 roadAt;
`+i.vertexShader.replace("#include <project_vertex>",`
     vec4 sitePosition=vec4(transformed,1.);
     #ifdef USE_INSTANCING
       sitePosition=instanceMatrix*sitePosition;
     #endif
     roadAt=(modelMatrix*sitePosition).xyz;
     #include <project_vertex>
   `),i.fragmentShader=`
     ${e?"#define ROAD_PAINT":""}
     varying vec3 roadAt;
     uniform sampler2D baseRoad,bitumen,aggregate,roughnessMapRoad,hydro,streetEcho,skyNoise;
     uniform mat4 streetProjection;
     uniform float uNight,uRain,uWet,uClock,echoOn;
     uniform vec3 uSkyBase,uHaze,uSun,uSunDir;
     vec3 strike(vec2 at,float t){
       vec4 key=texture2D(skyNoise,(floor(at)+.5)/256.);
       vec2 p=fract(at)-.5+(key.xy-.5)*.31;
       float age=fract(t*(1.92+key.x*.9)+key.z);
       float len=length(p);
       float q=(len-age*.302);
       float band=sin(92.*q)*exp(-37.*abs(q));
       float amp=step(key.w,.86*uRain)*(1.-smoothstep(.0,.99,age));
       return vec3(p*band*amp*3.4,amp*band);
     }
   `+i.fragmentShader,i.fragmentShader=i.fragmentShader.replace("#include <color_fragment>",`
     #include <color_fragment>
     vec2 road=roadAt.xz;
     vec2 coord=road*.19;
     vec2 avenue=abs(mod(road+vec2(70.,32.),vec2(70.,64.))-vec2(35.,32.));
     float lane=min(avenue.x,avenue.y);
     float kerb=smoothstep(5.43,7.18,lane);
     float distEye=length(cameraPosition-roadAt);
     float detailed=1.-smoothstep(34.,107.,distEye);
     vec4 cover=texture2D(hydro,road*.037);
     vec4 sampleA=texture2D(hydro,road*.147);
     vec4 coarse=texture2D(baseRoad,coord);
     vec3 gravel=texture2D(bitumen,road*mat2(.428,-.21,.21,.428)).rgb;
     vec2 normalSlope=texture2D(aggregate,coord).rg-.50;
     float roughRoad=texture2D(roughnessMapRoad,coord).r;
     float darken=1.-smoothstep(.015,.086,coarse.g);
     float scar=darken*smoothstep(.21,.73,cover.r);
     float tracks=1.-smoothstep(.085,.50,abs(abs(lane-2.74)-.764+.105*(cover.g-.51)));
     float tone=dot(coarse.rgb,vec3(.31,.57,.12));
     vec3 pigment=mix(gravel*vec3(.84,.99,1.18),vec3(tone)*vec3(.84,.93,1.02),.42+.42*cover.g);
     pigment*=.96+.37*(cover.r-.5)-.21*tracks-.28*scar-.32*kerb;
     vec3 skyLight=normalize(cameraPosition-roadAt);
     float basin=smoothstep(-.38,.71,.62*sin(road.x*.273+road.y*.62)+.38*cos(road.x*.89-road.y*.323));
     float patchiness=.33*cover.g+.35*basin+.28*sampleA.r+.42*(.73-roughRoad);
     float pool=smoothstep(.28,.69,patchiness+.25*kerb+.056*tracks);
     float film=uWet*(.35+.65*pool);
     #ifdef ROAD_PAINT
       float chip=clamp(.26+2.1*darken-.46*cover.r+.21*tracks+.27*(roughRoad-.67),0.,1.);
       float shoulder=smoothstep(.39,.52,max(abs(vRoadUv.x-.5),abs(vRoadUv.y-.5)));
       float gap=smoothstep(.24,.76,chip+shoulder*.39+sampleA.b*.21)*detailed;
       pigment=mix(diffuseColor.rgb*(.53+.83*tone+.20*sampleA.g-.13*tracks),pigment,gap);
       if(roadAt.y>.50)pigment=diffuseColor.rgb*.83;
     #endif
     diffuseColor.rgb=pigment*(1.-film*.49);
   `),i.vertexShader=`varying vec2 vRoadUv;
`+i.vertexShader.replace("roadAt=(modelMatrix",`vRoadUv=uv;
 roadAt=(modelMatrix`),i.fragmentShader=`varying vec2 vRoadUv;
`+i.fragmentShader,i.fragmentShader=i.fragmentShader.replace("#include <normal_fragment_maps>",`
     #include <normal_fragment_maps>
     float angleSmooth=1.-smoothstep(.0,.28,skyLight.y);
     vec2 perturb=normalSlope*(1.07-film*.64)*detailed;
     normal=normalize(normal+mat3(viewMatrix)*vec3(perturb.x,0.,-perturb.y));
   `),i.fragmentShader=i.fragmentShader.replace("#include <opaque_fragment>",`
     vec2 local=vec2(mod(road.x+1.+12.,24.)-12.,avenue.y-6.49);
     vec2 vLocal=vec2(avenue.x-6.52,mod(road.y+5.+12.,24.)-12.);
     float poolX=exp(-.049*dot(local,local)),poolY=exp(-.055*dot(vLocal,vLocal));
     outgoingLight+=uNight*(vec3(.33,.179,.071)*(poolX+poolY+.02*pool))*(.45+tone*3.7);
     if(uWet>.003&&roadAt.y<.51){
       float nearRain=1.-smoothstep(10.,34.,distEye);
       vec3 impact=vec3(0.);
       if(uRain>.01&&nearRain>.01){
         impact=(strike(road*3.38,uClock)+strike(road.yx*2.12+34.,uClock*.82).yxz)*nearRain;
       }
       vec2 micro=normalSlope*(.375+.67*(1.-film));
       micro+=.079*(sampleA.rg-.5)+.043*(cover.rg-.5)+.31*impact.xy;
       vec3 n=normalize(vec3(micro.x*.44,1.,micro.y*.44));
       float facing=clamp(dot(n,skyLight),0.,1.);
       float f=.028+.91*pow(1.-facing,4.4);
       vec3 reflection=mix(uHaze,uSkyBase,.47)*(.38+.18*pool);
       if(echoOn>.5){
          vec4 screen=streetProjection*vec4(roadAt,1.);
          vec2 uv=screen.xy/max(screen.w,.0001);
          vec2 dx=micro*vec2(.034,.105)*(.43+roughRoad*.84);
          dx*=.48+.84*detailed;
          vec2 e=uv+dx;
          vec2 mask=smoothstep(vec2(.0),vec2(.032),min(e,1.-e));
          vec3 echo=texture2D(streetEcho,clamp(e,.001,.999)).rgb;
          vec2 blur=(.001+.0031*(1.-pool))*vec2(1.1,1.62);
          echo=mix(echo,.5*(texture2D(streetEcho,clamp(e+blur,.001,.999)).rgb+texture2D(streetEcho,clamp(e-blur,.001,.999)).rgb),.61-.51*pool);
          reflection=mix(reflection,echo,mask.x*mask.y);
       }
       float mirror=(.23+f*.71)*film*(1.-smoothstep(95.,223.,distEye));
       #ifdef ROAD_PAINT
         mirror=mix(mirror*.53,mirror,pool*.57);
       #endif
       outgoingLight=mix(outgoingLight,reflection*vec3(.86,.928,.99),mirror);
       outgoingLight+=uSun*pow(clamp(dot(reflect(-skyLight,n),uSunDir),.0,1.),86.)*film*.67;
       outgoingLight+=impact.z*(.036+.071*pool)*vec3(.62,.78,.95)*(.79-.46*uNight);
     }
     #include <opaque_fragment>
   `)},t}const Er=`
  vec4 localVertex=vec4(transformed,1.);
  #ifdef USE_INSTANCING
     localVertex=instanceMatrix*localVertex;
  #endif
  pWorld=(modelMatrix*localVertex).xyz;`;function rs(s,e,t){s.customProgramCacheKey=()=>t,s.onBeforeCompile=o=>{o.vertexShader=`varying vec3 pWorld;
`+o.vertexShader.replace("#include <project_vertex>",Er+`
#include <project_vertex>`),o.fragmentShader=`varying vec3 pWorld;
`+o.fragmentShader,e(o)}}function Fr(s,e){s.material("tarmac",Pa(e)),s.material("paint",Pa(e,!0));const t=e.surfaces,o={value:t.get("paving")},a={value:t.get("pavers")},i=new je({shininess:24,specular:3290423});rs(i,n=>{Object.assign(n.uniforms,{paving:o,slope:a},e.u),n.fragmentShader=`uniform sampler2D paving,slope,hydro,streetEcho;uniform mat4 streetProjection;uniform float uNight,uWet,echoOn;uniform vec3 uSkyBase;
`+n.fragmentShader.replace("#include <color_fragment>",`
     #include <color_fragment>
     vec2 tile=pWorld.xz*.412;
     vec3 cement=texture2D(paving,tile).rgb;
     vec4 salt=texture2D(hydro,pWorld.xz*.019);
     float shade=dot(cement,vec3(.3,.5,.2));
     float wetWalk=uWet*smoothstep(.12,.62,salt.r+.12*salt.g);
     vec3 base=mix(cement,shade*vec3(1.1,1.09,1.035),.67);
     diffuseColor.rgb=base*(1.37+.48*salt.r)*(1.-.38*wetWalk);
   `).replace("#include <normal_fragment_maps>",`
     #include <normal_fragment_maps>
     vec2 relief=(texture2D(slope,tile).rg-.5)*(.49-.15*wetWalk);
     normal=normalize(normal+mat3(viewMatrix)*vec3(relief.x,0.,-relief.y));
   `).replace("#include <opaque_fragment>",`
     vec3 toEye=normalize(cameraPosition-pWorld);
     float grazing=pow(max(0.,1.-abs(toEye.y)),4.);
     if(wetWalk>.02){
       vec3 glint=uSkyBase*.45;
       if(echoOn>.5){
         vec4 skyAt=streetProjection*vec4(pWorld.x,.146,pWorld.z,1.);
         vec2 uv=skyAt.xy/skyAt.w+vec2(relief.x*.105,relief.y*.41)+vec2(.003,.021)*(salt.gb-.5);
         vec3 mirror=texture2D(streetEcho,clamp(uv,.002,.998)).rgb;
         glint=mix(glint,mirror,.81);
       }
       outgoingLight=mix(outgoingLight,glint,wetWalk*(.08+.31*grazing)*smoothstep(.085,.26,shade));
     }
     #include <opaque_fragment>`)},"harbour-block-paving"),s.material("walk",i);const r=new _e,h={value:t.get("grass")};rs(r,n=>{Object.assign(n.uniforms,{grass:h},e.u),n.fragmentShader=`uniform sampler2D grass,hydro;uniform float uWet;
`+n.fragmentShader.replace("#include <color_fragment>",`
     #include <color_fragment>
     vec3 mottle=texture2D(hydro,pWorld.xz*.024).rgb;
     vec3 turf=texture2D(grass,pWorld.xz*.207).rgb;
     float blade=smoothstep(.0,.145,turf.g-turf.r);
     float mottled=(.26+2.*turf.g)*(.59+.62*mottle.r+.24*mottle.g);
     diffuseColor.rgb=mix(diffuseColor.rgb*vec3(.77,.76,.56),vec3(.083,.204,.052),blade*.53)*mottled*(1.-.25*uWet);
   `)},"botanic-grass"),s.material("turf",r);const d={value:t.get("cement")},l={value:t.get("aggregate")},f=new je({shininess:24,specular:2303784});rs(f,n=>{Object.assign(n.uniforms,{concrete:d,mineral:l},e.u),n.fragmentShader=`uniform sampler2D concrete,mineral,hydro;uniform float uWet,uNight;
`+n.fragmentShader.replace("#include <normal_fragment_maps>",`
     #include <normal_fragment_maps>
     vec3 nw=inverseTransformDirection(normal,viewMatrix);
     vec2 proj=abs(nw.y)>.65?pWorld.xz:vec2(abs(nw.x)>.65?pWorld.z:pWorld.x,pWorld.y);
     vec2 uvStone=proj*vec2(.146,.18);
     vec2 relief=(texture2D(mineral,uvStone).rg-.5);
     float nearView=1.-smoothstep(43.,116.,distance(pWorld,cameraPosition));
     normal=normalize(normal+mat3(viewMatrix)*(abs(nw.y)>.65?vec3(relief.x,0.,relief.y):vec3(relief.x,relief.y,relief.x))*.38*nearView);
   `).replace("#include <opaque_fragment>",`
     vec3 grains=texture2D(concrete,uvStone).rgb;
     float patina=texture2D(hydro,proj*vec2(.117,.029)).g;
     float streak=smoothstep(.44,.73,patina);
     float foot=1.-smoothstep(.0,2.24,pWorld.y);
     outgoingLight*=.71+1.22*grains.g+.135*patina-.086*streak-.058*foot;
     outgoingLight*=1.-uWet*(.14+.08*streak+.09*foot);
     outgoingLight+=uNight*vec3(.032,.017,.007)*foot*diffuseColor.rgb;
     #include <opaque_fragment>`)},"granite-and-cast-stone"),s.material("std",f);const u=new _e({emissive:16759658});u.onBeforeCompile=n=>{n.uniforms.uNight=e.u.uNight,n.fragmentShader=`uniform float uNight;
`+n.fragmentShader.replace("#include <opaque_fragment>",`
     outgoingLight=diffuseColor.rgb*(1.05+3.8*uNight);
     #include <opaque_fragment>`)},s.material("lamps",u)}function qr(){const s=new Yo(320,{generateMipmaps:!0,minFilter:gs}),e=new Zo(.55,4900,s);e.position.set(0,22,28);const t={value:null};let o=!1;return{sky:t,invalidate(){o=!1},update(a,i){o||(t.value=null,e.update(a,i),t.value=s.texture,o=!0)},dispose(){s.dispose()}}}function Wr(s,e,t,o,a,i){const r={value:e.surfaces.get(i?"office":"housing")},h={value:e.surfaces.get("rooms")};rs(s,d=>{d.uniforms.uDistrict=t.sky,d.uniforms.rooms=h,d.uniforms.facadeSkin=r,d.uniforms.uRain=e.u.uRain,d.vertexShader=`varying vec2 floorOffset;
`+d.vertexShader.replace("#include <begin_vertex>",`
      #include <begin_vertex>
      floorOffset=floor(instanceMatrix[3].xz*3.72);
    `),d.uniforms.uNight=e.u.uNight,d.uniforms.grit=e.u.skyNoise,d.uniforms.panes={value:new G(o,a,i?1:0)},d.fragmentShader=`varying vec2 floorOffset;uniform sampler2D rooms,facadeSkin;uniform float uRain;uniform samplerCube uDistrict;uniform vec3 panes;uniform float uNight;uniform sampler2D grit;
`+d.fragmentShader,d.fragmentShader=d.fragmentShader.replace("#include <opaque_fragment>",`
      vec2 uv=vMapUv*panes.xy;
      vec2 id=floor(uv);
      vec2 pane=fract(uv);
      vec4 random=texture2D(grit,(id+floorOffset+vec2(18.5,92.5))/256.);
      float height=pWorld.y;
      vec3 viewDir=normalize(pWorld-cameraPosition);
      vec3 norm=inverseTransformDirection(normal,viewMatrix);
      vec3 reflected=reflect(viewDir,norm);
      float fresnel=pow(1.-abs(dot(-viewDir,norm)),3.);
      reflected.xz+=(random.rg-.5)*.009+sin(pane.xy*6.283)*.0022;
      vec3 reflections=textureCube(uDistrict,reflected).rgb;
      vec2 corner=mix(vec2(.124,.225),vec2(.018,.035),panes.z);
      vec2 inner=abs(pane-mix(vec2(.509,.535),vec2(.5),panes.z));
      vec2 dist=vec2(.5)-corner-inner;
      float glass=smoothstep(-.014,.012,min(dist.x,dist.y));
      float frame=(1.-smoothstep(.013,.03,abs(pane.x-.50)))*(1.-panes.z);
      // Trace a ray from this pane to the back or side of the room.
      // The atlas is sampled in the room projection. Blinds and mullions
      // remain on the front plane and reflections follow the camera.
      float nearFace=abs(dot(viewDir,norm));
      vec2 glassCentre=mix(vec2(.509,.535),vec2(.5),panes.z);
      vec2 roomPos=clamp((pane-glassCentre)/(.5-corner),-.999,.999);
      vec2 drift=vec2(viewDir.x*norm.z-viewDir.z*norm.x,viewDir.y);
      drift*=vec2(.86,1.13);
      vec2 hit=(sign(drift)-roomPos)/(drift+vec2(.00001));
      float rayLength=min(min(abs(hit.x),abs(hit.y)),1.32/max(.002,nearFace));
      float depth=clamp(nearFace*rayLength/1.32,.0,1.);
      vec2 uvRoom=(roomPos+drift*rayLength)*(.476-.153*depth)+.5;
      float idx=floor(random.b*15.96);
      vec2 cell=vec2(mod(idx,4.),floor(idx*.25));
      vec2 tile=(cell+clamp(uvRoom,vec2(.032),vec2(.968)))*.25;
      vec3 room=textureGrad(rooms,tile,dFdx(uv)*.17,dFdy(uv)*.17).rgb;
      float windowBorder=min(dist.x,dist.y);
      float reveal=smoothstep(.0,.09,windowBorder)*.43+.57;
      float lit=step(.59-.155*panes.z,random.x);
      vec3 roomTone=mix(vec3(1.,.67,.42),vec3(.72,.887,1.07),smoothstep(.31,.67,random.g));
      float energy=(.49+.77*random.a)*lit;
      vec3 interior=room*(.24+.14*random.g)*(1.-.84*uNight);
      interior+=mix(vec3(.004,.017,.029),vec3(.023,.056,.076),random.y)*(.72-.61*uNight);
      interior+=roomTone*(room*1.48+vec3(.063,.047,.035))*energy*(.21+uNight*1.84);
      float shade=mix(1.,.42,step(random.r*.8+.17,pane.y)*step(.52,random.b));
      float slats=.5+.5*cos(113.*pane.y);
      float thin=1.-smoothstep(.018,.067,fwidth(uv.y));
      interior=interior*shade+vec3(.077,.085,.096)*(1.-shade)*(.54+slats*thin*.66);
      float dust=texture2D(grit,pWorld.xy*.043+pWorld.zy*.006).g;
      vec3 colorGlass=mix(interior*reveal,reflections*vec3(.68,.89,1.025),
         clamp((.41+fresnel*.56+panes.z*.12+.082*uRain)*(1.-.46*uNight),.1,.94));
      float glare=exp(-87.*abs(windowBorder-.012))*thin;
      colorGlass+=.039*glare*mix(vec3(.59,.75,.92),roomTone,uNight*lit);
      // Keep the air conditioners, concrete streaks, window gaskets and
      // desk lamps fixed to the building while the view into the room moves.
      vec2 gridSize=mix(vec2(6.,9.),vec2(8.),panes.z);
      vec2 plateUV=(uv+mod(floorOffset,gridSize))/gridSize;
      vec3 plate=texture2D(facadeSkin,plateUV).rgb;
      float value=dot(plate,vec3(.26,.62,.12));
      float daylight=1.-.92*uNight;
      vec3 diffuseWall=outgoingLight*.87;
      vec3 paint=plate*(.47+.83*diffuseWall)*mix(vec3(1.),vec3(.75,.9,1.05),.32+random.g*.16);
      vec3 exterior=mix(diffuseWall,paint*daylight,mix(.73,.31,panes.z));
      colorGlass*=mix(.62+1.33*value,.63+2.21*value,panes.z)*(1.-uNight*.04)+.15*uNight;
      vec3 face=mix(exterior,colorGlass,glass*(1.-frame)*.96);
      float wallWeight=mix(.41,.27,panes.z)*(.9-.68*uNight)*(1.-.68*fresnel);
      outgoingLight=mix(face,plate*vec3(.93,1.,1.04)*(.74+.63*diffuseWall)*daylight,wallWeight);
      outgoingLight=mix(outgoingLight,diffuseWall,step(.72,abs(norm.y)));
      outgoingLight*=.943+dust*.11;
      outgoingLight*=.74+.26*smoothstep(2.,31.,height);
      #include <opaque_fragment>
    `)},"window-glass")}const Br={palm:()=>{const s=new de(1,1,10,4),e=s.getAttribute("position");for(let t=0;t<e.count;t++){const o=e.getX(t)+.44,a=e.getY(t);e.setXYZ(t,o,1.34*o*(.81-o)-.53*a*a+.14*a*o,a)}return s.computeVertexNormals(),s},sprig:()=>{const s=new de(1,1,2,2),e=s.getAttribute("position");for(let t=0;t<e.count;t++){const o=e.getX(t),a=e.getY(t)+.5;e.setZ(t,a*a*.21-o*o*.31+a*o*.19)}return s.computeVertexNormals(),s},bole:()=>new Se(.74,1.14,1,8,1,!0),leaf:()=>new de(1,1),cube:()=>new zt,cylinder:()=>new Se(1,1,1,10),tank:()=>new Se(1,1,1,36),ball:()=>new it(1,12,8),rock:()=>new Qo(1,0),hedge:()=>new Jo(1,1),tip:()=>new ba(1,1,10),glass:()=>new zt,tri:()=>new ba(1,1,4),quarter:()=>new dt(1,.09,6,32,Math.PI)},Jt=s=>new G(...s),No=new G(0,1,0);function Ne(s=13){return()=>(s=Math.imul(1664525,s)+1013904223>>>0,s/4294967296)}const le=(s,e)=>e[Math.floor(s()*e.length)];function Fe(s,e,t){const o=document.createElement("canvas");o.width=s,o.height=e;const a=o.getContext("2d");t(a);const i=new en(o);return i.colorSpace=Ya,i.anisotropy=4,i}class qe{constructor(e,t=!0){this.plane=e,this.shadow=t}piles=new Map;materials=new Map;root=new Pe;put(e,t,o,a){const i=e+":"+a;let r=this.piles.get(i);r||(r=[],this.piles.set(i,r)),r.push({m:o,c:new ne(t)})}shape(e,t,o,a,i,r,h,d,l=0,f="std",u=0,n=0){const m=new ee().makeRotationFromEuler(new ea(u,l,n,"YXZ"));m.scale(new G(i,r,h)).setPosition(t,o,a),this.put(e,d,m,f)}box(e,t,o,a,i,r,h,d=0,l="std"){this.shape("cube",e,t,o,a,i,r,h,d,l)}cyl(e,t,o,a,i,r,h=!1,d="std"){this.shape(h?"tank":"cylinder",e,t,o,a,i,a,r,0,d)}beam(e,t,o,a,i="std",r=!1){const h=Jt(t).sub(Jt(e)),d=h.length();if(d<1e-6)return;const l=new ee().compose(Jt(e).add(Jt(t)).multiplyScalar(.5),new St().setFromUnitVectors(No,h.normalize()),new G(o,d,o));this.put(r?"cube":i==="bark"?"bole":"cylinder",a,l,i)}material(e,t){return this.plane&&(t.clippingPlanes=[this.plane],t.clipShadows=!0),this.materials.set(e,t),t}sign(e,t,o,a,i,r,h,d,l=0){const f=Fe(512,128,m=>{m.fillStyle=h,m.fillRect(0,0,512,128),m.fillStyle=d,m.font="700 76px Arial",m.textAlign="center",m.textBaseline="middle",m.fillText(r,256,65,465)}),u=new xe({map:f,side:Ce});this.plane&&(u.clippingPlanes=[this.plane]);const n=new ae(new de(a,i),u);n.position.set(e,t,o),n.rotation.y=l,this.root.add(n)}finish(){this.materials.has("std")||this.material("std",new _e),this.materials.has("flat")||this.material("flat",new xe),this.materials.has("glazed")||this.material("glazed",new je({specular:11592959,shininess:35}));for(const[e,t]of this.piles){const[o,a]=e.split(":"),i=Br[o](),r=new fe(i,this.materials.get(a),t.length);for(let h=0;h<t.length;h++)r.setMatrixAt(h,t[h].m),r.setColorAt(h,t[h].c);r.name=e,r.receiveShadow=a!=="flat",r.castShadow=this.shadow&&a!=="flat"&&a!=="paint"&&a!=="tarmac"&&a!=="rootshadow"&&a!=="lamps",r.computeBoundingSphere(),this.root.add(r)}return this.piles.clear(),this.root}}function Et(s,e,t,o,a,i,r,h){const d=Ne(i),l=Fe(512,1024,u=>{const n=512/t,m=1024/o;u.fillStyle=a==="office"?"#3d647c":a==="hotel"?"#e6e1d6":"#d0dbde",u.fillRect(0,0,512,1024);for(let b=0;b<o;b++)for(let k=0;k<t;k++){const x=k*n,M=b*m,z=u.createLinearGradient(0,M,0,M+m),y=a==="office"?["#82abbc","#6296a8","#aed1d7","#88a8b8"]:["#588397","#426785","#87afb7","#708799"],g=d()<.068;z.addColorStop(0,g?"#f9eacf":le(d,y)),z.addColorStop(1,g?"#edb989":le(d,["#1e4759","#2b546a","#2b435a","#46748c"])),a==="office"?(u.fillStyle=z,u.fillRect(x+1,M+2,n-2,m-4),u.fillStyle="rgba(236,253,252,.72)",u.fillRect(x,M,2.5,m),u.fillRect(x,M,n,2),(b+1)%5===0&&(u.fillStyle="#a0b7bc",u.fillRect(x,M+m*.8,n,m*.18))):(u.fillStyle="#3d5765",u.fillRect(x+n*.115,M+m*.12,n*.79,m*.64),u.fillStyle=z,u.fillRect(x+n*.14,M+m*.18,n*.75,m*.58),u.fillStyle="#b3c5c7",u.fillRect(x+n*.48,M+m*.15,n*.035,m*.6),u.fillStyle="#f6f4e8",u.fillRect(x+n*.09,M+m*.75,n*.84,m*.05),a==="hotel"&&(u.fillStyle="rgba(47,57,67,.52)",u.fillRect(x,M+m*.79,n,m*.15),u.fillStyle="#f8f6eb",u.fillRect(x,M+m*.68,n,m*.105)))}const v=u.createLinearGradient(0,0,0,1024);v.addColorStop(0,"rgba(255,255,255,.09)"),v.addColorStop(.75,"rgba(18,39,46,.04)"),v.addColorStop(1,"rgba(12,32,42,.32)"),u.fillStyle=v,u.fillRect(0,0,512,1024)}),f=new je({map:l,shininess:a==="office"?45:12,specular:a==="office"?7901336:2236962});Wr(f,r,h,t,o,a==="office"),s.material(e,f)}function Po(s){const e=new Set,t=new Set;s.traverse(o=>{const a=o;if(a.geometry&&a.geometry.dispose(),o.isInstancedMesh&&o.dispose(),a.material){for(const i of Array.isArray(a.material)?a.material:[a.material])if(!e.has(i)){e.add(i);for(const r of Object.values(i))r instanceof $a&&t.add(r)}}}),e.forEach(o=>o.dispose()),t.forEach(o=>o.dispose())}function Or(s,e){const t=s.box.bind(s),o=s.cyl.bind(s),a=s.beam.bind(s),i=s.shape.bind(s),r="#adb3ac",h="#59646a",d="#a07952",l="#e9ebdc",f="#263744",u="#cf6c3b",n=Ne(6425),m=e.surfaces.get("ridge"),v=new _e({map:m});v.onBeforeCompile=p=>{p.vertexShader=`varying float tide;
`+p.vertexShader.replace("#include <begin_vertex>",`
      #include <begin_vertex>
      tide=(instanceMatrix*vec4(position,1.)).y;
      vMapUv=uv*.63+fract(instanceMatrix[3].xz*.67);
    `),p.fragmentShader=`varying float tide;
`+p.fragmentShader.replace("#include <opaque_fragment>",`
      outgoingLight*=.61+.82*smoothstep(-2.02,-.55,tide);
      outgoingLight+=vec3(.018,.038,.041)*(1.-smoothstep(-2.07,-1.41,tide));
      #include <opaque_fragment>`)},s.material("riprap",v);const b=["#d0d4d8","#c4bdaf","#fff4d8","#b0bfc6","#b7c3b5"];for(const p of[-1,1]){for(let w=-108;w<=108;w+=1.42){const S=Math.sin(w*.095+.32*p)+.72*Math.cos(w*.214)+.34*Math.sin(.083*w+3),j=1+Math.round(1.17+.58*S);for(let N=0;N<j;N++){const C=.96+n()*.76,P=(154+.37*n()+1.39*N)*p,L=w+n()*1.2;i("rock",P,-1.1-.48*N,L,C*1.26,C*.71,C*1.1,le(n,b),n()*3,"riprap",n()*.46,n()*.55)}}if(p===1)for(let w=-151;w<151;w+=1.8)for(let S=0;S<(w<-85||w>94?3:1);S++){const j=1+n()*.87;i("rock",w+n(),-1.39-S*.4,-111-S*1.73-n(),j*1.27,j*.86,j,le(n,b),n()*3,"riprap",n(),n())}for(let w=-105;w<105;w+=3.5){const S=p*153.21;o(S,1.048,w,.053,.98,h);for(const j of[.834,1.14,1.48])t(S,j,w+1.75,.063,.058,3.51,j>1.3?l:h);(w+105)%14===0&&(o(S,1.54,w,.096,.127,"#ffdb8d",!1,"lamps"),o(S,1.62,w,.107,.043,h))}}for(let p=0;p<89;p++){const w=-151.1+p*3.4;if(!([12,58,-75,-111,-132].some(S=>Math.abs(S-w)<6.7)||w>72&&w<114)){o(w,1.08,110.51,.061,1.02,h);for(const S of[.95,1.226,1.555])t(w+1.7,S,110.51,3.43,.056,.058,S>1.5?l:h);p%4===0&&(t(w,1.56,110.51,.207,.15,.206,"#ffbe6a",0,"lamps"),o(w,-.57,111.45,.376,2.18,f),o(w,.57,111.45,.448,.22,u),o(w,.725,111.45,.363,.129,"#ffcc81",!1,"lamps"))}}const k=(p,w,S,j)=>{t(p,-.158,w,S,.95,j,r),t(p,.315,w,S-.19,.12,j-.18,"#bbb3a4",0,"walk");for(let N=-S/2+1;N<S/2;N+=3.9)o(p+N,-1.15,w+j*.5-.72,.354,2.78,h),t(p+N,-.479,w+j*.5,.354,1.61,.42,f),t(p+N,.386,w+j*.5,.359,.09,.44,l);for(const N of[-1,1]){for(let C=0;C<j;C+=2.8)o(p+N*(S*.5-.36),.886,w+j*.5-.36-C,.075,1.06,h);t(p+N*(S*.5-.36),1.425,w,.092,.09,j,l),t(p+N*(S*.5-.36),.89,w,.056,.05,j,h)}t(p,1.44,w+j*.5-.38,S-.68,.07,.07,l),t(p,.907,w+j*.5-.38,S-.68,.064,.064,h);for(let N=-S/2+.5;N<S/2;N+=2.6)o(p+N,.896,w+j*.5-.38,.049,1.08,h)};k(91,116,37,11.6),k(-141,116,9.1,11.9);const x=new de(1,1,16,12).rotateX(-Math.PI/2),M=x.getAttribute("position");for(let p=0;p<M.count;p++){const w=M.getX(p),S=M.getZ(p);M.setXYZ(p,w*(1-.22*(1-4*S*S)),4*w*S*.83+(w*w+S*S-.5)*.85,S*(1-.21*(1-4*w*w)))}x.computeVertexNormals();const z=new je({color:"#f2eee0",side:Ce,emissive:1248775,shininess:22}),y=new fe(x,z,4);y.receiveShadow=y.castShadow=!0;const g=new ee;for(let p=0;p<4;p++){const w=p<3?79.65+p*11.2:-141,S=116.35,j=p<3?10.4:7.12,N=8.27,C=p%2?1:-1,P=4.916;g.makeRotationY(C<0?Math.PI*.5:0).scale(new G(C<0?N:j,1.565,C<0?j:N)).setPosition(w,P,S),y.setMatrixAt(p,g);for(const L of[-1,1])for(const I of[-1,1]){const _=[w+L*j*.5,P+1.299*L*I*C,S+I*N*.5],R=[_[0]+L*.21,_[1]+.24,_[2]];a([_[0]-.008*L,.38,_[2]],R,.083,h),a(R,_,.025,f),o(R[0],R[1],R[2],.105,.132,"#ffce8b",!1,"lamps"),t(w+2.17*L,.834,S+2.83*I,2.57,.153,.632,d);for(const T of[-.938,.938])t(w+2.17*L+T,.596,S+2.83*I,.134,.443,.47,h)}t(w,3.74,S,3.2,.087,.137,"#ffe2ac",0,"lamps");for(const L of[-1,1])o(w+L*1.46,4.07,S,.024,.671,h)}y.name="Tensioned canvas · south landing",s.root.add(y),t(135,.005,115,19,.682,8.56,"#827d72");for(let p=126.6;p<144.6;p+=3.02){o(p,-1,118.82,.44,2.51,"#50545a"),t(p,-.24,119.25,.65,1.83,.45,f),o(p,.588,118.3,.206,.493,u),o(p,.88,118.3,.263,.162,"#f6ad41");for(let w=0;w<2;w++)t(p+.79*w,.152,119.32,.78,.278,.13,w?"#f3b33f":"#18232e")}for(let p=0;p<2;p++){const w=128.54+p*12.98;t(w,.458,114.39,2.47,.119,6.36,h),t(w,1.74,114.4,2.44,2.55,6.12,p?"#277476":"#993c29");for(let S=-4;S<=4;S++)t(w+S*.246,1.74,117.48,.114,2.48,.09,"#697574");for(const S of[-1,1])for(let j=-9;j<=9;j++)t(w+S*1.242,1.74,114.398+j*.31,.089,2.46,.103,p?"#235357":"#63362e")}}const me=[-105,-35,35,105],ye=[-64,0,64],ps=9.36,ms=1.8,Ao=4.72;function Ro(s,e){const t=[-129,-70,0,70,129][s],o=[-87,-32,32,87][e],a=[34,56,56,56,34][s]-(e===0||e===3?2*ms:0),i=[32,50,50,32][e]-(s===0||s===4?2*ms:0);return{x:t,z:o,w:a,d:i}}Array.from({length:20},(s,e)=>Ro(Math.floor(e/4),e%4));function Vr(s,e){const t=s.box.bind(s),o=s.cyl.bind(s),a=s.beam.bind(s),i=s.shape.bind(s),r=Ne(8854),h="#233a49",d="#f4e6cc",l="#a95c36",f="#b6b6a8",u=(m,v,b,k)=>{const x=new xe({map:Fe(v,b,k)});x.customProgramCacheKey=()=>"enamel street signs",x.onBeforeCompile=M=>{M.uniforms.night=e.u.uNight,M.fragmentShader=`uniform float night;
`+M.fragmentShader.replace("#include <opaque_fragment>",`outgoingLight*=.93+night*.74;
#include <opaque_fragment>`)},s.material(m,x)};u("marketStrip",384,1024,m=>{m.fillStyle="#103b43",m.fillRect(0,0,384,1024),m.strokeStyle="#ebc177",m.lineWidth=8,m.strokeRect(20,20,344,984),m.fillStyle="#70e0cd",m.textAlign="center",m.font="bold 67px Arial",m.fillText("03",192,129),m.font='bold 169px "Microsoft JhengHei",sans-serif',m.fillStyle=d,Array.from("海隅街市").forEach((v,b)=>m.fillText(v,192,329+b*182)),m.fillStyle="#ebc177",m.font="bold 50px Arial",m.fillText("MARKET",192,967)});for(let m=0;m<3;m++){const v=36.47+m*5.5,b=["#226766","#b54c33","#35623d"][m];t(-48.96,2.6,v,5.3,4.18,.148,"#ffffff",Math.PI/2,"shop"+[2,0,6][m]),t(-48.89,2.47,v-2.692,.237,4.35,.149,h);for(let k=0;k<7;k++)t(-48.849,4.79+k*.128,v,.14,.069,5.38,k%2?f:h);for(let k=0;k<18;k++){const x=v-2.55+.3*k,M=k%2?d:b;i("cube",-47.888,3.59,x,2.08,.075,.301,M,0,"std",0,-.209),t(-46.88,3.277,x,.054,.217,.298,M)}for(const k of[-1,1])a([-48.96,3.03,v+k*2.57],[-46.86,3.382,v+k*2.57],.036,h),t(-47.96,3.46,v+k*1.41,.061,.048,1.87,"#ffd898",0,"lamps");for(let k=0;k<4;k++){const x=v-1.84+k*1.23,M=le(r,["#ffb822","#c04532","#77a448","#e7ad57","#a93723"]);t(-47.94,.84,x,1.15,.912,1.17,"#644636");for(let z=0;z<6;z++)t(-47.335,.519+z*.136,x,.061,.114,1.19,z%2?"#b58055":"#bf8350");for(const z of[-1,1])t(-47.94,1.404,x+z*.556,1.16,.237,.059,l),t(-47.94+z*.56,1.404,x,.06,.23,1.09,l);for(let z=-2;z<=2;z++)for(let y=-2;y<=2;y++)i("hedge",-47.94+.2*z,1.446+r()*.114,x+.2*y,.111,.119,.112,M,r());t(-47.29,1.357,x,.05,.162,.268,d)}}t(-48.13,4.81,48.94,1.82,.091,.106,h),t(-48.13,6.8,48.94,1.82,.091,.106,h),t(-47.25,5.66,48.94,1.04,2.91,.28,"#ffffff",0,"marketStrip"),u("busStop",768,1024,m=>{m.fillStyle="#edede3",m.fillRect(0,0,768,1024),m.fillStyle="#0a5d63",m.fillRect(0,0,768,181),m.fillStyle=d,m.font="800 105px Arial",m.fillText("18X",52,124),m.font='bold 68px "Microsoft JhengHei",sans-serif',m.fillText("海濱公園",307,90),m.font="bold 34px Arial",m.fillText("WATERFRONT PARK",313,141),m.fillStyle="#10787a",m.fillRect(113,268,14,590),["北門  North Gate","街市  Market","海濱公園  Waterfront Park","海堤  Sea Wall","海隅碼頭  Victoria Pier"].forEach((b,k)=>{m.beginPath(),m.arc(120,268+k*146,26,0,Math.PI*2),m.fillStyle=k===2?"#e75538":"#145169",m.fill(),m.fillStyle="#153848",m.font='bold 35px "Microsoft JhengHei",sans-serif',m.fillText(b,184,282+k*146,530),m.fillStyle="#a7b8b4",m.fillRect(182,309+k*146,495,3)}),m.fillStyle="#095765",m.fillRect(0,949,768,90),m.fillStyle="white",m.font="bold 26px Arial",m.fillText("VICTORIA REACH     /     WATERFRONT      •      PIER 03",35,995)}),((m,v,b)=>{const k=x=>m+b*x;for(const x of[-1,1])o(k(1.44),1.741,v+x*3,.078,2.79,h),o(k(-.86),1.741,v+x*3,.058,2.79,h),t(k(1.4),1.6,v+x*2.94,.094,2.31,.086,l),t(k(1.32),.655,v+x*1.26,.548,.58,.242,h);t(m,3.143,v,3.37,.17,6.83,"#d7e1dc"),t(k(-1.656),3.06,v,.154,.362,6.84,"#1c7168"),t(k(-1.75),2.889,v,.08,.06,6.72,"#ffd3a3",0,"lamps"),t(k(1.466),1.482,v,.096,2.195,5.945,"#375665",0,"glazed"),t(k(1.392),1.8,v+.45,2.88,1.14,.04,"#ffffff",-b*Math.PI/2,"shop11"),t(k(-.778),1.852,v+b*2.43,.93,1.237,.089,"#ffffff",-b*Math.PI/2,"busStop"),o(k(-.778),1.268,v+b*2.43,.04,1.73,h);for(let x=0;x<4;x++)t(k(.71+.153*x),.97,v,.142,.067,3.95,"#ba7f4a");s.sign(k(-1.756),3.06,v,5.35,.35,"18X     WATERFRONT PARK   /   PIER 03","#155857",d,-b*Math.PI/2)})(-24.44,36,1);for(const m of me)for(const v of ye){o(m,.161,v,.676,.006,"#52616a",!0),o(m,.165,v,.606,.007,"#2c3942",!0);for(let b=-4;b<=4;b++)t(m,.169,v+b*.12,1.19*Math.sqrt(1-(b*.192)**2),.007,.042,"#6b767b");for(const b of[-1,1])t(m+b*.328,.172,v,.038,.007,1.026,"#849195");for(const b of[-1,1]){const k=m+6.28*b,x=v+12.95*b;t(k,.15,x,.54,.011,.94,"#203442");for(let M=-4;M<=4;M++)t(k,.159,x+M*.102,.55,.01,.038,"#72808a")}}}const Xs=[["海隅冰室","HARBOUR CAFÉ","#883d34"],["南岸書局","SOUTH BOOKS","#35486a"],["上環茶行","BAY TEA","#2c625b"],["東港大藥房","PHARMACY","#267965"],["金帆麵家","GOLDEN SAIL","#92563d"],["海域辦事處","VICTORIA WATERS","#0a5473"],["新記果欄","GREEN MARKET","#536f3e"],["萬里照相館","THE PHOTO LAB","#355271"],["藍灣銀行","BLUE BAY BANK","#165884"],["風巷花店","THE FLORIST","#754461"],["山下工房","WORKSHOP","#774934"],["海港客運","FERRY LINES","#0c697d"]],Ur=["#df985b","#e3dbb4","#c7906a","#83b3b8","#617b76","#ac7a61"];function Hr(s,e,t){const o=Ne(764+s),[a,i,r]=Xs[s],h=Fe(768,384,l=>{const f=l.createLinearGradient(0,60,0,384);f.addColorStop(0,"#16262c"),f.addColorStop(.46,"#846c50"),f.addColorStop(1,"#413933"),l.fillStyle=f,l.fillRect(0,0,768,384);for(let u=0;u<4;u++){const n=u*190;l.fillStyle="#674c3d",l.fillRect(n+6,194,173,176);for(let m=209;m<373;m+=36){l.fillStyle="#2d2128",l.fillRect(n+5,m,173,25);for(let v=0;v<10;v++){const b=o()*16+6;l.fillStyle=le(o,Ur),l.fillRect(n+11+v*16,m+23-b,13,b)}l.fillStyle="#bf9963",l.fillRect(n+7,m+24,170,2)}l.fillStyle="#efdeb0",l.fillRect(n+37,118,104,6),l.fillStyle="#b49663",l.fillRect(n+37,124,104,4),l.fillStyle="#704535",l.fillRect(n+29,141,92,44),l.fillStyle="#ebdcaa",l.font='700 16px "Microsoft JhengHei",sans-serif',l.fillText(i,n+33,161,85),l.fillRect(n+37,171,60,3)}l.fillStyle="rgba(22,59,75,.42)",l.fillRect(0,105,768,284);for(let u=0;u<800;u+=96)l.beginPath(),l.moveTo(u,111),l.lineTo(u+33,111),l.lineTo(u-41,355),l.lineTo(u-68,355),l.closePath(),l.fillStyle="rgba(158,203,233,.13)",l.fill(),l.fillStyle="#172b38",l.fillRect(u,104,7,278),l.fillRect(u,202,96,6);l.fillStyle=r,l.fillRect(0,0,768,104),l.fillStyle="#ffe9c0",l.textAlign="center",l.textBaseline="middle",l.font='800 57px "Microsoft JhengHei",sans-serif',l.fillText(a,384,40,560),l.font="700 24px Arial",l.fillText(i,384,83,482),l.fillRect(16,46,112,3),l.fillRect(640,46,112,3),l.fillStyle="#474344",l.fillRect(0,369,768,15),l.fillStyle="#090e13",l.fillRect(0,0,12,384),l.fillRect(756,0,12,384)}),d=new _e({map:h});return d.onBeforeCompile=l=>{Object.assign(l.uniforms,{shops:{value:e.surfaces.get("shop")},streetImage:t.sky,row:{value:[3,1,3,2,3,2,0,2,2,0,1,2][s]}},e.u),l.fragmentShader=`uniform float uNight,uRain,row;uniform samplerCube streetImage;uniform sampler2D shops;
`+l.fragmentShader.replace("#include <opaque_fragment>",`
    vec3 norm=inverseTransformDirection(normal,viewMatrix);
    vec3 dir=inverseTransformDirection(normalize(vViewPosition),viewMatrix);
    vec3 rf=reflect(-dir,norm);
    vec2 uv=vMapUv;
    float edge=min(min(uv.x,1.-uv.x),min(uv.y,.724-uv.y));
    float glass=smoothstep(.014,.03,edge)*smoothstep(.025,.037,uv.y);
    vec2 decal=vec2(uv.x,(uv.y-.041)/.68);
    vec2 inside=decal-vec2(dir.x*norm.z-dir.z*norm.x,dir.y)*vec2(.094,.13);
    inside=clamp(.92*inside+.04,vec2(.015,.04),vec2(.985,.963));
    vec3 shop=texture2D(shops,vec2(inside.x,(inside.y+row)*.25)).rgb;
    vec3 env=textureCube(streetImage,rf).rgb;
    float oblique=pow(1.-clamp(dot(dir,norm),.0,1.),2.);
    float mullion=1.-smoothstep(.011,.029,abs(fract(decal.x*4.+.5)-.5));
    vec3 lit=shop*(.72+1.08*uNight)+vec3(.027,.035,.037);
    vec3 glazing=mix(lit,env*vec3(.64,.84,.91),.235+.48*oblique+.051*uRain);
    glazing=mix(glazing,vec3(.018,.027,.033)+.09*env,mullion);
    float spill=smoothstep(.46,.73,uv.y);
    outgoingLight+=diffuseColor.rgb*(.24+1.22*uNight)*(.51+.53*spill);
    outgoingLight=mix(outgoingLight,glazing,glass);
    #include <opaque_fragment>`)},d}function Gr(s,e,t){for(let d=0;d<Xs.length;d++)s.material("shop"+d,Hr(d,e,t));const o=Ne(163),a=s.box.bind(s),i=s.cyl.bind(s);function r(d,l,f,u){for(let n=0;n<4;n++){const m=Math.PI*.5*n,v=n%2?u:f,b=(n%2?f:u)*.5,k=Math.max(1,Math.round(v/8)),x=v/k,M=Math.sin(m),z=Math.cos(m);for(let y=0;y<k;y++){const g=(y+.5)*x-v*.5,p=(S,j,N,C,P,L,I,_="std")=>{a(d+z*(g+S)+M*(b+N),j,l-M*(g+S)+z*(b+N),C,P,L,I,m,_)},w=Math.floor(o()*Xs.length);p(0,1.91,.704,x-.23,2.92,.13,"#ffffff","shop"+w),p(-x*.5,.38+1.63,.64,.19,3.24,.48,"#575a5a"),p(0,3.61,1.06,x,.17,1.18,le(o,["#445162","#78644e","#ab594c","#396861"])),p(0,3.49,1.24,x*.72,.076,.13,"#ffedb2","lamps"),p(0,.462,1,x-.38,.132,.62,"#969993"),p(0,1.61,.794,.074,2.32,.054,"#303841"),o()>.79&&(p(.21,1.36,.859,.048,.48,.075,"#b9af8f"),p(x*.32,1.1,1.27,.94,1.35,.28,"#454742"),p(x*.32,1.13,1.43,.84,1.16,.07,"#b28d5d"))}}}function h(d,l,f,u,n,m,v){v<1&&r(d,l,f,u);const b=m==="slab",k=m==="apart"||m==="tall",x=v+n,M=m==="apart"?9:m==="tall"?18:b?26:6,z=(n-3.6)/M;for(let g of[-1,1]){const p=d+g*(f*.5+.12),w=l+g*(u*.5+.12);if(k){for(let S=1;S<M;S++){const j=v+3.6+S*z;a(d,j+.82,w+g*.73,f*.724,.064,.062,"#94a4af"),a(d,j+.39,w+g*.73,f*.724,.038,.043,"#aebac1");for(let N=-2;N<=2;N++)a(d+N*f*.18,j+.44,w+g*.73,.058,.846,.068,"#8998a6");S%2===0&&(a(p,j+1.1,l-u*.2,.82,.65,1.26,"#b5babb"),a(p+g*.426,j+1.1,l-u*.2,.06,.45,.86,"#586770"))}a(p,v+(n+4)*.5,l-u*.27,.26,n-4,.23,"#949a98")}if(b||m==="hall"){for(let S=0;S<10;S++){const j=S%3===0?"#b1c5ca":"#5c8296";a(d+f*(S/10-.5),v+(n+3.6)*.5,w,.103,n-3.6,.18,j),a(p,v+(n+3.6)*.5,l+u*(S/10-.5),.16,n-3.6,.103,j)}a(d+f*.477,v+(n+3.6)*.5,w,.13,n-3.6,.19,"#65def1",0,"lamps"),a(d,x+.002,w,f,.159,.25,"#ffa76c",0,"lamps")}a(d,x+.773,l+g*(u*.5-.12),f,.484,.21,"#c6c9c6"),a(p-g*.25,x+.773,l,.21,.484,u,"#dadedc")}const y=x+.77;a(d,y,l,f*.684,.22,.18,"#737e85");for(let g=0;g<4;g++)a(d-f*.22+g*f*.16,y,l+u*.087,.155,.195,u*.284,"#657080");if(n>22){const g=d+f*.28,p=l-u*.23;i(g,x+1.7,p,1.49,2.25,"#8e9ca1",!0);for(let w=0;w<3;w++)i(g,x+.92+w*.85,p,1.56,.104,"#d1d4d1",!0);i(g,x+2.88,p,.47,.256,"#666e79")}}return{skin:h}}const $s=["#c0ddab","#9dc39e","#b9d4a7","#9db79c","#cdcc90","#e2eabc","#cedfa3","#83b08f"],_o=["#d6e4a3","#cad59b","#d3da86","#eff2b8","#a4c7a3"],Kr=["#8d8175","#9a9680","#96836e","#76705f"];function Xr(s,e){const t=new _e({map:e.surfaces.get("bark")});t.onBeforeCompile=i=>{Object.assign(i.uniforms,e.u),i.vertexShader=i.vertexShader.replace("#include <uv_vertex>",`
     #include <uv_vertex>
     vMapUv*=vec2(.69,1.36);
     vMapUv+=fract(instanceMatrix[3].xz*.81);
   `),i.fragmentShader=`uniform float uWet;
`+i.fragmentShader.replace("#include <opaque_fragment>",`
      outgoingLight=outgoingLight*vec3(1.64,2.01,2.39)*(1.-.25*uWet);
      #include <opaque_fragment>`)},s.material("bark",t);const o=new _e({map:e.surfaces.get("foliage"),side:Ce,alphaTest:.24,alphaToCoverage:!0});o.onBeforeCompile=i=>{Object.assign(i.uniforms,e.u),i.vertexShader=`uniform float uClock,uRain;varying vec3 foliageAt;
`+i.vertexShader.replace("#include <uv_vertex>",`
     #include <uv_vertex>
     float species=mod(float(gl_InstanceID),4.);
     vec2 variant=vec2(mod(species,2.),floor(species*.5));
     vMapUv=uv*.493+variant*.5+.003;
   `).replace("#include <begin_vertex>",`
     #include <begin_vertex>
     vec3 base=instanceMatrix[3].xyz;
     float gust=dot(base.xz,vec2(.23,.12))-uClock*1.35;
     float rustle=sin(1.61*gust+base.y*.62)+.25*cos(uClock*4.7+base.x*1.35);
     float lean=(.022+.063*uRain)*uv.y*uv.y;
     transformed.x+=lean*rustle;
     transformed.z+=lean*(.48+.83*sin(gust+base.y));
     foliageAt=(instanceMatrix*vec4(transformed,1.)).xyz;
   `),i.fragmentShader=`varying vec3 foliageAt;uniform vec3 uSun,uSunDir;uniform float uNight,uWet;
`+i.fragmentShader.replace("#include <opaque_fragment>",`
     vec3 v=normalize(foliageAt-cameraPosition);
     float scatter=pow(max(dot(v,uSunDir),0.),3.);
     float crown=smoothstep(2.,6.5,foliageAt.y);
     float rim=pow(1.-min(1.,abs(dot(normalize(normal),normalize(vViewPosition)))),3.);
     float sunward=clamp(.24+.9*crown,.0,1.);
     vec3 leaf=diffuseColor.rgb*vec3(.97,1.09,.91);
     vec3 transmission=leaf*(vec3(.28,.30,.24)*(.33+.67*crown)+(.44+.47*scatter)*uSun*sunward);
     outgoingLight=outgoingLight*(.69+.49*crown)+transmission*(1.-.86*uNight);
     outgoingLight*=1.-uWet*.22;
     outgoingLight+=rim*(.022+.028*uWet)*crown*vec3(.66,.84,.95)*(1.-.76*uNight);
     #include <opaque_fragment>
   `)},s.material("canopy",o);const a=new _e({map:e.surfaces.get("trees"),side:Ce,alphaTest:.34,alphaToCoverage:!0});a.customProgramCacheKey=()=>"crown-understorey",a.onBeforeCompile=i=>{Object.assign(i.uniforms,e.u),i.vertexShader=`uniform float uClock,uRain;varying float edgeLight;
`+i.vertexShader.replace("#include <uv_vertex>",`
     #include <uv_vertex>
     float tile=mod(float(gl_InstanceID),4.);
     vMapUv=uv*.49+.005+vec2(mod(tile,2.),floor(tile*.5))*.5;
   `).replace("#include <begin_vertex>",`
     #include <begin_vertex>
     vec3 centre=instanceMatrix[3].xyz;
     float gust=sin(dot(centre.xz,vec2(.23,.12))-1.35*uClock);
     transformed.x+=gust*uv.y*(.011+.021*uRain);
     edgeLight=.63+.32*uv.y+.14*clamp((centre.y-3.)*.25,0.,1.);
   `),i.fragmentShader=`varying float edgeLight;uniform float uNight,uWet;
`+i.fragmentShader.replace("#include <opaque_fragment>",`
      outgoingLight=(.81*outgoingLight+diffuseColor.rgb*(.56-.49*uNight))*edgeLight*(1.-.26*uWet);
      #include <opaque_fragment>`)},s.material("tangle",a)}function $r(s,e){Xr(s,e);const t=Ne(14271),o=Fe(128,128,r=>{const h=r.createRadialGradient(64,64,1,64,64,64);h.addColorStop(0,"rgba(14,22,18,.68)"),h.addColorStop(.32,"rgba(11,21,14,.32)"),h.addColorStop(1,"rgba(7,15,10,0)"),r.fillStyle=h,r.fillRect(0,0,128,128)});s.material("rootshadow",new xe({transparent:!0,depthWrite:!1,map:o}));const a=(r,h,d,l)=>s.beam(r,h,d,l,"bark"),i=(r,h,d,l,f)=>{l*=1.27;const u=.377*l*Math.sin(d);s.shape("sprig",r[0]+u*Math.sin(h),r[1]+l*.377*Math.cos(d),r[2]+u*Math.cos(h),l*(.87+.34*t()),l,l,f,h,"canopy",d,(t()-.5)*1.33)};return(r,h,d,l)=>{const f=Math.max(3.37,d*(1.46+t()*.64))*(.94+.17*t()),u=t()*6.283,n=Math.sin(u)*d*.106,m=Math.cos(u)*d*.106,v=[r,l,h],b=[r+n*.58,l+f*.71,h+m*.58],k=[r+n,l+f*1.12,h+m],x=le(t,Kr),M=t()<.18?_o:$s,z=le(t,M);a(v,b,d*.082,x),a(b,k,.061*d,x),s.shape("leaf",r,l+.016,h,d*2.39,d*2.55,1,"#ffffff",u,"rootshadow",-Math.PI/2),l<.48&&(s.cyl(r,l+.015,h,.55,.024,"#645a50"),s.cyl(r,l+.029,h,.47,.015,"#51493c"));for(let g=0;g<4;g++){const p=u+g*1.57;a([r+.22*d*Math.sin(p),l+.032,h+.22*d*Math.cos(p)],[r+.23*n,l+f*.09,h+.23*m],.054*d,x)}const y=5+Math.floor(t()*3);for(let g=0;g<y;g++){const p=(g+t()*.42)*6.283/y+u,w=d*(.58+.38*t()),S=Math.sin(p),j=Math.cos(p),N=[r+w*.46*S+n,l+f*(.96+.14*t()),h+w*.46*j+m],C=[r+w*S+n,l+f+d*(.12+.86*t()),h+w*j+m];a(g%2?b:k,N,.035*d,x);const P=(C[0]+N[0])*.5,L=(C[2]+N[2])*.5,I=C[1]+d*.217;s.shape("sprig",P,I,L,d*1.56,d*(1.22+.19*Math.cos(p)),d*.97,z,p,"tangle",.29+.23*Math.sin(p),.24*Math.cos(p)),g%2===0&&s.shape("sprig",P,I+d*.028,L,d*1.67,d*1.56,d*1.09,z,p+1.8,"tangle",1.24,.18*Math.sin(p)),a(N,C,.022*d,x);for(let _=0;_<4;_++){const R=p+(_-1.5)*.88+t()*.48,T=d*(.56+.45*t());i(_===0?N:C,R,_===3?.09+t()*.55:.31+t()*1.26,T,_===2?le(t,M):z)}i(k,p,.34+t()*.91,d*(.83+.31*t()),le(t,M)),i(N,p+.28,.33+t()*.67,d*(.86+.5*t()),le(t,M))}}}function Yr(s,e){const t=Ne(38624),o=new _e({map:e.surfaces.get("palm"),side:Ce,alphaTest:.19,alphaToCoverage:!0});o.onBeforeCompile=i=>{Object.assign(i.uniforms,e.u),i.vertexShader=`uniform float uClock,uRain;
`+i.vertexShader.replace("#include <uv_vertex>",`
     #include <uv_vertex>
     vMapUv=vec2(uv.x,uv.y*.492+.5*mod(float(gl_InstanceID),2.)+.004);
   `).replace("#include <begin_vertex>",`
     #include <begin_vertex>
     float loc=instanceMatrix[3].x*.25+float(gl_InstanceID)*.65;
     transformed.y+=sin(loc+uClock*1.98+uv.x*3.)*pow(uv.x,2.)*(.022+.053*uRain);
   `),i.fragmentShader=`uniform float uNight;
`+i.fragmentShader.replace("#include <opaque_fragment>",`
     outgoingLight+=diffuseColor.rgb*(.29-.21*uNight);
     #include <opaque_fragment>`)},s.material("palmLeaf",o);function a(i,r,h,d){const l=t()*6.283;let f=[i,h,r];const u=.152+.074*t();for(let b=1;b<=6;b++){const k=b/6,x=[i+.86*Math.sin(1.74*k)*Math.cos(l),h+d*k,r+.67*k*k*Math.sin(l)];s.beam(f,x,u*(1.16-.37*k),"#b7b6a2","bark"),s.cyl(x[0],x[1],x[2],u*(1-.21*k),.061,"#91846c"),f=x}const[n,m,v]=f;s.shape("ball",n,m-.085,v,.32,.62,.33,"#635a3b");for(let b=0;b<15;b++){const k=l+b*2.399963,x=2.76+t()*1.38;s.shape("palm",n,m+.044*b,v,x,x,x*.289,le(t,b<6?$s:_o),k,"palmLeaf",.11*(t()-.5),b*.069-.39)}}for(let i=-2;i<=2;i++)for(const r of[-1,1])a(i*8+r*.48,87+r*6,.762,5.9+t()*2.84);for(const i of[-140,-122,-101,-83,-64,35,51,70,86,100,116])s.cyl(i,.566,104.47,.95,.36,"#b7ad9b",!0),s.cyl(i,.76,104.47,.82,.036,"#433a2c",!0),a(i,104.47,.765,4.76+t()*2.2);for(const i of[-23,23])for(const r of[14,19,24,29,38,43,48])for(let h=0;h<5;h++){const d=i+t()*.71,l=r+1.67*(t()-.5);s.shape("sprig",d,.92,l,1.37,.95,.87,le(t,$s),t()*6.28,"canopy",t()*.62,t()-.5)}}const Me="#f3eee3",Qt="#dedfd6",ct="#b7c5c2",et="#465768",Ft="#bf7350",es="#52869c",Zr="#59636b";function Jr(s,e,t){const o=new qe(s),a=o.box.bind(o),i=o.shape.bind(o),r=o.cyl.bind(o),h=o.beam.bind(o),d=Ne(378);Et(o,"civic",5,5,"wall",23,e,t),Et(o,"apart",6,9,"hotel",318,e,t),Et(o,"tall",8,18,"wall",364,e,t),Et(o,"slab",10,26,"office",481,e,t),Et(o,"hall",10,6,"office",3224,e,t),Fr(o,e);const l=(y,g,p,w,S,j=.147)=>a(y,j,g,p,.003,w,S,0,"paint"),f=.38;a(0,-1.36,0,308,2.6,222,"#869694"),a(0,-.04,0,307,.23,221,"#dbd9cc"),a(0,.085,0,304,.12,217,Zr,0,"tarmac");for(let y of[-1,1]){a(0,.24,y*107,307,.28,7.8,Qt),a(y*150,.235,0,6,.27,207,Qt),a(0,.48,y*110.6,307,.28,.5,ct),a(y*153.3,.48,0,.5,.28,221,ct);for(let g=-151;g<=151;g+=4.5)a(g,-.78,y*111.1,4.32,1.3,.45,le(d,["#929d9b","#a6aead","#8e9b9c"])),Math.abs(g)%18<5&&a(g,-.2,y*111.45,1.4,.85,.5,"#354654");for(let g=-108;g<108;g+=4.5)a(y*154,-.75,g,.5,1.4,4.26,ct)}const u=Gr(o,e,t),n=$r(o,e),m=(y,g,p=2,w=f)=>n(y,g,p,w),v=(y,g,p,w)=>{a(y,.24,g,p,.26,w,"#d1d4cf"),a(y,.352,g,p-.65,.07,w-.65,"#e3ded2",0,"walk");for(const S of[-1,1])a(y,.3,g+S*(w/2-.15),p,.16,.21,ct),a(y+S*(p/2-.15),.3,g,.21,.16,w,ct)};for(let y=0;y<5;y++)for(let g=0;g<4;g++){const{x:p,z:w,w:S,d:j}=Ro(y,g);v(p,w,S,j);for(const N of[-1,1])for(let C=-S/2+4;C<S/2;C+=7.5)d()>.2&&m(p+C,w+N*(j/2-2),1.32+.65*d());if(j>40)for(const N of[-1,1])for(let C=-16;C<=16;C+=8)d()>.28&&m(p+N*(S/2-2),w+C,1.5+.72*d())}const b=(y,g,p=1)=>{r(y,2.85,g,.081,5.3,et),r(y,.646,g,.131,.521,"#34414c"),r(y,.91,g,.128,.041,"#a8b6bb"),r(y,1.12,g,.083,.18,"#bec2b8"),r(y,5.371,g,.112,.131,"#646d78"),h([y,5.4,g],[y+1.1*p,5.65,g],.075,et),a(y+1.25*p,5.65,g,.7,.16,.3,et),a(y+1.25*p,5.55,g,.69,.08,.31,"#ffdd93",0,"lamps")};for(const y of me)for(let g=-101;g<=101;g+=6)if(!ye.some(p=>Math.abs(p-g)<11)){Math.abs(g)<84&&l(y,g,.15,3.4,"#faedb5");for(let p of[-1,1])Math.abs(g)<88&&l(y+p*(Math.abs(g)>74?7.38:5.55),g,.13,6,"#d8dbcd"),(g+101)%24===0&&b(y+p*(Math.abs(g)>71?7.9+ms:7.9),g,-p)}for(const y of ye)for(let g=-145;g<=146;g+=6)if(!me.some(p=>Math.abs(p-g)<11)){Math.abs(g)<129&&l(g,y,3.7,.15,"#fff0b3");for(const p of[-1,1])Math.abs(g)<132&&l(g,y+(Math.abs(g)>114?7.38:5.65)*p,6,.13,"#dcded0"),(g+145)%24===0&&b(g,y+(Math.abs(g)>112?7.86+ms:7.86)*p)}for(const y of[0,1])for(const g of y?me:ye)for(const p of[-1,1]){const w=p*((y?96:140)-Ao*Math.PI/2),S=j=>{const N=Math.PI*(j/27-.5),C=w+p*7.38*Math.cos(N),P=g+7.38*Math.sin(N);return y?[P,.218,C]:[C,.218,P]};for(let j=0;j<27;j++){const[N,,C]=S(j),[P,,L]=S(j+1);a((N+P)*.5,.147,(C+L)*.5,Math.hypot(P-N,L-C)+.012,.003,.12,"#e7e2c8",Math.atan2(C-L,P-N),"paint")}}for(const y of me)for(const g of ye){for(const p of[-1,1]){for(let j=-4;j<=4;j++)l(y+j*1.1,g+8*p,.6,2.95,"#f0f1e4"),l(y+8*p,g+j*1.1,2.95,.6,"#f0f1e4");l(y+2.9*p,g+10.1*p,4.7,.24,Me),l(y+10.1*p,g-2.9*p,.24,4.7,Me);const w=y+ps*p,S=g+ps*p;r(w,1.929,S,.091,3.36,"#4c5b61"),r(w,.636,S,.166,.49,"#38454c");for(const j of[.472,.845,1.31,2.56,2.88])r(w,j,S,.122,.062,"#97a5a7");r(w,1.12,S,.093,.231,"#dbab53"),a(w,3.55,S,.525,1.46,.522,"#384246"),a(w,4.294,S,.55,.056,.55,"#54656a");for(const j of[0,1]){const N=j?0:p,C=j?p:0;a(w+.275*N,3.55,S+.275*C,j?.475:.04,1.411,j?.04:.475,"#111e23"),a(w-.276*N,3.55,S-.276*C,j?.369:.054,.92,j?.054:.369,"#445051");for(const P of[4.007,3.557,3.107])a(w+.38*N,P+.176,S+.38*C,j?.34:.243,.027,j?.243:.34,"#192727");a(w-.12*N,1.522,S-.12*C,j?.159:.094,.235,j?.094:.159,"#dbb142"),a(w-.174*N,1.536,S-.174*C,j?.121:.023,.15,j?.023:.121,"#29414c")}}r(y,.149,g,.83,.013,"#28333d",!0),r(y,.157,g,.745,.009,"#666b69",!0)}function k(y,g,p,w,S,j,N=Me,C=f){u.skin(y,g,p,w,S,j,C);const P=j==="slab"||j==="hall";a(y,C+1.8,g,p+.8,3.6,w+.8,P?"#32586b":"#726d67");for(let I=-p/2+1;I<=p/2-.4;I+=3.6)for(const _ of[-1,1])a(y+I,C+1.78,g+_*(w*.5+.47),.28,3.52,.3,N);a(y,C+3.5,g,p+1.4,.6,w+1.4,N),a(y,C+(S+3.6)/2,g,p,S-3.6,w,16777215,0,j);for(const I of[-1,1]){for(const _ of[-1,1])a(y+I*p*.5,C+(S+3.5)*.5,g+_*w*.5,P?.36:.64,S-3.2,P?.36:.64,N);if(j==="apart"||j==="tall"){const _=j==="apart"?9:18;for(let R=1;R<_;R++)a(y,C+3.65+(S-3.6)*R/_,g+I*(w*.5+.35),p*.71,.27,1.08,N)}}a(y,C+S+.18,g,p+1,.58,w+1,N),a(y,C+S+.49,g,p-.9,.1,w-.9,"#abbab9"),a(y-p*.17,C+S+1.65,g-w*.24,p*.36,2.25,w*.29,N),a(y-p*.17,C+S+2.86,g-w*.24,p*.34,.18,w*.27,Qt);const L=Math.max(1,Math.floor(p/5));for(let I=0;I<L;I++){const _=y-p*.5+2.3+I*3.1;a(_,C+S+1.07,g+w*.24,2.55,1.04,2.55,"#cad2cd"),r(_,C+S+1.63,g+w*.24,.85,.12,"#5d7478"),r(_,C+S+1.72,g+w*.24,.26,.14,"#d8e3de")}S>43&&(r(y-p*.17,C+S+5.48,g-w*.24,.11,6.4,et),r(y-p*.17,C+S+8.76,g-w*.24,.16,.28,"#ef4d38",!1,"lamps"))}const x=(y,g,p,w,S,j)=>{k(y,g,p,w,S,"civic",j);for(let N=0;N<5;N++)a(y-p*.4+N*p*.2,2.97,g+w/2+1,p*.186,.44,1.9,N%2?Me:j)};k(-132,-87,19,19,26,"apart","#f5efe0"),k(-84,-87,21,21,54,"tall","#f7d8ba"),k(-57,-87,21,17,46,"apart","#eeefdf"),k(-13,-87,19,22,65,"slab","#ebeadc"),k(10,-87,18,17,43,"tall","#d2dbd6"),k(59,-87,22,19,29,"apart","#d0d9d4"),k(82,-87,15,18,40,"tall","#efd1ae"),x(130,-87,20,20,14,Ft),x(-130,-42,23,14,13,"#d57857"),x(-130,-22,19,17,16,"#e9cc82");for(let y=0;y<2;y++)for(let g=0;g<2;g++){const p=-82+g*24,w=-43+y*22;k(p,w,18,15,[36,48,21,31][y*2+g],"apart",[Me,"#e8b889","#b8cfcd","#f3e4cd"][y*2+g])}k(0,-34,44,31,12,"hall","#f0f0e5");for(const y of[-1,1]){const g=y*12,p=y===-1?67:49;k(g,-36,15,21,p,"slab","#deecee",12.6);for(const w of[-1,1]){for(const S of[-1,0,1])a(g+w*7.65,13+p/2,-36+S*8,.58,p,.75,"#c0dce0");for(const S of[-1,1])a(g+S*5,13+p/2,-36+w*10.64,.54,p,.53,"#c4dbde")}for(const w of[22,41])a(g,13+w,-36,16.6,1,22.3,"#e9f3ee");a(g,13+p+2,-36,12.7,4,16.6,es,0,"glazed"),a(g,13+p+4.2,-36,13.2,.55,17.4,Me)}a(0,44,-36,12,5.5,8,es,0,"glazed"),a(0,47,-36,12,.55,9,Me),a(0,41,-36,12,.55,9,Me),o.sign(0,9,-18.44,19,3.2,"VICTORIA","#203e55","#e6faff"),k(57,-40,18,24,32,"apart","#e9b987"),k(81,-40,18,23,46,"slab","#f4ede0"),x(68,-17,40,12,12,Ft),k(130,-43,20,17,27,"apart"),M(130,-20);function M(y,g){for(let p of[-1,1])for(let w of[-1,1])r(y+p*3,8.1,g+w*3,.36,16,Me),h([y+p*3,1,g+w*3],[y-p*3,9,g+w*3],.18,et),h([y+p*3,9,g+w*3],[y+p*3,15,g-w*3],.18,et);r(y,17,g,5.5,6,Me,!0),r(y,17,g,5.58,1.4,"#1596ac",!0),i("tip",y,21,g,5.9,2.45,5.9,"#366b7e")}for(const y of[21,43]){r(-128,.88,y,8.4,1.28,ct,!0),r(-128,1.54,y,7.7,.16,"#2798a9",!0,"glazed"),r(-128,1.66,y,1.6,.54,Me,!0),a(-128,2.22,y,16.8,.48,.91,"#f0ac47");for(let g=0;g<=4;g++)a(-142,.65,y+g*1.15-2,4,.5,.5,"#668590")}a(-143,2.51,0,5,4.5,8,"#f6b35d"),a(-143,5,0,6,.62,9,Me);for(let y=0;y<3;y++)a(-143+y*1.4-1.4,3,4.15,.98,1,.18,es),h([-143+y*1.3,1.4,4],[-143+y*1.3,1.4,17],.42,["#e08644",Me,"#4096a5"][y]);x(-83,22,18,16,15,"#c06452"),x(-57,22,21,16,17,"#dca24f");for(let y=0;y<3;y++){let g=-85+15*y;a(g,3.05,42,12,5.4,17,"#cfb092");for(let p of[-1,1])i("cube",g+p*3.38,6.54,42,7.24,.52,19,y===1?"#e4dac1":"#bd6043",0,"std",0,-p*.26);for(let p=0;p<3;p++)a(g-3.5+p*3.5,2.2,50.6,2.4,3.6,.4,"#4f6065")}a(0,.45,32,48,.16,42,"#89b66c",0,"turf"),a(0,.55,32,49,.085,3.5,"#f0ddb9",.37),a(0,.56,32,3.6,.09,43,"#f4dcb1",-.2),r(-1,.63,32,8.5,.26,"#e7dac3",!0),r(-1,.8,32,6.2,.19,"#7aa8a5",!0),r(-1,.93,32,5.8,.17,"#32afba",!0,"glazed"),r(-1,1.5,32,1.05,1.2,Qt,!0);for(let y=0;y<50;y++){const g=d()*44-22,p=d()*38-19;Math.hypot(g,p)<10||Math.abs(g-p*.2)<3||Math.abs(p+g*.38)<3||m(g,p+32,1.6+d()*1.78,.53)}for(let y=0;y<8;y++){const g=y*Math.PI*.25;a(-1+7.3*Math.cos(g),1.19,32+7.3*Math.sin(g),2.55,.32,.7,"#a3714c",-g+Math.PI/2)}k(59,33,19,34,19,"hall","#f9ebdd"),a(81,.48,32,18,.18,33,"#4b9a93"),a(81,.59,32,14,.09,26,"#487ea5");for(const y of[-1,1])l(81+y*6.8,32,.25,26,Me,.65),l(81,32+y*12.8,14,.25,Me,.65),l(81,32+y*6,14,.22,Me,.65),l(81,32+y*3,.2,6,Me,.65);a(81,1.25,32,16,1.1,.11,et),x(130,21,19,14,10,"#469493"),x(130,42,18,18,16,Ft),x(-128,88,18,18,11,"#519aaa"),k(-71,86,40,15,11,"hall"),a(-71,11.8,86,45,.65,21,"#eff2e9"),o.sign(-71,7,93.65,20,3.4,"PIER   03","#076c82","#fff9ee");for(let y=0;y<4;y++){a(-89+y*12,6.3,95,.65,12,1.1,Me);for(let g=0;g<4;g++)a(-89+y*12+g*2.1,12.3,85,1.88,.24,9.65,"#304e61",0,"glazed")}for(let y=-2;y<=2;y++)a(y*8,.57,87,6.4,.37,18,"#76a066",0,"turf"),m(y*8,87,2.04,.765);for(let y=0;y<3;y++)x(53+y*17,86,13.25,20,9+y*2,[Ft,"#52978d","#ecc87b"][y]);for(let y=0;y<3;y++)for(let g=0;g<4;g++){const p=d()>.5?2:1;for(let w=0;w<p;w++){const S=118+y*4.1,j=78+g*6.65,N=le(d,["#d76d44","#16637b","#e2b252","#eee7d4","#568d84"]);a(S,1.74+w*2.7,j,3.95,2.63,6.45,N);for(let C=-1;C<2;C++)a(S+C,1.74+w*2.7,j+3.24,.12,2.48,.12,ct)}}const z="#ee9b3c";for(let y of[-1,1]){h([135+3*y,.5,83],[135+1.3*y,26,89],.42,z),h([135+3*y,.5,94],[135+1.3*y,26,89],.42,z),h([135+1.3*y,26,89],[135+1.3*y,33,113],.32,z),h([135+1.3*y,26,89],[135+1.3*y,28,113],.32,z),h([135+1.3*y,33,113],[135+1.3*y,28,113],.22,z);for(let g=0;g<6;g++)h([135+1.3*y,26+7*g/6,89+4*g],[135+1.3*y,26+2*(g+1)/6,93+4*g],.16,z);h([135+1.3*y,28,113],[135+1.3*y,16,113],.09,et)}a(135,16,113,4,.42,1.37,z),a(135,23.8,86,5.33,3.74,7.2,z),a(135,24,89.8,4.5,1.78,1.42,es);for(let y=-144;y<=144;y+=8)Math.abs(y)<24||(b(y,108),a(y,1.06,106,2.6,.32,.75,Ft));return Or(o,e),Yr(o,e),Vr(o,e),o.finish()}const re="#f8f1dd",$e="#b27342",xt="#162d38",Aa="#a0afb2",Cs="#f8cc70",Wt="#102333",Ra=["#087c6d","#1566a4","#bd4338","#077768"];function Qr(s,e,t){const o=[[-12.08,.5,.15],[-11.83,1.37,.11],[-11.2,2.27,.05],[-10.1,3.31,0],[-8.9,3.83,0],[-7.45,4.09,0],[-4.2,4.18,0],[3.6,4.18,0],[7.62,4.09,.01],[9,3.87,.06],[10,3.46,.16],[11,2.76,.28],[12.08,1.42,.48],[12.88,.14,.65]],a=[[-1.22,.61,"#932a22"],[.16,.88,t],[1.15,.973,xt],[1.24,.993,Wt],[1.38,1,re],[1.43,.986,t],[1.65,.985,re],[1.78,1,$e]],i=[],r=[],h=(n,m,v,b,k)=>{i.push(...n,...m,...v,...v,...b,...n);const x=new ne(k);for(let M=0;M<6;M++)r.push(x.r,x.g,x.b)},d=(n,m,v)=>{const[b,k,x]=o[n],[M,z]=a[m];return[k*z*v,M+x*Math.max(0,(M-.2)/1.58),b*(.93+.07*z)]};for(let n=1;n<a.length;n++){for(let m=1;m<o.length;m++)for(const v of[-1,1])h(d(m-1,n-1,v),d(m-1,n,v),d(m,n,v),d(m,n-1,v),a[n-1][2]);for(const m of[0,o.length-1])h(d(m,n-1,-1),d(m,n-1,1),d(m,n,1),d(m,n,-1),a[n-1][2])}const l=a.length-1;for(let n=1;n<o.length;n++)h(d(n-1,l,-1),d(n,l,-1),d(n,l,1),d(n-1,l,1),$e);const f=new De;f.setAttribute("position",new ze(i,3)),f.setAttribute("color",new ze(r,3)),f.computeVertexNormals();const u=new ae(f,new je({side:Ce,vertexColors:!0,specular:3293252,shininess:36,clippingPlanes:[e],clipShadows:!0}));u.castShadow=u.receiveShadow=!0,s.root.add(u);for(const n of[-1,1])for(let m=0;m<o.length;m++){if(m===6||m===7)continue;const[v,b,k]=d(m,l,n);if(s.cyl(v,b+.51,k,.043,1.07,re),!m||m===8)continue;const[x,M,z]=d(m-1,l,n);for(const y of[.38,.7,1.05])s.beam([x,M+y,z],[v,b+y,k],y>1?.06:.027,y>1?$e:re)}}function ec(s,e,t){const o=Ra[t%Ra.length],a=Ne(4019+t),i=s.box.bind(s),r=s.cyl.bind(s),h=s.beam.bind(s);Qr(s,e,o);const d=new _e({color:"#bfd4da",emissive:"#ffd894",emissiveIntensity:.15});s.material("lantern",d);const l=new je({color:"#4c7889",emissive:"#f9c574",emissiveIntensity:.18,shininess:65,specular:10471118});s.material("cabin",l);const f=(u,n,m,v,b,k)=>i(u,n,m,v,b,k,re,0,"lantern");for(let u=0;u<2;u++){const n=1.8+2.44*u,m=u?.68:0,v=u?3.12:3.45,b=u?7:9,k=1.92,x=b*k,M=m+x/2,z=m-x/2;i(0,n+1.14,m,2*v-.08,2.23,x,re),i(0,n+.46,m,2*v+.16,.91,x+.06,u?re:o),i(0,n+.96,m,2*v+.26,.12,x+.15,$e),i(0,n+1.52,m,2*v+.035,1.11,x+.05,re,0,"cabin"),i(0,n+2.15,m,2*v+.45,.18,x+.52,re),i(0,n+2.35,m,2*v+1.06,.25,x+1.44,u?re:o),i(0,n+2.25,m,2*v+1.11,.068,x+1.51,u?o:Cs);for(const y of[-1,1]){const g=y*(v+.26);for(let p=0;p<=b;p++){const w=z+p*k;if(i(g,n+1.1,w,.115,2.13,.118,re),p===b)break;const S=w+k*.5;if(f(g,n+2.06,S,.107,.051,1.38),p===0||p===b-1){i(y*(v+.051),n+1,S,.09,2.05,1.13,u?o:re),i(y*(v+.106),n+1.42,S,.05,.94,.83,Wt),i(y*(v+.14),n+1.42,S,.03,.8,.7,"#608794",0,"glazed"),i(y*(v+.19),n+.87,S+.34,.08,.04,.34,Cs);continue}if(a()>.25){const j=y*(v+.14),N=n+1.29+a()*.21,C=S+(a()-.5)*.58,P=le(a,["#2f2526","#1d2632","#684331","#473337"]),L=le(a,["#b37454","#c79568","#eead8b","#804a38"]),I=le(a,["#194a5e","#c65a36","#635365","#475c73","#5b715e","#eedece"]);s.shape("ball",j,N-.416,C,.154,.284,.23,I),s.shape("ball",j,N-.093,C,.112,.133,.117,L),s.shape("ball",j,N,C,.13,.165,.133,L),s.shape("ball",j-y*.022,N+.072,C-.025,.137,.123,.144,P);for(const _ of[-1,1])h([j,N-.284,C+_*.161],[j+y*.093,N-.524,C+_*.25],.073,I),h([j+y*.093,N-.524,C+_*.25],[g+y*.051,n+1.042,C+_*.09],.048,L)}}i(g+y*.078,n+1.02,m,.089,.081,x,$e),i(g+y*.072,n+.711,m,.062,.52,x,u?re:o),i(g,n+.38,m,.055,.08,x,re),u||i(g,n+.6,m,.063,.13,x,Cs);for(const p of[M,z])for(let w=-2;w<=2;w++)i(w*1.15,n+1.51,p+(p===M?.055:-.055),.094,1.21,.13,re)}}for(const u of[-1,1]){for(let n=0;n<=4;n++)r(u*3.82,4.74,-9.23+n*.77,.036,.97,re);for(const n of[4.59,4.88,5.19])i(u*3.82,n,-7.69,.063,.059,3.1,n>5?$e:re),i(0,n,-9.23,7.62,.056,.061,n>5?$e:re)}for(let u=-3;u<=3;u++)r(u,4.74,-9.23,.031,.98,re);i(0,5.12,7.7,5.92,1.66,1.66,re),i(0,5.83,7.62,6.07,.92,2,Wt),i(0,6.42,7.63,6.38,.23,2.43,o);for(let u=-3;u<=3;u++)s.shape("cube",u*.86,5.79,8.64,.064,1.07,.094,re,0,"std",.095);f(0,6.17,8.68,1.5,.072,.072);for(const u of[-1,1]){const n=u*3.33,m=u*3.46;for(let v=0;v<=10;v++)r(m,7.09,-6.29+1.43*v,.03,.99,re);for(const v of[6.93,7.21,7.55])i(m,v,.86,.05,.054,14.3,re),i(0,v,u*7.15+.86,6.95,.052,.049,re);for(let v=-2;v<=2;v++){const b=v*3.38,k=u*4.12;for(const x of[-.15,.15])h([k,2.04,b+x],[u*3.76,2.66,b+x*1.55],.025,$e);r(k,1.52,b,.285,1.16,Wt),r(k,1.94,b,.297,.087,Aa),r(k,1.12,b,.297,.087,Aa)}for(const v of[-4.05,4.65]){const b=k=>[u*3.53,5.19+Math.cos(k)*.385,v+Math.sin(k)*.385];for(let k=0;k<16;k++)h(b(k*Math.PI/8),b((k+1)*Math.PI/8),.094,k%4===0?re:"#ff6026")}for(let v=-1;v<=1;v++){const b=-2.63+v*1.9,k=u*2.45;i(k,6.81,b,.24,.45,.32,xt),s.shape("cylinder",k,7.17,b,.38,1.72,.38,re,0,"std",Math.PI/2);for(const x of[-.49,.49])s.shape("cylinder",k,7.17,b+x,.397,.075,.397,$e,0,"std",Math.PI/2)}i(n,6.86,7,.4,.48,.73,xt),i(n+u*.18,6.93,7,.17,.22,.52,u<0?"#49efac":"#ff3734",0,"flat");for(const v of[-9.5,9.8])r(u*1.91,2.05,v,.14,.48,xt),r(u*1.91,2.27,v,.2,.087,xt);typeof document<"u"&&s.sign(u*3.844,2.49,0,4.5,.46,"BAY   •   0"+(t+1),o,"#fff6df",u*Math.PI/2)}i(0,7.45,-1,1.5,1.62,2.58,o),i(0,7.95,-1,1.51,.38,2.61,re),i(0,8.31,-1,1.55,.34,2.64,Wt);for(let u=0;u<4;u++)i(0,7.06+.16*u,-1,1.57,.075,1.6,xt);r(0,8.97,4.4,.1,4.59,re);for(const u of[-1,1])h([u*1.38,6.63,4.37],[0,9.12,4.41],.065,re);return i(0,9.2,4.4,3.21,.145,.16,re),i(0,9.95,4.4,1.76,.25,.57,re),r(0,11.32,4.4,.125,.24,"#fffbd4",!1,"flat"),u=>{l.emissiveIntensity=.043+.87*u,d.emissiveIntensity=.25+1.75*u}}function tc(s){const e=new qe(s),t=e.box.bind(e),o=e.cyl.bind(e);e.shape.bind(e);const a=[],i=[],r=[new bt,new bt,new bt],h=M=>new ta(M.map(([z,y])=>new G(z,-2.04,y)),!0,"centripetal");function d(M,z,y=!1){const g=228+M,p=156+M,w=59+M,S=w*Math.SQRT1_2,j=[[0,p],[98,p],[g-w,p],[g-w+S,p-w+S],[g,p-w],[g,0],[g,-p+w],[g-w+S,-p+w-S],[g-w,-p],[98,-p],[0,-p],[-98,-p],[-g+w,-p],[-g+w-S,-p+w-S],[-g,-p+w],[-g,0],[-g,p-w],[-g+w-S,p-w+S],[-g+w,p],[-98,p]],N=h(j.map((C,P)=>j[(z+(y?-P:P)+j.length)%j.length]));return N.arcLengthDivisions=1024,N}const l=[d(0,0),d(34,9,!0),d(69,18)],f=l.map(M=>M.getLength()),u=new G,n=new G,m="#a87e5e",v="#f8f2e9",b="#244862";function k(M,z,y){t(M,-.35,111+z/2,y,1.24,z,m),t(M,.34,111+z/2,y-.7,.18,z,"#c89e73");for(let g=112;g<112+z;g+=4.5){t(M,.45,g,y-.9,.05,.12,"#785841");for(const p of[-1,1])o(M+p*(y/2-.41),-.43,g,.34,3.14,b),o(M+p*(y/2-.41),1.25,g,.39,.22,v)}}for(const M of[12,58])k(M,11,7),t(M,1.6,118,3.8,2.4,4.2,"#d6dfde"),t(M,3.05,118,4.2,.42,4.55,"#3d7889"),t(M,1.85,120.2,2.76,.85,.27,b),o(M+2.55,1.02,114,.5,1.34,"#e89d41");k(-75,24,12),t(-75,2.9,123,8,4.4,12,v),t(-75,5.3,123,9,.44,13,b),t(-75,3.2,129.2,7.2,1.64,.38,"#77a9b9");for(let M of[-111,-132]){k(M,18,5);for(let z of[117,124])t(M+5.1,-.79,z,9.84,.65,1.22,"#eed4aa")}function x(M,z,y,g,p,w=1){const S=new qe(s),j=S.box.bind(S),N=i.filter(P=>P.speed!==0).length;if(y)a.push(ec(S,s,g?N:3));else{S.shape("ball",0,.89,0,4.03,1.85,12.8,b),S.shape("ball",0,1.59,0,4.14,1.03,12.72,v),j(0,2.85,0,7.4,2.45,18.1,v),j(0,3.25,0,7.65,1.23,17.1,"#285a6e"),j(0,3.26,8.97,6.9,1.23,.33,b);for(let P=-7;P<9;P+=2.1)j(0,3.34,P,7.74,1.56,.18,v);j(0,4.12,0,7.87,.42,19.16,"#ffffff"),S.cyl(0,10.05,1,.21,13.5,"#8b8a85"),S.shape("tri",0,10,-1.1,1.25,11.87,5.3,"#f2efe5",.1)}const C=S.finish();C.position.set(M,-2.04,z),C.rotation.y=p,C.scale.setScalar(w),C.name=g?"Ferry "+(N+1):"Moored vessel",i.push({o:C,speed:g,lane:N,seed:z*.033+M}),e.root.add(C)}x(-87.66,124,!0,0,0,.87),x(-3,149,!0,4.2,Math.PI/2,1.21),x(101,-138,!0,5.2,-Math.PI/2,.85),x(-125,145,!0,6.9,0,.62),x(-182,14,!1,0,-.37,1.03),x(172,-28,!1,0,.54,1.3);for(let M of[-105,-126])for(let z of[120.5,127.6])x(M,z,!1,0,Math.PI/2,.4);for(let M=0;M<12;M++){const z=M<6?-170:170,y=-112+M%6*45;o(z,-1.64,y,.98,1.16,"#e2653d"),o(z,-.4,y,.21,1.64,"#f0db96"),o(z,.55,y,.48,.32,"#e44830",!1,"flat")}return{root:e.finish(),trails:r,update(M,z=0){for(const y of a)y(z);for(const{o:y,speed:g,lane:p,seed:w}of i){if(g){const S=X.euclideanModulo(g*M/f[p],1),j=l[p];j.getPointAt(S,n),j.getTangentAt(S,u),y.position.copy(n),y.rotation.y=Math.atan2(u.x,u.z),r[p].set(n.x,n.z,u.x,u.z)}y.position.y=-2.04+Math.sin(M*1.36+w)*.078,y.rotation.z=Math.sin(M*.92+w)*.024}}}}function sc(s,e){const t=[],o=[],a=[],h=s?-.427:-.307,d=.205,l=e?[.884,.936,.976,1,1.036,1.065,1.078]:[0,.15,.32,.55,.71,.824,.908,.951];for(const[m,v]of l.entries()){const b=Math.min(1,v),k=e?X.smoothstep(v,.943,1.08):0,x=h*b-.496*(1-b)-.028*Math.sin(b*3.142),M=d*b+.49*(1-b)+.032*Math.sin(b*3.142),z=(x+M)*.5,y=(M-x)*.5*(1-k*.28),g=(.5-.093*b+.018*Math.sin(b*3.142))*(1-k*.71),p=e?.01:0;for(let w=0;w<4;w++)for(let S=0;S<=7;S++){const j=w===0||w===3?1:-1,N=w<2?1:-1,C=Math.PI*.5*(w+S/7),P=y*(.149+.19*k),L=g*(.275+k*.24),I=z+(y-P+p*.61)*j+Math.cos(C)*P,_=(g-L+p)*N+Math.sin(C)*L;if(t.push(I,v-.5,_),a.push(.5+I,.5+_),m>0){const R=w*8+S,T=(m-1)*32+R,A=(m-1)*32+(R+1)%32;o.push(T,T+32,A,A,T+32,A+32)}}}const f=32*(l.length-1),u=t.length/3;t.push((d+h)/2,e?.602:.466,0),a.push(.5,.5);for(let m=0;m<32;m++)o.push(f+m,u,f+(m+1)%32);const n=new De;return n.setAttribute("position",new ze(t,3)),n.setAttribute("uv",new ze(a,2)),n.setIndex(o),n.computeVertexNormals(),n}function ac(s,e,t,o){if(typeof document>"u")return()=>{};const a=Fe(2048,2048,l=>{const f=["VW","BB","RK","HK","YS","MJ","PV","KC","KA","HB","VR","KF","TK","AS"];for(let u=0;u<192;u++){const n=u%96,m=u%8*256,v=Math.floor(u/8)*85,b=u>=96;l.fillStyle=b?"#edba37":"#e9eadf",l.fillRect(m,v,256,85),l.fillStyle="#252c32",l.font="700 61px Arial",l.textBaseline="middle",l.textAlign="center",l.fillText(f[n%f.length]+" "+(1037+(n*367+731)%8703),m+128,v+44,234),l.fillStyle="#99907a",l.fillRect(m+6,v+40,5,5),l.fillRect(m+245,v+40,5,5)}}),i=new _e({map:a,clippingPlanes:[o]});i.onBeforeCompile=l=>{Object.assign(l.uniforms,t.u),l.vertexShader=l.vertexShader.replace("#include <uv_vertex>",`
      #include <uv_vertex>
      float plateId=floor(float(gl_InstanceID)*.5)+96.*mod(float(gl_InstanceID),2.);
      vMapUv.x=(mod(plateId,8.)+.02+.96*uv.x)/8.;
      vMapUv.y=1.-(floor(plateId/8.)+.947-uv.y*.89)*85./2048.;
   `),l.fragmentShader=`uniform float uNight;
`+l.fragmentShader.replace("#include <opaque_fragment>",`
     outgoingLight+=diffuseColor.rgb*(.14+.41*uNight);
     #include <opaque_fragment>`)};const r=new fe(new de(.509,.145),i,s.length*2);r.name="Fleet registration",r.frustumCulled=!1,r.receiveShadow=!0,r.instanceMatrix.setUsage(Ze);const h=new ee,d=[!1,!0].map(l=>[1,-1].map(f=>new ee().makeRotationY(f*Math.PI/2).setPosition(f*(l?5.579:2.318),.64,0)));return e.add(r),()=>{for(let l=0;l<s.length;l++){const f=s[l];for(let u=0;u<2;u++)r.setMatrixAt(l*2+u,h.multiplyMatrices(f.matrix,d[f.bus?1:0][u]))}r.instanceMatrix.needsUpdate=!0}}function oc(s,e,t,o){if(typeof document>"u")return()=>{};const a=Fe(512,672,f=>{function u(v,b,k,x,M){f.fillStyle=M,f.fillRect(v,b,k,x)}function n(v,b,k,x,M){f.textAlign="left",f.font="bold "+x+'px "Microsoft JhengHei", Arial, sans-serif',f.fillStyle=M,f.fillText(v,b,k)}u(0,0,512,672,"#1e2b31");const m=f.createLinearGradient(0,10,0,243);m.addColorStop(0,"#7999a2"),m.addColorStop(.48,"#394e58"),m.addColorStop(1,"#233143"),f.fillStyle=m,f.fillRect(12,14,488,228);for(let v of[34,118,270,366,454])f.fillStyle="#192b34",f.beginPath(),f.roundRect(v-26,195,57,60,9),f.fill();u(12,139,488,6,"#889d96"),u(12,154,488,3,"#889d96");for(const v of[45,255,472])u(v,14,5,224,"#182934");u(24,18,192,110,"#111e25"),n("18X",35,100,84,"#ffbb4a"),n("VICTORIA",315,223,27,"#fbf9eb"),u(0,240,512,16,"#0e1924"),u(0,255,512,215,"#eae0c5"),u(0,257,512,198,"#006a73");for(let v=0;v<6;v++)f.lineWidth=3,f.strokeStyle="#51c7bd",f.beginPath(),f.arc(450,487,v*30+40,Math.PI,2*Math.PI),f.stroke();f.fillStyle="#ffd487",f.beginPath(),f.arc(429,347,44,0,Math.PI*2),f.fill(),n("海隅灣",23,340,62,"#fff8e0"),n("VICTORIA REACH",24,383,32,"#feeab9"),n("HARBOUR    •    PIER    •    MARKET",26,427,19,"#a2efe2"),u(0,471,512,201,"#27323a");for(let v=0;v<11;v++)u(20,486+v*15,472,9,v%4===0?"#374956":"#43535c"),u(20,486+v*15,472,3,"#74818a");for(let v of[94,259,413])u(v,484,6,165,"#27343b");u(359,644,135,26,"#162331"),n("ELECTRIC",372,665,20,"#f0ebd2")}),i=Fe(512,128,f=>{f.fillStyle="#071422",f.fillRect(0,0,512,128),f.fillStyle="#ffb350",f.font="bold 96px Arial",f.fillText("18X",9,100,176),f.font='700 57px "Microsoft JhengHei", sans-serif',f.fillText("海隅碼頭",207,66,265),f.font="bold 32px Arial",f.fillText("VICTORIA PIER",211,110,275)}),r=Fe(1024,64,f=>{f.fillStyle="#0d615e",f.fillRect(0,0,1024,64),f.font='bold 41px "Microsoft JhengHei", sans-serif',f.fillStyle="#ffefc7",f.textAlign="center",f.fillText("18X      海隅灣      •      VICTORIA   REACH      •      海濱線",512,47,949)}),h=[];function d(f,u,n,m,v,b,k){const x=new xe({map:f,clippingPlanes:[t]});f===a&&(x.customProgramCacheKey=()=>"busPaint",x.onBeforeCompile=z=>{z.uniforms.uNight=o.u.uNight,z.fragmentShader=`uniform float uNight;
`+z.fragmentShader.replace("#include <opaque_fragment>",`
       float led=step(vMapUv.x,.437)*step(.815,vMapUv.y);
       outgoingLight*=mix(.75-.42*uNight,1.05+1.75*uNight,led);
       #include <opaque_fragment>
       `)});const M=new fe(new de(u,n),x,e.length);M.name="Harbour line · route panel",M.instanceMatrix.setUsage(Ze),M.frustumCulled=!1,s.add(M),h.push({fixture:M,pose:new ee().makeRotationY(m).setPosition(v,b,k)})}d(a,2.28,3,-Math.PI/2,-5.528,2.64,0),d(i,2.11,.49,Math.PI/2,5.56,2.62,0),d(r,6.83,.41,0,-1.26,2.62,1.297),d(r,6.83,.41,Math.PI,-1.26,2.62,-1.297);const l=new ee;return()=>{for(const{fixture:f,pose:u}of h)e.forEach((n,m)=>f.setMatrixAt(m,l.multiplyMatrices(n,u))),f.instanceMatrix.needsUpdate=!0}}function nc(){const s=[],e=[],t=[-2.225,-2.194,-2.114,-1.924,-1.78,-.94,-.55,-.02,.48,1.06,1.923,2.074,2.181,2.218];for(const i of[-1.425,1.483])for(let r=0;r<=16;r++)t.push(i+.365*Math.cos(r*Math.PI/16));t.sort((i,r)=>i-r);let o=0;for(let i=0;i<t.length;i++){const r=t[i],h=Math.min(Math.abs(r-1.483),Math.abs(r+1.425)),d=Math.sqrt(Math.max(0,.365**2-h**2)),l=X.smoothstep(Math.abs(r),1.97,2.24),f=.472+d*1.095,u=1.16-.047*l-.076*X.smoothstep(r,.96,2.21),n=.916-.094*l+.021*d,m=[[f-.01,-n+.064],[f+.014,-n+.012],[f+.048,-n],[.962,-n-.001],[u-.072,-n+.012],[u-.035,-n+.043],[u-.008,-n+.112],[u+.018,-.48],[u+.029,0],[u+.018,.48],[u-.008,n-.112],[u-.035,n-.043],[u-.072,n-.012],[.962,n+.001],[f+.048,n],[f+.014,n-.012],[f-.01,n-.064]];o=m.length;for(const[v,b]of m)s.push(r,v,b);if(i>0)for(let v=0;v<o;v++){const b=(i-1)*o+v,k=(i-1)*o+(v+1)%o;e.push(b,k,b+o,k,k+o,b+o)}}for(let i=1;i<o-1;i++){const r=(t.length-1)*o;e.push(0,i+1,i,r,r+i,r+i+1)}const a=new De;return a.setAttribute("position",new ze(s,3)),a.setIndex(e),a.computeVertexNormals(),a}function _a(s,e,t,o=!1){const a=new je({clippingPlanes:[s],specular:o?5333878:7567738,shininess:o?120:78});return a.customProgramCacheKey=()=>o?"coach-glazing":"clearcoat",a.onBeforeCompile=i=>{const{uRain:r,uNight:h,uSkyTop:d,uSkyBase:l,skyNoise:f,hydro:u}=e.u;Object.assign(i.uniforms,{uRain:r,uNight:h,uSkyTop:d,uSkyBase:l,skyNoise:f,hydro:u,streetCube:t?.sky??{value:null}}),i.vertexShader=`varying float busPanel,deck; varying vec3 panel,toPassenger;
`+i.vertexShader.replace("#include <begin_vertex>",`#include <begin_vertex>
 panel=position;busPanel=step(6.,length(instanceMatrix[0].xyz)); deck=step(2.6,instanceMatrix[3].y); vec3 rel=normalize(cameraPosition-instanceMatrix[3].xyz); toPassenger=vec3(dot(normalize(instanceMatrix[0].xyz),rel),rel.y,dot(normalize(instanceMatrix[2].xyz),rel));`),i.fragmentShader=`
     uniform samplerCube streetCube;
     uniform sampler2D skyNoise,hydro;
     varying float busPanel,deck;
     varying vec3 toPassenger;
     uniform vec3 uSkyTop,uSkyBase;
     uniform float uRain,uNight;
     varying vec3 panel;
   `+i.fragmentShader.replace("#include <opaque_fragment>",`
      vec3 surf=inverseTransformDirection(normal,viewMatrix);
      vec3 dir=inverseTransformDirection(normalize(vViewPosition),viewMatrix);
      vec3 ray=reflect(-dir,surf);
      float upg=abs(surf.y);
      vec2 panelUv=vec2(panel.x+panel.z*.46,panel.y);
      vec3 beads=texture2D(hydro,panelUv*vec2(1.18+.76*busPanel,1.14)).rgb;
      ray.xy+=.006*(beads.rg-.5)*uRain;
      vec3 reflected=textureCube(streetCube,ray).rgb;
      vec3 sky=mix(uSkyBase,uSkyTop,smoothstep(.0,1.,ray.y));
      reflected=mix(reflected,sky,.18+.24*smoothstep(-.025,.63,ray.y));
      float fres=pow(1.-abs(dot(dir,surf)),3.);
      float rainGlints=texture2D(skyNoise,panel.xz*.371+panel.yy*.48).r;
      float coat=${o?"(.39+.465*fres)":"(.141+.46*fres)"}+.042*uRain;
      float edgeSky=smoothstep(-.34,.33,ray.y);
      reflected*=mix(vec3(.46,.55,.62),vec3(1.1,1.15,1.18),edgeSky);
      outgoingLight=mix(outgoingLight,reflected,clamp(coat,.0,.96));
      outgoingLight+=vec3(.092,.109,.139)*pow(max(0.,1.-abs(ray.y-.21)),27.)*(.23+.72*fres);
      float wash=smoothstep(.46,.74,beads.g*.62+.36*beads.b);
      outgoingLight*=1.-.09*wash*(1.-upg);
      outgoingLight+=uRain*smoothstep(.91,.99,rainGlints)*(.126+.089*fres)*sky;
      ${o?`
        if(busPanel>.5){
          // Three depths behind the laminated glass. Different parallax
          // for the far windows, seated travellers and the handrails.
          float side=1.-smoothstep(.46,.498,abs(panel.x));
          float windowX=panel.x*11.045;
          vec2 slope=toPassenger.xy/max(.36,abs(toPassenger.z));
          vec2 farRow=vec2(windowX,panel.y*1.1)-slope*2.06;
          vec2 nearRow=vec2(windowX,panel.y*1.1)-slope*.32;
          vec2 railRow=vec2(windowX,panel.y*1.1)-slope*.157;
          vec3 inner=mix(vec3(.021,.053,.081),vec3(.047,.06,.076),uNight);
          float panelFrame=smoothstep(.035,.058,abs(fract(farRow.x+.5)-.5));
          float farOpening=(1.-smoothstep(.38,.48,abs(farRow.y)))*panelFrame;
          inner=mix(inner,vec3(.095,.184,.222)*(1.-.89*uNight),farOpening);
          float downlight=exp(-32.*abs(farRow.y-.401));
          vec3 warm=mix(vec3(.95,.82,.61),vec3(.78,.89,.92),deck);
          inner+=warm*(.014+.47*uNight)*downlight;
          inner+=warm*(.021+.18*uNight)*smoothstep(-.39,.41,panel.y);
          float across=nearRow.x*1.18+deck*.323;
          float seat=fract(across)-.5;
          float pick=fract(sin(floor(across)*47.538+deck*76.19)*643.12);
          float seated=step(.22,pick)*step(abs(nearRow.x),4.81);
          vec2 head=vec2(seat-.046,nearRow.y+.132-pick*.14);
          float face=1.-smoothstep(.099,.126,length(head*vec2(.95,.89)));
          float body=1.-smoothstep(.22,.262,length((head+vec2(.047,.452))*vec2(1.,.66)));
          float seatBack=(1.-smoothstep(-.17,-.12,nearRow.y))*(1.-smoothstep(.074,.112,abs(seat+.244)));
          vec3 shape=mix(vec3(.014,.021,.029),vec3(.14,.079,.044),.67*face*(1.-smoothstep(-.031,.042,head.y-.66*head.x)));
          inner=mix(inner,shape,max(seated*max(face,body),seatBack));
          float pole=1.-smoothstep(.012,.024,abs(fract(railRow.x*.5+.491)-.5));
          float rail=1.-smoothstep(.012,.023,abs(railRow.y-.238));
          float hookX=fract(railRow.x*2.12)-.5;
          float hook=1.-smoothstep(.009,.023,abs(length(vec2(hookX*.48,railRow.y-.164))-.049));
          inner=mix(inner,vec3(.45,.27,.048)*(.57+.57*uNight),.84*max(max(rail,pole),hook*(1.-deck)));
          float blend=mix(.19,.63+.17*uNight,side)*(1.-.62*fres);
          outgoingLight=mix(outgoingLight,inner,blend);
          outgoingLight+=warm*(.017+.47*uNight)*exp(-51.*abs(panel.y-.389));
          outgoingLight*=.39+.61*(1.-smoothstep(.425,.486,abs(panel.y)));
        }else{
          float silhouette=1.-smoothstep(.088,.13,length((panel.xy-vec2(.137,-.026))*vec2(2.7,1.32)));
          float seat=(1.-smoothstep(-.21,-.092,panel.y))*(1.-smoothstep(.106,.147,abs(panel.x-.089)));
          outgoingLight=mix(outgoingLight,vec3(.014,.023,.031),(.23+.21*uNight)*max(seat,silhouette)*(1.-fres));
          outgoingLight*=.82+.19*pow(abs(panel.y)*1.8,2.);
        }
        float top=smoothstep(.31,.47,panel.y);
        float sill=1.-smoothstep(-.36,-.22,panel.y);
        outgoingLight*=1.-.17*top-.37*sill;
        outgoingLight+=vec3(.014,.026,.039)*(.38+uNight);
      `:""}
      #include <opaque_fragment>
   `)},a}function ic(){const s=[],e=[],t=[[-.53,.94,.88],[-.48,.99,.93],[-.39,.995,.94],[-.2,.92,.84],[.03,.885,.847],[.31,.945,.91],[.418,.91,.98],[.486,.86,1],[.528,.68,.84],[.584,.48,.37],[.59,0,0]];for(const[a,[i,r,h]]of t.entries())for(let d=0;d<14;d++){const l=d*2*Math.PI/14;if(s.push(Math.cos(l)*r,i,Math.sin(l)*h),!a)continue;const f=(a-1)*14+d,u=(a-1)*14+(d+1)%14;e.push(f,f+14,u,u,f+14,u+14)}const o=new De;return o.setAttribute("position",new ze(s,3)),o.setIndex(e),o.computeVertexNormals(),o}const ha=8,rc=1.254,cc=.677,fa=Math.PI*2/ha;function ua(s,e,t){const o=Math.sin(t*Math.PI)**2,a=Math.sin(e*1.186)/Math.sin(1.186),i=cc*a*(1-.052*a*o),r=rc-.295*(1-Math.cos(e*1.186))/(1-Math.cos(1.186))+.018*o*a-.014*o*e**6;return[Math.cos(s)*i,r,Math.sin(s)*i]}function lc(){const s=[],e=[],t=[],o=[],a=[0,.23,.46,.63,.79,.93,.985,1];for(let h=0;h<ha;h++){const d=s.length/3;for(let l=0;l<a.length;l++)for(let f=0;f<=6;f++){const u=f/6,n=a[l],m=ua((h+u)*fa,n,u);s.push(...m),t.push(u,n);const v=(.91+.09*Math.sin(Math.PI*u))*(h%2?.92:1);if(o.push(v,v,v),f&&l){const b=d+l*7+f;l>1&&e.push(b-8,b-7,b-1),e.push(b-1,b-7,b)}}}const i=new De;i.setAttribute("position",new ze(s,3)),i.setAttribute("uv",new ze(t,2)),i.setAttribute("color",new ze(o,3)),i.setIndex(e),i.computeVertexNormals();const r=i.getAttribute("normal");for(let h=0;h<r.count;h++)h%56<7&&r.setXYZ(h,0,1,0);return i}function dc(s,e){const t=new je({clippingPlanes:[s],vertexColors:!0,shininess:54,specular:4744057,side:Ce});return t.customProgramCacheKey=()=>"rainCloth/v3",t.onBeforeCompile=o=>{o.uniforms.uClock=e.u.uClock,o.uniforms.uRain=e.u.uRain,o.uniforms.hydro=e.u.hydro,o.vertexShader=`varying vec2 panel; varying float stitch; 
`+o.vertexShader.replace("#include <begin_vertex>",`#include <begin_vertex>
 panel=uv;stitch=fract(float(gl_InstanceID)*.618034);`),o.fragmentShader=`varying vec2 panel; varying float stitch; uniform sampler2D hydro;uniform float uClock,uRain;
`+o.fragmentShader.replace("#include <color_fragment>",`
     #include <color_fragment>
     float x=panel.x, r=panel.y;
     float far=1.-smoothstep(.026,.114,fwidth(r));
     float seam=1.-smoothstep(.0,.023,min(x,1.-x));
     float edge=smoothstep(.978,.995,r);
     float stripe=step(.58,stitch)*(1.-smoothstep(.009,.013,abs(r-.908)));
     float w=clamp((.39*seam+.86*edge+.72*stripe)*far,0.,1.);
     diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.71,.84,.86),w);
     vec2 folds=vec2(x*.85,1.54*r)+stitch;
     vec4 weave=texture2D(hydro,folds*3.3);
     vec4 rivulet=texture2D(hydro,vec2(folds.x*1.9+.028*weave.g,folds.y*.115-uClock*.177));
     float trail=smoothstep(.61,.88,rivulet.r+.16*rivulet.b);
     vec2 drip=vec2(x*26.+.21*rivulet.r,r*7.-uClock*(1.26+stitch+1.37*trail)+stitch*17.);
     vec3 cell=texture2D(hydro,(floor(drip)+.5)*.183).rgb;
     vec2 drop=(fract(drip)-.5+vec2(.43,.27)*(cell.xy-.5))*vec2(1.36,.69);
     float bead=length(drop);
     float water=(1.-smoothstep(.0,.067+.105*cell.g,bead))*smoothstep(.22,.66,cell.r)*far*r*uRain;
     float rib=exp(-32.*abs(x-.047))+.6*exp(-27.*abs(.953-x));
     diffuseColor.rgb*=.941+.115*weave.r-.13*trail*r-.078*rib;
     diffuseColor.rgb+=vec3(.37,.49,.60)*water*(.65+2.*drop.y);
     diffuseColor.rgb+=vec3(.016,.022,.030)*uRain;
   `).replace("#include <normal_fragment_maps>",`
      #include <normal_fragment_maps>
      normal=normalize(normal+vec3((rivulet.rg-.5)*.067*far+drop*water*2.9,.0));
   `)},t}function hc(s,e){const t=[],o=[],a=[];for(let h=0;h<16;h++){const d=h%8,l=d*fa,f=ua(l,1,0);for(let n=0;n<4;n++)t.push(...f),a.push(n%2-.5,Math.floor(n/2)-.5,h,d);const u=h*4;o.push(u,u+1,u+2,u+1,u+3,u+2)}const i=new De;i.setAttribute("position",new ze(t,3)),i.setAttribute("phase",new ze(a,4)),i.setIndex(o);const r=new ce({uniforms:e.u,clippingPlanes:[s],clipping:!0,transparent:!0,depthWrite:!1,vertexShader:`
     #include <clipping_planes_pars_vertex>
     attribute vec4 phase;
     uniform float uClock,uRain,uNight;
     varying float a;
     varying vec2 q;
     void main(){
       float n=float(gl_InstanceID)*.713+phase.z*.31417;
       float f=fract(sin(17.13*n+.1)*354.35);
       float time=uClock*(1.16+f*.85+uRain*.69)+n;
       float keep=fract(7.612*floor(time)+f*18.73);
       float age=fract(time)*.469;
       vec4 start=modelMatrix*instanceMatrix*vec4(position,1.);
       vec3 radial=normalize((modelMatrix*instanceMatrix*vec4(position.x,0.,position.z,0.)).xyz);
       start.xyz+=radial*(.013+age*(.14+.21*keep));
       start.x+=age*age*.54;
       start.y-=.013+age*(.19+age*4.905);
       vec4 mvPosition=viewMatrix*start;
       q=phase.xy*2.;
       mvPosition.xy+=phase.xy*vec2(.0064+.0032*f,.012+.13*age);
       gl_Position=projectionMatrix*mvPosition;
       a=(1.-smoothstep(.13,.46,age))*step(keep,.22+.5*uRain)*(.24+.53*f)*(1.-.35*uNight);
       #include <clipping_planes_vertex>
     }`,fragmentShader:`
    #include <clipping_planes_pars_fragment>
    varying float a;
    varying vec2 q;
    void main(){
      #include <clipping_planes_fragment>
      gl_FragColor=vec4(.68,.81,.95,a*(1.-smoothstep(.02,1.,dot(q,q))));
      #include <colorspace_fragment>
    }`});return{geo:i,mat:r}}function fc(){const s=[],e=[],t=new G,o=new G,a=new G;function i(d,l,f,u=4){t.set(l[0]-d[0],l[1]-d[1],l[2]-d[2]).normalize(),o.set(0,Math.abs(t.y)<.95?1:0,Math.abs(t.y)<.95?0:1).cross(t).normalize(),a.crossVectors(t,o);const n=s.length/3;for(const m of[d,l])for(let v=0;v<u;v++){const b=f*Math.cos(v*2*Math.PI/u),k=f*Math.sin(v*2*Math.PI/u);s.push(m[0]+o.x*b+a.x*k,m[1]+o.y*b+a.y*k,m[2]+o.z*b+a.z*k)}for(let m=0;m<u;m++){const v=n+m,b=n+(m+1)%u;e.push(v,b,v+u,v+u,b,b+u)}}const r=(d,l)=>{const f=ua(d,l,0);return[f[0],f[1]-.012,f[2]]};for(let d=0;d<ha;d++){const l=d*fa;for(let u=0;u<5;u++)i(r(l,u*.2),r(l,(u+1)*.2),.0045);i([0,.876,0],r(l,.4),.005);const f=r(l,1);i(f,[f[0]*1.022,f[1]-.011,f[2]*1.022],.009)}i([0,.084,0],[0,1.279,0],.0107,8),i([0,.809,0],[0,.911,0],.022,8),i([0,1.23,0],[0,1.316,0],.0195,8);const h=new De;return h.setAttribute("position",new ze(s,3)),h.setIndex(e),h.computeVertexNormals(),h}function uc(){const s=[new G(0,.115,0),new G(0,0,0),new G(0,-.079,0)];for(let e=1;e<=9;e++){const t=e*Math.PI/9;s.push(new G(.054*(1-Math.cos(t)),-.079-.054*Math.sin(t),0))}return s.push(new G(.108,-.047,0)),new Za(new ta(s),16,.015,7,!1)}const Ia=["#15689e","#aa303c","#183b68","#ed992e","#394b60","#138773","#eadfd0","#345476","#424c74","#8052a5","#df5c37","#28354a"];function pc(s,e){return{matrix:new ee,shade:e?"#e99022":Ia[s%Ia.length],size:e?1.084:.908+s%7*.032,staff:e}}const ts=new ee,mc=new ea;function Da(s,e,t,o,a,i,r){const h=(s.staff?.267:.139)+.021*i+.045*Math.sin(2.21*a+r)+.016*Math.cos(o),d=-.052+.021*Math.sin(o+.7)+.023*Math.sin(1.65*a+r);s.staff?ts.makeRotationZ(-t).setPosition(.144,-.563,.005):ts.makeRotationZ(-t).setPosition(.016,-.268,-.007),s.matrix.multiplyMatrices(e,ts),s.matrix.multiply(ts.makeRotationFromEuler(mc.set(d,.063*Math.sin(a*.93+r),h)))}function tt(s,e,t,o,a=10){const r=[],h=[];t.forEach(([f,u,n,m],v)=>{for(let b=0;b<24;b++){const k=b*2*Math.PI/24;if(r.push(Math.cos(k)*u+(m||0),f,Math.sin(k)*n),!v)continue;const x=(v-1)*24+b,M=(v-1)*24+(b+1)%24;h.push(x,x+24,M,M,x+24,M+24)}});const d=new De;d.setAttribute("position",new ze(r,3)),d.setIndex(h),d.computeVertexNormals();const l=new ae(d,new je({color:o,shininess:a,specular:1778222,side:Ce,clippingPlanes:[e]}));l.receiveShadow=!0,s.root.add(l)}function gc(s,e,t,o){const a="#ffb41f",i="#18314b",r="#101827",h="#273b51",d="#493729",l="#d6f2eb",f="#bc8466",u="#975947",n="#211e23",m="#2267a3",v=(k,x)=>{const M=new qe(e,!1);x(M);const z=M.finish();z.matrix=k,z.matrixAutoUpdate=!1,z.onBeforeRender=()=>{z.matrixWorldNeedsUpdate=!0},s.add(z)};v(o.root,k=>{const x=k.box.bind(k),M=(y,g,p,w,S,j,N)=>k.shape("ball",y,g,p,w,S,j,N);tt(k,e,[[.79,.052,.1],[.81,.118,.16],[.91,.134,.169],[1.05,.125,.146]],h),tt(k,e,[[.92,.12,.161],[.94,.135,.17],[1.12,.116,.148],[1.29,.135,.182,.01],[1.383,.122,.203],[1.423,.1,.172],[1.48,.064,.086],[1.48,0,0]],i),tt(k,e,[[.948,.147,.182],[.972,.144,.178],[1.13,.129,.166],[1.306,.147,.202,.013],[1.396,.134,.193],[1.458,.089,.122]],a);for(const y of[1.047,1.115])tt(k,e,[[y,.143,.18],[y+.042,.139,.177]],l,55);k.cyl(.003,1.492,0,.067,.126,f,!0),k.cyl(0,1.455,0,.096,.075,i,!0),k.cyl(.001,1.487,0,.091,.015,m,!0),x(.154,1.226,0,.012,.32,.012,i),x(.144,1.071,0,.009,.214,.014,i);for(const y of[-1,1])k.beam([.106,1.411,y*.09],[.128,1.158,y*.09],.038,l,"std",!0),k.beam([-.11,1.411,y*.09],[-.125,1.158,y*.09],.038,l,"std",!0),x(.14,1.283,y*.085,.024,.094,.083,i),x(.155,1.292,y*.085,.003,.058,.067,m),x(.156,1.3,y*.085,.006,.025,.049,l),k.beam([.106,1.375,y*.137],[0,1.44,y*.14],.028,r,"std",!0),k.beam([-.158,1.37,y*.11],[0,1.44,y*.14],.031,r,"std",!0),x(-.172,1.251,.135*y,.127,.264,.04,i),x(-.187,1.22,.151*y,.062,.142,.018,m),x(.005,.94,y*.17,.103,.09,.046,r);const z=(y,g,p,w,S,j,N)=>{const C=new je({color:N,clippingPlanes:[e],specular:2241089,shininess:17}),P=new ae(new qt(p,w,S,3,j),C);P.position.set(y,g,0),P.receiveShadow=!0,k.root.add(P)};z(-.187,1.237,.157,.341,.286,.048,r),z(-.242,1.223,.094,.29,.259,.037,i),z(-.282,1.194,.037,.149,.218,.018,m);for(const y of[-1,1])k.beam([-.268,1.329,.087*y],[-.292,1.11,.1*y],.0063,"#6f8489"),k.beam([-.225,1.374,.063*y],[-.181,1.431,.042*y],.0119,r),x(-.304,1.244,.094*y,.009,.042,.014,"#96a3a3"),x(-.303,1.157,.037*y,.006,.011,.061,"#153654");k.beam([-.181,1.431,.042],[-.181,1.431,-.042],.012,r),x(-.279,1.331,0,.019,.033,.225,l),typeof document<"u"&&k.sign(-.301,1.21,0,.161,.042,"WATER","#2267a3","#ebffff",-Math.PI/2),x(.142,1.318,.113,.051,.102,.067,r),k.cyl(.13,1.41,.128,.008,.098,r),x(.17,1.34,.113,.011,.016,.05,"#49ddca"),tt(k,e,[[1.502,.019,.043,.067],[1.527,.067,.07,.034],[1.562,.085,.089,.026],[1.616,.096,.096,.021],[1.648,.103,.098,.019],[1.721,.101,.097,.018],[1.765,.065,.07],[1.782,0,0]],f),M(-.039,1.678,0,.082,.112,.107,n),M(.122,1.61,0,.014,.026,.017,f),M(.129,1.598,0,.012,.012,.017,f),M(.111,1.567,0,.008,.006,.032,u);for(const y of[-1,1])M(0,1.61,.097*y,.022,.036,.013,f),M(.101,1.641,.045*y,.014,.008,.018,n),M(.101,1.662,.047*y,.012,.006,.026,n),M(-.008,1.659,.087*y,.04,.053,.015,n),k.beam([-.035,1.705,.1*y],[.04,1.534,.077*y],.0075,i),k.beam([.044,1.518,.07*y],[.062,1.503,0],.0075,i),x(0,1.704,.113*y,.08,.016,.009,l);M(.031,1.71,0,.163,.015,.136,"#ffbe10"),M(.005,1.719,0,.141,.113,.126,"#ffce29"),M(.023,1.727,0,.115,.11,.045,"#f5a913");for(const y of[-1,1]){M(.019,1.733,.049*y,.105,.094,.016,"#f2af1f");for(let g=0;g<3;g++)x(-.06+.027*g,1.766,.112*y,.018,.01,.009,"#8c611c");x(-.098,1.68,.046*y,.046,.014,.058,r)}x(.139,1.75,0,.012,.039,.058,i),x(.147,1.75,0,.008,.027,.037,l)});for(let k=0;k<2;k++){const x=k*2-1;v(o.legs[k],M=>{tt(M,e,[[-.428,.069,.063],[-.364,.085,.076],[-.254,.087,.081],[-.115,.097,.09],[.01,.102,.09],[.05,.084,.081]],h),M.box(-.023,-.221,x*.081,.117,.133,.025,i),M.box(-.022,-.168,x*.094,.131,.034,.012,m),M.shape("ball",.054,-.413,0,.046,.087,.056,r)}),v(o.calves[k],M=>{tt(M,e,[[-.39,.066,.062],[-.313,.066,.065],[-.224,.07,.063,-.006],[-.147,.078,.073,-.012],[-.088,.08,.071,-.003],[.039,.069,.067]],h),M.cyl(0,-.269,0,.073,.018,l),M.cyl(0,-.348,0,.075,.089,d)}),v(o.ankles[k],M=>{M.shape("ball",.056,.006,0,.146,.064,.073,d),M.shape("ball",.072,-.039,0,.149,.023,.075,r),M.cyl(.004,.056,0,.074,.109,d);for(let z=0;z<3;z++)M.box(.068+.021*z,.072-.011*z,0,.008,.009,.083,"#b58759")}),v(o.arms[k],M=>{M.shape("ball",0,-.018,0,.08,.088,.083,i),tt(M,e,[[-.314,.061,.054],[-.18,.075,.066],[-.12,.087,.074],[0,.084,.078]],i),M.cyl(0,-.115,0,.085,.043,m),M.cyl(0,-.161,0,.078,.012,l),M.shape("ball",0,-.31,0,.06,.063,.059,i),M.beam([0,-.298,0],[.122,-.54,x*.005],.056,i),M.beam([.085,-.48,0],[.108,-.525,0],.058,a),M.shape("ball",.133,-.568,0,.043,.066,.038,r,0,"std",0,.32),M.shape("ball",.17,-.559,-x*.012,.021,.034,.02,r)})}const b=new tn("#ffdcac",0,6,2);return s.add(b),k=>{b.intensity=k?2.1+8*t.u.uNight.value:0,b.position.setFromMatrixPosition(o.root),b.position.z-=1.2,b.position.y+=2.6}}const Pt=[[1,0],[0,1],[-1,0],[0,-1]],yt=2.72,Ot=15.4,cs=s=>s<=0?0:s>=1?1:s*s*(3-2*s),at=[],Ys=(s,e,t)=>4*(s+4*e)+t,Io=(s,e,t)=>({x:s,z:e,heading:t*Math.PI/2});for(let s=0;s<3;s++)for(let e=0;e<4;e++)for(let t=0;t<4;t++){const[o,a]=Pt[t];at.push({key:Ys(e,s,t),i:e,j:s,direction:t,stop:Io(me[e]-Ot*o+yt*a,ye[s]-Ot*a-yt*o,t)})}function Ns(s,e){const{i:t,j:o,direction:a}=s,[i,r]=Pt[a],h=(a+e+4)%4,[d,l]=Pt[h],f=me[t],u=ye[o],n=at[Ys(t+d,o+l,h)],m=s.stop,v=t+d>=0&&t+d<4&&o+l>=0&&o+l<3,b=e===-1?6.45:e===1?11.3:0,k=Ot+e*yt-b,x=b*Math.PI/2,M=P=>{if(P<=k)return Io(m.x+i*P,m.z+r*P,a);const L=P-k,I=b?Math.min(Math.PI/2,L/b):0,_=k+Math.sin(I)*b,R=(1-Math.cos(I))*b+Math.max(0,L-x);return{x:m.x+i*_+d*R,z:m.z+r*_+l*R,heading:a*Math.PI/2+e*I}};if(v){const P=M(k+x),L=(n.stop.x-P.x)*d+(n.stop.z-P.z)*l;return{from:s,to:n,turn:e,length:k+x+L,at:M,exit:h}}const z=at[Ys(t,o,(h+2)%4)],y=h%2?29.5:31.8,g=4.68,p=M(k+x),w=y-((p.x-f)*d+(p.z-u)*l),S=k+x+w,j=y-Ot,N=S+Math.PI*g+j;function C(P){if(P<k+x)return M(P);const L=P-S>Math.PI*g,I=L?y-(P-S-Math.PI*g):y+P-S;if(P<S||L){const A=(I-Ot)/j,D=yt+(g-yt)*cs(A),q=A<=0||A>=1?0:6*(g-yt)*A*(1-A)/j,W=L?-1:1;return{x:f+d*I+W*l*D,z:u+l*I-W*d*D,heading:h*Math.PI/2+(L?Math.PI:0)-W*Math.atan(q)}}const _=(P-S)/g,R=y+g*Math.sin(_),T=g*Math.cos(_);return{x:f+d*R+l*T,z:u+l*R-d*T,heading:h*Math.PI/2+_}}return{from:s,to:z,turn:e,at:C,length:N,exit:h}}const vc=at.map(s=>[Ns(s,0),Ns(s,-1),Ns(s,1)]);function xc(s,e,t=s.length){let o=0;for(let a=0;a<=Math.ceil(t);a++){const i=s.at(Math.min(a,t)),r=-Math.sin(i.heading),h=Math.cos(i.heading);o=Math.max(o,e.sample(i.x,i.z),e.sample(i.x+r,i.z+h),e.sample(i.x-r,i.z-h))}return o}function yc(s){const e=[];for(const t of ye)for(const o of me){let a=0;for(const i of[-8.37,8.37])for(let r=-7;r<=7;r++)a=Math.max(a,s.sample(o+i,t+r),s.sample(o+r,t+i));e.push(a>=.027||!!s.blocked?.[e.length])}return e}function Do(s,e){const t=(s+e)%2;return{axis:t,sign:s%2*2-1,centre:(t?8:1)+14*((s+2*e)%3)}}function bc(s,e){if(!s.turn)return!1;const{i:t,j:o}=s.from,a=Do(t,o);return e%2!==a.axis||Pt[s.exit][1-a.axis]!==a.sign?!1:(e*7+1-a.centre)%42===0}const La=()=>({drivers:0,slow:0,detours:0,held:0,moves:0,closed:0,crossings:0,queued:0,waiting:0,joining:0,longest:0,released:0}),Xe=s=>{const[e,t]=Pt[s.direction];return s.i-e>=0&&s.i-e<4&&s.j-t>=0&&s.j-t<3},ss=(s,e)=>{const[t,o]=Pt[s.direction];return{x:s.stop.x-e*t,z:s.stop.z-e*o,heading:s.stop.heading}},st=(s,e)=>!!e.blocked?.[s.i+4*s.j]||e.sample(me[s.i],ye[s.j])>=e.closed,Ta=s=>s%10===3?5.59:2.34,Ea=(s,e)=>s.half+e.half+1.93,Fa=(s,e,t)=>e+t<=(Xe(s)?36:14.02);class wc{drivers=[];stats=La();phase=-1;last=-1;previous;episode="";crossing=[];reset(){this.phase=-1,this.previous=void 0,this.drivers=[],this.stats=La(),this.last=-1,this.crossing=[]}lanes(){const e=at.map(()=>[]);for(const t of this.drivers)t.trip||e[t.node.key].push(t);for(const t of e)t.sort((o,a)=>o.back-a.back);return e}spawn(e,t,o,a){const i=this.drivers.length,r={id:i,half:Ta(i),node:e,back:t,pose:ss(e,o),waiting:0,odometer:0,distance:0};return o>t&&(r.roll={from:o,started:a,duration:Math.sqrt((o-t)*2/1.46),arriving:!0}),this.drivers.push(r),r}enter(e,t,o){this.reset(),this.episode=t;const a=at.filter(d=>{if(!st(d,o))return d.direction<2==((d.i+d.j)%2===0);const l=d.i>=me.length/2,f=d.j>0&&(d.j===ye.length-1||d.i%2===0);return d.direction===(l?0:2)||d.direction===(f?1:3)});for(const d of a)this.spawn(d,0,0,e);const i=this.lanes(),r=[...a].sort((d,l)=>Number(st(l,o))-Number(st(d,o))),h=d=>{const l=i[d.key],f=l[l.length-1],u=Ta(this.drivers.length),n=f.back+f.half+u+1.93;if(this.drivers.length>=48||!Fa(d,n,u))return;const v=st(d,o)?Math.min(Xe(d)?1.66*l.length:.91,(Xe(d)?36:14)-n-u):0,b=f.roll?.from??f.back,k=Math.max(n,Math.min(n+v,Xe(d)?36-u:14-u));k-b<u+f.half+.45||l.push(this.spawn(d,n,k,e))};for(const d of r)st(d,o)&&h(d);for(let d=0;d<3;d++)for(const l of r)st(l,o)&&Xe(l)&&h(l);for(const d of r)Xe(d)&&i[d.key].length===1&&h(d);for(const d of r)!Xe(d)&&i[d.key].length===1&&h(d);for(const d of r)Xe(d)&&h(d);this.stats.drivers=this.drivers.length,this.phase=Math.floor((e+2.5)/7)-1}plan(e,t){const o=this.lanes(),a=new Map,i=new Set,r=new Set;for(let d=0;d<ye.length;d++)for(let l=0;l<me.length;l++)(t.blocked?.[l+4*d]||t.sample(me[l],ye[d])>=t.closed)&&r.add(l+4*d);this.stats.closed=r.size;const h=o.filter(d=>d.length&&d[0].node.direction%2===e%2);h.sort((d,l)=>l[0].waiting-d[0].waiting||l.length-d.length||d[0].id-l[0].id);for(const d of h){const l=d[0],f=l.node,u=f.i+4*f.j,n=a.get(u);let m=!1;const v=vc[f.key].map(p=>{const w=p.to,S=o[w.key],j=S.at(-1),N=j?j.back+Ea(j,l):0,C=!!j&&(!Xe(w)||!Fa(w,N,l.half)),P=r.has(w.i+4*w.j),L=p.length-N,I=xc(p,t,L),_=I>=t.closed||C;!p.turn&&(_||P)&&(m=!0);const R=P?p.turn||l.id%3!==0?1.22:.06:0,T=I/t.closed+Math.abs(p.turn)*.33+(p.turn===1?.05:0)+S.length*.23+R;return{link:p,depth:I,score:T,blocked:_,back:N,length:L}}).filter(p=>!p.blocked&&!i.has(p.link.to.key)&&!bc(p.link,e)&&(!n||!n.turn&&!p.link.turn));if(v.sort((p,w)=>p.score-w.score),!v.length||r.has(u)||i.has(f.key)||d.some(p=>p.roll)){for(const p of d)p.obstruction=m||r.has(u),p.waiting++;continue}const{link:b,depth:k,length:x,back:M}=v[0],y=4.96+1.52*cs((k-.005)/(t.closed-.005));(l.obstruction||l.waiting>=2)&&this.stats.released++,l.obstruction=!1,l.trip={link:b,detour:!!b.turn&&m,started:e*7-2.5+.39,duration:y,depth:k,length:x,back:M},l.waiting=0,a.set(u,b),i.add(f.key),i.add(b.to.key);let g=0;for(let p=1;p<d.length;p++){const w=d[p];p>1&&(g+=Ea(d[p-1],w)),w.roll={from:w.back,started:l.trip.started+.12*p,duration:Math.min(5.65,4.3+.17*p),arriving:!1},w.back=g,w.obstruction=!1,w.waiting=0}k>=.012&&this.stats.slow++,b.turn&&m&&this.stats.detours++,this.stats.moves++}}update(e,t,o){(!this.drivers.length||this.last>e||this.episode!==o||e-this.last>2)&&this.enter(e,o,t),this.last=e,this.previous!==t&&(this.crossing=yc(t),this.stats.crossings=this.crossing.filter(Boolean).length,this.stats.closed=at.filter(u=>u.direction===0&&st(u,t)).length,this.previous=t);const a=Math.floor((e+2.5)/7);for(const u of this.drivers)u.trip&&e>=u.trip.started+u.trip.duration&&(u.node=u.trip.link.to,u.back=u.trip.back,u.pose=ss(u.node,u.back),u.odometer+=u.trip.length,u.distance=u.odometer,u.trip=void 0),u.roll&&e>=u.roll.started+u.roll.duration&&(u.pose=ss(u.node,u.back),u.odometer+=u.roll.from-u.back,u.distance=u.odometer,u.roll=void 0);a!==this.phase&&(this.plan(a,t),this.phase=a);let i=0,r=0,h=0,d=0,l=0;const f=new Uint8Array(at.length);for(const u of this.drivers)if(u.trip){const{link:n,started:m,duration:v,length:b}=u.trip,k=b*cs((e-m)/v);u.distance=u.odometer+k,u.pose=n.at(k)}else if(u.roll){const{from:n,started:m,duration:v,arriving:b}=u.roll,k=Math.max(0,Math.min(1,(e-m)/v)),x=(n-u.back)*(b?1-(1-k)**2:cs(k));u.distance=u.odometer+x,u.pose=ss(u.node,n-x),l++}else if(r++,st(u.node,t)||u.waiting>0&&(u.obstruction||u.waiting>=2)){i++;const n=++f[u.node.key];d=Math.max(d,n),n===2&&(h+=2),n>2&&h++}return Object.assign(this.stats,{held:i,queued:h,waiting:r,joining:l,longest:d}),this.drivers}}function kc(s,e){const t=new de(1,1,20,9),o=new nt(new Float32Array(e*4),4).setUsage(Ze);t.setAttribute("hydraulics",o);const a=new ce({uniforms:s.u,transparent:!0,side:Ce,depthWrite:!1,vertexShader:`
   attribute vec4 hydraulics;
   varying vec3 p;
   varying vec2 st;
   varying vec4 state;
   uniform sampler2D hydro;
   uniform float uClock;
   void main(){
     float h=hydraulics.x;
     float outflow=hydraulics.y;
     float wake=hydraulics.z;
     float clock=uClock*clamp(.31+h*1.13,.34,.94);
     float key=hydraulics.w;
     float rear=uv.x,crossing=uv.y;
     float angle=crossing*2.64;
     float f=smoothstep(0.,.24,rear);
     float l=rear*(.83+.17*crossing);
     float arch=sin(pow(l,.61)*3.14159265);
     float crest=max(.0,arch)*(1.-.53*rear);
     vec4 wave=texture2D(hydro,vec2(rear*.85-clock*1.46+key,crossing*.25+clock*.81));
     vec4 surge=texture2D(hydro,vec2(rear*1.76-clock*2.31,crossing*.72+key));
     float swell=.16+wave.r*.96+.57*surge.g;
     float height=h*crest*(.87*sin(angle)+.15*crossing)*swell;
     float plume=.078+rear*.49+crest*(.45+.18*wave.r);
     float width=plume*(.55*crossing+.24*(1.-cos(angle)))*(.54+.73*wave.g);
     vec3 q=vec3(.162-wake*rear*(.67+.22*crossing+.09*surge.r),.002+height,
                 outflow*(width+.034*surge.g)+sign(outflow)*.033);
     p=(modelMatrix*instanceMatrix*vec4(q,1.)).xyz;
     st=uv;
     state=vec4(clock,key,smoothstep(.012,.218,h),h);
     gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
   }`,fragmentShader:`
   varying vec3 p;
   varying vec2 st;
   varying vec4 state;
   uniform float uNight,uRain;
   uniform sampler2D hydro;
   uniform vec3 uHaze,uSun,uSunDir,uSkyBase;
   void main(){
     vec2 q=vec2(st.x*1.24-state.x*1.41+state.y,st.y*.54+.16*state.x);
     vec4 water=texture2D(hydro,q);
     vec4 spray=texture2D(hydro,q*3.6+water.rg*.29);
     vec4 cells=texture2D(hydro,q*vec2(1.67,.61)+.093*spray.rg);
     float width=st.y,depth=st.x;
     float opacity=1.05-1.05*pow(width,2.)-.54*depth+.93*(water.r-.44)+.84*(spray.g-.5);
     opacity=smoothstep(.02,.71,opacity);
     opacity*=smoothstep(.0,.092,depth)*(1.-smoothstep(.39,1.,depth));
     opacity*=smoothstep(.0,.19,width)*(1.-smoothstep(.70,1.,width));
     if(opacity<.002)discard;
     vec3 n=normalize(cross(dFdx(p),dFdy(p)));
     vec3 view=normalize(cameraPosition-p);
     n=normalize(n+vec3(spray.g-.48,.43*(water.g-.51),spray.r-.5));
     vec3 r=reflect(-view,n);
     float fresnel=pow(1.-clamp(abs(dot(n,view)),0.,1.),3.);
     float glint=pow(clamp(dot(uSunDir,r),.0,1.),50.);
     vec3 foamTint=mix(uHaze,vec3(.73,.8,.83),.65)*(1.-.57*uNight)+.13*uSun;
     vec3 under=vec3(.055,.095,.102)*(1.-uNight*.76);
     vec3 c=mix(under,mix(uSkyBase,uHaze,.26),(.32+.68*fresnel)*smoothstep(-.5,.58,r.y));
     float bubbles=clamp(.51*water.b+.63*cells.b+.25*spray.r,0.,1.);
     float foam=smoothstep( .41,.83,bubbles)*(.35+.57*width)+.24*smoothstep(.54,.91,water.g);
     c=mix(c,foamTint,clamp(.1+foam,.0,.97));
     c+=uSun*glint*1.5;
     float a=opacity*(.27+.73*state.z)*(.61+.49*foam);
     gl_FragColor=vec4(c,min(.82,a));
     #include <colorspace_fragment>
   }`});a.forceSinglePass=!0;const i=new fe(t,a,e);i.instanceMatrix.setUsage(Ze),i.frustumCulled=!1,i.renderOrder=42,i.name="Tyre contact · breaking bow";const r=new fe(new de(1,1),new ce({uniforms:s.u,transparent:!0,depthWrite:!1,side:Ce,vertexShader:`
     attribute vec4 hydraulics;
     uniform float uClock;
     varying vec2 st;
     varying vec3 world;
     varying vec3 state;
     void main(){
       float x=uv.x,y=uv.y*2.-1.;
       float h=hydraulics.x;
       float len=hydraulics.z;
       vec3 q=vec3(.08-x*len*1.83,.003,y*(.21+abs(hydraulics.y)*x*1.68));
       world=(modelMatrix*instanceMatrix*vec4(q,1.)).xyz;
       state=vec3(hydraulics.w,uClock,smoothstep(.012,.30,h));
       gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
       st=vec2(x,y);
     }`,fragmentShader:`
     uniform sampler2D hydro;
     uniform vec3 uHaze;
     varying vec2 st;
     varying vec3 world,state;
     void main(){
       vec4 a=texture2D(hydro,world.xz*vec2(.41,.47)+.077*state.y);
       vec4 b=texture2D(hydro,world.zx*1.19+vec2(state.x,.16*state.y));
       float lane=abs(st.y+.24*(a.g-.5)+.127*(b.r-.5));
       float track=exp(-3.8*lane*lane);
       float ridge=exp(-64.*pow(abs(lane-.62),2.));
       float edge=smoothstep(0.,.15,st.x)*(1.-smoothstep(.13,.98,st.x));
       float foam=clamp((ridge+.51*track)*(.32+.56*a.g)*(.31+.83*b.b),0.,1.);
       vec3 c=mix(vec3(.018,.043,.062),uHaze*.73+.08,smoothstep(.17,.56,foam));
       gl_FragColor=vec4(c,(.07+.57*state.z)*edge*(.46*track+.68*foam));
       #include <colorspace_fragment>
     }`}),e);return r.material.forceSinglePass=!0,r.geometry.setAttribute("hydraulics",o),r.instanceMatrix=i.instanceMatrix,r.renderOrder=39,r.frustumCulled=!1,r.name="Disturbed wheel tracks",{wash:i,tracks:r,force:o}}const Mc=`
attribute vec4 originTime;
attribute vec4 velocitySpan;
attribute vec4 packet;
varying vec2 v;
varying vec4 state;
varying vec3 tint;
uniform float uClock,uNight;
uniform vec3 uSunDir,uSun,uHaze;
void main(){
  gl_Position=vec4(2.,2.,2.,1.);
  float age=uClock-originTime.w;
  float life=packet.x;
  if(age<0.||age>=life)return;
  float phase=age/life;
  float mist=step(.045,velocitySpan.w);
  vec3 velocity=velocitySpan.xyz;
  float drag=mix(.55,4.68,mist);
  float air=exp(-drag*age);
  float travel=(1.-air)/drag;
  vec3 world=originTime.xyz+velocity*travel;
  world.y-=mix(4.905,.21,mist)*age*age;
  velocity*=air;
  velocity.y-=mix(9.81,.42,mist)*age;
  float ground=world.y-originTime.y;
  if(ground<-.001)return;
  vec4 eye=viewMatrix*vec4(world,1.);
  float distanceToEye=-eye.z;
  if(distanceToEye<.06||distanceToEye>87.)return;
  vec3 heading=(viewMatrix*vec4(velocity,0.)).xyz;
  vec2 track=heading.xy-heading.z*eye.xy/eye.z;
  float magnitude=max(.0001,length(track));
  vec2 along=track/magnitude;
  // Maintain counterclockwise winding for the stretched droplet quad.
  vec2 across=vec2(along.y,-along.x);
  float width=velocitySpan.w;
  float spread=mix(1.,.31+1.22*sqrt(phase),mist);
  float radius=width*spread;
  float blur=mix(.005,.019,mist)*magnitude;
  float pixel=distanceToEye/(610.*projectionMatrix[1][1]);
  float opacity=min(1.,radius/max(.0001,pixel));
  radius=max(radius,pixel*.94);
  float lengthwise=mix(radius*.94+blur*.56,radius*1.36+.04,mist);
  v=uv*2.-1.;
  vec2 offset=along*lengthwise*v.y+across*radius*v.x;
  if(mist>.5)offset=vec2(radius*1.38*v.x,radius*v.y);
  eye.xy+=offset;
  gl_Position=projectionMatrix*eye;
  float soft=clamp(ground/max(.005,radius*.97),.0,1.);
  opacity*=smoothstep(.0,.063,phase)*(1.-smoothstep(.48,1.,phase));
  opacity*=1.-smoothstep(36.,86.,distanceToEye);
  opacity*=mix(.81,.115,mist)*packet.y;
  state=vec4(opacity,packet.z,phase,mist);
  if(mist>.5)state.x*=soft;
  vec3 view=normalize(cameraPosition-world);
  float scattering=pow(clamp(dot(-view,uSunDir),0.,1.),6.);
  vec3 ambient=mix(uHaze,vec3(.63,.70,.78),.34)*(1.-.52*uNight);
  tint=ambient*(.69+.39*packet.z)+uSun*(.12+.68*scattering);
  tint+=vec3(1.,.058,.009)*packet.w*(.25+.27*uNight)*(1.-phase);
}`,jc=`
varying vec2 v;
varying vec4 state;
varying vec3 tint;
uniform sampler2D hydro;
void main(){
  float d=dot(v,v);
  if(d>1.)discard;
  float opacity=state.x;
  vec3 c=tint;
  if(state.w>.5){
    vec2 uvw=v*.36+vec2(state.y,state.y*6.692+state.z*.12);
    vec4 a=texture2D(hydro,uvw);
    vec4 b=texture2D(hydro,uvw.yx*2.2+.25*a.rg+state.z*.13);
    float density=clamp((a.r*.68+b.g*.52-.26)*1.69,0.,1.);
    opacity*=density*(1.-smoothstep(.06,.83,d))*smoothstep(-.76,.07,v.y);
    c*=.86+.35*b.r;
  }else{
    // A bright rim, a narrow glint and a dark, transparent centre.
    float core=exp(-4.8*pow(abs(v.x+.22),1.67));
    opacity*=pow(max(0.,1.-d),1.32)*(.45+.75*core);
    c=c*(.35+.73*core)+vec3(.64,.76,.81)*core*smoothstep(.73,.99,state.y);
  }
  gl_FragColor=vec4(c,clamp(opacity,0.,.84));
  #include <colorspace_fragment>
}`;function Sc(s,e){const t=new Ja,o=new de(2,2);t.setIndex(o.index),t.setAttribute("position",o.attributes.position),t.setAttribute("uv",o.attributes.uv);const a=x=>{const M=new nt(new Float32Array(4*e),4).setUsage(Ze);return t.setAttribute(x,M),M},i=a("originTime"),r=a("velocitySpan"),h=a("packet"),d=new ce({uniforms:s.u,transparent:!0,depthWrite:!1,vertexShader:Mc,fragmentShader:jc}),l=new ae(t,d);l.name="Airborne water · mist and specular streaks",l.visible=!1,l.frustumCulled=!1,l.renderOrder=45;let f=0,u=0,n=0,m=0;function v(x,M,z,y,g,p,w,S,j,N,C,P){i.setXYZW(f,x,M,z,y),r.setXYZW(f,g,p,w,S),h.setXYZW(f,j,N,C,P),f=(f+1)%e,m=Math.max(m,y+j),n++,u=Math.min(e,u+1)}function b(x){if(n){const M=f-n;for(const z of[i,r,h])z.updateRanges.length>12&&z.clearUpdateRanges(),M<0?(z.addUpdateRange(Math.max(0,e+M)*4,Math.min(-M,e)*4),f>0&&z.addUpdateRange(0,f*4)):z.addUpdateRange(M*4,n*4),z.needsUpdate=!0;n=0}x>=m&&(u=f=0),t.instanceCount=u,l.visible=!!u}function k(){f=n=m=u=0,b(0)}return{object:l,release:v,commit:b,reset:k}}const qa=X.clamp;function zc(s){const e=new Pe;e.name="Wet tyres and stop lamps";const t=384,o=s.u,a=Ne(60871),{wash:i,tracks:r,force:h}=kc(s,t),d=Sc(s,32768);e.add(i,d.object,r);const l=new de(1.04,.54).rotateY(-Math.PI/2),f=new ce({uniforms:o,transparent:!0,blending:He,depthWrite:!1,vertexShader:"varying vec2 st;void main(){st=uv;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}",fragmentShader:`
     varying vec2 st;uniform float uNight;
     void main(){
       vec2 v=abs(st-.5);
       float core=(1.-smoothstep(.149,.185,v.x))*(1.-smoothstep(.06,.104,v.y));
       float a=core+.6*exp(-dot(v,v)*21.);
       gl_FragColor=vec4(1.,.018+.076*core,.007,a*(.84+.16*uNight));
       #include <colorspace_fragment>
     }`}),u=new fe(l,f,192);u.frustumCulled=!1,u.renderOrder=43;const n=new fe(new de(2.17,1.24).rotateX(-Math.PI/2),new ce({uniforms:o,transparent:!0,blending:He,depthWrite:!1,vertexShader:f.vertexShader,fragmentShader:`
      varying vec2 st;uniform float uWet,uNight;
      void main(){
        vec2 q=st-vec2(.69,.5);
        float a=exp(-q.x*q.x*6.-q.y*q.y*17.)*smoothstep(0.,.2,st.x)*(1.-smoothstep(.78,1.,st.x));
        gl_FragColor=vec4(.86,.013,.008,a*(.025+.125*uNight+.11*uWet));
        #include <colorspace_fragment>
      }`}),192);n.frustumCulled=!1,n.renderOrder=41,e.add(u,n);const m=new ee,v=new Float64Array(96),b=new Float64Array(96),k=new Float64Array(96),x=new Float64Array(t),M={contacts:0,braking:0,drops:0,largest:0,wetDepth:0,moving:0,street:0};let z=0,y=0,g=-1,p="";function w(S,j,N,C=""){const P=S-g,L=P<0||P>.35||g<0||p!==C;if(L&&(d.reset(),x.fill(0),k.fill(0)),!L&&P===0)return;const I=Math.max(0,o.uRain.value),_=o.uWet.value;z=y=0,M.braking=M.drops=M.largest=M.wetDepth=M.moving=M.street=0,g=S,p=C;let R=0;for(let T=0;T<j.length;T++){const A=j[T],D=A.matrix.elements;if(D[13]<-100){v[T]=b[T]=1e4,R+=A.wheels.length;continue}M.street++;const q=Math.hypot(D[12]-v[T],D[14]-b[T]),W=L||q>31*P+.22?0:q/P,B=W<.35||W<k[T]-1.45*P;if(v[T]=D[12],b[T]=D[14],k[T]=W,W>.45&&M.moving++,B){M.braking++;const O=A.bus?5.49:2.23;for(const F of[-1,1]){const H=F*(A.bus?1.24:.918)*.688,te=D[12]-D[0]*(O+.083)+D[8]*H,J=D[14]-D[2]*(O+.083)+D[10]*H;u.setMatrixAt(y,m.copy(A.matrix).setPosition(te,.936,J));const ge=.209+(N?.sample(te,J)??0);n.setMatrixAt(y++,m.setPosition(te-D[0]*.72,ge,J-D[2]*.72))}}if(W<=.45||!N&&!(I>0||_>.02)){R+=A.wheels.length;continue}for(const O of A.wheels){const F=R++,H=O.z<0?-1:1,te=D[12]+D[0]*O.x+D[8]*O.z,J=D[14]+D[2]*O.x+D[10]*O.z,ge=N?.sample(te,J)??0,K=N?0:X.smoothstep(.62*Math.sin(te*.273+J*.62)+.38*Math.cos(te*.89-J*.323),-.38,.71),ie=I*.00245*(.78+.22*Math.sin(te*.65+J*.91))+(N?0:_*46e-5+I*I*(.0011+.029*K*K)),se=Math.max(ge,ie);if(se<26e-5)continue;const Q=A.bus?1.14:1,ke=Math.min(1.25,W/12),Y=qa(Math.sqrt(se/.062)*ke*Q,0,1.24);if(Y<.022)continue;const oe=.007+.774*Y**1.31,be=H*(.062+1.12*Y),he=.14+Math.min(3.28,W*(.052+Y*.12)),pe=.154+ge;h.setXYZW(z,oe,be,he,F*.6811),i.setMatrixAt(z++,m.copy(A.matrix).setPosition(te,pe,J)),M.largest=Math.max(M.largest,oe),M.wetDepth=Math.max(M.wetDepth,se);const Ie=Math.min(P,.1),pt=qa(W/9.5,.08,1.4);x[F]+=Ie*pt*(44+419*Math.sqrt(Y));const Ke=Math.floor(x[F]);x[F]-=Ke;for(let rt=0;rt<Ke;rt++){const Je=(rt+a())/Ke*Ie,We=(a()-.56)*.18-W*Je,Qe=H*(.041+a()*.09),mt=te+Qe*D[8]+We*D[0],Rt=J+Qe*D[10]+We*D[2],Be=a()<.091,gt=a()<.19&&!Be,Xt=gt?W*(.76+.45*a()):W*(Be?.07+.37*a():.027+.56*a()),_t=(Be?.43+a()*.68:.37+.95*a())*Math.sqrt(19.62*oe),It=H*(.36+(gt?1.6:1.35)*(.5+2.26*a())*Math.sqrt(Y)),bs=Be?(.064+.216*Y)*(.55+a()):.0022+Math.pow(a(),1.54)*(.005+.006*Y),ws=Be?.24+a()*.43:Math.max(.06,.193*_t),ks=(Be?.5+.61*Y:.45+.67*a())*Math.min(1,Y*4.5),$t=O.x<0?B?.76:.24:0;d.release(mt,pe+.015,Rt,S-Je,D[0]*Xt+D[8]*It,_t,D[2]*Xt+D[10]*It,bs,ws,ks,a(),$t),M.drops++}}}M.contacts=z,r.count=i.count=z,r.visible=i.visible=z>0,u.count=n.count=y,u.visible=n.visible=y>0,z&&(h.needsUpdate=!0,i.instanceMatrix.needsUpdate=!0),y&&(u.instanceMatrix.needsUpdate=!0,n.instanceMatrix.needsUpdate=!0),d.commit(S)}return{root:e,stats:M,update:w}}function Cc(s,e,t){const o=new xe({clippingPlanes:[s],transparent:!0,depthWrite:!1,blending:t?He:Qa,polygonOffset:!0,polygonOffsetFactor:-1,polygonOffsetUnits:-1});return o.customProgramCacheKey=()=>t?"headlampSpread":"groundContact",o.onBeforeCompile=a=>{if(Object.assign(a.uniforms,e.u),t){a.vertexShader=`varying vec2 vLocal;
`+a.vertexShader.replace("#include <begin_vertex>",`#include <begin_vertex>
vLocal=position.xz;`),a.fragmentShader=`varying vec2 vLocal;uniform float uNight,uWet;uniform sampler2D hydro;
`+a.fragmentShader.replace("#include <opaque_fragment>",`
        float x=vLocal.x+.5;
        float lamps=abs(vLocal.y);
        float halfCone=.064+.43*x;
        float core=exp(-4.3*pow(lamps/halfCone,2.));
        float width=(1.-smoothstep(.0,halfCone,lamps));
        float strength=(.31*width+.72*core)*smoothstep(.0,.17,x)*(1.-smoothstep(.14,1.,x));
        strength*=.82+.42*texture2D(hydro,gl_FragCoord.xy*.0063).r;
        diffuseColor.a*=uNight*strength*(.45+.082*uWet);
        #include <opaque_fragment>`);return}a.vertexShader=`uniform vec3 uSunDir;varying vec2 relativeAt,shadowVector;varying float person;
`+a.vertexShader.replace("#include <begin_vertex>",`
      #include <begin_vertex>
      vec2 dims=vec2(length(instanceMatrix[0].xyz),length(instanceMatrix[2].xyz));
      vec2 dir=vec2(dot(instanceMatrix[0].xyz,uSunDir),dot(instanceMatrix[2].xyz,uSunDir))/dims;
      person=1.-step(1.32,dims.x);
      float h=mix(1.45,3.74,step(8.,dims.x))+.15*person;
      shadowVector=-dir*h/max(.32,uSunDir.y)/dims;
      relativeAt=position.xz*(vec2(1.)+abs(shadowVector))+.5*shadowVector;
      transformed.xz=relativeAt;
    `),a.fragmentShader=`varying vec2 relativeAt,shadowVector;varying float person;uniform float uNight,uRain;
`+a.fragmentShader.replace("#include <opaque_fragment>",`
      vec2 edge=vec2(.366,.319)-person*vec2(.21,.104);
      float ambient=length(max(abs(relativeAt)-edge*.72,vec2(.0)));
      float ao=(.71-.31*person)*(1.-smoothstep(.02,.20,ambient));
      float shade=0.;
      for(int i=0;i<8;i++){
        float at=float(i)/7.;
        vec2 xy=abs(relativeAt-at*shadowVector);
        vec2 silhouette=mix(edge,vec2(.146,.22)*(.867+.21*sin(3.14159*at)),person);
        float penumbra=mix(.036,.135,at);
        float light=smoothstep(-penumbra,penumbra,max(xy.x-silhouette.x,xy.y-silhouette.y));
        shade=max(shade,1.-light);
      }
      diffuseColor.a*=ao+(.54-.38*uRain)*(1.-uNight)*shade*(1.-ao);
      #include <opaque_fragment>
    `)},o}function Lo(s,e,t){const o=new Map,a=new Pe,i=new ee;function r(l,f,u,n,m,v=0,b=0){let k=o.get(f);k||o.set(f,k={parts:[]}),(f==="wheel"||f==="hub")&&(n=[n[0],n[2],n[1]]);const x=new ee().makeRotationFromEuler(new ea(v,0,b,"XYZ")).scale(new G(...n)).setPosition(...u),M=Math.max(...n);let z=1/0;f==="head"&&M<.094&&(z=M<.047?26:55),(f==="foot"||f==="sole")&&(z=51),(f==="rib"||f==="stick")&&(z=61),f==="runoff"&&(z=13),(f==="spoke"||f==="hub"||f==="tyre")&&(z=78),f==="trim"&&(z=M<.093?47:M<.41?92:M<1?172:1/0),k.parts.push({base:l,matrix:x,color:new ne(m),range:z**2})}function h(){const l=_a(s,e,t),f=_a(s,e,t,!0),u=dc(s,e),n=o.has("runoff")?hc(s,e):null,m=new _e({clippingPlanes:[s]}),v=new xe({clippingPlanes:[s]});v.onBeforeCompile=b=>{b.uniforms.uNight=e.u.uNight,b.fragmentShader=`uniform float uNight;
`+b.fragmentShader.replace("#include <opaque_fragment>",`outgoingLight*=1.2+3.1*uNight;
#include <opaque_fragment>`)};for(const[b,k]of o){let x;b==="shadow"||b==="beam"?x=new de(1,1).rotateX(-Math.PI/2):b==="wheel"||b==="hub"?x=new Se(1,1,1,16).rotateX(Math.PI*.5):b==="trunk"?x=new qt(1,1,1,1,.14):b==="bus"?x=new qt(1,1,1,1,.045):b==="body"?x=nc():b==="cloth"?x=ic():b==="runoff"?x=n.geo:b==="canopy"?x=lc():b==="stick"?x=uc():b==="rib"?x=fc():b==="sole"?x=new it(1,9,6):b==="tyre"?x=new dt(1,.108,6,30):b==="busGlass"?x=new qt(1,1,1,1,.024):b==="glass"||b==="wagon"||b==="roof"||b==="estate"?x=sc(b==="wagon"||b==="estate",b==="estate"||b==="roof"):b==="head"?x=new it(1,9,7):b==="coat"?x=new Se(.98,.92,1,9):b==="arm"?x=new Se(.99,.8,1,7):b==="foot"?x=new qt(1,1,1,1,.22):x=new zt;const M=b==="shadow"||b==="beam"?Cc(s,e,b==="beam"):b==="glow"?v:["body","bus","hub","trunk","roof","estate"].includes(b)?l:b==="glass"||b==="wagon"||b==="busGlass"?f:b==="runoff"?n.mat:b==="canopy"?u:m,z=new fe(x,M,k.parts.length);k.parts.forEach((y,g)=>z.setColorAt(g,y.color)),z.frustumCulled=!1,z.instanceMatrix.setUsage(Ze),z.receiveShadow=!["glow","shadow","beam"].includes(b),z.name="Street traffic · "+b,a.add(z),k.mesh=z}}function d(l){for(const[f,{parts:u,mesh:n}]of o.entries()){if(!n||(f==="canopy"||f==="stick"||f==="rib"||f==="runoff")&&(n.visible=e.u.uRain.value>0,!n.visible))continue;let m=0;for(let v=0;v<u.length;v++){const b=u[v],k=b.base.elements;if(l){if(k[13]<-90||b.range<1/0&&(l.x-k[12])**2+(l.z-k[14])**2+l.y**2>b.range)continue;n.setColorAt(m,b.color)}n.setMatrixAt(m++,i.multiplyMatrices(b.base,b.matrix))}n.count=m,m>0&&(n.instanceMatrix.needsUpdate=!0,l&&n.instanceColor&&(n.instanceColor.needsUpdate=!0))}}return{root:a,part:r,seal:h,update:d}}const Zs=X.euclideanModulo,Ps="#cd2924",Wa="#e3e9e4",Ae="#132632",Oe="#b1c0cb";function Nc(s,e,t){const o=Lo(s,e,t),a=Ne(191),i=[],r=[Wa,"#34485c","#f6f5e8","#96a1a5",Ps,"#193450","#9198a2","#d2c3b7",Ps,"#2b5a57"];let h=0;for(const b of[0,1])for(const k of b?me:ye)for(const x of[-1,1]){const M=b?215:286,z=b?64:70,y=b?5:8;for(let g=0;g<y;g++){const p=h++%10===3,w=new ee().makeRotationY((b?-Math.PI/2:0)+(x<0?Math.PI:0)),S={matrix:w,axis:b,lane:k,dir:x,bus:p,wheels:[],slot:Math.floor(g/2),offset:g%2?15+a()*2:0,length:M,span:z};i.push(S);const j=(R,T,A,D,q,W,B,O,F=0,H=0)=>o.part(w,R,[T,A,D],[q,W,B],O,F,H),N=p?le(a,["#c03828","#cb9c53","#1a5864"]):le(a,r),C=N===Ps&&!p,P=!C&&!p&&(h%4===0||h%7===2),L=p?5.49:2.23,I=p?1.24:.918,_=p?.48:.324;j("shadow",0,.158,0,L*2.47,.018,I*3.22,"#0a1017");for(const R of[-1,1])j("beam",L+5,.252,R*.74,10.5,.01,6.2,"#ffd994"),j("beam",-L-1.2,.254,R*.75,2.45,.01,2.25,"#ed3122");if(p){j("bus",0,2.38,0,10.98,3.96,2.46,N),j("bus",0,4.37,0,10.9,.22,2.45,"#e9dda9"),j("trim",0,.434,0,10.57,.284,2.116,"#232e36");for(const R of[-3.92,-2.48,3.6]){j("wheel",R,.597,0,.154,2.26,.154,"#1c2529");for(const T of[-1,1]){j("trim",R-.57,.424,T*1.121,.07,.393,.32,"#1c292f"),j("trim",R-.575,.266,T*1.121,.078,.047,.312,"#303a3f");for(let A=0;A<9;A++){const D=Math.PI*(A+.5)/9;j("trim",R+.525*Math.cos(D),.62+.525*Math.sin(D),T*1.241,.191,.059,.069,"#20282b",0,D-Math.PI/2)}}}j("trunk",-3.35,4.61,0,2.4,.31,1.75,"#adb8bd");for(const R of[1.74,3.47]){j("busGlass",0,R,0,11.045,1.1,2.496,"#36536a");for(let T=-5;T<=5;T++)j("trim",T,R,0,.063,1.13,2.52,T===-5||T===5?N:"#8c9aa0")}for(const R of[-1,1]){j("trim",-.5,2.62,R*1.246,9,.44,.055,"#ece6cf"),j("trim",-1.35,2.62,R*1.282,6.4,.29,.021,"#0d807c");for(const T of[.83,4.61]){j("trim",T,1.33,-1.252,1.06,1.8,.066,Ae);for(const A of[-1,1])j("trim",T+A*.249,1.369,-1.293,.42,1.537,.027,"#346070"),j("trim",T+A*.249,1.418,-1.31,.415,.06,.02,"#d7ad52")}}j("trim",5.535,2.62,0,.04,.51,2.13,Ae);for(const R of[-3.95,-2.9]){j("trim",R,4.774,0,.84,.045,1.24,"#34424b");for(let T=0;T<9;T++)j("trim",R,4.803,-.53+T*.13,.789,.032,.031,Oe)}for(const R of[-1,1]){j("glow",-5.538,4.17,R*.968,.05,.075,.202,"#fd5842"),j("trim",5.11,2.48,R*1.38,.15,.094,.384,Ae),j("trunk",5.19,2.27,R*1.51,.18,.41,.185,Ae),j("trim",5.066,2.27,R*1.51,.025,.357,.14,Oe),j("trim",0,.507,R*1.242,10.72,.054,.022,"#888f91"),j("trim",-5.477,1.885,R*1.228,.084,2.61,.042,"#343b41");for(const T of[-4.42,-1.73,2.95,4.27])j("trim",T,.842,R*1.237,.017,.71,.021,"#352126");for(const T of[-4.92,-1.86,2.34,4.54])j("glow",T,.733,R*1.249,.124,.036,.016,"#faa13b");for(let T=0;T<2;T++)j("trim",-5.511,1.074+.037*T,R*.79,.041,.019,.597,"#b1b7b3");j("trim",-5.52,.927,R*.858,.058,.21,.506,"#1c2224"),j("trim",-5.514,.547,R*.849,.06,.065,.487,"#c6cacc"),j("trim",-5.509,.906,R*1.19,.043,.43,.034,"#f1db9a"),j("trim",-5.498,4.041,1.18*R,.051,.17,.031,"#d2c6b1"),j("trim",0,3.91,R*1.25,10.05,.039,.044,"#85969e");for(let T=0;T<5;T++)j("trim",-2.3+T,1.29,R*1.249,.42,.128,.031,"#314553")}j("trim",5.541,1.87,0,.029,1.45,.055,"#899896"),j("trim",5.53,3.46,0,.027,1.02,.035,"#889296")}else{j("body",0,0,0,1,1,1,N),j("trim",2.228,.865,0,.024,.078,.63,"#323b43"),j("trim",2.245,.875,0,.017,.013,.621,"#dae4e7"),j("trim",2.248,.844,0,.012,.024,.1,Oe),j("trim",-2.225,.845,0,.046,.026,1.56,"#80949e"),j("trim",-2.225,1.008,0,.036,.027,.131,Oe),j("trim",-2.219,.752,0,.02,.14,.62,N);for(const D of[-1,1])j("trunk",D*2.124,.56,0,.243,.16,1.705,N),j("trim",D*2.228,.522,0,.056,.056,1.581,Ae),j("trim",D*2.242,.479,0,.029,.024,1.579,Oe);const R=P?.78:C?.646:.589,T=P?-.301:-.116,A=P?3.387:3.064;if(j(P?"wagon":"glass",T,1.09+R*.5,0,A,R,1.778,"#142631"),j(P?"estate":"roof",T,1.09+R*.5,0,A,R,1.778,C?Wa:N),P)for(const D of[-.586,.586]){j("trim",-.63,1.918,D,1.73,.047,.045,"#444748");for(const q of[-1,1])j("trim",-.63+.746*q,1.872,D,.155,.085,.048,"#333739")}j("trim",2.225,.839,0,.033,.19,.85,"#131c23"),j("trim",2.259,.631,0,.048,.164,1.14,"#0f151b");for(let D=0;D<4;D++)j("trim",2.252,.767+.046*D,0,.027,.013,.78,D===3?"#b8c4c7":"#404952");j("trim",2.27,.852,0,.033,.064,.114,"#adbdc7"),j("trim",-2.241,.919,0,.052,.047,1.421,"#6c1819"),j("trim",-2.231,.953,0,.026,.014,1.348,"#d1ccbf"),j("trim",-2.21,1.008,.442,.023,.019,.166,"#d8dbdb");for(let D=0;D<2;D++)j("trim",-2.22,.465,.576+.104*D,.086,.048,.079,Oe);for(const D of[-1,1]){j("trim",P?-.41:-.253,1.09+R*.47,D*.842,.103,R*.864,.046,Ae,-D*.241),j("trim",P?.802:.936,1.104+R*.5,D*.803,.048,P?1.16:1.014,.054,N,-D*.151,P?.858:.901),j("trim",P?-1.82:-1.308,1.09+R*.466,D*.792,P?.142:.099,R*1.15,.056,N,-D*.172,P?-.245:-.741),P&&j("trim",-1.29,1.47,.838*D,.067,.628,.036,Ae,-D*.245,-.215),j("trim",.04,.568,D*.914,2.152,.066,.025,Oe),j("trim",-.165,.999,D*.913,2.476,.017,.022,N),j("trim",-.31,.792,D*.915,.012,.4,.008,"#35404a"),j("trim",.842,.794,D*.915,.012,.4,.008,"#35404a"),j("trim",-.153,1.144,D*.871,2.72,.026,.024,"#bbc3c5"),j("trim",1.853,.92,D*.908,.148,.045,.017,"#f9941c"),j("trim",1.957,.927,D*.896,.152,.135,.036,"#d5e3ed"),j("trim",-2.012,.913,D*.876,.213,.145,.043,"#ae2617"),j("trim",.757,1.288,D*1.003,.035,.096,.214,"#a1b4c1");for(const W of[-.92,.06])j("trim",W,1.04,.931*D,.209,.038,.023,Oe);j("trunk",.85,1.287,1*D,.22,.165,.27,N)}C&&j("glow",-.2,1.86,0,.235,.18,.64,"#fff1cf")}for(const R of[-1,1]){j("trim",R*(L+.018),.669,0,.08,.25,I*1.12,Ae),j("trim",R*(L+.066),.64,0,.033,.133,.49,R>0?"#eae8d9":"#e5a924"),j("trim",R*(L+.04),.475,0,.105,.069,I*1.7,"#334149");for(const T of[-1,1])j("trunk",R*(L+.013),.915,T*I*.68,.084,.165,.438,R>0?"#354555":"#992332"),j("glow",R*(L+.045),.939,T*I*.688,.035,.077,.376,R>0?"#faeed5":"#ed2716"),j("glow",R*(L+.045),.882,T*I*.65,.034,.024,.312,R>0?"#e0f6ff":"#bb100c"),j("glow",R*(L+.028),.905,T*I*.92,.054,.11,.08,"#fd9235")}for(const R of p?[3.6,-2.48,-3.92]:[1.483,-1.425])for(const T of[-1,1]){const A=new ee;S.wheels.push({pose:A,x:R,y:.146+_,z:T*(I+.066),r:_}),j("tyre",R,.146+_,T*(I+.036),_*.884,_*.884,_*.76,"#19212a");for(let D=0;D<5;D++)o.part(A,"spoke",[0,0,0],[_*1.22,_*.081,.019],"#56626a",0,D*Math.PI/5);j("wheel",R,.146+_,T*(I-.079),_,.24,_,"#141820"),j("hub",R,.146+_,T*(I+.042),_*.63,.039,_*.63,Oe),j("wheel",R,.146+_,T*(I+.067),_*.32,.023,_*.32,Ae),j("hub",R,.146+_,T*(I+.083),_*.16,.028,_*.16,Oe)}}}o.seal();const d=ac(i,o.root,e,s),l=oc(o.root,i.filter(b=>b.bus).map(b=>b.matrix),s,e),f=new ee,u=zc(e);o.root.add(u.root);const n=new wc;function m(b,k,x){if(k?.field){const z=n.update(b,k.field,k.episode??"");for(let y=0;y<i.length;y++){const g=i[y],p=z[y];if(p){const w=p.pose;g.matrix.makeRotationY(-w.heading).setPosition(w.x,0,w.z)}else g.matrix.makeTranslation(0,-1200,0);for(const w of g.wheels)w.pose.multiplyMatrices(g.matrix,f.makeRotationZ(-(p?.distance??0)/w.r).setPosition(w.x,w.y,w.z))}u.update(b,i,k.field,k.episode??"forecast"),l(),d(),o.update(x);return}n.drivers.length&&n.reset();const M=(b+2.5)/14;for(const z of i){const y=M+(z.axis?.5:0),g=X.smoothstep(y%1,.03,.47),w=(z.axis?-64:-105)+(Math.floor(y)+g+z.slot)*z.span-z.offset-15,S=z.axis?192:280,j=Zs(w+S*.5,2*S),N=z.dir*(j>=S?-1:1),C=j%S-S*.5,P=Ao,L=S*.5-Math.PI*P*.5,I=Math.sign(C)*Math.max(0,Math.abs(C)-L)/P,_=X.clamp(C,-L,L)+P*Math.sin(I),T=-(2.72+(P-2.72)*X.smoothstep(Math.abs(C),L-15,L))*Math.cos(I);z.matrix.makeRotationY((z.axis?-Math.PI/2:0)+(N<0?Math.PI:0)-I),z.axis?z.matrix.setPosition(z.lane-T*N,0,_*N):z.matrix.setPosition(_*N,0,z.lane+T*N);for(const A of z.wheels)A.pose.multiplyMatrices(z.matrix,f.makeRotationZ(-w/A.r).setPosition(A.x,A.y,A.z))}u.update(b,i),l(),d(),o.update(x)}m(0);const v=i.find(b=>b.bus&&!b.axis&&b.lane===64&&b.dir===1)||i.find(b=>b.bus&&!b.axis);return{root:o.root,update:m,coach:v.matrix,trafficPlan:n,tyreWater:u}}function Pc(s,e){const t=Lo(s,e),o=Ne(472),a=[],i=["#e6e7df","#5b707a","#aa775b","#3f4d68","#97989c","#ede3d0","#ede0da","#0d7178","#964233","#213c5a","#bf7536"],r=["#ad7358","#b58871","#e5b599","#dfad84","#ba8669","#db9371"],h=(v,b,k,x,M=!1)=>{const z=new ee,y={x:v,z:b,angle:k,umbrella:pc(a.length,M),elbows:[],phase:o()*5.7,speed:.89+o()*.48,length:x,scale:.89+o()*.18,root:z,legs:[],arms:[],calves:[],ankles:[]},g=y.umbrella,p=[g.size,M?1.075:1,g.size];if(t.part(g.matrix,"canopy",[0,0,0],p,g.shade),t.part(g.matrix,"rib",[0,0,0],p,"#84949c"),t.part(g.matrix,"runoff",[0,0,0],p,"#ffffff"),t.part(g.matrix,"stick",[0,0,0],[1,1,1],a.length%3?"#273341":"#7b5238"),M){y.scale=1;for(const T of[y.legs,y.arms,y.calves,y.ankles])T.push(new ee,new ee);return t.part(z,"shadow",[0,-.006,0],[.81,.015,.57],"#101c26"),a.push(y),y}const w=le(o,i),S=le(o,["#3b4f69","#424045","#505559","#aba48a","#272f3d"]),j=le(o,r),N=le(o,["#2b2627","#382e27","#1d252b","#58463f"]),C=t.part,P=a.length,L=[Ae,"#5b4339","#547671","#2b4e76"][P%4];if(C(z,"cloth",[0,1.19,0],[.14,.516,.207],w),C(z,"head",[0,1.394,0],[.112,.066,.192],w),P%5===0&&(C(z,"trim",[.13,1.227,0],[.011,.379,.031],"#f7e5ca"),C(z,"trim",[.14,1.336,.079],[.018,.062,.061],L)),P%5===2&&(C(z,"foot",[.01,1.279,-.21],[.112,.38,.034],L),C(z,"foot",[-.038,.953,-.21],[.131,.202,.095],L)),C(z,"coat",[.012,1.513,0],[.063,.173,.066],j),C(z,"head",[.013,1.651,0],[.105,.145,.105],j),C(z,"head",[-.008,1.699,0],[.117,.112,.116],N),C(z,"head",[.115,1.633,0],[.017,.027,.019],j),C(z,"head",[.103,1.551,0],[.02,.026,.031],j),C(z,"head",[.11,1.584,0],[.01,.005,.031],"#8e5549"),C(z,"coat",[0,1.462,0],[.105,.044,.12],S),C(z,"coat",[0,.938,0],[.138,.084,.18],S),C(z,"coat",[0,.957,0],[.141,.037,.181],L),o()<.14&&(C(z,"head",[0,1.753,0],[.128,.077,.126],w),C(z,"head",[.119,1.742,0],[.086,.015,.11],w)),o()<.29&&C(z,"head",[-.075,1.562,0],[.071,.17,.119],N),o()<.36){const T=le(o,[Ae,"#639ca7","#695c42"]);C(z,"foot",[-.155,1.23,0],[.17,.357,.292],T),C(z,"foot",[-.229,1.18,0],[.06,.171,.257],L),C(z,"trim",[-.261,1.225,0],[.007,.015,.201],"#898e82");for(let A of[-1,1])C(z,"head",[.091,1.34,A*.113],[.026,.123,.026],L)}const I=o()<.36?"#efede0":Ae,_=o()<.17,R=o()<.43;for(const T of[-1,1]){const A=new ee,D=new ee,q=new ee,W=new ee,B=new ee;y.elbows.push(B),y.ankles.push(W),y.legs.push(A),y.arms.push(q),y.calves.push(D),C(A,"arm",[0,-.209,0],[.091,.46,.087],S),C(D,"arm",[0,-.194,0],[.073,.4,.066],S),C(A,"head",[0,-.404,0],[.072,.082,.069],S),C(W,"sole",[.048,.006,0],[.145,.058,.067],I),C(W,"foot",[.047,-.026,0],[.264,.027,.135],P%3?"#e8e5de":Ae),C(q,"arm",[0,-.136,0],[.067,.285,.064],w),C(q,"head",[0,-.012,0],[.071,.072,.067],w),C(q,"arm",[0,-.214,0],[.068,.121,.061],R?w:j),C(B,"head",[0,0,0],[.052,.055,.052],R?w:j),C(B,"arm",[0,-.119,0],[.048,.251,.045],R?w:j),C(B,"head",[0,-.273,0],[.041,.069,.035],j),C(B,"head",[.034,-.262,-.014*T],[.018,.034,.021],j),C(z,"head",[.11,1.663,.042*T],_?[.017,.026,.044]:[.012,.008,.013],Ae),C(z,"head",[.105,1.685,.044*T],[.012,.006,.022],N),_&&C(z,"trim",[.063,1.667,.088*T],[.104,.012,.009],Ae),C(z,"head",[0,1.637,.097*T],[.026,.04,.019],j),C(z,"head",[0,.918,.09*T],[.1,.095,.095],S)}return C(z,"shadow",[0,-.006,0],[.81,.015,.57],"#101c26"),a.push(y),y};for(const v of me)for(const b of[-32,32])for(let k of[-1,1])for(let x=-2;x<=2;x++)o()<.36||h(v+k*7.56,b+x*8+o()*3,Math.PI*.5,5.8);for(let v of[-1,1])for(let b=-140;b<140;b+=9)o()<.2||h(b,104.65*v+o()*.18,0,6+o()*2);for(const v of ye)for(let b of[-1,1])for(let k=-4;k<=4;k++){const x=k*16;me.some(M=>Math.abs(x-M)<11)||h(x,v+7.48*b,0,6)}const d=[];for(const v of me)for(const b of ye){const{axis:k,sign:x,centre:M}=Do(me.indexOf(v),ye.indexOf(b)),z=h(v+(k?8.37*x:0),b+(k?0:8.37*x),k?-Math.PI/2:0,48,v===-35&&b===0);z.cross={axis:k,index:me.indexOf(v)+ye.indexOf(b)*4,centre:M,sign:x},d.push(z)}const l=d.find(v=>v.x===-35&&v.z===8.37),f=new ee,u=new G,n=gc(t.root,s,e,l);t.seal();function m(v,b,k){for(const x of a){const M=Zs(v*x.speed+x.phase,x.length*2);let z=(M<x.length?M:x.length*2-M)-x.length*.5,y=2*Math.PI*(v*x.speed/1.38+x.phase),g=X.smoothstep(M,x.length-.27,x.length+.27)-X.smoothstep(M,x.length*2-.46,x.length*2-.06),p=.414+.022*Math.cos(y*2);if(x.cross){const P=v-x.cross.centre,L=Math.floor((P+21)/42),I=(L%2?-1:1)*x.cross.sign,_=P-42*L,R=Math.abs(_),T=Math.max(0,R-19.65),A=R*1.08+Math.min(R,5)*.49-.4*T*T;z=I*Math.sign(_)*A,g=(I===1?0:1)+Math.sign(_)*.5*X.smoothstep(R,20.18,21),y=(A*Math.sign(_)+L*2*(21*1.08+2.45-.4*1.35*1.35))*2*Math.PI/1.43+x.phase,b?.[x.cross.index]&&(z=x.cross.sign*(8.63+.58*A),g=Math.acos(X.clamp(x.cross.sign*Math.sin(_*Math.PI/21)*12,-1,1))/Math.PI,y=(A*Math.sign(_)+L*2*(21*1.08+2.45-.4*1.35*1.35))*.58*2*Math.PI/1.43+x.phase),p=.168+.246*X.smoothstep(Math.abs(z),6.65,7.25)+.022*Math.cos(y*2)}const w=y/(Math.PI*2),S=p-.022*Math.cos(y*2),j=.02*Math.cos(y*2);let N=x.x+Math.cos(x.angle)*z,C=x.z-Math.sin(x.angle)*z;if(x.cross){const P=x.cross.axis?Math.abs(C)-64:Math.abs(N)-105,L=X.smoothstep(P,8.15,13.45)*1.22*x.cross.sign;x.cross.axis?N+=L:C+=L}x.root.makeRotationY(x.angle+g*Math.PI).scale(u.setScalar(x.scale)).setPosition(N,S+j,C);for(let P=0;P<2;P++){const L=2*P-1,I=Zs(w+P*.5+.25,1),_=I>.5,R=_?(I-.5)*2:I*2,T=_?Math.sin(R*Math.PI):0,A=(_?R*R*(3-2*R)-.5:.5-R)*.67,D=.819+j/x.scale-.041-.136*T,q=X.clamp(Math.hypot(A,D),.21,.82999),W=Math.atan2(A,D)+Math.acos((.425**2+q**2-.405**2)/(.85*q)),B=-Math.acos((q**2-.425**2-.405**2)/(2*.425*.405));x.legs[P].multiplyMatrices(x.root,f.makeRotationZ(W).setPosition(0,.819,L*.093)),x.calves[P].multiplyMatrices(x.legs[P],f.makeRotationZ(B).setPosition(0,-.425,0)),x.ankles[P].multiplyMatrices(x.calves[P],f.makeRotationZ(-W-B-.31*T*(1-R)).setPosition(0,-.405,0));const O=e.u.uRain.value>0&&P===1,F=O?(x===l?.697:.208)+Math.sin(y)*.045:-A*1.17-(x===l?.235:.12);if(x.arms[P].multiplyMatrices(x.root,f.makeRotationZ(F).setPosition(0,1.391,L*.215)),x.elbows[P]){const H=O?1.05-.04*Math.cos(y):.27+Math.max(0,-.41*A);x.elbows[P].multiplyMatrices(x.arms[P],f.makeRotationZ(H).setPosition(0,-.279,0)),O&&Da(x.umbrella,x.elbows[P],F+H,y,v,e.u.uRain.value,x.phase)}else O&&Da(x.umbrella,x.arms[P],F,y,v,e.u.uRain.value,x.phase)}}t.update(k)}return m(0),{root:t.root,update:m,follow:l.root,illuminate:n,crossing:d,people:a.length,inspector:l}}function Ac(s){const e=new it(.145,8,6),t=new fe(e,new xe({clippingPlanes:[s]}),me.length*ye.length*12),o=["#ff3020","#ffd63b","#19ffab"].map(d=>new ne(d)),a=new ne("#222926");let i=0,r=-1;const h=new ee;for(const d of me)for(const l of ye)for(let f of[-1,1])for(const u of[0,1])for(let n=0;n<3;n++){const m=d+ps*f+(u?0:.305*f),v=l+ps*f+(u?.305*f:0);t.setMatrixAt(i++,h.makeTranslation(m,4.007-n*.45,v))}return{root:t,update(d){const l=(d+2.5)%14,f=l<.35?0:l<5.65?1:l<6.65?2:l<7.35?0:l<12.65?3:l<13.65?4:0;if(r!==f){r=f;for(let u=0;u<i;u++){const m=Math.floor(u/3)%2?f===3?2:f===4?1:0:f===1?2:f===2?1:0;t.setColorAt(u,u%3===m?o[m]:a)}t.instanceColor.needsUpdate=!0}}}}function pa(s,e,t,o){const a=e==="shaft"?1120:e==="fountain"?3700:4400,i=Ne(o),r=new de(1,1),h=new Ja;h.setIndex(r.index),h.setAttribute("position",r.attributes.position),h.setAttribute("uv",r.attributes.uv),h.setAttribute("choice",new nt(Float32Array.from({length:a*4},i),4)),h.instanceCount=a;const d=new ce({uniforms:{...s.u,flux:t,bias:{value:i()}},defines:{MODE:{pipe:0,fountain:1,shaft:2}[e]},transparent:!0,depthWrite:!1,side:Ce,vertexShader:`
   uniform float uClock,uNight,flux,bias;
   uniform vec3 uHaze,uSun,uSunDir;
   attribute vec4 choice;
   varying vec2 v;
   varying vec4 water;
   varying vec3 tint;
   void main(){
    float seed=choice.x,size=choice.w;
    float mist=step(.88,choice.z);
    float azimuth=6.2831853*choice.y;
    float energy,vertical,across,radius;
    float start=.0,endY=.0,x=.0;
    vec2 drift=vec2(.0);
    #if MODE==0
     energy=clamp((flux-1.32)/5.4,.035,1.16);
     float angle=.58*choice.z+.24*size;
     float skirt=step(.57,choice.z);
     vertical=(.92+8.55*energy)*(.58+.43*sqrt(seed))*(1.-.61*skirt);
     across=(.18+energy*2.02)*(.11+angle)*(.32+skirt*.91+choice.x);
     radius=.0019+pow(1.-size,2.)*(.004+.016*energy);
     start=.025;endY=-.30;
     drift=vec2(.35,-.12)*energy;
    #elif MODE==1
     energy=.71;
     vertical=7.62+.31*(seed-.35);
     across=3.02+.21*(size-.5);
     azimuth=mod(float(gl_InstanceID),9.)*.6981317+.031*(choice.y-.5);
     start=.81;endY=-.91;
     radius=.002+.011*size;
    #else
     energy=sqrt(clamp(flux*1.98,.0,1.));
     vertical=(1.1+energy*2.38)*(.45+.55*choice.x);
     across=.27+energy*(.46+choice.z)*1.12;
     start=.34+.32*seed;endY=.012;
     radius=.002+.016*size*energy;
    #endif
    float life=(vertical+sqrt(max(.0,vertical*vertical-19.62*endY)))/9.81;
    float cycle=uClock/max(life,.08)+choice.y*.741+choice.z*.42+size+bias;
    float t=fract(cycle),age=t*life;
    float perturb=sin(floor(cycle)*2.37+choice.y*18.+bias);
    vec2 outDir=vec2(cos(azimuth),sin(azimuth));
    float xz=across*age;
    vec2 wind=drift*age+.12*vec2(.61,.28)*age*age;
    vec3 pos=vec3((start+xz)*outDir.x,vertical*age-4.905*age*age,(start+xz)*outDir.y);
    pos.xz+=wind+vec2(.065*perturb*age,-.038*seed*age);
    pos.y+=.086*perturb*t*(1.-t);
    vec3 speed=vec3(outDir.x*across+drift.x,vertical-9.81*age,outDir.y*across+drift.y);
    vec4 world=modelMatrix*vec4(pos,1.);
    vec4 eye=viewMatrix*world;
    float distanceToEye=max(.01,-eye.z);
    vec3 vel=(modelViewMatrix*vec4(speed,0.)).xyz;
    vec2 tangent=vel.xy-vel.z*eye.xy/eye.z;
    float velocity=max(.0002,length(tangent));
    tangent/=velocity;
    vec2 acrossView=vec2(-tangent.y,tangent.x);
    float pixel=distanceToEye/(670.*projectionMatrix[1][1]);
    float area=clamp(radius/pixel,.0,1.);
    float reach=max(radius,pixel*.91);
    v=uv*2.-1.;
    float spread=(.077+size*.14)*sqrt(t)*(.59+energy);
    vec2 delta=acrossView*reach*v.x+tangent*(reach+velocity*.007)*v.y;
    eye.xy+=mix(delta,v*spread,mist);
    gl_Position=projectionMatrix*eye;
    vec3 view=normalize(cameraPosition-world.xyz);
    float backscatter=pow(max(dot(-view,uSunDir),.0),5.);
    float albedo=clamp(.63+.76*size,.0,1.32);
    tint=(mix(uHaze,vec3(.68,.75,.79),.56)*albedo+.28*uSun*(1.+backscatter))*(1.-.45*uNight);
    float alpha=mix(.72*area,.124,mist)*smoothstep(.0,.058,t)*(1.-smoothstep(.89,1.,t));
    alpha*=.32+.68*energy;
    #if MODE==1
     alpha*=.58;
    #endif
    water=vec4(alpha,mist,t,choice.y);
   }`,fragmentShader:`
   varying vec2 v;varying vec4 water;varying vec3 tint;
   uniform sampler2D hydro;
   void main(){
      float r=dot(v,v);
      if(r>=1.)discard;
      vec3 c=tint;
      float alpha=water.x;
      if(water.y>.5){
         vec2 st=v*.48+vec2(water.w,water.z);
         float density=texture2D(hydro,st).r+texture2D(hydro,st*1.98).g*.4;
         alpha*=smoothstep(.46,.89,density)*(1.-smoothstep(.02,.98,r));
      }else{
         float reflection=exp(-8.*pow(abs(v.x-.25),1.6));
         c*=.48+.96*reflection;
         alpha*=(1.-smoothstep(.03,.96,r))*(.42+.55*reflection);
      }
      gl_FragColor=vec4(c,alpha);
      #include <colorspace_fragment>
   }`});d.forceSinglePass=!0;const l=new ae(h,d);return l.name="Ballistic water · "+e,l.frustumCulled=!1,l.renderOrder=28,l}function Rc(s){const e=new Pe;e.position.set(-1,1.98,32);const t=pa(s,"fountain",{value:1},336);e.add(t);const o=new fe(new Se(1,1,1,7,29,!0).translate(0,.5,0),new ce({uniforms:s.u,depthWrite:!1,transparent:!0,side:Ce,vertexShader:`
       uniform float uClock;
       varying vec3 p;
       varying float u;
       void main(){
         u=position.y;
         float age=u*1.664;
         float wav=sin(u*98.-uClock*44.+float(gl_InstanceID)*.57);
         float radius=(.024+.014*u)*(1.+wav*.22);
         vec3 local=vec3(.81+age*3.02,7.62*age-4.905*age*age,0.);
         local.xy+=normalize(vec2(9.81*age-7.62,3.02))*position.x*radius;
         local.z+=position.z*radius;
         p=(modelMatrix*instanceMatrix*vec4(local,1.)).xyz;
         gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
       }`,fragmentShader:`
       uniform vec3 uSkyBase,uSun;
       uniform float uNight;
       varying vec3 p;varying float u;
       void main(){
          vec3 normal=normalize(cross(dFdx(p),dFdy(p)));
          vec3 view=normalize(cameraPosition-p);
          float light=1.-abs(dot(view,normal));
          vec3 water=mix(vec3(.075,.157,.182),uSkyBase*.72+.23*uSun,light);
          gl_FragColor=vec4(water+vec3(.06,.13,.17)*uNight,.67-.32*u);
          #include <colorspace_fragment>
       }`}),9);o.material.forceSinglePass=!0;for(let a=0;a<9;a++)o.setMatrixAt(a,new ee().makeRotationY(-a*Math.PI*2/9));return o.renderOrder=23,o.frustumCulled=!1,e.add(o),e}function Js(s){const e=new xe;return e.onBeforeCompile=t=>{t.uniforms.uNight=s.u.uNight,t.fragmentShader=`uniform float uNight;
`+t.fragmentShader.replace("#include <opaque_fragment>",`outgoingLight*=.86+3.9*uNight;
#include <opaque_fragment>`)},e}function _c(s,e){const t=new qe(s),o=new qe(s,!1);for(const g of[t,o])g.material("bulbs",Js(e));const a=new Pe;a.name="Tide Wheel · Ferry promenade",a.position.set(-34.5,0,122.4),a.rotation.y=Math.PI,a.scale.setScalar(.84);const i="#e4e5dc",r="#abb4c0",h="#1f4254",d=23,l=29,f=o.beam.bind(o);t.box(0,-1.27,0,61,3.1,18,"#686e72"),t.box(0,.39,0,61.2,.39,18.5,"#cec8b9"),t.box(0,-.04,13,8,1.35,12,"#868e98"),t.box(0,.676,13,8,.117,12,"#d2c4a6"),t.box(0,1.55,0,24,1.96,13,i),t.box(0,3.08,0,16,1.33,9,"#386580"),t.box(0,3.88,0,19,.36,10,"#eeeeec"),t.sign(0,2.87,6.68,12.5,2.4,"TIDE  WHEEL","#15495b","#feefe3");for(let g of[-1,1]){t.beam([0,l,3.12*g],[13.8,1.35,8*g],.79,i),t.beam([0,l,3.12*g],[-13.8,1.35,8*g],.79,i),t.beam([-12,4.6,7.5*g],[12,4.6,7.5*g],.46,r),t.beam([-2.9,l-4.6,4*g],[2.9,l-4.6,4*g],.38,r);for(let p=-29;p<30;p+=3)t.cyl(p,1.16,8.75*g,.06,1.15,r),p%2!==0&&t.cyl(p,1.72,g*8.76,.098,.12,"#ffd17d",!1,"bulbs");t.box(0,1.7,g*8.75,60,.103,.09,"#fadca7",0,"bulbs")}t.beam([0,l,-4],[0,l,4],1.36,h);const u=72,n=(g,p,w)=>[Math.cos(g*Math.PI*2/u)*p,Math.sin(g*Math.PI*2/u)*p,w];for(let g=0;g<u;g++){for(let p of[-1,1]){const w=1.36*p;f(n(g,23,w),n(g+1,23,w),.153,i),f(n(g,21.9,w),n(g+1,21.9,w),.083,i),f(n(g,23,w),n(g+1,21.9,w),.056,r),f(n(g,23.28,w),n(g+1,23.28,w),.078,g%6<3?"#f6c6a6":"#6dcdfa","bulbs"),g%2===0&&f([0,0,w*.6],n(g,22,w),.043,"#c0cccb"),g%6===0&&f([0,0,w*1.1],n(g,22,w),.103,i)}g%3===0&&f(n(g,23,-1.43),n(g,23,1.43),.132,r)}const m=o.finish();m.position.y=l;const v=new fe(new it(1,16,10),new je({color:"#245269",specular:8829154,shininess:45,clippingPlanes:[s]}),24),b=new fe(new Se(1.25,1.26,.24,14),new _e({color:"#bb443c",clippingPlanes:[s]}),48),k=Js(e);k.clippingPlanes=[s];const x=new fe(new Se(1.18,1.18,.52,16),k,24);for(let g=0;g<24;g++)x.setColorAt(g,new ne(g%2?"#edb781":"#52a3b6"));for(const g of[v,b,x])g.frustumCulled=!1,g.instanceMatrix.setUsage(Ze);a.add(t.finish(),m,v,b,x);const M=new ee,z=new Pe;z.add(a),z.add(Rc(e));function y(g){const p=g*Math.PI/82;m.rotation.z=p;for(let w=0;w<24;w++){const S=p+w*Math.PI*2/24,j=Math.cos(S)*d,N=l+Math.sin(S)*d-1.4;v.setMatrixAt(w,M.makeScale(1.17,1.42,1.14).setPosition(j,N,0)),x.setMatrixAt(w,M.makeTranslation(j,N+.18,0)),b.setMatrixAt(w*2,M.makeTranslation(j,N+.94,0)),b.setMatrixAt(w*2+1,M.makeTranslation(j,N-.87,0))}for(const w of[v,b,x])w.instanceMatrix.needsUpdate=!0}return y(0),{root:z,update:y}}const Ic=["ferry","bus","walk"];class Dc{constructor(e,t,o){this.ferry=e,this.coach=t,this.person=o}subject=new G;heading=new G;out=new G;eye=new G;aim=new G;fov=58;mode=null;sample(e,t=!1,o=0){const{eye:a,aim:i,heading:r,out:h,subject:d}=this,l=e?1.33:1;if(this.mode==="ferry"){const f=this.ferry;d.set(f.x,0,f.y),r.set(f.z,0,f.w).normalize(),h.copy(d).normalize(),a.copy(d).addScaledVector(h,l*31).addScaledVector(r,-l*24),a.y=10.3*l,i.copy(d).addScaledVector(r,2.25).addScaledVector(h,-6),i.y=6.3,this.fov=e?61:48}else if(this.mode==="bus"){d.setFromMatrixPosition(this.coach),r.setFromMatrixColumn(this.coach,0).normalize(),h.set(-r.z,0,r.x);const f=X.smoothstep(Math.abs(d.x),t?94:110,131),u=t?1-f:0,n=.48+.27*Math.sin(.59*o+.38);a.copy(d).addScaledVector(r,-l*(14.65-u*(4.15+n*.75))).addScaledVector(h,2.55+u*(.37+n)),a.x=X.clamp(a.x,-153,153),a.z=64+X.clamp(a.z-64,-4.92,4.92),a.y=(7.2+14*f-u*5.9)*l,i.copy(d).addScaledVector(r,3.8-2*f-5.88*u),i.y=3.36-1.79*u,this.fov=e?58:54}else{d.setFromMatrixPosition(this.person),r.setFromMatrixColumn(this.person,0).normalize();const f=(d.x+35)*r.x,u=X.smoothstep(f,2.43,6.31)*(1-X.smoothstep(f,9.84,15.34)),n=X.lerp((t?3.4:4.25)*l,e?2.46:2.26,u),m=X.lerp((t?3.18:2.08)+(t?1.3:2.3)*(1-Math.abs(r.x)),e?3.575:3.42,u);a.set(d.x-n*r.x,(t?1.97:2.28)+u*.185,d.z-Math.min(m,3.58)),i.set(d.x+X.lerp(t?.63:1.53,.37,u)*r.x,t?1.63:1.72,d.z),this.fov=e?56:44}}}class Lc{constructor(e,t,o,a){this.canvas=e,this.camera=t,this.target=o,this.invalidate=a;const i={signal:this.stop.signal};window.addEventListener("keydown",h=>{!this.active||h.ctrlKey||h.altKey||h.metaKey||document.querySelector("dialog[open]")||["KeyW","KeyA","KeyS","KeyD","ShiftLeft","ShiftRight"].includes(h.code)&&(this.hold(h.code,!0),h.preventDefault())},i),window.addEventListener("keyup",h=>this.hold(h.code,!1),i),window.addEventListener("blur",()=>this.held.clear(),i),e.addEventListener("pointerdown",h=>{!this.active||this.drag.pointer>=0||(this.drag={pointer:h.pointerId,x:h.clientX,y:h.clientY},this.canvas.setPointerCapture(h.pointerId))},i),e.addEventListener("pointermove",h=>{!this.active||h.pointerId!==this.drag.pointer||(this.yaw-=(h.clientX-this.drag.x)*.0043,this.pitch=X.clamp(this.pitch-(h.clientY-this.drag.y)*.004,-.9,1.31),this.drag.x=h.clientX,this.drag.y=h.clientY,this.invalidate())},i);const r=h=>{this.drag.pointer===h.pointerId&&(this.drag.pointer=-1)};e.addEventListener("pointerup",r,i),e.addEventListener("pointercancel",r,i),e.addEventListener("lostpointercapture",r,i)}active=!1;held=new Set;yaw=0;pitch=.06;drag={pointer:-1,x:0,y:0};forward=new G;delta=new G;stop=new AbortController;enable(){this.active=!0,this.camera.getWorldDirection(this.forward),this.yaw=Math.atan2(-this.forward.x,-this.forward.z),this.pitch=Math.asin(this.forward.y),this.invalidate()}disable(){this.active=!1,this.held.clear(),this.drag.pointer=-1}hold(e,t){t&&this.active?this.held.add(e):this.held.delete(e),this.invalidate()}turn(e){this.yaw+=e,this.invalidate()}get moving(){return this.active&&this.held.size>0}open(e,t){return Math.abs(e)>151.25||Math.abs(t)>109.45||e<-139&&Math.abs(t)<6.5?!1:me.some(o=>Math.abs(e-o)<7.1)||ye.some(o=>Math.abs(t-o)<7.1)||Math.abs(t)>104.3||Math.abs(e)>147.4}update(e){if(!this.active)return;const t=this.camera.position,o=this.yaw,a=Math.cos(o),i=Math.sin(o),r=l=>this.held.has(l)?1:0,h=r("KeyW")-r("KeyS"),d=r("KeyD")-r("KeyA");if((h||d)&&!document.querySelector("dialog[open]")){const l=r("ShiftLeft")||r("ShiftRight")?8.3:3.85;this.delta.set(a*d-i*h,0,-i*d-a*h).normalize().multiplyScalar(l*e),this.open(t.x+this.delta.x,t.z)&&(t.x+=this.delta.x),this.open(t.x,t.z+this.delta.z)&&(t.z+=this.delta.z),this.invalidate()}this.forward.set(-i*Math.cos(this.pitch),Math.sin(this.pitch),-a*Math.cos(this.pitch)),this.target.copy(t).addScaledVector(this.forward,10),this.camera.lookAt(this.target),this.camera.updateMatrixWorld()}dispose(){this.stop.abort(),this.disable()}}const Tc=`
 varying vec2 st;
 uniform vec2 extent,centre;
 uniform float range,clock;
 uniform sampler2D section;
 const float PI=3.14159265359;
 float stroke(float distance,float w){return 1.-smoothstep(w-.54,w+.54,abs(distance));}
 void main(){
   vec2 offset=st*extent-centre;
   float r=length(offset),d=r-range;
   if(d>22.)discard;
   float arc=(atan(offset.y,offset.x)+PI)/(2.*PI);
   float alpha=1.-smoothstep(-.65,.65,d);
   vec3 col=vec3(.001,.009,.024);
   if(d<1.){
     vec3 data=texture2D(section,st).rgb;
     vec2 offsetUV=1.6/extent;
     vec3 halo=texture2D(section,st-offsetUV).rgb+texture2D(section,st+offsetUV).rgb;
     data+=.079*max(vec3(0.),halo-.22);
     float row=sin(st.y*extent.y*2.23);
     data*=1.+.021*row;
     float edge=smoothstep(.70,1.,r/range);
     col=mix(data,vec3(.017,.33,.55),edge*.23);
     col+=vec3(.01,.22,.45)*pow(clamp((d+15.)/15.,0.,1.),3.);
     float h=range*(2.*fract(clock*.184)-1.);
     float slit=offset.y-h;
     col+=vec3(.023,.23,.33)*exp(-abs(slit)*.072)*smoothstep(-1.,1.6,slit);
     col+=vec3(.085,.35,.46)*stroke(slit,.68);
   }
   vec3 cold=vec3(.14,.93,1.);
   vec3 white=vec3(.77,1.,1.);
   float outer=stroke(d-4.,3.4);
   col=mix(col,vec3(.003,.029,.057),outer*.91);
   alpha=max(alpha,outer*.82);
   float entry=stroke(d,.94);
   float notch=stroke(d-7.9,.47)*.59;
   col=mix(col,white,entry);
   col+=notch*cold;
   alpha=max(alpha,max(entry,notch));
   float tick=abs(fract(arc*100.+.5)-.5);
   float longTick=1.-smoothstep(.04,.065,abs(fract(arc*20.+.5)-.5));
   float ridges=(1.-smoothstep(.036,.112,tick))*smoothstep(.4,1.3,d)*(1.-smoothstep(4.+longTick*2.6,5.+longTick*2.6,d));
   col+=ridges*mix(vec3(.035,.36,.64),white,.48*longTick);
   float zone=abs(fract(arc*4.+.5)-.5);
   float bracket=stroke(d-12.3,1.14)*(1.-smoothstep(.085,.088,zone));
   float cross=stroke(min(abs(offset.x),abs(offset.y)),.82)*(1.-smoothstep(15.,16.,abs(d)));
   cross*=smoothstep(6.9,7.8,abs(d));
   float highlight=stroke(d-8.3,1.43)*pow(fract(arc-clock*.079),16.);
   float glare=max(bracket,max(cross,highlight));
   col=mix(col,white,glare);
   alpha=max(alpha,glare);
   col+=cold*exp(-abs(d)*.17)*.32;
   gl_FragColor=vec4(min(col,vec3(1.)),alpha);
   #include <colorspace_fragment>
 }`;class Ec{cam=new sa(-1,1,1,-1,0,1);scene=new Vt;target=new Ut(1,1,{depthBuffer:!0,minFilter:Ge,magFilter:Ge});pixel=new Te;eq={extent:{value:new Te},centre:{value:new Te},range:{value:180},clock:{value:0},section:{value:this.target.texture}};plate=new ae(new de(2,2),new ce({depthTest:!1,depthWrite:!1,transparent:!0,uniforms:this.eq,vertexShader:"varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}",fragmentShader:Tc}));fixed;constructor(){this.plate.frustumCulled=!1,this.scene.add(this.plate)}clear(){this.fixed=void 0}track(e,t){this.fixed??=new Te,this.fixed.set(e,t)}contains(e,t,o=0){const a=this.eq.centre.value;return Math.hypot(e-a.x,this.eq.extent.value.y-t-a.y)<this.eq.range.value-o}draw(e,t,o,a,i,r,h,d=1,l=0){const f=this.fixed?.x??(.5+h.x*.5)*a,u=this.fixed?.y??(.5-h.y*.5)*i,n=this.eq.centre.value,m=i>a,b=Math.max(76,Math.min(322,a*(m?.335:.178),i*(m?.183:.308)))*d+l*Math.hypot(a,i)*.71;this.eq.extent.value.set(a,i),n.set(X.clamp(f,6,a-6),i-X.clamp(u,6,i-6)),this.eq.clock.value=r,this.eq.range.value=b,e.getDrawingBufferSize(this.pixel);const k=Math.min(this.pixel.x/a,1.55,1960/a);this.target.setSize(Math.max(2,Math.round(a*k)),Math.max(2,Math.round(i*k))),this.target.scissor.set(Math.floor((n.x-b-6)*k),Math.floor((n.y-b-6)*k),Math.ceil(2*(b+6)*k),Math.ceil(2*(b+6)*k)),this.target.scissorTest=!0,e.setRenderTarget(this.target),e.render(t,o),e.setRenderTarget(null);const x=e.autoClear;e.autoClear=!1,e.render(this.scene,this.cam),e.autoClear=x}dispose(){this.plate.geometry.dispose(),this.plate.material.dispose(),this.target.dispose()}}const As=new G,Fc=new G,as=s=>X.smoothstep(s,0,1),Ba=X.clamp;function qc(s,e,t){const o=s.shot==="sweep"?as(t/yo):1,a=s.motion&&s.shot==="sweep",i=a?-78*Math.sin(2*Math.PI*o):0,r=a?-61+o*122-61*as((o-.79)/.21):0,h=s.shot==="expand"&&s.motion?as(t/bo):0,d=a?.05+.95*as(t/480):1;return{anchor:Fc.set(i,-4,r).project(e),enter:d,widen:h}}function Wc(s,e,t,o,a,i){const r=s.querySelector(".districtOverlay");if(!r||!e.district)return;const d=(e.storm?Z:t.nodes).map(M=>(As.set(M.x,-1.6-M.depth*2,M.z).project(o),{x:Math.round(a*(.5+As.x*.5)),y:Math.round(i*(.5-As.y*.5))})),f=s.querySelector(".floatingInspector .island")?.getBoundingClientRect().top??i-85,n=r.querySelector(".sweepStatus").getBoundingClientRect().bottom+5,m=Array.from(r.querySelectorAll(".meterPair")),v=m[0]?.offsetWidth??82,b=m[0]?.offsetHeight??39,k=[];function x(M,z){const[y,g]=e.district.pairs[z].map(_=>d[_]),p=e.storm&&z===4,w=(y.x+g.x)*.5,S=(y.y+g.y)*.5+(p?b*.94:e.storm&&z===5?-b*.58:-b*.36);let j=1/0,N=w,C=S;const P=v/2+5,L=b/2+4,I=(_,R)=>{const T=Math.round(Ba(_,P,a-P)),A=Math.round(Ba(R,n+L,f-L-6)),D=(T-w)**2+(A-S)**2+k.reduce((q,W)=>q+(Math.abs(W.x-T)<v+4&&Math.abs(W.y-A)<b+3?1e6:0),0);D<j&&(N=T,C=A,j=D)};if(I(w,S),j>=1e6){for(let _=-4;_<=4;_++)for(let R=-4;R<=4;R++)I(w+_*(v+4)*.51,S+R*(b+4)*.54);if(j>=1e6)for(let _=P;_<=a-P;_+=v+4)for(let R=n+L;R<=f-L;R+=b+4)I(_,R)}k.push({x:N,y:C}),M.style.transform="translate3d("+N+"px,"+C+"px,0) translate(-50%,-50%)";for(let _=0;_<2;_++){const R=_?g:y,T=M.children[_];T.style.transform="rotate("+Math.atan2(R.y-C,R.x-N)+"rad) scaleX("+Math.hypot(R.x-N,R.y-C)+")";const A=M.children[2+_];A.className==="meterDot"&&(A.style.transform="translate("+(R.x-N)+"px,"+(R.y-C)+"px)")}}m.forEach(x)}const To=`
uniform sampler2D streetDepth;
uniform vec2 span;
float levelAt(vec2 world){
  vec2 uv=world/span+.5;
  return dot(texture2D(streetDepth,uv).rg,vec2(65.28,.255));
}
`,Bc=`
${To}
uniform float uClock;
varying vec3 world;
void main(){
  world=position;
  world.xz*=span;
  float depth=levelAt(world.xz);
  float ripples=.004*sin(2.7*world.x+4.7*world.z+2.3*uClock)+.003*sin(1.9*world.x-6.*world.z+4.1*uClock);
  world.y=.15+depth+min(1.,depth*35.)*ripples;
  gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
}`,Oc=`
${To}
varying vec3 world;
uniform float uClock,uRain,uNight,echoOn,uFog;
uniform sampler2D streetEcho,skyNoise,hydro;
uniform mat4 streetProjection;
uniform vec3 uSunDir,uSun,uHaze,uSkyBase;
vec2 drop(vec2 p,float t){
  vec2 key=floor(p);
  float k=fract(52.982*fract(.06711*key.x+.00584*key.y));
  vec2 r=fract(p)-.5+.28*(vec2(fract(k*17.71),fract(k*21.17))-.5);
  float a=fract(t*1.36+17.1*k);
  float d=length(r),w=.36*a;
  float edge=d-w;
  return r*sin(edge*98.)*exp(-43.*abs(edge))*(1.-smoothstep(.36,.94,a))*step(k,.12+.84*uRain);
}
void main(){
  vec2 p=world.xz;
  float d=levelAt(p);
  if(d<.0025)discard;
  // Kerbs are impermeable faces. Do not feather the water across buildings.
  vec2 lane=abs(mod(p+vec2(70.,32.),vec2(70.,64.))-vec2(35.,32.));
  if(min(lane.x,lane.y)>6.98)discard;
  float t=uClock;
  vec3 view=cameraPosition-world;
  float distanceToEye=length(view);
  view=normalize(view);
  vec2 direction=vec2(levelAt(p-vec2(.34,0.))-levelAt(p+vec2(.34,0.)),levelAt(p-vec2(0.,.34))-levelAt(p+vec2(0.,.34)));
  vec2 noiseA=texture2D(hydro,p*.094+vec2(.018,-.007)*t).rg-.5;
  vec2 noiseB=texture2D(hydro,p.yx*.251+vec2(-.024,.013)*t).gr-.5;
  vec2 drops=drop(p*1.55,t)+drop(p.yx*2.3+.42,t*.82).yx;
  vec2 warp=direction*.84+noiseA*.087+noiseB*.048+.43*drops*uRain;
  warp+=.006*vec2(sin(9.*p.x+p.y*2.5+2.3*t),sin(7.*p.y+3.*p.x+2.7*t));
  vec3 normal=normalize(vec3(warp.x,1.,warp.y));
  float f=pow(1.-clamp(dot(normal,view),0.,1.),3.);
  vec3 sky=uSkyBase*.58+vec3(.04,.105,.145)*(.88-.6*uNight);
  vec3 reflected=sky;
  if(echoOn>.5){
    vec4 pin=streetProjection*vec4(p.x,.146,p.y,1.);
    vec2 uv=pin.xy/max(pin.w,.001)+warp*vec2(.042,.126);
    vec2 border=smoothstep(vec2(.0),vec2(.027),min(uv,1.-uv));
    vec3 mirror=texture2D(streetEcho,clamp(uv,.002,.998)).rgb;
    reflected=mix(sky,mirror,border.x*border.y);
  }
  float light=1.-.71*uNight;
  vec3 shallow=vec3(.042,.068,.081)*light;
  vec3 deep=vec3(.016,.055,.075)*light;
  vec3 base=mix(shallow,deep,smoothstep(.018,.24,d));
  vec3 c=mix(base,reflected,.46+.49*f);
  c+=vec3(.08,.15,.195)*length(drops)*uRain;
  vec3 sun=normalize(uSunDir);
  c+=uSun*pow(max(0.,dot(reflect(-view,normal),sun)),110.)*.43;
  float foam=(1.-smoothstep(.005,.017,d))*(.68+noiseA.x)*smoothstep(.002,.005,d);
  float ripple=smoothstep(.035,.09,length(drops))*uRain;
  c+=vec3(.35,.52,.61)*(.157*foam+.18*ripple)*(.83+.17*light);
  c=mix(c,uHaze,smoothstep(.03,1.,distanceToEye*uFog));
  float alpha=smoothstep(.0025,.014,d)*(.57+.35*smoothstep(.015,.13,d));
  gl_FragColor=vec4(c,alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;function Eo(s){const e=new Pe;e.name="Predicted road water · finite volume grid";const t={value:new Te},o={value:null},a=new ce({vertexShader:Bc,fragmentShader:Oc,uniforms:{...s.u,span:t,streetDepth:o},transparent:!0,depthWrite:!1,side:eo,polygonOffset:!0,polygonOffsetFactor:-1,polygonOffsetUnits:-1});let i,r,h;function d(l){if(e.visible=!!l,!l||i===l)return;const{nx:f,nz:u,depth:n,dx:m,dz:v}=l;if(!r||i?.nx!==f||i?.nz!==u){r&&(e.remove(r),r.geometry.dispose(),o.value?.dispose()),h=new Uint8Array(f*u*2);const b=new aa(h,f,u,sn,to);b.magFilter=b.minFilter=Ge,b.generateMipmaps=!1,b.flipY=!1,o.value=b;const k=new de(1,1,f*3,u*3).rotateX(-Math.PI/2);r=new ae(k,a),r.frustumCulled=!1,r.renderOrder=11,e.add(r)}t.value.set(f*m,u*v);for(let b=0;b<n.length;b++){const k=Math.min(65535,Math.round(n[b]*1e3));h[2*b]=k>>8,h[2*b+1]=k&255}o.value.needsUpdate=!0,i=l}return{root:e,set:d,dispose(){o.value?.dispose(),r?.geometry.dispose(),a.dispose()}}}function Vc(s,e){const r=new Float32Array(17472),h=Array(12).fill(!1);return e.slice(0,12).forEach((l,f)=>{if(l<.01)return;const u=s.nodes[f],n=2+l*.75;h[f]=l>=4.9;const m=[],v=[];let b=0;for(let k=0;k<17472;k++){const x=(k%156+.5-78)*2-u.x,M=(Math.floor(k/156)+.5-112/2)*2-u.z;if(Math.min(Math.abs(x),Math.abs(M))>7||Math.hypot(x,M)>n*2.4)continue;const z=(x*x+M*M*.95)/(n*n),y=Math.exp(-z*1.67)*(1+.16*Math.sin(x*.83+M*1.66));b+=y,m.push(k),v.push(y)}for(let k=0;k<m.length;k++)r[m[k]]+=l*.36*v[k]/(b*2*2)}),{nx:156,nz:112,dx:2,dz:2,depth:r,closed:.15,affected:.05,wet:.003,blocked:h,sample(l,f){const u=Math.floor(l/2+78),n=Math.floor(f/2+112/2);return n<0||u<0||u>=156||n>=112?0:r[n*156+u]}}}const ma=s=>s>85?s+6:s;function Uc(s){const e=new Pe,t=Eo(s);e.name="Supply • local emitter reconstruction",e.add(t.root);const o=new Se(1,1,1,24,1),a=(M,z=.18)=>new ao({color:M,metalness:z,roughness:.4}),i=a(1474220),r=a(9477030,.54),h=a(1516853),d=a(3554629),l=a(3178616),f=a(14787394),u=new so(1,37).rotateX(-Math.PI/2),n=new zt(.055,.058,.073),m=new Se(1,1,1,26,86,!0).translate(0,.5,0);function v(M){const z=new Pe,y={value:0},g={...s.u,flow:y,seed:{value:M*.82}};e.add(z);const p=new ae(u,h);p.scale.set(1.12,1,.71),p.position.y=.061,z.add(p);function w(P,L,I,_){const R=new ae(o,_);return R.scale.set(L,I,L),R.rotation.z=Math.PI/2,R.position.set(P,.131,0),z.add(R),R}w(0,.163,1.75,i);for(const P of[-1,1]){w(.24*P,.212,.07,r),w(.316*P,.175,.064,f),w(.77*P,.193,.12,d);for(let L=0;L<8;L++){const I=new ae(n,h),_=L*Math.PI/4;I.position.set(.251*P,.131+.195*Math.sin(_),.195*Math.cos(_)),I.rotation.x=-_,z.add(I)}}const S=w(0,.182,.34,r);w(-.018,.187,.031,h);const j=pa(s,"pipe",y,63828+M*67);j.position.y=.32,j.frustumCulled=!1,j.renderOrder=28,z.add(j);const N=new ae(m,new ce({uniforms:g,transparent:!0,depthWrite:!1,side:Ce,vertexShader:`
    uniform float uClock,flow,seed;
    varying vec3 p;
    varying float a;
    void main(){
      float s=clamp((flow-1.32)/5.4,.025,1.16);
      float u=position.y,t=uClock;
      float h=(.042+4.46*s*s)*(.94+.034*sin(4.4*t+seed)+.026*sin(11.7*t));
      float phi=atan(position.z,position.x);
      float wav=.2*sin(33.*u-17.*t+phi)+.15*sin(19.*u-12.*t+phi*4.);
      float r=(.022+.034*s+u*.128)*(1.+wav)+.116*pow(u,1.23)*abs(sin(7.*phi-u*41.+t*8.5));
      p=vec3(r*position.x+.46*s*u*u+.052*u*sin(7.*t+u*12.),h*(2.*u-u*u),r*position.z-.21*s*u);
      a=1.-smoothstep(.39,.96,u);
      gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
    }`,fragmentShader:`
    varying vec3 p;
    varying float a;
    uniform float uNight,uClock;
    uniform vec3 uSkyBase,uSun;
    uniform sampler2D hydro;
    void main(){
      vec3 n=normalize(cross(dFdx(p),dFdy(p)));
      vec4 flowA=texture2D(hydro,p.xz*2.8+vec2(p.y*.26-uClock*1.37,.0));
      vec4 flowB=texture2D(hydro,p.xy*vec2(1.96,.88)+vec2(p.z*1.64,-uClock*2.64));
      float turbulence=smoothstep(.35,.93,flowA.g*.48+flowB.b*.26+flowB.r*.51);
      float fres=clamp(abs(n.x*.58+n.z*.82)+.36*flowA.b,0.,1.);
      vec3 stream=mix(vec3(.021,.052,.075),uSkyBase*.74+uSun*.108,fres);
      vec3 white=mix(uSkyBase,vec3(.93,.95,.94),.63)*(.96-.52*uNight);
      vec3 c=mix(stream,white,turbulence);
      gl_FragColor=vec4(c,clamp((.42+.63*turbulence)*a,0.,.91));
      #include <colorspace_fragment>
    }`}));N.position.y=.315,N.frustumCulled=!1,N.renderOrder=26,z.add(N);const C=new ae(u,new ce({uniforms:g,transparent:!0,depthWrite:!1,vertexShader:"varying vec2 uvw;void main(){uvw=position.xz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",fragmentShader:`
      varying vec2 uvw;uniform float uClock,flow,uNight;uniform sampler2D hydro;
      void main(){
        float r=length(uvw),a=atan(uvw.y,uvw.x);
        vec4 mixA=texture2D(hydro,uvw*1.13+vec2(.04,.07)*uClock);
        vec4 mixB=texture2D(hydro,uvw*2.9+mixA.rg*.12-uClock*.086);
        float d=r+.045*sin(5.*a+3.*uClock)+.056*(mixA.g-.5);
        float wave=sin(d*57.-uClock*12.+mixB.r*3.84);
        float foam=smoothstep(.61,.94,mixA.g*.51+mixB.r*.5+.24*mixB.b+.16*wave);
        float edge=(1.-smoothstep(.077,.99,d))*smoothstep(.035,.25,d);
        vec3 c=mix(vec3(.03,.064,.079),vec3(.68,.78,.83),foam*.87+.11*wave);
        gl_FragColor=vec4(c*(1.-.49*uNight),edge*(.15+.31*foam)*smoothstep(1.,5.,flow));
        #include <colorspace_fragment>
      }`}));return C.renderOrder=18,z.add(C),{group:z,set(P,L,I){z.position.set(L,I>85?.465:.204,ma(I)),z.rotation.y=1.08,y.value=P,S.material=P>=.01?r:l,j.visible=N.visible=C.visible=P>=.01;const _=.9+.47*P;C.scale.set(_,1,_*.84),C.position.y=.052}}}const b=[];let k,x="";return e.visible=!1,{root:e,get analysis(){return k},set(M,z){const y=z.storm?void 0:z.dispatch;if(e.visible=!!y,!y){k=void 0,x="";return}const g=z.state.episode+" "+y.leaks.join(",");if(g===x)return;x=g;for(const S of b)S.group.visible=!1;for(const[S,j]of y.sites.entries()){const N=b[S]??(b[S]=v(S));N.group.visible=!0;const{x:C,z:P}=M.nodes[j];N.set(y.leaks[j],C,P)}const p=y.leaks.some(S=>S>.01),w=Vc(M,y.leaks);t.set(p?w:void 0),k={field:w,risk:[],active:-1,episode:z.state.episode}},dispose(){t.dispose();for(const M of[o,u,n,m,i,r,h,d,l,f])M.dispose()}}}class Hc{view=new Ht(43,1,.15,480);target=new Ut(2,2,{minFilter:Ge,magFilter:Ge,depthBuffer:!0});screen=new Vt;ortho=new sa(-1,1,1,-1,0,1);surface=new ae(new de(2,2),new ce({depthWrite:!1,depthTest:!1,uniforms:{image:{value:this.target.texture},night:{value:0}},vertexShader:"varying vec2 st; void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}",fragmentShader:`
     uniform sampler2D image;
     uniform float night;
     varying vec2 st;
     void main(){
       vec3 col=texture2D(image,st).rgb;
       vec2 e=st*2.-1.;
       col=pow(max(col,vec3(.0)),vec3(.945-.09*night))*(1.06+.22*night);
       col*=1.-.105*dot(e,e);
       gl_FragColor=vec4(col,1.);
       #include <colorspace_fragment>
     }`}));frame=null;source=null;status=null;priority=new G;x=0;z=0;near=0;distance=0;clock=-1;oldKey="";lastText="";focus=-1;heading=1;obstructed=!1;hasWater=!1;vector=new G;previous=new bt;constructor(){this.surface.frustumCulled=!1,this.screen.add(this.surface)}set(e,t,o){this.frame=e.querySelector(".incidentViewport"),this.source=e.querySelector(".incidentLeader"),this.status=e.querySelector("[data-queue]");const a=o.dispatch;if(!a||!this.frame){this.oldKey="",this.lastText="";return}const i=a.focus,r=o.storm?Z[i]:t.nodes[i],h=Math.max(a.leaks[i]??0,a.priorLeaks?.[i]??0),d=[!!o.storm,i,a.verified,h,o.motion].join("/");d!==this.oldKey&&(this.oldKey=d,this.clock=-1,this.lastText=""),this.focus=i,this.x=r.x,this.z=ma(r.z),this.priority.set(this.x,3,this.z),this.near=o.storm?.75:.52+Math.min(1.3,h*h*.029),this.distance=o.storm?9.8:4.45+h*.82,this.hasWater=!!o.storm||(a.leaks[i]??0)>.01,this.obstructed=!o.storm&&h>=4.9&&i<12,this.heading=this.obstructed||o.storm?r.x>0?1:-1:r.x>0?-1:1}render(e,t,o,a,i,r,h,d,l,f,u){if(!this.frame||!this.source)return;const n=this.frame.getBoundingClientRect();if(n.width<5||n.height<5)return;const m=Math.round(n.left),v=Math.round(d-n.bottom),b=Math.round(n.width),k=Math.round(n.height);if(l||this.clock<0){const g=this.vector.set(this.x,.93,this.z).project(o),p=Math.round((.5+g.x*.5)*h),w=Math.round((.5-g.y*.5)*d),S=p>=0&&p<h&&w>=0&&w<d&&g.z<1;if(this.source.style.display=S?"":"none",S){const j=n.bottom<w&&h<=760&&d>h,N=j?n.left+b*.5:n.left,C=j?n.bottom:n.top+k*.53,P=j?C+28:N-32,L=j?[N,P]:[P,C];this.source.firstElementChild?.setAttribute("d","M"+N+" "+C+" L"+L.join(" ")+" L"+p+" "+w);const I=this.source.lastElementChild;I.setAttribute("cx",String(p)),I.setAttribute("cy",String(w))}}if(this.status){const{held:g,queued:p,closed:w,longest:S}=r.stats,j=this.status.dataset.language==="zh",N=g?j?"全區有 "+g+" 輛車受阻，最長車龍 "+S+" 輛":g+" vehicles held, longest queue "+S:"";let C=0,P=0;for(const I of r.drivers)I.node.i+4*I.node.j===this.focus&&(I.trip&&I.node.direction%2===0?P++:!I.roll&&!I.trip&&C++);const L={queued:p,drivers:r.stats.drivers,closed:w,waiting:C,departing:P,longest:S};for(const[I,_]of Object.entries(L))this.status.dataset[I]!==String(_)&&(this.status.dataset[I]=String(_));(this.lastText!==N||this.status.textContent!==N||this.status.dataset.queue!==String(g))&&(this.status.textContent=N,this.status.dataset.queue=String(g),this.status.dataset.traffic=g?"queued":w?"closed":"clear",this.lastText=N)}const x=Math.min(1.42,(this.frame.parentElement?.dataset.enlarged?870:544)/b),M=Math.round(b*x),z=Math.round(k*x);if(i-this.clock>=.031||this.clock<0||M!==this.target.width||z!==this.target.height){this.target.setSize(M,z),this.view.aspect=b/k,this.view.updateProjectionMatrix();const g=this.distance*(this.view.aspect<1.54?.94:1);this.z>85?this.view.position.set(this.x+g*this.heading*.81,1.5+g*.37,this.z+g*.68):this.obstructed?this.view.position.set(this.x+g*this.heading,1.2+g*.46,this.z-g*.54*this.heading):this.view.position.set(this.x+g*this.heading,1+g*.26,this.z+g*.26),this.view.lookAt(this.x,this.near,this.z),this.view.updateMatrixWorld();const p=a.u.echoOn.value;try{f.reflect(e,t,this.view,u&&this.hasWater,this.clock<0,.68,!0),e.setRenderTarget(this.target),e.render(t,this.view),this.clock=i}finally{e.setRenderTarget(null),a.u.echoOn.value=p}}this.surface.material.uniforms.night.value=a.u.uNight.value;const y=e.autoClear;e.getViewport(this.previous);try{e.autoClear=!1,e.setViewport(m,v,b,k),e.render(this.screen,this.ortho)}finally{e.setViewport(this.previous),e.autoClear=y}}dispose(){this.target.dispose(),this.surface.geometry.dispose(),this.surface.material.dispose()}}const Gc=`
varying vec2 st;
uniform sampler2D frame;
uniform highp sampler2D depthBuf;
uniform vec2 size;
uniform mat4 invProjection;
uniform float haze,night,urban,xray;
vec3 point(vec2 uv){
  float depth=texture2D(depthBuf,uv).x;
  vec4 v=invProjection*vec4(uv*2.-1.,depth*2.-1.,1.);
  return v.xyz/v.w;
}
float randomValue(vec2 p){return fract(52.98214*fract(dot(p,vec2(.06711056,.00583715))));}
float shadowing(vec3 at,vec3 normal,float radius,float phase){
  vec2 dir=vec2(cos(phase),sin(phase));
  const mat2 rotate=mat2(-.73736888,.67549029,-.67549029,-.73736888);
  float occ=0.;
  float sizeView=clamp(radius*size.y/max(.15,-at.z)/max(.1,invProjection[1][1]),4.,68.);
  vec2 scale=.5*sizeView/size;
  for(int i=0;i<14;i++){
    dir=rotate*dir;
    vec2 q=st+dir*scale*(.11+.071*float(i));
    vec3 diff=point(q)-at;
    float d2=dot(diff,diff);
    float dotN=dot(diff,normal)*inversesqrt(max(d2,.00004));
    occ+=max(0.,dotN-.061)*max(0.,1.-d2/(radius*radius));
  }
  return clamp(1.-occ*(1.7/14.),.32,1.);
}
void main(){
  vec3 p=point(st);
  vec3 px=point(st+vec2(1./size.x,0.))-p;
  vec3 py=point(st+vec2(0.,1./size.y))-p;
  vec3 left=p-point(st-vec2(1./size.x,0.));
  vec3 bottom=p-point(st-vec2(0.,1./size.y));
  vec3 n=cross(abs(px.z)<abs(left.z)?px:left,abs(py.z)<abs(bottom.z)?py:bottom);
  n*=inversesqrt(max(1.e-12,dot(n,n)));
  float r=randomValue(gl_FragCoord.xy);
  vec3 color=texture2D(frame,st).rgb;
  if(-p.z<655.){
     float radius=min(13.,.98+.027*abs(p.z));
     float ao=shadowing(p,n,r*0.03+radius,r*1.96);
     color*=mix(1.,ao,(1.-smoothstep(460.,650.,-p.z))*(.61+.32*urban));
  }
  // Energy-preserving soft shoulder and a small bloom around luminous areas.
  vec3 glow=textureLod(frame,st,2.8).rgb*.47+textureLod(frame,st,4.).rgb*.33+textureLod(frame,st,5.5).rgb*.20;
  color+=max(vec3(0.),glow-vec3(.49-.356*night))*(.175+.43*night)*urban;
  if(xray>.5){
    vec3 halo=textureLod(frame,st,2.1).rgb*.5+textureLod(frame,st,3.4).rgb*.3+textureLod(frame,st,5.).rgb*.2;
    color+=max(vec3(0.),halo-vec3(.084))*.39;
    color*=1.0-.095*dot(st*2.-1.,st*2.-1.);
  }
  float lum=dot(color,vec3(.2126,.7152,.0722));
  color=mix(vec3(lum),color,1.012+urban*(.049-.063*night));
  vec3 accent=mix(vec3(.885,.97,1.06),vec3(1.055,1.011,.953),smoothstep(.026,.47,lum));
  color=mix(color,color*accent,urban);
  // Film toe retains shape in shaded fabrics and on the night quay.
  vec3 toe=vec3(.0026,.0031,.0044)*(.45+night);
  vec3 dark=max(color,vec3(0.));
  float mask=1.-smoothstep(.008,.17,lum);
  color=mix(color,dark*(1.069+.33*night*mask)+toe*mask,urban);
  color*=1.-urban*.058*(1.-night)*smoothstep(.02,.12,lum)*(1.-smoothstep(.15,.48,lum));
  float peak=max(color.b,max(color.r,color.g));
  if(peak>.76){
    float top=.76+.28*(1.-exp(-3.57143*(peak-.76)));
    color*=top/peak;
    color=mix(color,vec3(top),.21*smoothstep(1.,3.,peak));
  }
  vec2 edge=st*2.-1.;
  color*=1.-urban*.087*dot(edge,edge);
  gl_FragColor=vec4(max(color,vec3(.0)),1.);
  #include <colorspace_fragment>
  gl_FragColor.rgb+=(r-.5)*.006*urban;
}`;class Kc{camera=new sa(-1,1,1,-1,0,1);screen=new Vt;quad;target;uniforms;dims=new Te;constructor(e){const t=new an(1,1,on);t.format=nn,this.target=new Ut(1,1,{depthBuffer:!0,depthTexture:t,samples:Math.min(e.capabilities.maxSamples,2),type:e.extensions.has("EXT_color_buffer_float")?rn:to,minFilter:gs,magFilter:Ge,generateMipmaps:!0}),this.uniforms={size:{value:this.dims},frame:{value:this.target.texture},depthBuf:{value:t},invProjection:{value:new ee},night:{value:0},urban:{value:1},xray:{value:0}},this.quad=new ae(new de(2,2),new ce({depthTest:!1,depthWrite:!1,uniforms:this.uniforms,vertexShader:"varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}",fragmentShader:Gc})),this.quad.frustumCulled=!1,this.screen.add(this.quad)}render(e,t,o,a,i,r=!1){e.getDrawingBufferSize(this.dims),this.target.setSize(this.dims.x,this.dims.y),this.uniforms.night.value=a,this.uniforms.urban.value=i?1:0,this.uniforms.xray.value=r?1:0,this.uniforms.invProjection.value.copy(o.projectionMatrixInverse),e.setRenderTarget(this.target),e.render(t,o),e.setRenderTarget(null),e.render(this.screen,this.camera)}dispose(){this.target.dispose(),this.quad.geometry.dispose(),this.quad.material.dispose()}}function Xc(s){const e=new qe(void 0,!1),t=e.box.bind(e),o=e.beam.bind(e),a="#75828a",i="#1b2329",r="#e5e4c8",h="#ffab17",d="#1d3139",l=new ce({uniforms:{clock:s.u.uClock},vertexShader:"void main(){gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}",fragmentShader:`uniform float clock;
   void main(){
     float f=pow(max(0.,cos(clock*7.6)),6.);
     gl_FragColor=vec4(1.,.19+.55*f,.018+.28*f,1.);
     #include <colorspace_fragment>
   }`});e.material("warning",l),t(0,.525,0,2.37,.19,1.29,d),t(0,.661,0,2.22,.09,1.25,a),t(.29,1.18,0,1.55,1.04,1.12,h),t(.29,1.69,0,1.56,.07,1.16,r),t(-.71,1.09,0,.51,.79,1,d);for(const n of[-1,1]){const m=n*.694;o([.02,.705,m-.11],[.02,.705,m+.11],.32,i),o([.02,.705,m-.116],[.02,.705,m+.116],.17,a),o([.02,.705,m-.12],[.02,.705,m+.12],.064,d),t(0,1.058,m,.81,.056,.32,a),t(.52,1.34,n*.568,.78,.45,.034,d);for(let v=0;v<7;v++)t(.52,1.15+v*.064,n*.593,.74,.021,.04,a);t(-.72,1.03,n*.54,.49,.166,.04,h);for(const v of[-1,1])e.cyl(1.085*v,.99,n*.61,.034,1.21,a);o([-1.085,1.59,n*.61],[1.085,1.59,n*.61],.036,a),e.cyl(.87*n,.47,0,.079,.16,d)}e.cyl(-.26,1.79,0,.092,.216,d),e.cyl(-.26,1.947,0,.082,.118,h,!0,"warning"),e.sign(.27,.916,.58,1.07,.242,"P · 145","#162929","#faebc4");for(const[n,m]of[[-1.5,.34],[1.7,-.3]])t(n,.433,m,.37,.066,.37,d),e.shape("tip",n,.719,m,.165,.57,.165,"#ff5426"),e.cyl(n,.72,m,.091,.092,r,!1,"flat");const f=e.finish();function u(n,m,v){const b=new ta(n.map(M=>new G(...M))),k=new Za(b,45,m,12,!1),x=new ao({color:v,metalness:.19,roughness:.55});f.add(new ae(k,x))}return u([[-.7,1.02,.57],[-.82,.8,1.17],[-.37,.502,1.63],[1.52,.5,1.28],[2.36,.477,1.63],[3.16,.34,2.77],[3.66,.244,3.65]],.091,"#2378a1"),u([[-1.12,1.01,0],[-1.56,.85,-.36],[-2,.52,-.27],[-2.87,.48,.32],[-4.3,.48,.2],[-4.82,.4,-.45]],.084,"#253e51"),f.name="Auxiliary pump · 145 L/s",f.visible=!1,{group:f,set(n){const m=n?.analysis;if(f.visible=!!(m?.pumping&&n?.surface&&m.target!==void 0),f.visible){const v=Z[m.target];f.position.set(v.x-9.6,0,v.z-9.36)}}}}function $c(s,e){const t=new Pe;t.name="Street weather and storm inlets";const o=Eo(s),a=Xc(s);t.add(o.root,a.group);const i=Ne(4621),r=new De,h=[];for(let C=0;C<11200;C++){const P=i(),L=i(),I=i();h.push(P,L,I,P,L,I)}r.setAttribute("position",new ze(h,3));const d=new oa(r,new ce({transparent:!0,depthWrite:!1,uniforms:s.u,vertexShader:`
    uniform float uClock,uRain,uNight;
    varying float opacity;
    void main(){
      float high=smoothstep(12.,120.,cameraPosition.y);
      float span=mix(39.,270.,high);
      vec3 size=vec3(span,span*.64,span);
      vec3 offset=vec3(1.6,-10.6,.85);
      float seed=fract(position.y*135.128+position.z*4.23);
      vec3 at=position*size+offset*uClock*(.78+.32*seed);
      vec3 rel=mod(at-cameraPosition+size*.5,size)-size*.5;
      vec3 point=cameraPosition+rel;
      float distance=length(rel);
      float k=1.-smoothstep(.27,.485,distance/span);
      k*=smoothstep(.47,1.54,distance)*(1.-smoothstep(uRain*.76,uRain*.76+.1,fract(173.62*position.x)));
      float head=mod(float(gl_VertexID),2.);
      float len=(.007+.015*seed)*(1.+high*4.);
      point+=offset*head*len;
      if(point.y<.23&&abs(point.x)<153.&&abs(point.z)<110.)k=0.;
      opacity=(.18+.52*seed)*k*(.24+.76*head)*(.5+.19*uRain+.13*uNight);
      gl_Position=projectionMatrix*viewMatrix*vec4(point,1.);
    }`,fragmentShader:`
     varying float opacity;
     void main(){
       gl_FragColor=vec4(.58,.76,.89,opacity);
       #include <colorspace_fragment>
     }`}));d.frustumCulled=!1,d.renderOrder=48,t.add(d);const l=new Pe;t.add(l);const f=Z.slice(0,12).map(C=>{const P=new Pe;P.position.set(C.x,.186,C.z),l.add(P);const L={value:0},I={value:0},_=new ae(new de(6.6,6.6).rotateX(-Math.PI/2),new ce({transparent:!0,depthWrite:!1,uniforms:{...s.u,spill:L,selected:I},vertexShader:`
      varying vec2 p;
      void main(){p=position.xz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
     `,fragmentShader:`
      uniform float uClock,spill,selected;
      varying vec2 p;
      float stripe(float d,float w){return 1.-smoothstep(w,w+max(.001,fwidth(d)),abs(d));}
      void main(){
        float dist=length(p);
        float theta=atan(p.y,p.x);
        vec3 c=mix(vec3(.025,.86,1.),vec3(1.,.14,.03),step(.00001,spill));
        float arcs=smoothstep(.18,.21,fract(theta*1.90986+.036*uClock));
        float ring=stripe(dist-.994,.01)+stripe(dist-1.101,.045)*arcs;
        float pulse=fract(uClock*.68);
        float outward=stripe(dist-1.25-pulse*1.6,.018)*(1.-pulse);
        float water=0.;
        float alpha=0.;
        if(spill>.00001){
          float wave=fract((dist-uClock*1.76+sin(theta*5.+uClock)*.08+sin(theta*13.)*.031)*2.6);
          float band=stripe(wave-.5,.015);
          water=(.032+.24*band)*(1.-smoothstep(.91,2.3,dist));
          alpha+=water;
        }
        float tracker=selected;
        alpha+=tracker*clamp(.86*ring+.66*outward,0.,1.);
        vec3 color=mix(c,vec3(.46,.85,1.),step(.025,water)*step(ring,.4));
        gl_FragColor=vec4(color,alpha);
        #include <colorspace_fragment>
      }
     `}));_.renderOrder=14,P.add(_);const R=new Fs(.001,1,96,30).rotateX(-Math.PI/2),T=new ae(R,new ce({transparent:!0,depthWrite:!1,side:Ce,uniforms:{...s.u,spill:L},vertexShader:`
       uniform float uClock,spill;
       varying vec3 p,v;
       varying float radial;
       void main(){
         float t=uClock;
         float a=atan(position.z,position.x);
         float strength=sqrt(min(1.,1.93*spill));
         float r=length(position.xz);
         float cap=sin(r*17.-4.3*t+.54*sin(5.*a-t))*sin(13.*a+t*4.);
         cap+=.76*sin(a*19.-r*24.+t*5.6)+.47*sin(7.*a+t*5.+r*8.);
         float height=(1.-smoothstep(.52,1.,r))*(.133+.087*sin(3.5*r)+.086*cap*smoothstep(.19,.53,r));
         height+=.076*sin(r*6.28-1.3)*sin(r*6.28-1.3);
         p=position*(.56+strength*.43);
         p.y=(.029+height)*strength*(1.-smoothstep(.87,1.,r));
         vec4 world=modelMatrix*vec4(p,1.);
         v=normalize(cameraPosition-world.xyz);
         radial=r;
         gl_Position=projectionMatrix*viewMatrix*world;
       }`,fragmentShader:`
       uniform sampler2D skyNoise,hydro;
       uniform float uClock,uNight;
       varying vec3 p,v;
       varying float radial;
       void main(){
         vec3 n=normalize(cross(dFdx(p),dFdy(p)));
         vec4 bubble=texture2D(hydro,p.xz*1.2-uClock*.17);
         vec4 foam=texture2D(hydro,p.xz*.58+uClock*.076+vec2(.13,.20)*bubble.rg);
         float bright=pow(clamp(1.-abs(dot(v,n)),.0,1.),.81);
         float froth=smoothstep(.49,.92,foam.r*.83+bubble.b*.21+foam.g*.19+.34*p.y);
         vec3 c=mix(vec3(.032,.067,.081),vec3(.54,.69,.72),.13*foam.r+.63*bright);
         c=mix(c,vec3(.86,.912,.93),froth);
         gl_FragColor=vec4(c*(.85-.54*uNight),.88*(1.-smoothstep(.51,1.,radial)));
         #include <colorspace_fragment>
       }`}));T.renderOrder=15,P.add(T);const A=pa(s,"shaft",L,1448+C.id*33);return P.add(A),{group:P,flow:L,selected:I,jet:A,volume:T}}),u=new Ut(2,2,{depthBuffer:!0,minFilter:Ge}),n=new Ht,m=new Te,v=new G,b=new G,k=new G(0,1,0),x=new qs,M=new bt,z=new bt,y=e.getObjectByName("cube:tarmac"),g=s.u,p=new ee().set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1);let w=-2,S=!1;return{root:t,set:C=>{d.visible=g.uRain.value>0,l.visible=!!C?.surface;const P=C?.surface?C.analysis?.field:void 0;if(o.set(P),a.set(C),l.visible&&C)for(const[L,I]of f.entries()){I.flow.value=C.frame.items[L].spill;const _=Z[L],R=P?.sample(_.x,_.z)??0;I.group.position.y=P?Math.max(.184,.154+R):.186,I.selected.value=+(C.focus===L),I.volume.visible=I.jet.visible=I.flow.value>1e-6,I.group.visible=I.jet.visible||I.selected.value===1}t.visible=d.visible||l.visible},reflect:(C,P,L,I,_,R,T=!1)=>{if(g.streetEcho.value=null,g.echoOn.value=0,!I||!y||!T&&!g.uWet.value||L.position.y>165)return;const A=g.uClock.value;if(!_&&T===S&&A>=w&&A-w<(T?.084:.06)){g.streetEcho.value=u.texture,g.echoOn.value=1;return}w=A,S=T,C.getDrawingBufferSize(m);const D=Math.min(.58*R,1280/m.x);u.setSize(Math.max(1,Math.floor(D*m.x)),Math.max(1,Math.floor(D*m.y))),n.copy(L,!1),n.position.y=.292-L.position.y,L.getWorldDirection(b).reflect(k),n.up.set(0,1,0).applyQuaternion(L.quaternion).reflect(k),n.lookAt(v.copy(n.position).add(b)),n.updateMatrixWorld();const q=n.projectionMatrix.elements;x.set(k,-.254).applyMatrix4(n.matrixWorldInverse),M.set(x.normal.x,x.normal.y,x.normal.z,x.constant),z.set((Math.sign(M.x)+q[8])/q[0],(Math.sign(M.y)+q[9])/q[5],-1,(1+q[10])/q[14]);const W=M.dot(z);if(Math.abs(W)<.001)return;M.multiplyScalar(2/W),q[2]=M.x,q[6]=M.y,q[10]=M.z+1,q[14]=M.w,n.projectionMatrixInverse.copy(n.projectionMatrix).invert(),g.streetProjection.value.copy(p).multiply(n.projectionMatrix).multiply(n.matrixWorldInverse);const B=C.getRenderTarget(),O=t.visible,F=y.visible;t.visible=!1,y.visible=!1;try{C.setRenderTarget(u),C.render(P,n)}finally{C.setRenderTarget(B),t.visible=O,y.visible=F}g.streetEcho.value=u.texture,g.echoOn.value=1},dispose(){u.dispose(),o.dispose()}}}const Yc=`
varying vec3 vP;
varying vec4 vReflection;
uniform sampler2D skyNoise,echo,hydro;
uniform vec3 uSkyBase,uSkyTop,uSun,uWater,uSunDir,uHaze;
uniform float uClock,uNight,uFog,uRain;
uniform float mirror,fleet;
uniform vec4 trail[3];
vec2 waves(vec2 p){
  vec2 drift=vec2(.6,.3)*uClock;
  mat2 spin=mat2(.764,.645,-.645,.764);
  vec2 n=texture2D(skyNoise,(p*vec2(.12,.38)+drift)/256.).rg-.5;
  vec2 m=texture2D(skyNoise,((spin*p)*vec2(.34,.89)-drift*.9)/256.).br-.5;
  vec2 s=texture2D(skyNoise,((spin*p)*vec2(1.1,2.3)+drift*1.81)/256.).ga-.5;
  vec2 f=texture2D(skyNoise,(p*vec2(2.4,5.8)+drift*3.3)/256.).rg-.5;
  vec2 h=vec2(.73,.45)*cos(dot(p,vec2(.38,.62))+.84*uClock);
  h+=vec2(-.3,.55)*cos(dot(p,vec2(-.21,.88))-.56*uClock);
  vec4 r=texture2D(hydro,(spin*p*vec2(.12,.29)+drift*.48)/11.);
  vec2 ripple=(r.rg-.5)*.13;
  return (h*.037+n*.087+m*.098+s*.081+f*.044+ripple)*(.88+uRain*.49);
}
float wake(vec2 at,vec4 boat,float scale){
 vec2 offset=(at-boat.xy)/scale;
 vec2 p=vec2(-dot(offset,boat.zw),dot(offset,vec2(-boat.w,boat.z)));
 float s=max(0.,p.x);
 float spread=abs(p.y);
 float bow=(1.-smoothstep(-1.,9.,p.x))*smoothstep(-9.3,-4.2,p.x);
 float along=smoothstep(-1.,9.,p.x)*(1.-smoothstep(19.,73.,s));
 vec4 curl=texture2D(hydro,at*.076+boat.zw*uClock*.043);
 vec4 density=texture2D(hydro,p*vec2(.04,.17)+.18*curl.rg-vec2(.62,.0)*uClock);
 float edge=spread-2.8-.263*p.x+.48*sin(1.7*spread+.44*s-2.85*uClock)+1.22*(curl.g-.47);
 float crest=exp(-abs(edge)*1.84)+.48*exp(-abs(edge+1.08)*2.81);
 float entry=exp(-abs(spread-(2.7+min(.0,p.x+4.)*.42))*1.83);
 float churn=.28+.87*density.r+.86*curl.b;
 float boiling=smoothstep(.16,.67,density.g+curl.r*.18);
 float prop=smoothstep(6.,12.,s)*exp(-spread*.34)*(1.-smoothstep(14.,43.,s));
 return mix(.34,1.,boiling)*(churn*(.51*along*crest+.48*entry*bow)+prop*.83);
}
void main(){
 vec2 p=vP.xz;
 vec2 box=abs(p)-vec2(154.,111.);
 if(max(box.x,box.y)<-.65)discard;
 float shore=max(0.,length(max(box,vec2(0)))+min(max(box.x,box.y),0.));
 vec3 eye=cameraPosition-vP;
 float dist=length(eye);
 vec3 view=eye/max(dist,.0001);
 vec2 w=waves(p);
 vec3 normal=normalize(vec3(w.x,1.,w.y));
 vec3 refl=reflect(-view,normal);
 float ndv=clamp(dot(normal,view),0.,1.);
 float fresnel=.12+.84*pow(1.-ndv,3.13);
 vec3 sky=mix(uSkyBase,uSkyTop,pow(max(0.,1.-exp(-max(.0,refl.y)*3.85)),.66));
 float aiming=clamp(dot(refl,uSunDir),0.,1.);
 sky+=uSun*pow(aiming,6.)*.31;
 vec3 seen=sky;
 if(mirror>.5){
   vec2 uv=vReflection.xy/vReflection.w;
   uv+=vec2(.75,1.)*w*(.13+.22*smoothstep(10.,245.,dist))*(1.-.52*ndv);
   vec2 edge=smoothstep(vec2(.0),vec2(.029),min(uv,1.-uv));
   vec3 image=texture2D(echo,clamp(uv,.002,.998)).rgb;
   seen=mix(sky,image,edge.x*edge.y*.95);
 }
 float under=texture2D(skyNoise,p*.00029).r;
 vec3 aqua=mix(uWater*vec3(.46,.58,.63),uWater*vec3(1.02,1.47,1.12),.19+.62*(1.-smoothstep(1.,108.,shore+under*27.)));
 aqua*=.86+.24*under+.084*normal.z;
 aqua*=.54+.46*smoothstep(.5,12.,shore);
 float current=texture2D(hydro,p*.004+vec2(uClock*.003,.01)).g;
 aqua*=vec3(.66,.64,.73)*(.66+.43*current);
 vec3 col=mix(aqua,seen,fresnel);
 float chop=texture2D(hydro,p*.044+uClock*.01).a;
 float breaking=smoothstep(.15,.255,length(w))*smoothstep(.64,.94,chop);
 col+=breaking*vec3(.13,.19,.21)*(1.-.87*uNight);
 float glitter=pow(aiming,723.)*4.7+pow(aiming,82.)*.19;
 col+=glitter*uSun*(1.-.78*uNight);
 float mist=1.-exp(-pow(dist*uFog*.89,2.));
 float surf=texture2D(skyNoise,p*vec2(.003,.009)+uClock*.0012).g;
 float wallSpray=(1.-smoothstep(.21,2.6,shore+1.4*w.y))*(.056+.31*surf)*(.79+1.6*chop);
 float foam=fleet*(wake(p,trail[0],1.)+wake(p,trail[1],.88)+.71*wake(p,trail[2],.54));
 foam=wallSpray+foam*(.46+.94*surf);
 col=mix(col,vec3(.77,.92,.91)*(1.-uNight*.68),min(foam,.78));
 col=mix(col,uHaze,mist);
 gl_FragColor=vec4(col,1.);
 #include <colorspace_fragment>
}`;function Zc(s,e){const t=new Ut(640,360,{depthBuffer:!0,minFilter:Ge}),o=new Ht,a=new ee,i=new ee,r={...s.u,trail:{value:e},fleet:{value:1},echo:{value:t.texture},mirror:{value:0},lookup:{value:i}},h=new ce({uniforms:r,vertexShader:`
    varying vec3 vP;
    varying vec4 vReflection;
    uniform mat4 lookup;
    uniform float uClock;
    void main(){
     vec4 p=modelMatrix*vec4(position,1.);
     float wave=sin(dot(p.xz,vec2(.38,.62))+.84*uClock);
     wave+=.62*sin(dot(p.xz,vec2(-.21,.88))-.56*uClock);
     p.y+=.053*wave;
     vP=p.xyz;
     vReflection=lookup*p;
     gl_Position=projectionMatrix*viewMatrix*p;
    }`,fragmentShader:Yc}),d=new de(740,740,224,224),l=d.attributes.position,f=M=>M+Math.sign(M)*Math.pow(Math.max(0,Math.abs(M)-260)/110,3)*3540;for(let M=0;M<l.count;M++)l.setXY(M,f(l.getX(M)),f(l.getY(M)));const u=new ae(d,h);u.name="Water · harbour reflections",u.rotation.x=-Math.PI/2,u.position.y=-2.04,u.frustumCulled=!1;const n=new G(0,1,0),m=new G,v=new G,b=new Te;let k=-99;function x(M,z,y,g,p,w){if(r.mirror.value=g?1:0,!g)return;const S=s.u.uClock.value;if(!p&&S>=k&&S-k<.16)return;k=S,M.getDrawingBufferSize(b);const j=Math.min(w,1152/b.x),N=Math.max(2,Math.round(b.x*j)),C=Math.max(2,Math.round(b.y*j));(N!==t.width||C!==t.height)&&t.setSize(N,C),o.copy(y,!1),o.position.y=2*u.position.y-y.position.y,y.getWorldDirection(m).reflect(n),o.up.set(0,1,0).applyQuaternion(y.quaternion).reflect(n),o.lookAt(v.copy(o.position).add(m)),o.updateMatrixWorld(),a.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1),i.copy(a).multiply(o.projectionMatrix).multiply(o.matrixWorldInverse);const P=M.getRenderTarget();u.visible=!1;try{M.setRenderTarget(t),M.render(z,o)}finally{u.visible=!0,M.setRenderTarget(P)}}return{mesh:u,reflect:x,fleet:r.fleet,dispose(){t.dispose()}}}const Rs={asphalt:"asphalt_02_diff_2k",normal:"asphalt_02_nor_gl_2k",rough:"asphalt_02_rough_1k",fine:"asphalt_01_diff_1k",paving:"concrete_pavers_diff_1k",pavers:"concrete_pavers_nor_gl_1k",cement:"concrete_wall_004_diff_1k",aggregate:"concrete_wall_004_nor_gl_1k",grass:"leafy_grass_diff_1k",bark:"bark_brown_01_diff_1k",ridge:"aerial_rocks_02_diff_1k",foliage:"banyan",rooms:"windows",shop:"shops",palm:"fanpalm",housing:"housing",office:"office",trees:"trees"},Oa=new Set(["normal","rough","pavers","aggregate"]);function Jc(s){const e=document.createElement("canvas");e.width=s.naturalWidth,e.height=s.naturalHeight;const t=e.getContext("2d");t.drawImage(s,0,0);const o=t.getImageData(0,0,e.width,e.height),a=o.data;for(let i=0;i<a.length;i+=4){const r=a[i],h=a[i+1],d=a[i+2],l=Math.min(r,d)-h;if(l<4)continue;const f=X.smoothstep(l,4,110);a[i+3]=Math.round(255*(1-f)),a[i]=Math.min(r,h+9)*(1-f)+75*f,a[i+1]=h*(1-f)+101*f,a[i+2]=Math.min(d,h*.91)*(1-f)+43*f}return t.putImageData(o,0,0),e}function Qc(){const s=new Map;let e=!1,t=0,o=!1;function a(r){const h=s.get(r);if(h)return h;const d=new $a;if(s.set(r,d),typeof document>"u")return d;d.name=Rs[r],d.wrapS=d.wrapT=na,d.anisotropy=4,d.colorSpace=Oa.has(r)?cn:Ya;const l=document.createElement("canvas");l.width=l.height=2;const f=l.getContext("2d"),u=r==="foliage"||r==="palm"||r==="trees";u||(f.fillStyle=Oa.has(r)?"#8080ff":r==="asphalt"||r==="fine"?"#595654":"#827e77",f.fillRect(0,0,2,2)),d.image=l,d.needsUpdate=!0;const n=new Image;return n.decoding="async",t++,n.onload=()=>{e||(d.dispose(),d.image=u?Jc(n):n,d.needsUpdate=!0,t--,o=!0)},n.onerror=()=>{t--,console.error("Missing local surface "+Rs[r])},n.src="/static/surface/"+Rs[r]+".jpg",d}function i(){return!t&&o?(o=!1,!0):!1}return{get:a,changed:i,dispose(){e=!0;for(const r of s.values())r.dispose();s.clear()}}}function el(){const e=new Uint8Array(262144);let t=18533;const o=()=>(t=Math.imul(t,1664525)+1013904223>>>0,t/4294967296),a=(n,m,v)=>n+(m-n)*v,i=n=>n*n*(3-2*n),r=n=>{const m=n-1,v=Float32Array.from({length:n*n},o);return(b,k)=>{const x=b*n,M=k*n,z=Math.floor(x),y=Math.floor(M),g=z&m,p=z+1&m,w=(y&m)*n,S=(y+1&m)*n,j=i(x-z);return a(a(v[w+g],v[w+p],j),a(v[S+g],v[S+p],j),i(M-y))}},h=[4,8,16,32,64,128,256].map(r),d=(n,m)=>{let v=0,b=.389;for(const k of h)v+=b*k(n,m),b*=.625;return v},l=Float32Array.from({length:256},o),f=Float32Array.from({length:256},o);for(let n=0,m=0;n<256;n++)for(let v=0;v<256;v++){const b=v/256,k=n/256,x=d(b,k),M=d(k-.17,1-b),z=b*16+.43*x,y=k*16+.38*M;let g=5,p=5;for(let w=Math.floor(y)-1;w<=Math.floor(y)+1;w++)for(let S=Math.floor(z)-1;S<=Math.floor(z)+1;S++){const j=(S&15)+16*(w&15),N=z-S-l[j],C=y-w-f[j],P=N*N+C*C;P<g?(p=g,g=P):P<p&&(p=P)}e[m++]=255*x,e[m++]=255*M,e[m++]=Math.round(255*(1-Math.min(1,Math.sqrt(p)-Math.sqrt(g)))),e[m++]=Math.round(255*(1-Math.min(1,Math.sqrt(g))))}const u=new aa(e,256,256,oo);return u.name="Periodic density, wind shear, foam border, cell interior",u.wrapS=u.wrapT=na,u.minFilter=gs,u.magFilter=Ge,u.generateMipmaps=!0,u.needsUpdate=!0,u}const _s=[[0,"#9baded","#435172","#051125","#263d5a","#052439","#7d9bcc",.48,.81,1,.00104],[4.7,"#adbdf9","#565982","#0a1936","#344d71","#083458","#96a7dc",.51,.8,1,.00103],[5.5,"#c1b8f3","#db9596","#242e63","#8a829b","#134769","#b7bde6",.85,.67,.79,.00105],[6.4,"#ffae6a","#ffd294","#5679ab","#e9b799","#205576","#c9bcdc",1.4,1.84,.17,.001],[7.4,"#ffdaac","#ffe7bd","#5988b8","#c1d1dc","#166587","#cadeff",1.55,3.08,0,8e-4],[9.8,"#fff1d9","#dcf3ff","#247bc4","#b0ccdf","#0a7496","#e6f0ff",1.65,2.71,0,7e-4],[12.2,"#fff8ea","#cde6ef","#247cc6","#b2d3e4","#0a7895","#d9e9fe",1.63,2.86,0,63e-5],[15.5,"#fff1db","#e4f0fb","#3278ba","#b6cddd","#146d8f","#ddebff",1.69,2.73,0,71e-5],[17.25,"#ffdaa0","#ffe5b9","#4476ac","#c4c5cd","#1c6680","#c7deff",1.57,3.21,.01,82e-5],[18.12,"#ffa065","#ffc48f","#535e94","#dda28b","#214f68","#c4c8ee",1.31,2.38,.34,.00105],[18.82,"#a9b9fa","#ce7983","#172952","#655f87","#07304e","#a3b8df",.73,.64,.96,.00106],[19.9,"#9daef5","#626885","#061735","#304b72","#092939","#8ba9e5",.52,.78,1,.00102],[24,"#9baded","#435172","#051125","#263d5a","#052439","#7d9bcc",.48,.81,1,.00104]];function tl(s){const e=X.euclideanModulo(s,1440)/60,t=_s.findIndex(m=>m[0]>e),[o,a]=[_s[t-1],_s[t]],i=X.smoothstep(e,o[0],a[0]),r=m=>new ne(o[m]).lerp(new ne(a[m]),i),h=m=>X.lerp(o[m],a[m],i),d=(e-6.15)*Math.PI/12,l=h(9),f=new G(-Math.cos(d),Math.max(.095,.88*Math.sin(d)),.34-.14*Math.cos(d)).normalize(),u=new G(Math.sin(d)*.65,.56,-.7).normalize(),n=new St().setFromUnitVectors(f,u);return f.applyQuaternion(new St().slerp(n,l)).normalize(),{sun:f,sunColor:r(1),horizon:r(2),zenith:r(3),mist:r(4),water:r(5),secondary:r(6),ambient:h(7),intensity:h(8),stars:l,fog:h(10)}}function sl(){const s=Ne(5091),e=256,t=new Uint8Array(e*e*4);for(let a=0;a<t.length;a++)t[a]=Math.floor(s()*256);const o=new aa(t,e,e,oo);return o.wrapS=o.wrapT=na,o.magFilter=Ge,o.minFilter=gs,o.generateMipmaps=!0,o.needsUpdate=!0,o}function al(){const s=Qc(),e={uRain:{value:0},uWet:{value:0},streetEcho:{value:null},streetProjection:{value:new ee},echoOn:{value:0},hydro:{value:el()},skyNoise:{value:sl()},uSkyTop:{value:new ne},uSkyBase:{value:new ne},uHaze:{value:new ne},uWater:{value:new ne},uSunDir:{value:new G},uSun:{value:new ne},uNight:{value:0},uClock:{value:0},uFog:{value:.001}},t=new ln(12441054,84e-5),o=new Ws(16777215,2),a=new no(16777215,10987701,1.8),i=new ae(new it(4600,38,20),new ce({side:io,depthWrite:!1,fog:!1,uniforms:e,vertexShader:`varying vec3 ray;
   void main(){
     ray=position;
     vec4 positionClip=projectionMatrix*viewMatrix*vec4(position+cameraPosition,1.);
     gl_Position=positionClip.xyww;
   }`,fragmentShader:`
   varying vec3 ray;
   uniform vec3 uSkyBase,uSkyTop,uHaze,uSunDir,uSun;
   uniform float uClock,uNight,uRain;
   uniform sampler2D skyNoise,hydro;
   float field(vec2 q){
     // Two wind scales and a warped high-frequency edge. Use mip levels for
     // grazing views to suppress subpixel cloud shimmer at the horizon.
     vec4 base=texture2D(hydro,q);
     vec4 curl=texture2D(hydro,q*3.27+.26*base.rg);
     return .73*base.r+.30*curl.g-.11*abs(base.g-.51);
   }
   void main(){
     vec3 v=normalize(ray);
     float c=clamp(dot(v,uSunDir),0.,1.);
     float y=max(.0,v.y),day=1.-uNight;
     float wet=sqrt(uRain);
     float haze=exp(-3.68*y);
     float horizontal=smoothstep(-.032,.056,v.y);
     vec3 zenith=uSkyTop*vec3(.84,.94,1.);
     vec3 sky=mix(zenith,uSkyBase,pow(haze,1.39));
     sky+=uSun*(.13+.31*day)*pow(c,6.)*(1.-wet*.86);
     float cover=0.;
     if(v.y>-.03){
        vec2 wind=vec2(uClock*.0018,-uClock*.00091);
        vec2 q=v.xz/(y+.13)*vec2(.162,.254)+vec2(.394,.586)+wind;
        vec2 light=uSunDir.xz*.069;
        float deck=field(q);
        float billow=field(q*2.28+.42*wind+.05*deck);
        float shape=deck*.67+billow*.33;
        float body=smoothstep(.448-.164*wet,.663-.15*wet,shape);
        float lit=clamp(.58+3.42*(deck-field(q+light))+.58*(billow-.52),.0,1.);
        float edge=pow(max(.0,4.*body*(1.-body)),1.5);
        vec3 shadow=mix(uHaze*vec3(.67,.82,.97),uSkyTop*vec3(.88,.91,1.),.42);
        vec3 highlight=mix(uSun*1.26+uHaze*.38,uHaze*(1.19-.34*wet),wet);
        vec3 cloud=mix(shadow,highlight,lit*.74+.21*smoothstep(.42,.72,billow));
        cloud*=.19+.81*day;
        vec2 wisps=q*vec2(.42,.94)+wind*.31;
        float thin=smoothstep(.495,.69,field(wisps))*.18*day;
        sky=mix(sky,uHaze*1.34,thin);
        sky=mix(sky,mix(uHaze,uSkyTop,.25+.51*y)*(.77+.23*lit),wet*.96);
        sky+=uSun*(.39*pow(c,22.)+.76*pow(c,184.)+.96*pow(c,1780.))*(1.-.94*wet);
        float disk=smoothstep(.999904,.999989,c);
        sky+=mix(uSun*11.4,vec3(1.68,1.98,2.28),uNight)*disk*(1.-wet);
        cover=body*smoothstep(.0,.125,y);
        sky=mix(sky,cloud,cover*(.81+.15*wet));
        sky+=edge*pow(c,16.)*uSun*.55*(1.-wet);
        vec2 stars=v.xz/(.80+y)*179.;
        vec4 seed=texture2D(skyNoise,(floor(stars)+.5)/256.);
        float point=(1.-smoothstep(.0,.128,length(fract(stars)-.5))) * step(.982,seed.x);
        sky+=mix(vec3(.56,.71,1.),vec3(1.,.88,.73),seed.a)*point*uNight*smoothstep(.08,.61,y)*(.29+.46*seed.y)*(1.-cover)*(1.-wet);
     }
     sky=mix(uHaze,sky,horizontal);
     gl_FragColor=vec4(sky,1.);
     #include <colorspace_fragment>
   }`}));i.frustumCulled=!1,i.renderOrder=64,i.name="Atmospheric scattering and cloud cover";let r=84e-5;function h(l,f){const u=r*Math.min(1,(f?155:350)/Math.max(1,l));e.uFog.value=u,t.density=u}function d(l,f=0,u=0){e.uRain.value=f,e.uWet.value=u;const n=tl(l);if(e.uSkyTop.value.copy(n.zenith),e.uSkyBase.value.copy(n.horizon),e.uHaze.value.copy(n.mist),e.uWater.value.copy(n.water),e.uSunDir.value.copy(n.sun),e.uSun.value.copy(n.sunColor),e.uNight.value=n.stars,e.uFog.value=n.fog,t.color.copy(e.uHaze.value),t.density=n.fog,r=n.fog,o.position.copy(e.uSunDir.value).multiplyScalar(349),o.color.copy(e.uSun.value),o.intensity=n.intensity,a.color.copy(n.secondary),a.intensity=n.ambient+n.stars*.135,a.groundColor.set("#a9988d").lerp(new ne("#888697"),n.stars),f>0){const m=Math.sqrt(f),v=new ne("#8f9fac").lerp(new ne("#20314b"),n.stars);e.uHaze.value.lerp(v,m*.89),e.uSkyTop.value.lerp(v,m*.68),e.uWater.value.lerp(v,m*.29),e.uSun.value.multiplyScalar(1-.68*m),o.intensity*=1-.74*m,a.intensity*=1-.18*m,a.color.lerp(v,m*.24),r+=.00148*m,t.color.copy(e.uHaze.value)}}return d(610),{sun:o,fill:a,fog:t,dome:i,u:e,surfaces:s,mode:d,range:h,dispose(){s.dispose(),e.skyNoise.value.dispose(),e.hydro.value.dispose()}}}function ol(s,e){const t=Math.hypot(s,e),o=Math.atan2(e,s),a=1450+185*Math.sin(o*5)+218*Math.cos(o*3-2),i=l=>Math.sin(s*l+Math.sin(e*l*.56))*Math.cos(e*l*.96),r=Math.abs(i(.0047))*155+Math.abs(i(.012))*65+32*i(.019)+13*i(.054)+4*i(.112),h=1+Math.sin(o*7)*.18+Math.cos(o*4-.8)*.18,d=Math.exp(-Math.pow((t-a)/618,2));return(150+r)*d*h+48*Math.sin(o*4+1.1)+18*Math.sin(o*11)-40}function nl(s){const o=[],a=[],i=[],r=new ne,h=new ne("#224c3b"),d=new ne("#789349");for(let n=0;n<=96;n++){const m=462+n*23;for(let v=0;v<=748;v++){const b=v/748*Math.PI*2-Math.PI,k=Math.cos(b)*m,x=Math.sin(b)*m;let M=ol(k,x);const z=664+80*Math.cos(b*3);M=.765*M*X.smoothstep(m,z,z+288)-24*(1-X.smoothstep(m,z,z+116)),M+=X.smoothstep(M,12,138)*(4.2*Math.sin(k*.113+Math.sin(.11*x))+3.3*Math.sin(.182*x+.051*k)),o.push(k,M,x),r.copy(h).lerp(d,.28+.16*Math.sin(x*.02)+.13*Math.sin(.118*k-.05*x)+M*75e-5),M>210&&r.lerp(new ne("#736b58"),X.smoothstep(M,196,378)*.48),i.push(r.r,r.g,r.b);const y=n*749+v;v<748&&n<96&&a.push(y,y+1,y+748+1,y+1,y+748+2,y+748+1)}}const l=new De;l.setAttribute("position",new ze(o,3)),l.setAttribute("color",new ze(i,3)),l.setIndex(a),l.computeVertexNormals();const f=new ce({side:Ce,vertexColors:!0,uniforms:{...s.u,bedrock:{value:s.surfaces.get("ridge")}},vertexShader:`
    varying vec3 hill,face,pigment;
    void main(){hill=position;face=normal;pigment=color;gl_Position=projectionMatrix*modelViewMatrix*vec4(hill,1.);}
   `,fragmentShader:`
     varying vec3 hill,face,pigment;
     uniform float uClock,uNight,uRain,uFog;
     uniform sampler2D hydro,bedrock;
     uniform vec3 uHaze,uSun,uSunDir,uSkyBase;
     void main(){
       vec3 eye=cameraPosition-hill;
       float d=length(eye);
       vec3 n=normalize(face);
       vec2 p=hill.xz+hill.y*vec2(.32,.59);
       vec4 broad=texture2D(hydro,p/550.);
       vec4 rock=texture2D(hydro,p/110.);
       vec3 cliffs=texture2D(bedrock,p*vec2(.0048,.0038)+hill.y*.008).rgb;
       float cliff=smoothstep(.31,.76,(1.-abs(n.y))+.51*broad.g+.42*rock.r-.21);
       float growth=clamp(.71+.63*(rock.g-.52)+.69*(broad.r-.55),.19,1.3);
       vec3 vegetation=mix(pigment*vec3(.68,.79,.77),vec3(.028,.083,.069),broad.r)*growth;
       vec3 albedo=mix(vegetation,cliffs*vec3(.67,.73,.73),cliff*.69);
       float horizon=clamp(1.-hill.y/320.,.0,1.);
       float band=texture2D(hydro,p*.00063+vec2(uClock*.0007,0.)).g;
       float light=smoothstep(-.29,.97,dot(n,uSunDir))*(.52+.64*band);
       vec3 col=albedo*((.47+.63*light)*uSun+vec3(.17,.28,.34))*(1.-.73*uNight);
       float rim=pow(max(0.,dot(uSunDir,-normalize(eye))),6.);
       float fogScale=clamp(uFog,.00032,.00114);
       float mist=1.-exp(-max(.0,d-265.)*fogScale*(.42+.83*horizon+.33*sqrt(uRain)));
       float low=smoothstep(.25,.74,band+rock.g*.19)*horizon;
       vec3 blue=mix(uHaze*vec3(.52,.76,.95),uHaze,.31+.66*rim);
       vec3 air=mix(blue,uHaze,clamp(.42*low+.61*smoothstep(1220.,2110.,d)+.21*rim,.0,1.));
       col=mix(col,air,clamp(mist+.116*low+.081*rim,.0,.94));
       gl_FragColor=vec4(col,1.);
       #include <colorspace_fragment>
     }`}),u=new ae(l,f);return u.name="Folded coastal ridges",u}function il(){const s=Ne(2597);return Fe(256,512,e=>{e.fillStyle="#d6e2e9",e.fillRect(0,0,256,512);for(let t=0;t<512;t+=13)for(let o=0;o<256;o+=13)e.fillStyle=le(s,["#667b93","#738da2","#6a829a","#8d99aa","#8095a4"]),e.fillRect(o+1,t+1,11,9),e.fillStyle=s()<.24?"#ffc880":"#879ab1",e.fillRect(o+2,t+2,8,3);for(let t=32;t<256;t+=52)e.fillStyle="#c6d3d9",e.fillRect(t,0,3,512)})}function rl(s){const e=new Pe;e.name="Victoria Reach · Outer islands";const t=new qe(void 0,!1),o=Ne(502),a=["#cdc5bd","#bdcad4","#8dabbc","#b0bdc7","#d6cec2","#ecd1af"],i=new _e({map:il()});i.onBeforeCompile=r=>{Object.assign(r.uniforms,s.u,{outskirts:{value:s.surfaces.get("housing")}}),r.vertexShader=`varying vec3 localFace;varying float streetNumber;
`+r.vertexShader.replace("#include <begin_vertex>",`
      #include <begin_vertex>
      vec3 dimensions=vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz));
      localFace=vec3(vMapUv*vec2(abs(normal.x)>.5?dimensions.z:dimensions.x,dimensions.y),abs(normal.y));
      streetNumber=fract(dot(instanceMatrix[3].xz,vec2(.1542,.2763)));
    `),r.fragmentShader=`varying vec3 localFace;varying float streetNumber;uniform sampler2D outskirts,skyNoise;uniform float uNight,uRain;uniform vec3 uHaze;
`+r.fragmentShader.replace("#include <opaque_fragment>",`
      vec3 cell=texture2D(map,vMapUv).rgb;
      vec2 windows=localFace.xy/vec2(3.46,3.14);
      vec3 wall=texture2D(outskirts,windows/vec2(6.,9.)).rgb;
      vec4 unit=texture2D(skyNoise,(floor(windows)+floor(streetNumber*136.)+.5)/256.);
      vec2 edge=abs(fract(windows)-.5);
      float mask=(1.-smoothstep(.244,.41,edge.x))*(1.-smoothstep(.171,.343,edge.y));
      float rare=smoothstep(.69+.18*streetNumber,.91,unit.g)*mask*(1.-localFace.z);
      vec3 lamp=mix(vec3(.52,.73,.99),vec3(1.,.617,.255),smoothstep(.17,.51,unit.a));
      outgoingLight*=mix(vec3(1.),.38+wall*1.9,.71*streetNumber);
      outgoingLight+=lamp*uNight*(.74*rare+.41*smoothstep(.051,.4,cell.r-cell.b));
      outgoingLight+=vec3(.064,.103,.16)*(.18+.51*streetNumber)*(1.-uNight);
      float trim=1.-smoothstep(.057,.236,abs(localFace.y-1.69));
      outgoingLight+=vec3(.62,.43,.275)*trim*uNight;
      #include <opaque_fragment>`).replace("#include <fog_fragment>",`
      float mist=1.-exp(-vFogDepth*min(.00221,fogDensity)*(.88+.16*uRain));
      gl_FragColor.rgb=mix(gl_FragColor.rgb,uHaze*vec3(.86,.94,1.),mist*.81);
    `)},t.material("skyline",i);for(let r=0;r<285;r++){const h=r/285*Math.PI*2,d=609+38*Math.cos(h*3)+28*Math.sin(h*7);if((Math.sin(h*3+1.6)>.79||Math.sin(h*8-.26)>.9)&&r%4!==0)continue;const f=Math.cos(h),u=Math.sin(h);t.box(f*(d+67),-2,u*(d+67),154,6,22,"#53606b",-h),t.box(f*(d+11),1,u*(d+11),23,3,23,"#c2bab0",-h);for(let n=0;n<3;n++){if(o()<.19)continue;const m=d+21+n*43+o()*9,v=13+o()*12,b=16+o()*19,x=10+(34+Math.pow(.5+.5*Math.cos(h*3.87-.6),7)*89+Math.pow(.5+.5*Math.sin(h*5.3+3),4)*85)*Math.pow(o(),1.41)+(n===2?12:0),M=f*m,z=u*m,y=-h+o()*.16;t.box(M,x*.5,z,v,x+4,b,le(o,a),y,"skyline"),x>64&&(t.box(M,x+4,z,v*.82,7,b*.8,"#b3beca",y),x>104&&(t.box(M,x+13,z,v*.66,14,b*.63,"#90a5b2",y,"skyline"),t.box(M,x+21,z,v*.63,2,b*.59,"#d7dbda",y)),o()>.6&&t.cyl(M,x+13,z,.36,14,"#748798"))}}return e.add(nl(s),t.finish(),cl(s)),e}function cl(s){const e=new qe(void 0,!1);e.material("skybulb",Js(s));const t="#83969f",o="#bec8c4",a="#cad3d6",i="#ca624c",r=882,h=22,d=e.beam.bind(e);for(let f=0;f<2;f++){const u=f?7:-7;e.box(0,h,u,r,2.2,13,t);for(const n of[-1,1])e.box(0,h+1.7,u+n*6.3,r,1,.33,o);e.box(0,h+1.74,u+6.54,r,.49,.14,"#fff2bc",0,"skybulb");for(let n=-427;n<430;n+=18)e.cyl(n,h+4.3,u,.12,6,t),e.box(n,h+7.33,u,1.3,.51,1.5,"#ffcf86",0,"skybulb")}for(const f of[-132,132]){e.box(f,0,0,19,14,49,"#90979a");for(let u of[-14.5,14.5]){d([f,1,u],[f,104,u*.76],6,o,"std",!0),e.box(f,104,u*.76,6,2,6,i,0,"skybulb"),d([f+3.06,1,u],[f+3.06,104,u*.76],.51,"#98cafb","skybulb");for(let n of[-1,1])for(let m=1;m<=15;m++){const v=n*(m*7.2+16),b=[f,h+33+m*3.1,u*.84],k=[f+v,h+.5,u*.94];d(b,k,.25,a)}}for(let u of[17,67,102])e.box(f,u,0,6.2,4,26,o)}for(const f of[-397,-338,-274,-208,208,274,338,397])e.box(f,8,0,6.8,24,17,"#9fa9ab"),e.box(f,19,0,9,4.5,26,"#84898f");const l=e.finish();return l.position.set(-326,0,-242),l.rotation.y=.98,l.name="Cable-stayed harbour crossing",l}function ll(s,e){const t=new de(318,218,82,56);t.rotateX(-Math.PI/2);const o=f=>{const u=new dn(new Float32Array(f.getAttribute("position").count),1);return u.setUsage(Ze),f.setAttribute("exposure",u),u},a=o(t),i=o(s),r={clock:e,strength:{value:0}},h=new ae(t,new ce({transparent:!0,blending:He,depthWrite:!1,uniforms:r,vertexShader:`attribute float exposure;varying float amount;varying vec2 loc;
     void main(){
       amount=exposure;loc=position.xz;
       gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
     }`,fragmentShader:`varying float amount;varying vec2 loc;
     uniform float clock,strength;
     void main(){
       vec2 bounds=abs(loc)/vec2(159.,109.);
       float edge=1.-smoothstep(.85,1.,max(bounds.x,bounds.y));
       float w=smoothstep(.20,.96,amount);
       float iso=amount*5.8;
       float contour=1.-smoothstep(.25,1.35,abs(fract(iso)-.5)/max(fwidth(iso),.004));
       float arc=1.-smoothstep(.0,.072,abs(fract(amount+clock*.28)-.5));
       float dotField=1.-smoothstep(.055,.17,length(fract(loc/4.)-.5));
       float alpha=pow(amount,1.7)*.105+contour*.34+arc*.055+dotField*.17;
       vec3 colour=mix(vec3(.20,.48,1.),vec3(.56,.39,1.),w);
       colour=mix(colour,vec3(.61,.85,1.),contour*.34);
       gl_FragColor=vec4(colour,edge*w*alpha*(.42+.58*strength));
     }`}));h.name="Rain intensity contours",h.renderOrder=2,h.position.y=.66,h.frustumCulled=!1;let d="";function l({event:f,frame:u}){const n=At(f),m=hs(f),v=n.length>0||!!f.gauges;h.visible=v&&u.rain>0&&m>0,r.strength.value=Math.min(1,u.rain/126);const b=f.gauges?.join(":")||n.map(x=>x.site+"@"+x.rain+"@"+x.at).join(",")||"uniform";if(b===d)return;d=b;const k=(x,M)=>{const z=x.getAttribute("position");if(!v)M.array.fill(1);else for(let y=0;y<z.count;y++)M.setX(y,m?ys(f,z.getX(y),z.getZ(y))/m:0);M.needsUpdate=!0};v&&k(t,a),k(s,i)}return{field:h,apply:l}}const dl=`
attribute vec4 gauge; // water depth fraction, relative flux, surcharge, obstruction
attribute float channel;
attribute vec3 signalColour;
varying vec3 tint;
varying vec4 state;
varying float distanceAlong, side, wall, top, station;
varying vec3 eyeNormal;
uniform float clock;
void main(){
 vec3 p=position;
 state=gauge;
 tint=signalColour;
 float level=clamp(2.*state.x-1.+.021*sin(29.*p.y-3.*clock)*smoothstep(.04,.25,state.x),-.999,.999);
 top=step(level-.012,p.z);
 #ifdef WATER
  if(p.z>level){
    p.z=level;
    p.x=clamp(p.x,-sqrt(1.-level*level),sqrt(1.-level*level));
  }
  p.xz*=.935;
 #endif
 distanceAlong=p.y+.5;
 side=p.x;
 wall=p.z;
 station=channel;
 eyeNormal=normalize(normalMatrix*mat3(instanceMatrix)*vec3(normal.x,.0,normal.z+.00001));
 gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(p,1.);
}`,hl=`
varying vec4 state;
varying float distanceAlong, side, wall, top,station;
varying vec3 eyeNormal;
uniform float clock,flowOn,selected,picked,blind,checking;
varying vec3 tint;
void main(){
 vec3 ink=mix(vec3(.002,.34,.24),vec3(.0,1.,.45),state.x);
 ink=mix(ink,vec3(1.,.315,.015),step(.9999,state.x));
 ink=mix(ink,vec3(1.0,.07,.017),state.z);
 ink=mix(ink,tint,blind);
 float scan=1.-step(.2,abs(station-checking));
 float pulse=scan*(1.-smoothstep(.0,.15,abs(fract(distanceAlong-clock*.69)-.5)));
 float focus=1.-step(.2,min(abs(station-selected),abs(station-picked)));
 float t=distanceAlong;
 float direction=(3.+state.y*3.)*t-(.32+.64*state.y)*clock;
 float light=smoothstep(.16,.6,fract(direction-.17*abs(side)))*(1.-smoothstep(.6,.74,fract(direction-.17*abs(side))));
 float stripe=1.-smoothstep(.032,.074,abs(fract(t*5.+.246*abs(side)-clock*(.85+state.y))-.5));
 float s=state.y;
 #ifdef WATER
   if(state.x<.002)discard;
   float edge=1.-pow(clamp(abs(eyeNormal.z),0.,1.),.6);
   float flow=step(.0001,s)*flowOn;
   vec3 c=ink*(.23+.72*edge+.35*top+.48*light*flow);
   c+=vec3(.60,1.,.86)*(.09*focus+.83*stripe*flow);
   c+=vec3(.00,.09,.035)*step(.95,top);
   gl_FragColor=vec4(c+tint*pulse,1.);
 #else
   float fresnel=pow(max(0.,1.-abs(eyeNormal.z)),2.);
   float seam=1.-smoothstep(.006,.019,abs(fract(t*8.-.5)-.5));
   float band=step(.84,t)*step(t,.935)*step(.01,state.w);
   float warning=fract((t+side*.021)*51.);
   float hatch=smoothstep(.2,.27,warning)*(1.-smoothstep(.72,.79,warning));
   vec3 c=mix(ink,vec3(.05,.92,.61),.12)+vec3(.12,.24,.19)*seam;
   c=mix(c,vec3(1.,.15+hatch*.38,.02),band);
   c=mix(c,tint*(1.03+pulse*2.)+vec3(.2,.15,.3)*seam,blind);
   float a=.125+.25*blind+.21*pulse+.63*fresnel+.26*seam+.17*focus+.71*band;
   gl_FragColor=vec4(c,min(1.,a));
 #endif
 #include <colorspace_fragment>
}`,fl=`
varying vec2 at;
uniform float clock;
void main(){
 float r=length(at);
 float circle=fract(r*2.7-clock*.59);
 float ring=1.-smoothstep(.0,.085,abs(circle-.5));
 float corners=step(.15,cos(atan(at.y,at.x)*12.+clock))*step(.81,r)*step(r,.85);
 float a=(.23+ring*.71)*(1.-smoothstep(.12,1.,r))+.9*corners;
 gl_FragColor=vec4(1.,.125,.023,a);
 #include <colorspace_fragment>
}`;function ul(){const s=new Pe,e=new qe(void 0,!1);s.name="Gravity drains · hydraulic state and posterior risk",s.visible=!1;const t=new Se(1,1,1,48,1,!1),o=new nt(new Float32Array(4*ue.length),4),a=new nt(Float32Array.from(ue,w=>w.a),1);t.setAttribute("gauge",o),t.setAttribute("channel",a);const i=new nt(new Float32Array(ue.length*3),3);t.setAttribute("signalColour",i);const r={blind:{value:0},checking:{value:-1},clock:{value:0},flowOn:{value:1},picked:{value:-1},selected:{value:-1},rain:{value:0}};function h(w){return new ce({uniforms:r,defines:w?{WATER:1}:{},vertexShader:dl,fragmentShader:hl,transparent:!w,side:Ce,depthWrite:w,blending:w?Qa:He})}const d=new fe(t,h(!1),ue.length),l=new fe(t,h(!0),ue.length);d.renderOrder=4;const f=new fe(new Se(1,1,1,24),new xe({color:"#ffffff"}),Z.length);f.frustumCulled=!1;const u=new fe(new Se(1,1,1,32),new xe({transparent:!0,opacity:.34,color:"#68ffd2",depthWrite:!1}),Z.length);u.renderOrder=3;const n=new fe(new dt(1,.089,6,40),new xe,Z.length),m=new fe(new de(1,1),new ce({uniforms:r,vertexShader:"varying vec2 at;void main(){at=position.xy*2.;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}",fragmentShader:fl,transparent:!0,depthWrite:!1,blending:He}),Z.length);m.frustumCulled=!1,m.renderOrder=9;const v=new ee,b=new G,k=new G(0,1,0),x=w=>{const S=Z[w];return new G(S.x,-1.4-S.depth*2,S.z)};for(const w of ue){const S=x(w.a),j=x(w.b),N=j.clone().sub(S),C=N.length(),P=1.61+3.24*w.diameter;N.normalize();const L=N.clone().cross(k).normalize(),I=L.clone().cross(N).normalize();v.makeBasis(L,N,I).scale(b.set(P,C,P)).setPosition(S.lerp(j,.5)),d.setMatrixAt(w.a,v),l.setMatrixAt(w.a,v)}for(const{id:w,x:S,z:j,depth:N}of Z){const C=-1.4-2*N,P=w===12?5.45:4.42,L=1.21-C;u.setMatrixAt(w,v.makeScale(P,L,P).setPosition(S,1.21-L*.5,j)),n.setMatrixAt(w,v.makeRotationX(-Math.PI/2).scale(b.set(P,P,P)).setPosition(S,1.22,j));for(let I=0;I<14;I++){const _=I*Math.PI/7;e.box(S+P*Math.cos(_),.83,j+P*Math.sin(_),.65,.44,.135,"#9bdef4",-_,"flat")}e.cyl(S,C-.22,j,P+.19,.56,"#124575",!0,"flat")}const M=new De,z=[];for(let w=0;w<844;w++){const S=P=>(Math.sin(w*71.335+P)*4573.762%1+1)%1,j=S(1)*310-155,N=S(3)*211-106,C=S(4)*45;z.push(j,C,N,j,C+.85,N)}M.setAttribute("position",new ze(z,3));const y=ll(M,r.clock),g=new oa(M,new ce({uniforms:r,transparent:!0,depthWrite:!1,blending:He,vertexShader:`uniform float clock,rain;attribute float exposure;varying float power;
    void main(){
     float base=mod(position.y-clock*37.,45.);
     float cap=mod(position.y-clock*37.+(gl_VertexID%2==1?-.85:0.),45.);
     float seed=fract(sin(position.x*64.132+position.z*1.55)*639.45);
     float intensity=rain*exposure;
      power=smoothstep(seed-.05,seed+.05,intensity)*(1.-smoothstep(42.,44.,cap))*(.22+.22*intensity);
     gl_Position=projectionMatrix*modelViewMatrix*vec4(position.x,base,position.z,1.);
    }`,fragmentShader:"varying float power;void main(){gl_FragColor=vec4(.38,.85,1.,power);}"}));g.frustumCulled=!1,g.renderOrder=5,s.add(e.finish(),d,l,f,u,n,m,g,y.field);const p=new ne;return{root:s,skin:d,select:w=>{r.picked.value=w},apply(w,S){if(s.visible=!!w&&!w.surface,!w)return;const{frame:j,event:N,focus:C,analysis:P}=w;r.blind.value=P?1:0,r.checking.value=P?.active??-1;const L=I=>Ar[Co(I===12?0:P?.risk[I]??0,P?.active===I)];r.selected.value=C,r.flowOn.value=S?1:0,y.apply(w),r.rain.value=j.rain/150,g.visible=S&&j.rain>0;for(const I of ue){const _=j.items[I.a],R=_.spill>1e-8;p.set(L(I.a)),i.setXYZ(I.a,p.r,p.g,p.b),o.setXYZW(I.a,_.ratio,_.flow/I.full,R?1:_.depth>I.diameter?.78:0,Ee(N,I.a)/100)}for(const{x:I,id:_,z:R,depth:T}of Z){const A=j.items[_],D=A?A.depth/T:j.outflow/ue[10].full*.92,q=A&&A.spill>1e-8,W=A&&A.depth>ue[_].diameter,B=P?L(_):q?"#ff4923":W?"#ff922e":_===12?"#00f0b4":"#33f8c6";n.setColorAt(_,p.set(_===C&&!P?"#f3ffff":B)),f.setColorAt(_,p.set(B));const O=Math.max(1e-5,D*(2.59+2*T)),F=D>.002?A?3.98:5.1:.001;f.setMatrixAt(_,v.makeScale(F,O,F).setPosition(I,-1.4-2*T+O*.5,R));const H=q?Math.min(64,24+90*A.spill):1e-5;m.setMatrixAt(_,v.makeRotationX(-Math.PI/2).scale(b.set(H,H,1)).setPosition(I,2.2,R))}o.needsUpdate=!0,i.needsUpdate=!0,m.instanceMatrix.needsUpdate=!0,f.instanceMatrix.needsUpdate=!0,f.instanceColor.needsUpdate=!0,n.instanceColor.needsUpdate=!0},update(w){r.clock.value=w}}}const Kt=`
uniform float t, scanZ, entering, strength, streaming;
uniform vec3 focus, focusTint;
uniform float focused;
float aa(float d,float halfWidth){
 float w=max(.001,fwidth(d)*.66);
 return 1.-smoothstep(halfWidth-w,halfWidth+w,abs(d));
}
float lattice(vec2 p,float stepSize,float thickness){
 vec2 s=abs(mod(p+stepSize*.5,stepSize)-stepSize*.5);
 vec2 dw=clamp(fwidth(p),vec2(.01),vec2(stepSize));
 vec2 l=1.-smoothstep(vec2(-.24),vec2(.93),(s-thickness)/dw);
 return max(l.x,l.y);
}
float h(vec2 p){return fract(sin(dot(p,vec2(12.87,73.19)))*52426.188);}
float sweep(vec3 p){return p.z-.16*p.x-scanZ;}
float acquired(vec3 p){return 1.-smoothstep(entering-11.,entering+8.,p.z-.16*p.x);}
`,pl=`
varying vec3 world;
`+Kt+`
void main(){
 vec2 p=world.xz;
 float d=length(p*vec2(.84,1.));
 float field=1.-smoothstep(100.,490.,d);
 vec2 edge=abs(p)-vec2(154.,111.);
 float e=max(edge.x,edge.y);
 float inside=1.-smoothstep(-.52,.52,e);
 float fine=lattice(p,5.,.033);
 float grid=lattice(p,20.,.104);
 vec2 tick=abs(mod(p+10.,20.)-10.);
 float crosses=1.-smoothstep(.59,1.,max(tick.x,tick.y));
 vec3 c=mix(vec3(.0014,.003,.011),vec3(.004,.026,.065),field*.88);
 c+=inside*vec3(.0004,.009,.02);
 c+=field*vec3(.003,.073,.16)*(.13*fine+.29*grid+.56*crosses);
 float boundary=aa(e,.225)+aa(e-1.08,.028)*.38;
 vec2 scaleMarks=abs(mod(p+1.,2.)-1.);
 float micro=(edge.x>edge.y?aa(scaleMarks.y,.078):aa(scaleMarks.x,.078));
 float major=edge.x>edge.y?aa(tick.y,.15):aa(tick.x,.15);
 float scale=step(.92,e)*(micro*(1.-step(2.44,e))+major*(1.-step(5.,e)));
 c+=vec3(.012,.43,.77)*(.62*boundary+.43*scale);
 float corner=step(143.,abs(p.x))*step(100.,abs(p.y));
 c+=vec3(.18,.79,.98)*corner*aa(e-1.41,.52);
 // Ranging reticle and concentric 25 metre rings, tied to the chosen sensor.
 vec2 r=p-focus.xz;
 float radius=length(r);
 float ring=aa(mod(radius+12.5,25.)-12.5,.157);
 float angle=atan(r.y,r.x);
 float radial=step(.44,cos(angle*14.))*.55+.45;
 float band=exp(-max(0.,radius-10.)*.035);
 float wave=mod(t*13.,58.);
 float pulse=exp(-.32*abs(radius-wave))*(1.-smoothstep(30.,58.,wave));
 c+=focusTint*focused*(.18*band+.07*ring*radial+.25*pulse)*field;
 float line=sweep(world);
 float sheen=exp(-abs(line)*.31)+.5*exp(-abs(line)*.059);
 c+=vec3(.018,.64,.92)*(.23*sheen+aa(line,.37)*.77)*inside;
 c+=vec3(.001,.044,.09)*exp(-abs(e)*.24);
 gl_FragColor=vec4(c,1.);
 #include <colorspace_fragment>
}`,ml=`
varying vec3 world, cell, ext, side;
void main(){
  mat4 pose=modelMatrix*instanceMatrix;
  world=(pose*vec4(position,1.)).xyz;
  cell=position;side=abs(normal);
  ext=vec3(length(pose[0].xyz),length(pose[1].xyz),length(pose[2].xyz));
  gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
}`,gl=`
varying vec3 world, cell, ext, side;
`+Kt+`
void main(){
 float scan=sweep(world);
 float hit=exp(-abs(scan)*.105);
 float linear=exp(-abs(scan)*1.35);
 vec3 margins=(.5-abs(cell))*ext+1000.*side;
 float outline=aa(min(margins.x,min(margins.y,margins.z)),.06);
 float height=clamp(world.y/77.,0.,1.);
 bool roof=side.y>.95;
 vec2 uv=roof?world.xz:vec2(side.x>.9?world.z:world.x,world.y);
 float slab=aa(mod(uv.y+1.66,3.32)-1.66,.057);
 vec2 tex=uv/vec2(2.18,3.32);
 vec2 q=abs(fract(tex)-.5);
 float points=1.-smoothstep(.08,.24,length(q));
 float data=smoothstep(.31,.86,h(floor(tex)));
 float across=1.-smoothstep(.07,.94,length(fwidth(tex)));
 float strips=aa(mod(uv.x+1.09,2.18)-1.09,.044);
 float glazing=across*(.23*strips+.30*slab+.36*points*data);
 float sky=roof?.41:.13;
 vec3 col=vec3(.004,.071,.19)*(sky+height*.32+glazing*1.76);
 col+=vec3(.008,.27,.49)*outline*(.43+height*.67);
 col+=vec3(.0,.43,.74)*(hit*(.14+glazing+outline*.89)+linear*.50);
 col+=vec3(.01,.12,.26)*(.6+.4*hit)*aa(100.*mod(uv.y+.3,.6)-30.,1.)*across;
 if(ext.y<1.)col*=.44;
 float a=acquired(world)*strength;
 gl_FragColor=vec4(col,a);
 #include <colorspace_fragment>
}`,vl=`
attribute vec4 energy;
attribute float lineId;
varying vec3 world;
varying vec4 data;
varying float along, facing, edge;
void main(){
 mat4 pose=modelMatrix*instanceMatrix;
 world=(pose*vec4(position,1.)).xyz;
 vec3 n=normalize(mat3(pose)*normal);
 facing=abs(dot(n,normalize(cameraPosition-world)));
 data=energy;
 edge=lineId;
 along=(position.y+.5)*length(pose[1].xyz);
 gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
}`,xl=`
varying vec3 world;
varying vec4 data;
varying float along, facing, edge;
uniform float picked;
`+Kt+`
void main(){
 float velocity=sign(data.w)*(3.+4.*sqrt(abs(data.w)));
 float u=fract((along-t*velocity)/12.);
 float trail=smoothstep(.54,.99,u)*step(.02,abs(data.w))*streaming;
 float scan=exp(-abs(sweep(world))*.125);
 float hover=1.-step(.2,abs(picked-edge));
 vec3 c=data.rgb;
 float glow=pow(clamp(facing,0.,1.),6.2);
 float a=(.095+glow*(.52+.58*trail+.95*scan+.66*hover));
 gl_FragColor=vec4(c+vec3(.15,.18,.19)*hover,a*acquired(world));
 #include <colorspace_fragment>
}`,yl=`
varying vec2 st;
`+Kt+`
void main(){
  float y=st.y;
  float x=st.x;
  float band=1.-smoothstep(.0,.89,y);
  float nearGround=exp(-y*14.);
  float striation=step(.985,fract(st.x*117.))*.21;
  float c=band*(.052+.02*sin(y*329.)+striation)+nearGround*.25;
  float worldZ=scanZ+(x-.5)*49.28;
  c*=(1.-smoothstep(108.,111.,abs(worldZ)));
  gl_FragColor=vec4(.009,.51,.88,c);
  #include <colorspace_fragment>
}`,bl=`
varying vec2 st;
`+Kt+`
void main(){
  vec2 p=(st-.5)*36.;
  float r=length(p);
  float u=atan(p.y,p.x);
  float disc=exp(-r*.20);
  float reticle=aa(r-6.3,.22)+aa(r-8.,.16)*step(-.5,cos(u*4.+t*1.6));
  float dials=aa(r-10.9,.87)*step(.75,cos(u*48.));
  float frames=aa(r-12.,.18)*step(.5,cos(u*3.-t));
  float ring=aa(r-14.3,.13)*step(.72,cos(u*4.));
  float w=reticle+.48*dials+.77*frames+.67*ring+.68*disc;
  gl_FragColor=vec4(focusTint,w);
  #include <colorspace_fragment>
}`,Va=`
varying vec2 st;
void main(){st=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
`;function wl(s,e){const t=[],o=new ee,a=new G;s.updateMatrixWorld(!0),s.traverse(r=>{const h=r;if(!(!h.isInstancedMesh||!h.name.startsWith("cube:")))for(let d=0;d<h.count;d++){h.getMatrixAt(d,o),o.premultiply(h.matrixWorld),a.setFromMatrixScale(o);const l=a.x*a.z;o.elements[13]<.2||l<33||l>4100||Math.min(a.x,a.z)<3.6||a.y<.5&&l<540||t.push(o.clone())}});const i=new fe(new zt,e,t.length);return t.forEach((r,h)=>i.setMatrixAt(h,r)),i.name="Survey · surface returns",i.renderOrder=5,i.frustumCulled=!1,i}function kl(s,e){const t=new Pe;t.visible=!1,t.name="Network tomography";const o={t:{value:0},entering:{value:333},scanZ:{value:0},strength:{value:1},streaming:{value:1},picked:{value:-1},focus:{value:new G},focusTint:{value:new ne("#49edff")},focused:{value:0}},a={uniforms:o,blending:He,transparent:!0,depthWrite:!1},i=new ae(new de(6400,6400),new ce({uniforms:o,vertexShader:"varying vec3 world;void main(){world=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);}",fragmentShader:pl}));i.rotation.x=-Math.PI/2,i.position.y=-11.2,i.renderOrder=-5;const r=wl(e,new ce({...a,vertexShader:ml,fragmentShader:gl})),h=new ae(new de(308,105),new ce({...a,side:Ce,vertexShader:Va,fragmentShader:yl}));h.rotation.y=-Math.atan(.16),h.scale.x=Math.hypot(1,.16),h.renderOrder=7;const d=new ae(new de(36,36),new ce({...a,vertexShader:Va,fragmentShader:bl}));d.rotation.x=-Math.PI/2,d.renderOrder=8;const l=new Se(1,1,1,24,1,!0),f=new nt(new Float32Array(s.edges.length*4),4),u=new nt(Float32Array.from(s.edges,(g,p)=>p),1);l.setAttribute("energy",f),l.setAttribute("lineId",u);const n=new fe(l,new ce({...a,vertexShader:vl,fragmentShader:xl}),s.edges.length);n.renderOrder=6;const m=g=>{const p=s.nodes[g];return new G(p.x,-2-2*p.depth,p.z)},v=new G(0,1,0);for(const[g,p]of s.edges.entries()){const w=m(p.a),S=m(p.b),j=S.clone().sub(w),N=j.length(),C=3.22+p.diameter*.008;n.setMatrixAt(g,new ee().compose(w.lerp(S,.5),new St().setFromUnitVectors(v,j.normalize()),new G(C,N,C)))}t.add(i,n,r,h,d);let b=-10,k=!1;const x=new ne,M=new ne("#ff7324");function z(g){if(t.visible=g.view!=="city"&&g.layer!=="surface"&&!g.storm?.surface,!t.visible){k=!1;return}k||(b=o.t.value,k=!0),n.visible=!g.storm,o.strength.value=g.storm?.55:g.view==="network"?1:.56,o.streaming.value=g.flow?1:0;const p=g.reveal&&g.view==="compare"?g.state.result:null,w=p?g.repaired?p.repair:p.truth:null,S=w??(g.valve?g.state.pending?.restricted:null)??g.summary,j=w?w.site:g.selected,N=!g.storm&&j!==null&&j>=0;d.visible=N,o.focused.value=N?1:0,N&&(o.focus.value.copy(m(j)),d.position.copy(o.focus.value),d.position.y+=3.7),o.focusTint.value.set(p?"#23ffc4":"#50ecfb");for(const[C,P]of s.edges.entries()){const L=S.flow[C],I=Math.max(g.summary.location[P.a]||0,g.summary.location[P.b]||0);x.set(g.repaired?"#13ffd2":"#1fcaff"),g.view!=="network"&&x.lerp(M,Math.sqrt(I)),g.valve&&g.selected!==null&&C===s.probes[g.selected].valve&&x.copy(M),f.setXYZW(C,x.r,x.g,x.b,L)}f.needsUpdate=!0}function y(g,p){if(o.t.value=g,!t.visible)return;const w=g-b;o.entering.value=p?Math.min(180,w*360-152):250,o.scanZ.value=p?w<.86?o.entering.value:(1-(w-.86)/10.8%1)*320-160:0,h.position.set(0,41.4,o.scanZ.value)}return{root:t,set:z,update:y,pick:g=>{o.picked.value=g}}}const Is=s=>new G(s.x,-2-s.depth*2,s.z),Ml=new Se(1,1,1,18),Ua=new it(1,10,7),Ha=new St,jl=new ne("#04d0cf"),Ga=new ne("#0396ed"),Ka=new ne("#22ecc5"),Sl=new ne("#f2fcff"),Ds=new ne("#ff7a25");function zl(s){const e=s.nodes,t="#a0b4bf",o=new qe(void 0,!1),a=new fe(Ml,new je({specular:"#a0e9fa",shininess:50,emissive:"#0a4c74"}),s.edges.length),i=new fe(Ua,new xe({color:"#ffffff"}),s.edges.length*7);i.instanceMatrix.setUsage(Ze),i.frustumCulled=!1;const r=[],h=new ee,d=new G,l=new G;for(const[I,_]of s.edges.entries()){const R=Is(e[_.a]),T=Is(e[_.b]),A=T.clone().sub(R),D=A.length(),q=A.clone().normalize(),W=new St().setFromUnitVectors(No,q),B=.88+_.diameter*.0033;r.push({a:R,v:A,thickness:B,len:D}),h.compose(R.clone().lerp(T,.5),W,new G(B,D,B)),a.setMatrixAt(I,h),a.setColorAt(I,Ga);for(const O of[.14,.5,.86]){const F=R.clone().lerp(T,O),H=O===.5?1.8:1.22;o.beam(F.clone().addScaledVector(q,-.62).toArray(),F.clone().addScaledVector(q,.62).toArray(),B*H,O===.5?"#508997":t),O===.5&&(o.cyl(F.x,F.y+2,F.z,.34,3,"#abb8c0"),o.cyl(F.x,F.y+3.5,F.z,1.63,.48,"#e67b3f"),o.cyl(F.x,F.y+3.81,F.z,.64,.18,"#6e503b"))}}const f=Fe(128,128,I=>{const _=I.createRadialGradient(64,64,0,64,64,64);_.addColorStop(0,"rgba(255,255,255,.83)"),_.addColorStop(.3,"rgba(255,255,255,.57)"),_.addColorStop(.68,"rgba(255,255,255,.17)"),_.addColorStop(1,"rgba(255,255,255,0)"),I.fillStyle=_,I.fillRect(0,0,128,128)}),u=[],n=[];for(const I of e){const _=Is(I);o.cyl(_.x,_.y,_.z,I.id===14?4.3:2.65,4.4,"#80a0b6",!0),o.cyl(_.x,_.y+2.42,_.z,2.96,.56,"#173d56",!0),o.cyl(_.x,_.y+2.8,_.z,2.45,.31,"#dce9e9",!0),o.cyl(_.x,_.y+3.06,_.z,1.92,.18,"#265168",!0);const R=new ae(new de(1,1),new xe({color:16749368,map:f,transparent:!0,depthWrite:!1}));R.rotation.x=-Math.PI/2,R.position.set(_.x,-10.96,_.z),u.push(R),o.root.add(R);const T=new ae(new dt(4,.45,6,48),new xe({color:"#82daff"}));T.position.set(_.x,_.y+3.22,_.z),T.rotation.x=-Math.PI/2,n.push(T),o.root.add(T)}const m=new fe(Ua,new xe({color:"#baf4ff"}),90),v=Ne(72),b=Array.from({length:90},()=>({a:v()*6.283,v:.57+v()*.55,d:2+v()*6,o:v()}));m.frustumCulled=!1;const k=new Pe,x=new Pe,M=new je({color:16746286,specular:"#f8dfc1",shininess:52,emissive:"#742c00"}),z=new ae(new dt(3.27,.52,8,40),M);z.rotation.x=-Math.PI/2,x.add(z);for(let I=0;I<3;I++){const _=new ae(new zt(.48,.44,6.4),M);_.rotation.y=I*Math.PI/3,x.add(_)}const y=new ae(new it(.71,10,8),new xe({color:"#ffffed"}));y.position.x=3.28,x.add(y);const g=new ae(new dt(5.4,.34,6,56),new xe({color:"#ffcf48"}));g.rotation.x=-Math.PI/2,x.add(g),k.add(o.finish(),a,i,m,x);let p=0,w=0,S=0;const j=new Float32Array(s.edges.length);let N=[];const C=new ne;function P(I){const{summary:_,selected:R,reveal:T,view:A}=I,D=T?I.state.result:null,q=D&&A==="compare"?I.repaired?D.repair:D.truth:null,W=I.valve&&A!=="city"?I.state.pending?.restricted:null,B=R!==null&&I.state.pending?s.probes[R].valve:null;if(x.visible=B!==null,B!==null){const F=r[B];x.position.copy(F.a).addScaledVector(F.v,.5),x.position.y+=4.23,g.material.color.set(W?"#ff8747":"#fff3b5")}p=W?Math.PI*2.25:0,(!I.motion||!x.visible)&&(w=p),N=q?(q.sites??[q.site,q.secondary]).filter(F=>F>=0):[],m.visible=N.length>0,i.visible=I.flow;const O=q?.pressure??W?.pressure??_.pressure;for(const[F,H]of s.edges.entries()){const te=q?.flow[F]??W?.flow[F]??_.flow[F];j[F]=te;const J=O[H.b],ge=R===null?null:s.probes[R],K=ge?.valve===F||ge?.meters.includes(F),ie=Math.max(_.location[H.a]||0,_.location[H.b]||0);if(C.copy(Ga).lerp(jl,X.clamp((J-364)/29,0,1)),(A==="inference"||A==="compare")&&C.lerp(Ds,Math.sqrt(ie)),K&&C.lerp(Sl,.5),W){const se=te-_.flow[F];C.lerp(se>0?Ka:Ds,Math.min(.86,Math.sqrt(Math.abs(se))*.78)),F===B&&C.copy(Ds)}I.repaired&&ie<.5&&C.lerp(Ka,.42),a.setColorAt(F,C)}a.instanceColor.needsUpdate=!0;for(let F=0;F<u.length;F++){const H=_.location[F]||0,te=R===F,J=N.includes(F),ge=I.repaired&&D?.verification?.fixed.includes(F),K=A==="compare"||A==="inference";u[F].visible=K&&H>.002,u[F].scale.setScalar(34+49*Math.sqrt(H)),u[F].material.opacity=Math.min(J?.48:.71,.14+.72*Math.sqrt(H)),u[F].material.color.set(J?"#ff5049":"#ff8731"),n[F].material.color.set(J?"#ff645e":ge?"#24fcbe":te?"#ffffff":K&&H>.13?"#fda444":"#55b8d4"),n[F].scale.setScalar(te||J?1.75:1.02)}}function L(I){const _=Math.min(.1,I-S);if(S=I,!!k.visible){if(x.visible&&(w=X.lerp(w,p,1-Math.exp(-_*4)),x.rotation.y=w,g.scale.setScalar(1+.09*Math.sin(I*4.7))),i.visible)for(const[R,{a:T,v:A,len:D,thickness:q}]of r.entries()){const W=j[R],B=Math.sign(W)*(3+Math.sqrt(Math.abs(W))*4)/D,O=Math.abs(W)<.02?0:Math.max(2,Math.floor(D/11));for(let F=0;F<7;F++){const H=X.euclideanModulo(I*B+F/Math.max(O,1),1);d.copy(T).addScaledVector(A,H),d.y+=q,l.setScalar(F<O?.38+Math.min(.48,.14*Math.sqrt(Math.abs(W))):1e-5),i.setMatrixAt(R*7+F,h.compose(d,Ha,l))}}if(i.instanceMatrix.needsUpdate=!0,m.visible){for(let R=0;R<b.length;R++){const T=b[R],A=(I*T.v+T.o)%1,D=e[N[R%N.length]];d.set(D.x+Math.cos(T.a)*T.d*A,-D.depth*2+2+47*A*(1-A)-6*A,D.z+Math.sin(T.a)*T.d*A),l.setScalar(.15+(1-A)*.42),m.setMatrixAt(R,h.compose(d,Ha,l))}m.instanceMatrix.needsUpdate=!0}}}return a.computeBoundingSphere(),{root:k,set:P,update:L,tubes:a}}class Cl{constructor(e,t,o,a,i){this.canvas=e,this.net=t,this.pins=o,this.onFrame=a,this.north=i;const r=this.renderer=new ro({canvas:e,antialias:!0,alpha:!1,preserveDrawingBuffer:!0,powerPreference:"high-performance"}),h=r.getContext(),d=h.getExtension("WEBGL_debug_renderer_info"),l=d?h.getParameter(d.UNMASKED_RENDERER_WEBGL):"";this.slow=/swiftshader|llvmpipe|software/i.test(l),this.slow||(this.final=new Kc(r)),this.basePixel=Math.min(window.devicePixelRatio||1,this.slow?1:1.65),r.setPixelRatio(this.basePixel),r.localClippingEnabled=!1,r.shadowMap.enabled=!0,r.shadowMap.type=hn,r.shadowMap.autoUpdate=!1,r.shadowMap.needsUpdate=!0,this.scene.background=new ne("#b9d5e2"),this.scene.fog=this.air.fog,this.sun.castShadow=!0,this.sun.shadow.mapSize.setScalar(this.slow?1536:3072),Object.assign(this.sun.shadow.camera,{left:-201,right:201,top:210,bottom:-192,near:30,far:710}),this.sun.shadow.bias=-125e-6,this.sun.shadow.normalBias=.124,this.sun.shadow.camera.updateProjectionMatrix(),this.lines=zl(t),this.scan=kl(t,this.city),this.scene.add(this.scan.root,this.weather.root,this.leaks.root),this.scene.add(this.sun,this.sun.target,this.air.fill,this.air.dome,this.distant,this.water.mesh,this.city,this.quay.root,this.cars.root,this.walkers.root,this.lamps.root,this.district.root,this.lines.root),this.camera.position.set(133,113,350);const f=this.controls=new fn(this.camera,e);this.pilot=new Lc(e,this.camera,f.target,()=>{this.dirty=!0,this.revision++}),f.enableDamping=!this.slow,f.dampingFactor=.14,f.screenSpacePanning=!1,f.minPolarAngle=.04,f.maxPolarAngle=Math.PI*.487,f.minDistance=8,f.maxDistance=1950,f.zoomSpeed=1.05,f.target.set(0,16,0),f.update(),f.addEventListener("start",()=>{(this.rig.mode||this.cruise)&&(this.canvas.dispatchEvent(new CustomEvent("trackingend")),this.rig.mode=null,this.cameraStyle="inspect"),this.moving=void 0,this.cruise=!1,this.dirty=!0}),f.addEventListener("change",()=>{this.dirty=!0,this.revision++}),this.observer=new ResizeObserver(()=>this.resize()),this.observer.observe(e),this.resize(),document.addEventListener("visibilitychange",this.visibility),this.frame=requestAnimationFrame(this.draw)}camera=new Ht(39,1,.25,7200);scene=new Vt;renderer;controls;pilot;section=new qs(new G(0,0,-1),280);air=al();cube=qr();final;lens;examining=!1;shotAt=0;holdAt=0;detail=new Hc;leaks=Uc(this.air);city=Jr(this.section,this.air,this.cube);weather=$c(this.air,this.city);rain=-1;wet=-1;quay=tc(this.section);cars=Nc(this.section,this.air,this.cube);walkers=Pc(this.section,this.air);rig=new Dc(this.quay.trails[0],this.cars.coach,this.walkers.follow);lamps=Ac(this.section);district=_c(this.section,this.air);relight=0;water=Zc(this.air,this.quay.trails);distant=rl(this.air);lines;scan;runoff;ink=new ne("#041027");ray=new un;sun=this.air.sun;frame=0;size=new Te;observer;dirty=!0;moving;state;last=0;t=0;hidden=!1;coords=new G;fps=0;fpsStart=0;pacedTicks=0;slow=!1;lowFrames=0;steadyFrames=0;quality=1;basePixel=1;height=800;width=1280;disposed=!1;glassTimer=0;revision=1;glassRevision=0;visibility=()=>{this.hidden=document.hidden,this.last=0,this.dirty=!0};resize(){const{clientWidth:e,clientHeight:t}=this.canvas;if(!e||!t)return;const o=e!==this.width||t!==this.height;o&&this.lens?.clear(),this.width=e,this.height=t,this.renderer.setSize(e,t,!1),this.frameDistrict(),o&&this.state&&this.cameraStyle!=="inspect"&&this.go(this.cameraStyle,!0),this.dirty=!0}fitDetail(){this.state?.dispatch&&(this.frameDistrict(),this.go("survey",!0),this.dirty=!0,this.revision++)}frameDistrict(){const e=this.width,t=this.height,o=e/t,a=t<=620&&e>t,i=e<=760&&!a,r=this.canvas.parentElement,h=this.state?.compact,d=i||h?r?.querySelector(".floatingInspector,.drawer"):null,l=d?.classList.contains("collapsed"),f=this.state?.view==="city",u=d?Math.min(d.offsetHeight,t*.51):f?66:0;if(h&&!this.state?.immersive){const M=r?.querySelector(".incidentWindow");if(M&&this.state?.dispatch){const S=M.getBoundingClientRect(),j=r?.querySelector(".floatingInspector .island")?.getBoundingClientRect().top??t-u-10,N=i?e-5:Math.max(e*.46,S.left-3),C=i?S.bottom+3:a?19:62,P=a?12:i?3:23,L=Math.max(135,j-C-P);this.fit=Math.max(310*t/Math.max(163,N-22),(a?173:201)*t/L,245),this.camera.setViewOffset(e,t,(e-N)*.46,t*.5-C-L*.51,e,t),this.camera.updateProjectionMatrix();return}if(a&&this.state?.storm&&!this.state.storm.surface&&!this.state?.district){const S=Math.max(128,t-Math.max(148,u)-9);this.fit=Math.max(226,288*t/(e-34),101*t/(S-55)),this.camera.setViewOffset(e,t,0,t*.5-S*.51,e,t),this.camera.updateProjectionMatrix();return}const z=a&&(r?.dataset.design==="on"||this.state?.state.config.mode==="map"&&!f&&!this.examining),y=z?12:i?61:a?48:70,g=f?i?80:82:u+(z?44:a?10:i?14:28),p=(y+t-g)/2,w=Math.max(t*.56,t-y-g);this.fit=i?Math.max((f?376:353)/o,206*t/w):Math.max((f?347:352)*t/(e-34),a?269:Math.min(405,229*t/w),f?300:276),this.camera.setViewOffset(e,t,0,t*.5-p,e,t),this.camera.updateProjectionMatrix();return}const n=i?f?Math.min(160,t*.24):Math.min(144,t*.215):0,m=t-u-(r?.classList.contains("touring")?89:16),v=f&&!r?.classList.contains("touring")?50:a?265:Math.min(350,Math.max(282,e*.229)+e*.018),b=a?47:75,k=Math.max(215,e-v-b);this.fit=i?Math.max((f?392:379)/o,236*t/Math.max(m-n,148)):Math.max((a?360:352)*t/k,a?320:304);const x=i?(n+m)/2-(this.state?.storm?.surface&&!l?42:0):t*.5+4;this.state?.immersive?this.camera.setViewOffset(e,t,0,0,e,t):this.camera.setViewOffset(e,t,i?0:(b-v)/2,t*.5-x,e,t),this.camera.updateProjectionMatrix()}set(e){const t=this.state;this.state=e;const o=performance.now();t?.shot!==e.shot&&(this.shotAt=o,this.holdAt=0),e.following&&this.holdAt&&(this.shotAt+=o-this.holdAt,this.holdAt=0),!e.following&&!this.holdAt&&(this.holdAt=o),this.frameDistrict(),(!t||e.view!==t.view||e.layer!==t.layer||t.storm?.surface!==e.storm?.surface||!e.motion)&&this.revision++,this.scan.set(e),e.storm&&!this.runoff&&(this.runoff=ul(),this.scene.add(this.runoff.root)),this.runoff?.apply(e.storm,e.flow),this.runoff&&e.layer==="surface"&&(this.runoff.root.visible=!1),this.leaks.set(this.net,e),this.detail.set(this.canvas.parentElement,this.net,e),this.examining=e.view!=="city"&&e.layer==="lens",this.examining&&(this.lens??=new Ec,(!t||t.layer!==e.layer||t.view!==e.view||t.selected!==e.selected)&&this.lens.clear()),this.lines.set(e);const a=e.storm?.surface?e.storm:void 0,i=a&&a.focus>=0?Z[a.focus]:void 0,r=a&&i?ys(a.event,i.x,i.z)/Math.max(1,hs(a.event)):1,h=e.layer==="surface"||e.view==="city"||this.examining,d=a?Math.min(1,a.frame.rain*r/90):h&&!e.storm&&e.showers?.82:0,l=a?.analysis?.field?.depth.some(u=>u>.005),f=a?.analysis?Math.max((a.analysis.film??1)*r,l?.34:0):a?Math.min(1,hs(a.event)*r/52)*Math.min(1,a.frame.second/54)*(1-.56*X.smoothstep(a.frame.second,480,900)):d;(!t||t.minutes!==e.minutes||d!==this.rain||!!a!=!!t.storm?.surface||t.view!==e.view||t.layer!==e.layer)&&(window.clearTimeout(this.relight),this.relight=window.setTimeout(()=>{this.cube.invalidate(),this.dirty=!0},a?.analysis?.sites?980:215),this.air.mode(h||a?e.minutes:648,d,f),this.rain=d,this.renderer.shadowMap.needsUpdate=!0),this.wet=f,this.air.u.uWet.value=f,this.weather.set(e.storm),e.shot==="city"&&t?.shot!=="city"?this.go("survey"):t?.layer==="surface"&&e.layer!=="surface"&&!e.district?this.go("survey"):e.layer==="surface"&&t?.layer!=="surface"&&!a?this.go("survey"):e.dispatch&&(!t?.dispatch||e.dispatch.verified!==t.dispatch.verified)?this.go("survey"):a&&(!t?.storm?.surface||a.focus!==t.storm.focus)?this.go(a.focus<0?"survey":String(a.focus)):t?.storm?.surface&&!a?this.go("home"):e.storm?.analysis?.sites&&e.storm.focus<0&&(t?.storm?.focus??-1)>=0?this.go("survey"):(this.rig.mode||t?.immersive)&&!e.immersive?(this.go("home"),this.canvas.dispatchEvent(new CustomEvent("trackingend",{detail:"port"}))):!t||t.view!==e.view&&(t.view==="city"||e.view==="city")?this.go("home",!t):this.width>this.height&&this.height<=620&&this.cameraStyle==="survey"&&!!t.storm!=!!e.storm?this.go("survey"):this.width<=760&&this.width<this.height&&t&&this.cameraStyle!=="inspect"&&["survey","port","top"].includes(this.cameraStyle)&&(t.state.episode!==e.state.episode||(!t.state.pending&&!t.state.records.length)!=(!e.state.pending&&!e.state.records.length))&&this.go(this.cameraStyle),this.dirty=!0}endpoint(e){const t=(this.state?.storm?Z:this.net.nodes)[e],o=new G(t.x,(this.state?.storm?-1.4:-2)-2*t.depth,t.z).project(this.camera);return{x:(o.x*.5+.5)*this.width,y:(.5-o.y*.5)*this.height,z:o.z}}pickPipe(e,t,o){const a=this.pipeAt(e,t);if(a>=0||!this.scan.root.visible||this.examining&&!this.lens?.contains(e,t))return a;let i=o?14:6,r=-1;const h=this.state?.storm?ue:this.net.edges;for(let d=0;d<h.length;d++){const l=this.endpoint(h[d].a),f=this.endpoint(h[d].b);if(Math.max(l.z,f.z)>1||Math.min(l.z,f.z)<-1)continue;const u=f.x-l.x,n=f.y-l.y,m=X.clamp(((e-l.x)*u+(t-l.y)*n)/Math.max(1,u*u+n*n),0,1),v=Math.hypot(l.x+m*u-e,l.y+m*n-t);v<i&&(i=v,r=d)}return r}rainAt(e,t){if(!this.scan.root.visible||!this.state?.storm||this.state.storm.analysis)return null;this.ray.setFromCamera(new Te(2*e/this.width-1,1-2*t/this.height),this.camera);const o=this.ray.ray.intersectPlane(new qs(new G(0,1,0),-.66),this.coords);return o&&Math.abs(o.x)<=140&&Math.abs(o.z)<=96?{x:Math.round(o.x),z:Math.round(o.z)}:null}refreshNotes(){this.dirty=!0}positionNote(e,t){const o=e.dataset.end!==void 0,a=this.endpoint(t),i=o?this.endpoint(Number(e.dataset.end)):a,r=this.width,h=this.height,d=Math.round((a.x+i.x)/2),l=Math.round((a.y+i.y)/2);if(!(Math.max(a.z,i.z)<1&&Math.min(a.z,i.z)>-1&&d>0&&d<r&&l>0&&l<h&&(!this.examining||this.lens?.contains(d,l)))){e.style.visibility="hidden";return}if(e.style.visibility="visible",e.style.transform="translate3d("+d+"px,"+l+"px,0)",o){const u=e.firstElementChild;u.style.width=Math.hypot(a.x-i.x,a.y-i.y)+"px",u.style.transform="translate(-50%,-50%) rotate("+Math.atan2(i.y-a.y,i.x-a.x)+"rad)"}if(e.classList.contains("noteAnchor")){const u=e.lastElementChild,n=u.offsetWidth,m=u.offsetHeight,v=9,b=h<=500?50:67,x=this.canvas.parentElement?.querySelector(".island")?.getBoundingClientRect().top??h,M=h<500?h-6:x-8,z=d+n+32<r?d+21:d-n>32?d-n-21:d-n/2,y=z===d-n/2&&l-m-20>=b?l-m-20:l-m*.55,g=X.clamp(z,v,r-v-n)-d,p=X.clamp(y,Math.max(v,Math.min(b,M-m)),Math.max(v,M-m))-l;u.style.transform="translate3d("+Math.round(g)+"px,"+Math.round(p)+"px,0)"}}pipeAt(e,t){let o=-1;if(this.scan.root.visible&&e>=0&&t>=0){this.examining&&!this.state?.following&&this.lens?.track(e,t),this.ray.setFromCamera(new Te(e*2/this.width-1,1-t*2/this.height),this.camera);const a=this.state?.storm&&this.runoff?this.runoff.skin:this.lines.tubes;o=this.ray.intersectObject(a,!1)[0]?.instanceId??-1}return this.scan.pick(this.state?.storm?-1:o),this.runoff?.select(o),this.dirty=!0,o}fit=304;cruise=!1;cameraStyle="port";walk(e,t){this.pilot.hold(e,t)}go(e,t=!1){if(this.pilot.active){if(e==="left"||e==="right"){this.pilot.turn(e==="left"?.31:-.31);return}if(e==="in"||e==="out"){this.camera.fov=X.clamp(this.camera.fov*(e==="in"?.8:1.25),34,79),this.camera.updateProjectionMatrix(),this.dirty=!0;return}}if(this.pilot.disable(),this.controls.enabled=!0,Ic.includes(e)&&this.state?.immersive){this.cruise=!1,this.moving=void 0,this.cameraStyle=e,this.rig.mode=e,this.rig.sample(this.width<this.height,this.air.u.uRain.value>0,this.t),this.camera.position.copy(this.rig.eye),this.controls.target.copy(this.rig.aim),this.camera.fov=this.rig.fov,this.camera.updateProjectionMatrix(),this.camera.lookAt(this.controls.target),this.camera.updateMatrixWorld(),this.dirty=!0,this.revision++;return}this.rig.mode&&(this.rig.mode=null,this.cameraStyle="inspect",this.canvas.dispatchEvent(new CustomEvent("trackingend",{detail:e==="home"?"port":e}))),Number.isInteger(Number(e))&&(this.cameraStyle="inspect");const o=this.controls.target.clone(),a=this.camera.position.clone().sub(o);let i=o.clone(),r=a.clone(),h=this.camera.fov;const d=this.state?.view!=="city",l=this.width<760&&this.width<this.height,f=(n,m,v,b,k=1)=>{h=b,r.set(n,m,v).normalize().multiplyScalar(this.fit*k/(2*Math.tan(X.degToRad(h*.5))))};switch(this.cruise=!1,e==="home"&&(e=d?"survey":"port"),["survey","port","pier","street","rooftop","cruise","top"].includes(e)&&(this.cameraStyle=e),this.controls.maxPolarAngle=this.cameraStyle==="street"?Math.PI*.59:Math.PI*.487,e){case"port":i.set(0,16,0),f(.39,l?.475:.26,1,l?42:39,l?.81:.93);break;case"survey":if(this.state?.shot==="city"||this.state?.district){i.set(0,0,0),f(.155,1.6,1,l?33:29,l?1.02:1.055);break}if(this.state?.dispatch){const n=this.height<=620&&this.width>this.height;i.set(0,2,10),f(n?0:.115,n?1.1:1.75,1,l?32:29,1.04);break}if(this.state?.storm?.surface&&this.state.storm.analysis?.sites){const n=this.height<=620&&this.width>this.height;i.set(0,2,0),f(n?0:.21,n?1:1.68,1,l?32:26,n?1.18:1.015);break}if(this.state?.compact&&this.state.storm&&!this.state.storm.surface&&this.height<=620&&this.width>this.height){i.set(0,-3,16),f(0,.65,1,21);break}i.set(0,d?-3:11,0),f(l?.22:.42,l?1.42:.94,1,l?31:25,1.03);break;case"cruise":this.cruise=!0,i.set(0,18,0),f(.46,.34,1,41,l?.84:.81);break;case"pier":i.set(-20,14,38),r.set(96,12,143),h=53;break;case"street":i.set(-34.8,5.9,-8),r.set(-5.65,-3.55,57),h=62;break;case"rooftop":i.set(4,32,-27),r.set(51,17,97),h=51;break;case"quays":this.cameraStyle="inspect",i.set(35,-3,76),r.set(20,76,98).multiplyScalar(l?2.1:1.03),h=43;break;case"top":i.set(0,0,0),f(0,1,.052,16,1.05);break;case"left":r.applyAxisAngle(new G(0,1,0),-.48);break;case"right":r.applyAxisAngle(new G(0,1,0),.48);break;case"in":r.multiplyScalar(1/1.33);break;case"out":r.multiplyScalar(1.33);break;default:{const n=(this.state?.storm?Z:this.net.nodes)[Number(e)];if(!n)return;if(i.set(n.x,d?-2:4,n.z),this.state?.storm?.surface){i.set(n.x,1.55,n.z),this.state.storm.analysis?r.set(3.8,5.25,16.5).multiplyScalar(l?1.24:1):r.set(3.4,3.65,14.6).multiplyScalar(l?1.18:1),h=51;break}r.set(50,94,82).multiplyScalar(l?1.3:1),h=45}}const u=i.clone().add(r);if(t||!this.state?.motion)this.moving=void 0,this.controls.target.copy(i),this.camera.position.copy(u),this.camera.fov=h,this.camera.updateProjectionMatrix(),this.controls.update(),e==="street"&&(this.controls.enabled=!1,this.pilot.enable());else{const n=u.distanceTo(this.camera.position);this.moving={from:this.camera.position.clone(),to:u,focus:o,target:i,z0:this.camera.fov,z1:h,since:performance.now(),ms:Math.min(1750,480+n*2.4)}}this.dirty=!0,this.revision++}project(){const{width:e,height:t}=this,o=this.camera,a=Math.atan2(o.position.x-this.controls.target.x,o.position.z-this.controls.target.z);this.north&&(this.north.style.transform="rotate("+-a+"rad)");const i=this.state?.storm?.focus??this.state?.selected,r=this.state?.view==="city";if(this.state?.district){Wc(this.canvas.parentElement,this.state,this.net,o,e,t);return}const h=!this.examining&&(!!this.state?.dispatch||!!this.pins.dataset.editable||this.pins.hasAttribute("data-many")||this.pins.hasAttribute("data-overview"));this.pins.hasAttribute("data-fit")!==h&&this.pins.toggleAttribute("data-fit",h);const d=[],l=[];for(const f of[...this.pins.children].sort((u,n)=>Number(n.dataset.priority)-Number(u.dataset.priority))){const u=Number(f.dataset.node);if(f.dataset.rainPin){const T=this.coords.set(Number(f.dataset.x),.66,Number(f.dataset.z)).project(o),A=Math.round((T.x*.5+.5)*e),D=Math.round((.5-T.y*.5)*t),q=this.endpoint(u);f.style.transform="translate3d("+A+"px,"+D+"px,0)",f.style.visibility=T.z>1||T.z<-1||A<0||D<0||A>e||D>t?"hidden":"",f.style.setProperty("--distance",Math.hypot(q.x-A,q.y-D)+"px"),f.style.setProperty("--direction",Math.atan2(q.y-D,q.x-A)+"rad");continue}if(f.dataset.annotation){this.positionNote(f,u);continue}const n=(this.state?.storm?Z:this.net.nodes)[u];if(!n)continue;const m=this.coords.set(n.x,r||this.state?.dispatch?1.3:this.state?.storm?1.5:-n.depth*2+1.2,this.state?.dispatch&&!this.state.storm?ma(n.z):n.z).project(o),v=Math.round((m.x*.5+.5)*e),b=Math.round((.5-m.y*.5)*t),k=i===u,x=Number(f.dataset.priority);if(h){d.push({node:f,index:u,x:v,y:b,priority:x,open:m.z>=-1&&m.z<=1&&v>=3&&v<=e-3&&b>=8&&b<=t-6});continue}const M=k||x>=4,z=e<=760,y=M?z?26:40:12,g=M?z?94:112:x===3?z?61:72:z?32:38,p=(f.dataset.centre||M&&z)&&f.firstElementChild?.clientWidth||g,w=M?32:z?20:23,j=!this.state?.storm&&this.state?.summary.ambiguous&&[12,13].includes(u)&&e<960?(u===12?-1:1)*(e<500?36:18):0,N=Math.max(p/2+6,Math.min(e-p/2-6,v+j));let C=b-y-w*.5;const P=()=>l.some(([T,A,D,q])=>Math.abs(N-T)<(p+D)/2+3&&Math.abs(C-A)<(w+q)/2+3);if(x>=3&&!k)for(let T=0;P()&&T<4;T++)C-=w+7;const L=m.z>1||m.z<-1||v<3||v>e-3||b<24||b>t-10,I=this.examining&&!this.lens?.contains(v,b,M?20:15),_=L||I||P()&&x<3?"none":"";if(!_){l.push([N,C,p,w]);const T=N-v+"px",A=b-y-w*.5-C+"px";f.style.getPropertyValue("--dx")!==T&&f.style.setProperty("--dx",T),f.style.getPropertyValue("--dy")!==A&&f.style.setProperty("--dy",A);const D=Math.atan2(v-N,b-w*.5-C)+"rad";f.style.getPropertyValue("--tilt")!==D&&f.style.setProperty("--tilt",D)}f.style.display!==_&&(f.style.display=_);const R="translate3d("+v+"px,"+b+"px,0)";f.style.transform!==R&&(f.style.transform=R)}h&&Tr(this.canvas.parentElement,d,e,t)}lastReflection=-1;cameraChanged(){const e=this.lastReflection!==this.revision;return this.lastReflection=this.revision,e}draw=e=>{if(this.disposed)return;if(this.frame=requestAnimationFrame(this.draw),this.hidden||this.canvas.parentElement?.dataset.section==="on"){this.last=0,this.fpsStart=0,this.fps=0,this.pacedTicks=0,this.dirty=!0;return}const t=this.state?.motion!==!1,o=this.pilot.moving||this.moving;if(!this.dirty&&!o&&(!t||e-this.last<(this.slow?78:15.2)))return;const a=e-this.last;this.fpsStart&&Math.min(Math.abs(a-1e3/24),Math.abs(a-40),Math.abs(a-1e3/30))<.9&&this.pacedTicks++;const i=this.last?Math.min(.12,a*.001):1/60;if(this.last=e,t&&(this.t+=i),this.moving){const n=this.moving,m=Math.min(1,Math.max(0,(e-n.since)/n.ms)),v=m*m*(3-2*m);this.camera.position.lerpVectors(n.from,n.to,v),this.controls.target.lerpVectors(n.focus,n.target,v),this.camera.fov=X.lerp(n.z0,n.z1,v),this.camera.updateProjectionMatrix(),m>=1&&(this.moving=void 0)}const r=this.scan.root.visible&&!this.examining;this.scan.update(this.t,t),this.examining&&(this.scan.root.visible=!1,this.runoff&&(this.runoff.root.visible=!1)),this.scene.background=r?this.ink:null,this.air.dome.visible=this.distant.visible=this.water.mesh.visible=!r;const h=!r;this.city.visible=this.quay.root.visible=this.cars.root.visible=this.walkers.root.visible=this.lamps.root.visible=this.district.root.visible=h,this.water.fleet.value=h?1:0,this.lines.root.visible=r&&!this.state?.storm,this.state?.storm&&this.runoff?.update(this.t),t&&this.cruise&&!this.moving&&this.camera.position.sub(this.controls.target).applyAxisAngle(new G(0,1,0),i*.063).add(this.controls.target),this.camera.position.y=Math.max(this.camera.position.y,1.65),!this.pilot.active&&!this.rig.mode&&this.controls.update(),!this.moving&&this.cameraStyle==="street"&&!this.pilot.active&&(this.controls.enabled=!1,this.pilot.enable()),this.pilot.update(i);const d=this.pilot.active?.18:X.clamp((this.camera.position.y-5)*.044,.21,20);Math.abs(this.camera.near-d)>.02&&(this.camera.near=d,this.camera.updateProjectionMatrix()),this.air.u.uClock.value=this.t,this.air.range(this.camera.position.distanceTo(this.controls.target),!h);const l=!!o||!!this.rig.mode||this.pilot.active||this.cameraChanged(),f=this.dirty||l||this.examining;if(this.dirty=!1,h){const n=this.state?.storm?.surface?this.state.storm.analysis:this.leaks.analysis,m=this.state?.dispatch?this.detail.priority:this.camera.position;this.cars.update(this.t,n,m),this.quay.update(this.t,this.air.u.uNight.value),this.walkers.update(this.t,n?this.cars.trafficPlan.crossing:void 0,m),this.lamps.update(this.t),this.district.update(this.t)}if(this.walkers.illuminate(h&&this.rig.mode==="walk"),h&&this.rig.mode){this.rig.sample(this.width<this.height,this.air.u.uRain.value>0,this.t);const n=1-Math.exp(-i*(this.rig.mode==="bus"?12:7));this.controls.target.lerp(this.rig.aim,n),this.camera.position.lerp(this.rig.eye,n),this.camera.lookAt(this.controls.target),this.camera.updateMatrixWorld(),this.revision++}this.lines.update(this.t),h&&this.air.surfaces.changed()&&(this.renderer.shadowMap.needsUpdate=!0,this.cube.invalidate()),h&&!this.slow&&this.cube.update(this.renderer,this.scene),this.weather.reflect(this.renderer,this.scene,this.camera,h&&!this.slow&&this.wet>0,l,this.quality);const u=this.state?.storm?.surface&&this.cameraStyle==="inspect"&&this.camera.position.y<17;if(!r&&!u&&this.water.reflect(this.renderer,this.scene,this.camera,h&&!this.slow,l,this.quality*.51),this.final?this.final.render(this.renderer,this.scene,this.camera,this.air.u.uNight.value,h,r):this.renderer.render(this.scene,this.camera),this.examining&&this.lens){const n=[this.air.dome,this.water.mesh,this.distant,this.city,this.quay.root,this.cars.root,this.walkers.root,this.lamps.root,this.district.root];for(const x of n)x.visible=!1;this.scene.background=this.ink,this.scan.root.visible=!0,this.lines.root.visible=!this.state?.storm,this.runoff&&(this.runoff.root.visible=!!this.state?.storm);const m=this.state,v=m.reveal&&m.view==="compare"?m.state.result?.truth.site:m.selected,b=this.net.nodes[v!=null&&v>=0?v:5];this.coords.set(b.x,-b.depth*2+1.2,b.z).project(this.camera);const k=m.district?qc(m,this.camera,(this.holdAt||performance.now())-this.shotAt):void 0;this.lens.draw(this.renderer,this.scene,this.camera,this.width,this.height,this.t,k?.anchor??this.coords,k?.enter,k?.widen);for(const x of n)x.visible=!0;this.scene.background=null,this.lines.root.visible=!1}if(h&&this.state?.dispatch&&this.detail.render(this.renderer,this.scene,this.camera,this.air,this.t,this.cars.trafficPlan,this.width,this.height,!!o||f,this.weather,!this.slow),!this.rig.mode&&(o||this.glassRevision!==this.revision)&&(this.glassRevision=this.revision,window.clearTimeout(this.glassTimer),this.glassTimer=window.setTimeout(()=>{this.disposed||window.dispatchEvent(new Event("resize"))},155)),f&&this.project(),this.fpsStart?this.fps++:this.fpsStart=e,e-this.fpsStart>1500){const n=1e3*this.fps/(e-this.fpsStart),m=this.fps>=28&&this.pacedTicks/this.fps>=.94&&n>=22&&n<31;if(this.onFrame(Math.round(n)),this.canvas.hasAttribute("data-profile")&&this.canvas.dispatchEvent(new CustomEvent("bbx-frame-rate",{detail:{frames:this.fps,ms:e-this.fpsStart,paced:m,quality:this.quality,w:this.canvas.width,h:this.canvas.height,renderCalls:this.renderer.info.render.calls,xray:r,traffic:{...this.cars.trafficPlan.stats},tyres:{...this.cars.tyreWater.stats},streak:this.lowFrames}})),t&&!this.slow){this.lowFrames=n<33&&!m?this.lowFrames+1:0,this.steadyFrames=n>=48||m?this.steadyFrames+1:0;const v=Math.min(1,Math.max(.53,.71/this.basePixel)),b=this.quality;this.lowFrames>=2?this.quality=Math.max(v,b*(n<24?.78:.89)):this.steadyFrames>=(m?3:6)&&(this.quality=Math.min(1,b*(m?1.15:1.08))),this.quality!==b&&(this.renderer.setPixelRatio(this.basePixel*this.quality),this.lowFrames=this.steadyFrames=0,this.lastReflection=-1)}else this.lowFrames=this.steadyFrames=0;this.fpsStart=e,this.fps=0,this.pacedTicks=0}};dispose(){this.disposed=!0,document.removeEventListener("visibilitychange",this.visibility),window.clearTimeout(this.glassTimer),cancelAnimationFrame(this.frame),this.observer.disconnect(),window.clearTimeout(this.relight),this.detail.dispose(),this.leaks.dispose(),this.lens?.dispose(),this.final?.dispose(),this.cube.dispose(),this.air.dispose(),this.water.dispose(),this.weather.dispose(),this.pilot.dispose(),this.controls.dispose(),Po(this.scene),this.sun.shadow.dispose(),this.renderer.dispose()}}const Nl=Array.from({length:7},(s,e)=>[2*e,2*e+1]);function Pl(s,e,t){const o=t!=="sweep";if(e){const a=e.agent;return{pairs:a.pairs,values:o?a.paired.map(i=>i[2]):[],gauges:o?a.gauges[2]:void 0,trunk:o?a.passive:void 0}}return{pairs:Nl,values:o?s.records[0]?.district??[]:[]}}function Al(s,e,t,o,a,i){if(t){const n=t.analysis;if(!n?.sites?.length||t.focus>=0||!t.surface)return;const m=n.sites,v=m.reduce((b,k)=>(o?.[k]??0)>(o?.[b]??0)?k:b);return{sites:m,focus:m.includes(i)?i:v,leaks:[],verified:!!n.outcome}}if(!s.service||s.recommended||!s.summary.siteGrades)return;const r=s.result,h=r?.truth.sites??(s.summary.stop?s.summary.location.flatMap((n,m)=>n>=.5?[m]:[]):[]);if(!h.length)return;const d=s.summary.siteGrades.map((n,m)=>h.includes(m)?e.severity.reduce((v,b,k)=>v+b*n[k+1],0)*Math.sqrt(Math.max(0,s.summary.pressure[m])/9.80665):0),l=r?(a?r.truth:r.repair).leaks:d,f=r?.truth.leaks??d,u=h.reduce((n,m)=>f[m]>f[n]?m:n);return{sites:h,focus:h.includes(i)?i:u,leaks:l,verified:!!r,priorLeaks:f}}function Rl({d:s,net:e,t}){const o=s.district;if(!o)return null;const a=!!s.storm,i=a?Z:e.nodes,r=o.values.length>0;return c.jsxs("div",{className:"districtOverlay","data-survey":a?"drains":"supply","data-acquired":r,"data-shot":s.shot,children:[o.pairs.map(([h,d],l)=>c.jsxs("div",{className:"meterPair","data-pair":l,children:[c.jsx("div",{className:"meterArm"}),c.jsx("div",{className:"meterArm"}),c.jsx("i",{className:"meterDot"}),c.jsx("i",{className:"meterDot"}),c.jsxs("div",{className:"meterPlate",children:[c.jsxs("b",{children:[i[h].code,c.jsx("i",{})," ",i[d].code]}),r?c.jsxs("strong",{"data-meter-reading":o.values[l],children:[V(o.values[l],a?1:2)," ",c.jsx("small",{children:a?"mm":"L/s"})]}):c.jsxs("span",{role:"img","aria-label":t("量測中","Measuring"),children:[c.jsx("i",{}),c.jsx("i",{}),c.jsx("i",{}),c.jsx("i",{}),c.jsx("i",{}),c.jsx("i",{}),c.jsx("i",{})]})]})]},l)),c.jsx("div",{className:"sweepStatus",role:"status",children:a?o.gauges&&o.trunk?c.jsxs(c.Fragment,{children:[c.jsxs("b",{children:[V(Math.max(...o.gauges),1)," mm/h"]}),c.jsxs("span",{children:["D04　",V(o.trunk[0],1)," cm"]}),c.jsxs("span",{children:["D09　",V(o.trunk[1],1)," L/s"]}),c.jsxs("span",{children:["OUT　",V(o.trunk[2],1)," L/s"]})]}):c.jsxs(c.Fragment,{children:[c.jsxs("b",{children:["12 ",t("個雨量計","rain gauges")]}),t("3 處主渠讀數 · 6 組雙井測試","3 trunk readings · 6 paired tests")]}):c.jsxs(c.Fragment,{children:[c.jsx("b",{children:"J06"}),t("分區流量","Shared flow")," · 7 ",t("組","pairs")]})})]})}function _l({d:s,net:e,t,pinpoint:o,frame:a}){const[i,r]=E.useState(!1),h=()=>{r(j=>!j),requestAnimationFrame(a)};E.useEffect(()=>{s.dispatch||r(!1)},[!!s.dispatch]),E.useEffect(()=>{if(!i)return;const j=N=>{N.key==="Escape"&&!document.querySelector("dialog[open]")&&(N.preventDefault(),N.stopPropagation(),r(!1),requestAnimationFrame(a))};return window.addEventListener("keydown",j,!0),()=>window.removeEventListener("keydown",j,!0)},[i,a]);const d=s.dispatch;if(!d)return null;const{sites:l,focus:f,leaks:u,verified:n}=d,m=l.indexOf(f),v=l.length,b=j=>o(l[(m+j+v)%v]),k=s.storm,x=k?Z[f]:e.nodes[f],M=s.state.summary.siteGrades?.[f]?.slice(1)??[],z=n?s.state.result?.truth.levels?.[x.code]??-1:M.indexOf(Math.max(...M)),y=k?da(k.analysis?.field,x.x,x.z):0,g=k?.frame.items[f].spill??0,p=k?g*1e3:u[f],S=n&&(k?!k.analysis?.before&&!k.analysis?.risk[f]:s.repaired&&p<1e-4)?k?t("已疏通","Cleared"):t("已修復","Fixed"):k?g>1e-6?t("沙井溢流","Overflow"):y>.005?t("路面積水","Ponding"):t("沙井","Inlet"):Nt(z,t)+t("漏水"," leak");return c.jsxs(c.Fragment,{children:[c.jsxs("svg",{className:"incidentLeader","aria-hidden":"true",children:[c.jsx("path",{}),c.jsx("circle",{r:"4"})]}),c.jsxs("section",{className:"incidentWindow","data-enlarged":i||void 0,"data-incident":x.code,"data-verified-scene":n,"data-water-flow":p,"aria-label":x.code+" · "+t("現場放大","Live detail"),children:[c.jsxs("header",{children:[c.jsx(ci,{size:15}),c.jsx("b",{children:x.code}),c.jsx("strong",{children:S}),v>1&&c.jsxs("div",{children:[c.jsx("button",{onClick:()=>b(-1),"aria-label":t("上一處近景","Previous detail"),"data-prev-incident":!0,children:c.jsx(xs,{})}),c.jsxs("small",{children:[m+1,"/",v]}),c.jsx("button",{onClick:()=>b(1),"aria-label":t("下一處近景","Next detail"),"data-next-incident":!0,children:c.jsx(ia,{})})]})]}),c.jsx("div",{className:"incidentViewport","data-window-view":x.code,children:c.jsxs("button",{type:"button",className:"expandStreet","aria-pressed":i,onClick:h,"aria-label":(i?t("縮小近景","Reduce street view"):t("放大近景","Enlarge street view"))+" "+x.code,children:[i?c.jsx(ra,{}):c.jsx(go,{}),c.jsx("i",{className:"frameCorner"})]})}),c.jsxs("footer",{children:[c.jsx("b",{children:k?V(y*100,1)+" cm":V(p,2)+" L/s"}),c.jsx("span",{className:"authority",children:n?t("模擬複查","Simulated check"):t("AI 推演","AI simulation")}),c.jsx("span",{className:"vehicleStatus","data-queue":!0,"data-language":s.cn?"zh":"en",role:"status"})]})]})]})}function Il({net:s,d:e,t,choose:o,frame:a,control:i,map:r,pinpoint:h=()=>{}}){const d=E.useRef(null),l=E.useRef(null),f=E.useRef(null),[u,n]=E.useState(!1);E.useEffect(()=>{try{i.current=new Cl(d.current,s,l.current,a,f.current)}catch(A){console.error(A),n(!0)}return()=>{i.current?.dispose(),i.current=null}},[s]),E.useEffect(()=>{i.current?.set(e)},[e]);const[m,v]=E.useState("port");E.useEffect(()=>{const A=d.current,D=q=>v(q.detail||"custom");return A?.addEventListener("trackingend",D),()=>A?.removeEventListener("trackingend",D)},[]);const b=E.useRef(null),[k,x]=E.useState(!1),M=E.useRef(null);E.useEffect(()=>{const A=M.current;if(!(!A||!k))return A.showModal(),()=>A.close()},[k]);const[z,y]=E.useState({id:-1,x:0,y:0}),g=e.view!=="city"&&e.layer!=="surface";E.useEffect(()=>{i.current?.refreshNotes()},[r.target,r.marked,r.enabled]),E.useEffect(()=>{(r.target||e.following)&&(y({id:-1,x:0,y:0}),i.current?.pipeAt(-1,-1))},[r.target,e.following]);const p=e.storm,w=p?At(p.event):[],S=p&&!p.surface&&z.id>=0?ue[z.id]:null,j=!p&&z.id>=0?s.edges[z.id]:null,N=e.view==="compare"&&e.reveal?e.state.result:null,P=(N?e.repaired?N.repair:N.truth:(e.valve?e.state.pending?.restricted:null)??e.summary).flow[z.id],L=(A,D)=>{if(!g||p?.surface||r.target||e.following)return;const q=i.current?.pipeAt(A,D)??-1;q<0&&z.id<0||y({id:q,x:Math.max(10,Math.min(innerWidth-222,A+17)),y:Math.max(78,Math.min(innerHeight-146,D-100))})};E.useEffect(()=>{y({id:-1,x:0,y:0}),i.current?.pipeAt(-1,-1)},[e.view,e.layer,e.step,e.state.episode,p?.surface]),E.useEffect(()=>{v("port"),x(!1)},[e.view,e.state.episode,e.immersive]),E.useEffect(()=>{const A=D=>{D.key==="Escape"&&!e.immersive&&!document.querySelector("dialog[open]")&&v("port")};return window.addEventListener("keydown",A),()=>window.removeEventListener("keydown",A)},[e.immersive]);const I=A=>{["in","out","left","right"].includes(A)||v(A==="home"?"port":A),i.current?.go(A)},_=e.reveal&&e.state.result,R=e.view==="inference"||e.view==="compare",T=p?!!p.analysis&&(!p.surface||p.focus<0)&&(!!p.analysis.sites||w.length>=5||p.analysis.risk.filter(A=>A>=.12).length>=5):(e.dispatch?.sites.length??0)>=5||e.state.config.mode==="map"&&e.layer==="scan"&&R&&((N?.truth.sites?.length??0)>=5||e.summary.location.filter(A=>A>.12).length>=5);return c.jsxs(c.Fragment,{children:[c.jsx("canvas",{ref:d,className:"city",style:{cursor:S?"pointer":g&&j?"crosshair":void 0},onPointerMove:A=>{const D=b.current;D&&Math.hypot(D.x-A.clientX,D.y-A.clientY)>7&&(b.current=null),!A.buttons&&A.pointerType!=="touch"&&L(A.clientX,A.clientY)},onPointerDown:A=>{b.current=g&&!p?.surface&&A.button===0&&A.isPrimary?{id:A.pointerId,x:A.clientX,y:A.clientY,menu:!!r.target}:null,r.target&&r.close(),A.pointerType==="touch"?L(A.clientX,A.clientY):L(-1,-1)},onPointerCancel:()=>{b.current=null},onPointerUp:A=>{const D=b.current;if(b.current=null,r.enabled&&g&&!p?.surface&&D?.id===A.pointerId&&Math.hypot(D.x-A.clientX,D.y-A.clientY)<=7){const q=i.current?.pickPipe(A.clientX,A.clientY,A.pointerType==="touch")??-1;if(q>=0)L(-1,-1),r.choose({id:q,edge:!0});else if(p&&r.editing&&!D.menu){const W=i.current?.rainAt(A.clientX,A.clientY);W&&r.rainAt(W.x,W.z)}}},onDoubleClick:()=>{r.editing||(r.close(),I("home"))},onPointerLeave:A=>{A.pointerType!=="touch"&&L(-1,-1)},onWheel:()=>L(-1,-1),"aria-label":t("海隅灣三維街區，可拖動旋轉，滾輪縮放","Victoria Reach. Drag to orbit, scroll to zoom.")}),u&&c.jsx("div",{className:"render-warning",children:t("無法啟動 3D。請用支援 WebGL 2 的瀏覽器並開啟硬體加速。","3D unavailable. Enable hardware acceleration in a WebGL 2 browser.")}),c.jsx(Rl,{d:e,t,net:s}),c.jsx(_l,{d:e,t,net:s,pinpoint:h,frame:()=>i.current?.fitDetail()}),c.jsxs("div",{ref:l,className:"pins","data-testid":"pins","data-inset":e.dispatch?.focus,"data-surveying":!!e.district||e.shot==="city"||void 0,"data-editable":r.draft?"supply":p&&!p.analysis&&!p.surface?"drain":void 0,"data-many":T||void 0,"data-overview":p?.surface&&p.analysis?.sites&&p.focus===-1||void 0,"data-dense":T||(r.draft?.length??0)>=5||p&&Math.max(w.length,p.frame.items.filter((A,D)=>A.spill>1e-6||Ee(p.event,D)>0).length)>=5?!0:void 0,children:[p?Z.map((A,D)=>{const q=p.focus===D,W=D===12,B=w.find(Ie=>Ie.site===D),O=p.frame.items[D],F=O?.spill>1e-6,H=p.analysis&&!W?p.analysis.risk[D]:0,te=Co(H,p.analysis?.active===D),J=p.analysis?te>=2:Ee(p.event,D)>0,ge=W?p.frame.outflow:p.surface?O.spill:O.flow,K=p.surface?t("溢流","Spill"):t("流量","Flow"),ie=p.analysis?.sites,se=ie?.includes(D),Q=p.analysis?.tested?.includes(D)&&!se,ke=p.analysis?.outcome&&!p.analysis?.forecasting,Y=ke&&p.analysis?.actual?.includes(D),oe=Y&&(p.analysis?.before||p.analysis?.remaining?.includes(D)),be=Y?p.analysis?.before?t("堵塞","Clog"):oe?t("仍堵塞","Clogged"):t("已疏通","Cleared"):ke&&se?t("未堵塞","Clear"):se&&p.analysis?.located&&!p.analysis.forecasting?H>.99995?">99.99%":V(100*H,1)+"%":"",he=!!(p.surface&&ie&&p.focus===-1);if(he&&p.analysis?.outcome&&!p.analysis.forecasting&&!se)return null;const pe=he&&!W?da(p.analysis?.field,A.x,A.z):0;return!q&&p.surface&&!(he&&!W&&(se||!ie?.length||pe>=.05||F))||!q&&!B&&!W&&!e.labels&&!F&&!J?null:c.jsxs("div",{"data-on-screen":e.dispatch?.focus===D||void 0,"data-node":D,"data-report":se||void 0,"data-resolved":ke&&se||void 0,"data-missed":oe||void 0,"data-unread":p.analysis?.wait||void 0,"data-measured":Q||void 0,"data-pond":he?Math.round(pe*1e3):void 0,"data-centre":B?!0:void 0,"data-cell-rate":B?.rain,"data-rain-selected":B&&p.event.centre===D?!0:void 0,"data-configured":!p.analysis&&J?!0:void 0,"data-risk":p.analysis?te:void 0,"data-priority":q?5:se||F?4:B||he||J||W?3:1,className:"pinSpot drainPin"+(q?" active":"")+(F?" surge":"")+(W?" outfall":""),children:[c.jsxs("button",{type:"button",className:"mapPin","data-manhole":A.code,"aria-pressed":!p.analysis&&!W?J:void 0,"aria-label":A.code+(be?" · "+be:"")+(he?" · "+t("路面積水 ","Surface water ")+V(pe*100,1)+" cm · "+t("查看近景","Street view"):"")+" · "+K+" "+V(ge*1e3)+" L/s"+(B?" · "+B.rain+" mm/h":"")+(!p.analysis&&J?" · "+t("堵塞 ","Clog ")+Ee(p.event,D)+"%":""),title:p.analysis?.wait?A.code+t(" · 等待首次量測"," · Awaiting readings"):p.analysis?A.code+(W?"":" · "+V(100*H,1)+"%"):J?A.code+t(" · 移除堵塞"," · Remove clog"):A.code+t(" · 設置堵塞"," · Add clog"),onClick:()=>r.enabled?r.choose({edge:!1,id:D}):I(String(D)),children:[!p.analysis&&J?c.jsx(kt,{size:14}):Y?c.jsx(ka,{size:16}):B&&!p.surface?c.jsx(Ct,{className:"cellIcon",size:14}):q?c.jsx(ft,{size:16}):Q?c.jsx(kt,{size:13}):null,c.jsx("b",{children:A.code}),!p.surface&&be&&c.jsx("span",{className:"drainOutcome",children:be}),he&&c.jsxs("span",{className:"localDepth",children:[V(pe*100,1)," cm"]}),B&&!p.surface&&!p.analysis&&c.jsx("span",{className:"cellRate",children:B.rain}),q&&p.surface&&c.jsxs("span",{children:[K," ",V(ge*1e3,0)," L/s"]}),!p.analysis&&J&&c.jsxs("span",{children:[Ee(p.event,D),"%"]}),p.analysis&&!p.surface&&!W&&!be&&q&&te!==4&&c.jsxs("span",{children:[H>.999?">99.9":V(100*H,1),"%"]})]}),c.jsx("span",{className:"stem"}),c.jsx("span",{className:"targetDot"})]},"D"+D)}):s.nodes.map((A,D)=>{const q=!!_&&e.view==="compare"&&(_.truth.sites??[_.truth.site,_.truth.secondary]).includes(D),W=q&&e.repaired&&!!e.state.result?.verification?.remaining.includes(D),B=r.draft?0:e.summary.location[D]||0,O=R&&B>.12,F=D>=s.standard&&D<s.probes.length,H=!!r.draft?.includes(D),te=D===e.selected,J=D===s.probes.length,ge=e.view==="city",K=B>.99995?">99.99%":(100*B).toFixed(B>.995?2:1)+"%",ie=!r.draft&&F&&e.summary.ambiguous&&!e.reveal;if(!te&&!q&&!O&&!ie&&(!e.labels||ge||J&&e.view!=="network"))return null;const se=e.state.records.slice(0,e.step).some(be=>be.probe===D),Q=H?r.levels?.[D]:void 0,ke=fs(A,e.cn)+" "+A.code+(Q==null?"":" · "+Nt(Q,t)+t("漏水 · 點選移除"," leak · Tap to remove")),Y=q?W?t("仍漏水","Leaking"):e.repaired?t("已修復","Fixed"):t("漏水","Leak"):R&&O?K:"",oe=ke+(Y?" · "+Y:"");return r.draft&&J||e.layer==="surface"&&!e.dispatch?.sites.includes(D)?null:c.jsxs("div",{"data-missed":W||q&&!e.repaired||void 0,"data-editing-leak":H&&r.editingLeak===D||void 0,"data-on-screen":e.dispatch?.focus===D||void 0,"data-supply-report":e.dispatch?.sites.includes(D)||void 0,"data-leak-level":Q,"data-configured":H?!0:void 0,"data-node":D,"data-priority":te?5:q||H?4:O||ie?3:se?2:1,className:"pinSpot"+(te?" active":"")+(se?" seen":"")+(O?" likely":"")+(q?" truth":""),children:[c.jsxs("button",{type:"button",className:"mapPin","aria-pressed":r.draft?H:void 0,"aria-label":oe,"data-station":A.code,title:oe,onClick:()=>r.enabled?r.choose({edge:!1,id:D}):J?I(String(D)):o(D),children:[(te||q)&&c.jsx("span",{className:"pingIcon",children:q?c.jsx(ka,{size:16}):c.jsx($n,{size:17})}),ie&&!te&&!O&&c.jsx(bi,{size:11}),Q!=null&&c.jsxs("i",{"aria-hidden":!0,className:"gradeBars",children:[c.jsx("i",{}),c.jsx("i",{}),c.jsx("i",{})]}),c.jsx("b",{children:A.code}),Q!=null&&c.jsx("span",{className:"gradeName",children:Nt(Q,t)}),te&&(!R||B<=.01)&&c.jsx("span",{children:fs(A,e.cn)}),q&&c.jsx("span",{children:Y}),R&&!e.repaired&&!q&&(O||q||te&&B>.01)&&c.jsx("span",{children:K})]}),c.jsx("span",{className:"stem"}),c.jsx("span",{className:"targetDot"})]},A.id)}),p&&!p.analysis&&!p.surface&&w.map(A=>A.at&&c.jsx("div",{className:"rainSpot","data-node":A.site,"data-priority":"0","data-rain-pin":Z[A.site].code,"data-x":A.at[0],"data-z":A.at[1],"data-chosen":A.site===p.event.centre||void 0,children:c.jsx("button",{"aria-label":Z[A.site].code+" · "+A.rain+" mm/h",onClick:()=>r.focus(A.site),children:c.jsx(Ct,{size:14})})},"rain"+A.site)),c.jsx(mr,{actions:r,d:e,net:s,t,go:I})]}),c.jsx("div",{hidden:!0,children:c.jsx("i",{ref:f})}),e.view==="city"&&m==="street"&&c.jsxs("div",{className:"walkGuide",children:[c.jsx("span",{className:"glassBacking",children:t("WASD 移動 · 拖曳環視","WASD to walk · Drag to look")}),c.jsx("div",{className:"walkPad",role:"group","aria-label":t("步行方向","Walk"),children:["KeyW","KeyA","KeyS","KeyD"].map((A,D)=>c.jsx("button",{type:"button",className:"glassBacking","aria-label":[t("前進","Forward"),t("左移","Step left"),t("後退","Backward"),t("右移","Step right")][D],onPointerDown:q=>{q.currentTarget.setPointerCapture(q.pointerId),i.current?.walk(A,!0)},onPointerCancel:()=>i.current?.walk(A,!1),onLostPointerCapture:()=>i.current?.walk(A,!1),onPointerUp:()=>i.current?.walk(A,!1),children:[c.jsx(Nn,{}),c.jsx(Sn,{}),c.jsx(Mn,{}),c.jsx(is,{})][D]},A))})]}),e.view==="city"&&e.immersive&&c.jsx("div",{className:"tracking",children:c.jsx(ut,{className:"followGroup",label:t("跟隨鏡頭","Follow camera"),children:["ferry","bus","walk"].map((A,D)=>c.jsxs(jt,{"data-camera":A,"aria-pressed":m===A,onClick:()=>I(A),children:[[c.jsx(Ri,{}),c.jsx(An,{}),c.jsx(ti,{})][D],[t("跟船","Ferry"),t("跟車","Bus"),t("行人","Walker")][D]]},A))})}),e.view==="city"&&e.immersive&&c.jsxs("div",{className:"shotPicker",children:[c.jsxs("button",{type:"button","data-angles":!0,"aria-haspopup":"dialog","aria-expanded":k,className:"glassBacking",onClick:()=>x(!0),children:[c.jsx(fo,{size:17}),t("視角","Views"),c.jsx(Fn,{size:15})]}),k&&c.jsx("dialog",{ref:M,className:"moreMenu angleMenu","aria-label":t("選擇視角","Choose view"),onCancel:A=>{A.preventDefault(),x(!1)},onClick:A=>{A.target===M.current&&x(!1)},children:c.jsx(ut,{className:"angleFace",children:["port","survey","pier","rooftop","street","cruise"].map((A,D)=>c.jsxs("button",{type:"button","data-camera":A,"aria-pressed":m===A,onClick:()=>{I(A),x(!1)},children:[[t("海港","Harbour"),t("全景","Aerial"),t("碼頭","Pier"),t("天台","Rooftop"),t("街道","Street"),t("巡航","Orbit")][D],m===A&&c.jsx(kt,{size:17})]},A))})})]}),p&&S&&c.jsxs("div",{className:"pipeTrace","data-testid":"drain-info",style:{left:z.x,top:z.y},children:[c.jsxs("strong",{children:[c.jsx("span",{children:Z[S.a].code})," ",c.jsx(is,{size:14}),Z[S.b].code]}),c.jsxs("div",{children:[c.jsx("span",{children:t("排水流量","Discharge")}),c.jsxs("b",{children:[V(p.frame.items[S.a].flow*1e3,1)," L/s"]})]}),c.jsxs("div",{children:[c.jsxs("span",{children:["Ø ",V(S.diameter*1e3,0)," mm"]}),c.jsxs("span",{children:[V(S.slope*1e3,1)," ‰"]})]}),c.jsxs("div",{children:[c.jsx("span",{children:p.analysis?t("堵塞機率 ","Blockage ")+V(100*p.analysis.risk[S.a],1)+"%":t("點選以標記或檢查","Tap to flag or inspect")}),c.jsx(ft,{size:14})]})]}),g&&j&&c.jsxs("div",{className:"pipeTrace","data-testid":"pipe-info",style:{left:z.x,top:z.y},children:[c.jsxs("strong",{children:[c.jsx("span",{children:s.nodes[P<0?j.b:j.a].code})," ",c.jsx(is,{size:14}),s.nodes[P<0?j.a:j.b].code]}),c.jsxs("div",{children:[c.jsx("span",{children:N?e.repaired?t("修復後流量","After repair"):t("模擬流量","Simulated flow"):t("估計流量","Estimated flow")}),c.jsxs("b",{children:[V(Math.abs(P),2)," L/s"]})]}),c.jsxs("div",{children:[c.jsxs("span",{children:["Ø ",j.diameter," mm"]}),c.jsxs("span",{children:[V(j.length)," m"]})]})]})]})}const lt=2.15,os=`
varying vec3 p;
varying vec3 v;
void main(){
  p=position;
  v=cameraPosition-p;
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
}`,Dl=`
varying vec3 p;
varying vec3 v;
uniform float time,level,scan,wet,phase,lost,flowing;
const float tau=6.28318530718;
float line(float n,float thickness){
  return 1.-smoothstep(thickness,thickness+max(fwidth(n),.001),abs(n));
}
float grid(float x,float width){
  float a=max(fwidth(x),.00001);
  return (1.-smoothstep(width,width+a,abs(fract(x+.5)-.5)))*(1.-smoothstep(.27,.75,a));
}
float hash(vec2 x){
  vec3 p3=fract(vec3(x.xyx)*vec3(.1031,.103,.0973));
  p3+=dot(p3,p3.yzx+19.19);
  return fract((p3.x+p3.y)*p3.z);
}
float noise(vec2 x){
  vec2 f=fract(x);f=f*f*(3.-2.*f);
  vec2 i=floor(x);
  return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
}
float laser(float z){
  float d=abs(z-scan);
  return exp(-d*14.)*.34+line(z-scan,.0055);
}
vec3 cyan=vec3(.07,.84,1.);
vec3 mint=vec3(.16,1.,.82);
vec3 edge=vec3(.42,.9,1.);
vec3 tint=vec3(.005,.13,.28);
vec3 amber=vec3(1.,.28,.058);
float angle(vec2 xy){return atan(xy.x,xy.y)/tau;}
`;function Ll(s){const{frame:e,event:t,focus:o}=s,a=e.items[o],i=ue[o],r=2*a.ratio-1,{area:h}=Os(i.diameter,a.ratio,i.slope),d=h>1e-6?a.flow/h:0;return{level:r,lost:Ee(t,o)/100,speed:d,wet:a.stored>1e-6}}class Fo{constructor(e){this.canvas=e;const t=this.renderer=new ro({canvas:e,alpha:!0,antialias:!0,powerPreference:"high-performance"});t.setPixelRatio(Math.min(1.7,window.devicePixelRatio||1)),t.setClearColor(4392,0);const o=this.u,a=(g,p,w=0)=>{const S=new ae(g,p);return S.renderOrder=w,this.scene.add(S),S},i=(g,p=2*lt,w=144)=>new Se(g,g,p,w,1,!0).rotateX(Math.PI/2),r=(g,p={})=>new ce({vertexShader:os,uniforms:o,depthWrite:!1,transparent:!0,side:Ce,fragmentShader:Dl+`
void main(){
`+g+`
#include <colorspace_fragment>
}`,...p});a(i(1.023),r(`
      float a=angle(p.xy);
      vec2 uv=vec2(a*8.,p.z);
      float layer=noise(uv*5.)*.2+noise(uv*31.)*.24+hash(floor(uv*320.))*.14;
      float grout=line(abs(p.z)-.89,.018);
      float bright=pow(abs(dot(normalize(v),normalize(vec3(p.xy,0.)))),.5);
      float light=laser(p.z);
      vec3 col=(vec3(.032,.09,.142)+vec3(.14,.19,.2)*layer)*(.31+.69*bright);
      col*=1.-.69*grout;
      col+=tint*(grid(a*40.,.011)+grid(p.z*6.,.006));
      col+=mint*light*.76+cyan*exp(-6.*abs(p.z+2.1))*.13;
      col+=cyan*line(p.y-level,.008)*wet;
      gl_FragColor=vec4(col,1.);
    `,{side:io,transparent:!1,depthWrite:!0})),a(i(1.065),r(`
      float a=angle(p.xy);
      float fres=1.-abs(dot(normalize(vec3(p.xy,0.)),normalize(v)));
      float boundary=grid(a*24.,.01)*.35+grid(p.z*4.,.005)*.32;
      float light=laser(p.z);
      float alpha=clamp(.025+boundary*.34+pow(fres,3.)*.62+light*.7,0.,1.);
      gl_FragColor=vec4(mix(vec3(.045,.43,.68),mint,light),alpha);
    `,{side:eo}),6);const h=new je({color:2384001,specular:12708607,shininess:45}),d=new je({color:860987,specular:7655142,shininess:24}),l=new je({color:9943240,specular:11389145,shininess:55}),f=new xe({color:6745599}),u=(g,p,w,S)=>a(new dt(g,p,10,140),S).position.z=w;for(const g of[-1,1]){const p=lt*g,w=(N,C,P,L)=>{const I=new Fs(N,C,128);g<0&&I.rotateY(Math.PI),a(I,L).position.z=p+P*g};w(.998,1.162,.005,h),w(1.017,1.094,.012,d),u(1.016,.008,p+.023*g,f),u(1.155,.021,p,h),u(1.109,.069,p-.055*g,d),u(1.164,.009,p-.105*g,f),u(1.107,.038,p-.14*g,h);const S=new Se(.027,.028,.034,6).rotateX(Math.PI/2),j=new fe(S,l,24);for(let N=0;N<24;N++){const C=Math.PI*N/12;j.setMatrixAt(N,new ee().makeRotationZ(C).setPosition(Math.cos(C)*1.122,Math.sin(C)*1.122,p+g*.017))}this.scene.add(j)}const n=(g,p)=>new so(g,144).translate(0,0,p),m=(g,p,w)=>new Fs(g,p,192).translate(0,0,w);a(m(1.035,1.085,lt+.026),r(`
       float t=angle(p.xy)+.5;
       float stepLength=step(.5,grid(t*10.,.005))*.018+.021;
       float a=grid(t*100.,.054)*step(length(p.xy),1.035+stepLength);
       gl_FragColor=vec4(edge,a*.85);
    `),8),a(m(1.226,1.295,lt+.045),r(`
       float t=fract(angle(p.xy)+1.);
       float band=grid(t*100.,.022);
       float sweep=1.-smoothstep(0.,.12,fract(time*.14-t));
       vec3 c=t<lost?amber:cyan;
       gl_FragColor=vec4(c*(.73+.45*sweep),(.95-band*.78)*(t<lost?1.:.45));
    `),9);for(const g of[-1.27,-.42,.42,1.27])u(1.092,.007,g,new xe({color:3259604,transparent:!0,opacity:.32,depthWrite:!1}));a(i(.999),r(`
      if(wet<.5||p.y>level)discard;
      float a=angle(p.xy);
      float r=dot(normalize(v),normalize(vec3(p.xy,0.)));
      float glint=noise(vec2(a*65.,p.z*2.-phase*2.));
      float deep=.29+.67*clamp(1.-.5*(level-p.y),0.,1.);
      vec3 col=mix(vec3(.003,.065,.18),vec3(.005,.44,.69),glint*deep);
      float light=laser(p.z);
      col+=edge*(.76*light+.52*pow(1.-abs(r),4.));
      col+=cyan*line(p.y-level,.016);
      float vline=grid(a*19.,.012)*smoothstep(.41,.99,fract(p.z*.68-phase*.68+floor(a*19.+.5)*.418));
      col+=mint*vline*.8;
      gl_FragColor=vec4(col,.34+.18*glint+.42*light+.15*vline);
    `),2),a(n(.999,lt+.002),r(`
      if(wet<.5||p.y>level)discard;
      float vertical=clamp((p.y+1.)*.5,0.,1.);
      float wave=noise(p.xy*4.+vec2(phase*.36,.3));
      float g=grid(p.y*5.,.008)+grid(p.x*5.,.008);
      vec3 col=mix(vec3(.004,.053,.128),vec3(.006,.43,.62),vertical)*(.67+wave*.46);
      col+=mint*(line(level-p.y,.012)+.09*g+.72*line(length(p.xy)-.99,.007));
      gl_FragColor=vec4(col,.64);
    `),7);const v=new ae(new de(2,2*lt,100,100).rotateX(-Math.PI/2),r(`
        if(wet<.5||level>.997||dot(p.xy,p.xy)>1.)discard;
        float x=p.x*4.;
        float z=(p.z-phase)*3.;
        float n=noise(vec2(x,z))+.35*noise(vec2(x*8.,z*4.));
        float lineA=grid(sin(x*.94+time*.75)*.36+p.z*2.-phase*2.+n*1.51,.003);
        vec3 normal=normalize(cross(dFdx(p),dFdy(p)));
        float gloss=pow(1.-abs(dot(normalize(v),normal)),3.);
        float streak=pow(noise(vec2(p.x*18.,(p.z-phase)*5.)),6.);
        vec3 c=mix(vec3(.003,.17,.37),vec3(.015,.76,.88),n*.71);
        c+=edge*(.15*lineA+.75*laser(p.z)+.92*streak+.63*gloss);
        c+=mint*.35*smoothstep(.92,.999,length(p.xy));
        gl_FragColor=vec4(c,.89);
      `,{vertexShader:os.replace("p=position;",`p=position;
        float a=p.z-phase;
        float d=max(0.,1.-level*level-p.x*p.x);
        float wave=sin(a*12.+1.3*sin(5.*p.x+time))+.64*sin(p.x*16.-a*8.);
        wave+=.42*sin(29.*p.x+3.1*time+27.*a)*cos(p.x*11.-13.*a);
        p.y=level+.014*wave*d;
      `).replace("varying vec3 v;","varying vec3 v; uniform float level,phase,time;")}));v.renderOrder=4,v.frustumCulled=!1,this.scene.add(v),a(n(1.068,0),r(`
       float r=length(p.xy);
       float g=grid(p.x*6.,.02)+grid(p.y*6.,.02);
       float k=.026+.115*g+line(r-1.,.012)+line(r-1.055,.005);
       if(wet>.5&&p.y<level)k+=.08;
       gl_FragColor=vec4(mint,k);
    `,{vertexShader:os.replace("p=position;","p=position;p.z=scan;").replace("varying vec3 v;","varying vec3 v;uniform float scan;"),blending:He}),5);const b=[];for(let g=0;g<210;g++){const p=.94*Math.sqrt((g+.5)/210),w=2.399963*g,S=Math.sin(w)*p,j=Math.cos(w)*p,N=g*.29455%1*4.1;b.push(S,j,N,S,j,N)}const k=new De;k.setAttribute("position",new ze(b,3));const x=r(`
       if(wet<.5||p.y>level||flowing<.5)discard;
       gl_FragColor=vec4(.53,.98,1.,.83);
    `,{vertexShader:os.replace("p=position;",`p=position;
       float k=1.+.37*(1.-length(p.xy));
       p.z=mod(p.z+phase*k,4.1)-2.10+float(gl_VertexID%2)*.14;
    `).replace("varying vec3 v;","varying vec3 v;uniform float phase;"),blending:He}),M=new oa(k,x);M.renderOrder=3,M.frustumCulled=!1,this.scene.add(M);const z=new Ws(14019839,2.4);z.position.set(4,7,4);const y=new Ws(3594495,1.8);y.position.set(-4,1,-3),this.scene.add(z,y,new no(12244220,1853033,1.6)),this.frame=requestAnimationFrame(this.animate)}renderer;scene=new Vt;cam=new Ht(27,1,.1,50);hover=!1;width=0;height=0;t=0;rate=0;motion=!0;last=0;dirty=!0;frame=0;a=.945;b=.285;yaw=this.a;pitch=this.b;dx=0;dy=0;ratio=1;u={time:{value:0},level:{value:1},scan:{value:1},phase:{value:0},flowing:{value:0},lost:{value:.75},wet:{value:1}};set(e,t,o){const a=Ll(e);this.motion=t,this.u.level.value=a.level,this.u.lost.value=o===void 0?a.lost:Math.max(0,Math.min(1,o/100)),this.u.wet.value=Number(a.wet),this.rate=Math.min(3.5,a.speed*2/ue[e.focus].diameter),this.u.flowing.value=+(a.speed>1e-5),this.dirty=!0}aim(e){this.a=e?0:.945,this.b=e?0:.285,this.dirty=!0}grab(e,t){this.hover=!0,this.dx=e,this.dy=t}move(e,t){this.hover&&(this.a=X.clamp(this.a+(this.dx-e)*.007,-1.55,1.55),this.b=X.clamp(this.b+(t-this.dy)*.005,-.75,.76),this.dx=e,this.dy=t,this.dirty=!0)}release(){this.hover=!1}animate=e=>{this.frame=requestAnimationFrame(this.animate);const{clientWidth:t,clientHeight:o}=this.canvas;if(!t||!o||document.hidden||((this.width!==t||this.height!==o)&&(this.width=t,this.height=o,this.ratio=t/o,this.renderer.setSize(t,o,!1),this.cam.aspect=this.ratio,this.cam.updateProjectionMatrix(),this.dirty=!0),!this.dirty&&(!this.motion||e-this.last<16)))return;const a=this.last?Math.min((e-this.last)/1e3,.1):.016;this.last=e,this.dirty=!1,this.motion&&(this.t+=a,this.u.phase.value+=a*this.rate),this.u.time.value=this.t,this.u.scan.value=Math.sin(this.t*1.02)*lt*.977,this.yaw=X.lerp(this.yaw,this.a,this.motion?1-Math.exp(-a*9):1),this.pitch=X.lerp(this.pitch,this.b,this.motion?1-Math.exp(-a*9):1);const i=Math.abs(Math.sin(this.yaw)),r=Math.cos(this.yaw),h=Math.abs(Math.sin(this.pitch)),d=Math.tan(this.cam.fov*Math.PI/360),l=2.36*r+1.31*i,f=(2.18*i+1.31*r)/this.ratio,u=1.31+2.18*h*r,n=l+Math.max(f,u)*(i>.3?1.015:1.05)/d;this.cam.position.setFromSphericalCoords(n,Math.PI*.5-this.pitch,this.yaw),this.cam.lookAt(0,0,0),this.renderer.render(this.scene,this.cam)};dispose(){cancelAnimationFrame(this.frame),Po(this.scene),this.renderer.dispose(),this.renderer.forceContextLoss()}}function Tl({frames:s,second:e,t}){const o=s[e],a=Math.max(.05,s[1].inflow,...s.map(d=>d.outflow)),i=d=>s.filter((l,f)=>f%3===0).map((l,f)=>(f?"L":"M")+Xa(l.second*300/Ye)+","+Xa(60-54*l[d]/a)).join(" "),r=E.useMemo(()=>[i("inflow"),i("outflow")],[s]),h=e*300/Ye;return c.jsxs("div",{className:"drainPlot",children:[c.jsxs("div",{className:"subline",children:[c.jsxs("span",{children:[c.jsx("i",{}),t("流入","Runoff")," ",V(o.inflow*1e3,0)]}),c.jsxs("span",{children:[c.jsx("i",{}),t("排海","Outlet")," ",V(1e3*o.outflow,0)," L/s"]})]}),c.jsxs("svg",{viewBox:"0 0 300 65",role:"img","aria-label":t("十五分鐘雨水流量曲線，首八分鐘降雨","Runoff and outfall rates. Rain ends at eight minutes."),children:[c.jsx("rect",{x:"0",y:"0",width:300*ko/Ye,height:"60",fill:"#308fed",opacity:".13"}),[6,33,60].map(d=>c.jsx("path",{d:"M0 "+d+" H300",stroke:"#64acda",strokeOpacity:".31",strokeDasharray:"2 3"},d)),c.jsx("path",{d:r[0],fill:"none",stroke:"#67a7ff",strokeWidth:"1.66"}),c.jsx("path",{d:r[1],fill:"none",stroke:"#50ffe2",strokeWidth:"2"}),c.jsx("path",{d:"M"+h+" 0 V63",stroke:"#d7f4ff",strokeWidth:"1.2"}),c.jsx("circle",{cx:h,cy:60-54*o.outflow/a,r:"3.1",fill:"#50ffe2",stroke:"#064569"})]}),c.jsxs("div",{className:"stormTimes",children:[c.jsx("span",{children:"0"}),c.jsxs("span",{children:[t("停雨","Rain ends")," 08:00"]}),c.jsx("span",{children:"15:00"})]})]})}function Xa(s){return s.toFixed(2)}function El({sim:s,t:e,motion:t,language:o,close:a}){const i=E.useRef(null),r=E.useRef(null),h=E.useRef(null),[d,l]=E.useState("cut"),[f,u]=E.useState(!1),{event:n,configure:m,focus:v,layer:b,select:k,second:x,seek:M,frames:z,reference:y}=s;if(E.useEffect(()=>{const R=i.current;if(!(!R||!r.current)){R.showModal();try{h.current=new Fo(r.current)}catch(T){console.error(T),u(!0)}return()=>{h.current?.dispose(),h.current=null,R.close()}}},[]),E.useEffect(()=>{b&&h.current?.set(b,t)},[b,t]),!b||!z||!y)return null;const{frame:g}=b,p=g.spilled-y.spilled,w=g.items[v],S=ue[v],j=Z[v].code,N=Ee(n,v),C=R=>m(Vs(n,v,R)),P=R=>{l(R?"face":"cut"),h.current?.aim(R)},L=R=>k((v+R+ue.length)%ue.length),I=w.spill>1e-6,_=I?e("井口溢流","Overflow"):w.ratio>=1?e("滿管","Full bore"):w.ratio>.001?e("未滿管","Part full"):e("空管","Empty");return c.jsxs("dialog",{className:"sectionLab",ref:i,"aria-labelledby":"sectionTitle",onCancel:R=>{R.preventDefault(),a()},onKeyDown:R=>{R.key.toLowerCase()==="c"&&!R.ctrlKey&&!R.metaKey&&!R.altKey&&(R.preventDefault(),a())},children:[c.jsxs("header",{className:"sectionHeader",children:[c.jsx(ft,{className:"sectionIcon",size:24}),c.jsx("h2",{id:"sectionTitle",children:e("管內斷層掃描","Pipe section scan")}),c.jsxs("div",{className:"sectionPager",children:[c.jsx("button",{"aria-label":e("上一段","Previous pipe"),"data-pipe-prev":!0,onClick:()=>L(-1),children:c.jsx(xs,{})}),c.jsxs("strong",{"data-section-node":!0,children:[j," ",c.jsx(is,{size:15})," ",Z[S.b].code]}),c.jsx("button",{"aria-label":e("下一段","Next pipe"),"data-pipe-next":!0,onClick:()=>L(1),children:c.jsx(ia,{})})]}),c.jsx("button",{className:"sectionLang",onClick:o,children:e("EN","繁")}),c.jsx("button",{className:"sectionClose","data-section-exit":!0,"aria-label":e("返回雨水渠","Return to drains"),onClick:a,children:c.jsx(Gt,{})})]}),c.jsxs("div",{className:"sectionArea",children:[c.jsxs("div",{className:"sectionCanvas",children:[c.jsx("canvas",{ref:r,"aria-label":e("放大管段，拖曳以旋轉","Enlarged pipe. Drag to turn."),onPointerDown:R=>{R.currentTarget.setPointerCapture(R.pointerId),h.current?.grab(R.clientX,R.clientY)},onPointerMove:R=>{R.currentTarget.hasPointerCapture(R.pointerId)&&(h.current?.move(R.clientX,R.clientY),l("user"))},onLostPointerCapture:()=>h.current?.release()}),c.jsxs("div",{className:"scopeTop",children:[c.jsx("span",{"data-status":I?"spill":w.ratio>=1?"full":"ok",children:_}),c.jsxs("b",{children:["Ø ",V(S.diameter*1e3,0)," mm"]}),c.jsxs("b",{children:[V(S.slope*1e3,1)," ‰"]})]}),c.jsxs("div",{className:"scopeBottom",children:[c.jsx("span",{className:"scopeRing",children:e("橙色弧線表示堵塞","Orange arc marks blockage")}),c.jsxs(Ko,{className:"bg-[#0c2740] text-white",material:"tinted",size:"md",tint:.69,"aria-label":e("掃描方向","Scan angle"),children:[c.jsxs(jt,{"data-angle":"cut",onClick:()=>P(!1),"aria-pressed":d==="cut",children:[c.jsx(mi,{}),e("立體","Oblique")]}),c.jsxs(jt,{"data-angle":"face",onClick:()=>P(!0),"aria-pressed":d==="face",children:[c.jsx(ft,{}),e("正視","End view")]})]})]}),f&&c.jsx("div",{className:"scopeError",children:e("請開啟 WebGL 2。仍可操作下方數據。","Enable WebGL 2. Data controls are still available.")})]}),c.jsxs("aside",{children:[c.jsxs("div",{className:"sectionValues",children:[c.jsxs("div",{children:[c.jsx("label",{children:e("水深／內徑","Depth / diameter")}),c.jsxs("output",{"data-ratio":!0,children:[V(w.ratio*100,1),c.jsx("small",{children:" %"})]})]}),c.jsxs("div",{children:[c.jsx("label",{children:e("管段流量","Discharge")}),c.jsxs("output",{"data-channel":!0,children:[V(w.flow*1e3,0),c.jsx("small",{children:" L/s"})]})]}),c.jsxs("div",{children:[c.jsx("label",{children:e("井內水深","Shaft depth")}),c.jsxs("output",{children:[V(w.depth,2),c.jsx("small",{children:" m"})]})]}),c.jsxs("div",{children:[c.jsx("label",{children:e("井口溢流","Surface spill")}),c.jsxs("output",{"data-channel-spill":!0,className:I?"hot":"",children:[V(w.spill*1e3,0),c.jsx("small",{children:" L/s"})]})]})]}),c.jsxs("div",{className:"sectionSettings",children:[c.jsxs("label",{children:[c.jsxs("span",{children:[n.centre!==void 0&&n.centre<12?Z[n.centre].code+e(" 雨心"," rain"):e("降雨強度","Rain intensity")," ",c.jsxs("b",{children:[n.rain," mm/h"]})]}),c.jsx("input",{type:"range","data-section-rain":!0,min:"0",max:"180",step:"1",value:n.rain,onChange:R=>m(Mo(n,+R.currentTarget.value))})]}),c.jsxs("label",{children:[c.jsxs("span",{children:[j," · ",e("堵塞","Capacity lost")," ",c.jsxs("b",{children:[N,"%"]})]}),c.jsx("input",{type:"range","data-section-loss":!0,min:"0",max:"100",step:"1",value:N,onChange:R=>C(+R.currentTarget.value)})]})]}),c.jsxs("details",{className:"stormEvidence",children:[c.jsx("summary",{children:e("流量與蓄水","Flow and storage")}),c.jsx(Tl,{frames:z,second:x,t:e}),c.jsxs("div",{className:"evidence",children:[c.jsx("span",{children:e("井深","Shaft height")}),c.jsxs("b",{children:[V(Z[v].depth,2)," m"]})]}),c.jsxs("div",{className:"evidence",children:[c.jsx("span",{children:e("排水上限","Capacity")}),c.jsxs("b",{children:[V(w.capacity*1e3,0)," L/s"]})]}),c.jsxs("div",{className:"evidence",children:[c.jsx("span",{children:e("管網蓄水","In storage")}),c.jsxs("b",{children:[V(g.stored)," m³"]})]}),c.jsx("p",{className:"hint","data-benefit":!0,children:p>.05?e("若所有渠管暢通，累計溢流可減少 ","Keeping all drains clear avoids ")+V(p)+e(" m³。"," m³."):e("選一個檢查井可測試堵塞。每次更改會從零重算。","Pick a manhole to test one blockage. Edits recalculate from the start.")}),c.jsx("p",{children:e("合成降雨持續八分鐘。地面水紋只標示溢流位置，不代表水浸面積或深度。","Eight minutes of synthetic rain. Street ripples indicate spill locations, without predicting flood extent or depth.")})]}),c.jsx("p",{children:e("拖曳可旋轉管段。更改參數後會從零重算。","Drag to rotate. Edits rerun the storm from its start.")})]})]}),c.jsxs("div",{className:"scopeTrack",children:[c.jsx("button",{"data-section-play":!0,onClick:s.toggle,"aria-label":s.running?e("暫停","Pause"):e("播放","Play"),children:s.running?c.jsx(ca,{}):c.jsx(ds,{})}),c.jsx("button",{"data-section-reset":!0,onClick:()=>M(0),"aria-label":e("回到起點","Rewind"),children:c.jsx(la,{})}),c.jsx("b",{children:Us(x)}),c.jsx("input",{"aria-label":e("降雨時間軸","Storm time"),"data-section-time":!0,type:"range",min:"0",max:Ye,step:"1",value:x,onChange:R=>M(+R.currentTarget.value)}),c.jsx("span",{children:"15:00"}),c.jsx("em",{children:"20×"})]})]})}function Fl(s){const[e,t]=E.useState(Zt),[o,a]=E.useState(Zt.site),i=P=>{a(P),t(L=>Bt(L,P,"pick"))},[r,h]=E.useState(75),[d,l]=E.useState(null),f=ht(e),u=d!==null&&f.some(P=>P.site===d)?d:null,n=u===null?r:Ee(e,u),m=P=>{l(P),P!==null&&a(P)},v=P=>{const L=!!Ee(e,P),I=Vs(e,P,L?0:r);t(I),a(P),l(L?ht(I).at(-1)?.site??null:P)},b=P=>{if(u!==null){const L=Vs(e,u,P);t(L),P||l(ht(L).at(-1)?.site??null)}else{const L=Math.max(1,P);h(L),f.length&&t({...e,clog:f.some(I=>I.site===e.site)?L:0,points:f.map(I=>({...I,clog:L}))})}},k=()=>{t(Zt),a(Zt.site),l(null),h(75),p(!1),M(180),y(!1)},[x,M]=E.useState(180),[z,y]=E.useState(!1),[g,p]=E.useState(!1),w=E.useMemo(()=>s?Sa(e):null,[e,s]),S=E.useMemo(()=>s?Sa({site:10,clog:0,rain:e.rain,centre:e.centre,cells:e.cells}):null,[s,e.rain,e.centre,e.cells]);E.useEffect(()=>{if(!s){y(!1),p(!1);return}if(!z)return;const P=performance.now(),L=x,I=setInterval(()=>{const _=Math.floor(L+(performance.now()-P)*.02);M(Math.min(_,Ye)),_>=Ye&&y(!1)},100);return()=>clearInterval(I)},[s,z]);const j=E.useMemo(()=>w?{frame:w[x],event:e,focus:o,surface:g}:void 0,[w,x,e,o,g]);return{editing:u,level:n,chooseLoss:m,changeLoss:b,toggleSite:v,defaultLoss:r,reset:k,surface:g,above:p,event:e,configure:t,focus:o,select:i,second:x,seek:P=>{y(!1),M(Math.min(Ye,Math.max(0,Math.round(P))))},running:z,toggle:()=>{x>=Ye&&M(0),y(!z)},frames:w,layer:j,reference:S?.[x]}}const we=s=>Z[s]?.code??"—",ot=s=>V(s*100)+" cm",ns=s=>s.map(we).join(" · ")||"—",qo=(s,e)=>s==="district"?e("區域初查","District sweep"):s==="control"?e("對照檢查","Cross-check"):s==="repeat"?e("重複量測","Retest"):e("單井量測","Inlet test"),Wo=(s,e)=>s==="jet"?e("高壓沖洗","Jet flushing"):s==="mechanical"?e("機械清淤","Mechanical clearing"):s==="pump"?e("清淤加抽水","Clear + pump"):e("暫不疏通","Hold clearance"),ql=(s,e)=>s.kind==="wait"?e("保留現況","Leave in place"):s.id==="jet"?e("較快，最多恢復 65 個百分點的通水能力","Faster. Restores up to 65 percentage points of capacity"):s.id==="mechanical"?e("清理定位到的堵塞","Clear the identified obstructions"):e("同步清淤，在 ","Clear all targets and pump at ")+we(s.site)+e(" 抽水","");function Wl({sim:s,t:e,disabled:t,closeNote:o}){const a=s.event,i=a.centre??12,r=s.editing,h=At(a),d=ht(a);function l(n){o(),s.configure(n)}const f=n=>{if(n===12){l(Bt(a,12,"move"));return}l(Bt(a,n,h.some(m=>m.site===n)?"pick":"toggle")),s.select(n)},u=r===null&&d.length>1&&new Set(d.map(n=>n.clog)).size>1;return c.jsxs("div",{className:"rainInputs","data-location":r===null?"all":we(r),"data-instant-rain":s.layer?.frame.rain,children:[c.jsxs("div",{className:"rainBoundary blockageSetting",children:[c.jsxs("span",{children:[d.length?c.jsxs("select",{"data-clog-target":!0,"aria-label":e("調整堵塞率的位置","Adjust clog level for"),value:r??12,disabled:t,onChange:n=>{o();const m=+n.currentTarget.value;s.chooseLoss(m===12?null:m)},children:[c.jsx("option",{value:12,children:e("全部堵塞","All clogs")}),d.map(n=>c.jsxs("option",{value:n.site,children:[we(n.site)," ",e("堵塞","clog")]},n.site))]}):c.jsx("strong",{children:e("堵塞率","Clog level")}),c.jsx("b",{children:u?e("混合","Mixed"):s.level+"%"})]}),c.jsx("input",{"data-clog":!0,"aria-label":(r===null?"":we(r)+" ")+e("堵塞率","Clog level"),min:r===null?1:0,max:100,step:1,type:"range",value:s.level,disabled:t,"aria-valuetext":u?e("各井不同","Mixed levels"):s.level+"%",onChange:n=>{o(),s.changeLoss(+n.currentTarget.value)}})]}),c.jsxs("div",{className:"rainBoundary","data-cells":h.length,children:[c.jsxs("span",{children:[c.jsx(Ct,{size:15}),c.jsxs("select",{"data-rain-centre":!0,"aria-label":e("降雨位置","Rain location"),value:i,disabled:t,onChange:n=>f(+n.currentTarget.value),children:[c.jsx("option",{value:12,children:e("全區降雨","All areas")}),Z.slice(0,12).map((n,m)=>c.jsxs("option",{value:m,children:[n.code," ",m!==i&&h.some(v=>v.site===m)?"●":e("雨心","rain")]},m))]}),i!==12&&c.jsx("button",{"data-remove-cell":!0,disabled:t,"aria-label":h.length===1?e("回到全區降雨","Restore uniform rain"):e("移除雨心","Remove rain cell"),onClick:()=>l(Bt(a,i,"toggle")),children:c.jsx(Gt,{})}),c.jsxs("b",{children:[a.rain," mm/h"]})]}),c.jsx("input",{"data-rain":!0,"aria-label":e("降雨強度","Rain intensity"),type:"range",min:0,max:180,step:1,value:a.rain,"aria-valuetext":a.rain+" mm/h",disabled:t,onChange:n=>l(Mo(a,+n.currentTarget.value))})]})]})}function Bl({f:s,t:e,motion:t}){const o=E.useRef(null),a=E.useRef(null),i=s.inspecting,r=s.layer,h=s.state?.agent.losses[i];return E.useEffect(()=>{if(o.current){try{a.current=new Fo(o.current)}catch{o.current.hidden=!0}return()=>{a.current?.dispose(),a.current=null}}},[]),E.useEffect(()=>{r&&i>=0&&a.current?.set(r,t,h)},[r,i,t,h]),c.jsx("div",{className:"echoView","data-echo":we(i),role:"img","aria-label":e("模型推斷的管內狀態","Estimated pipe state"),children:c.jsx("canvas",{ref:o,"aria-hidden":"true"})})}function Ol({f:s,t:e,closeNote:t}){const o=s.focus;if(!s.surface||o<0||o>=12)return null;const a=s.sites??[],i=a.indexOf(o),r=a.length,h=f=>{t(),s.select(f)},d=Z[o],l=da(s.field,d.x,d.z);return c.jsxs("div",{className:"streetFocus","data-street-focus":we(o),children:[c.jsxs("button",{"data-overview-back":!0,onClick:()=>h(-1),children:[c.jsx(di,{}),e("全區","All sites")]}),c.jsxs("span",{"aria-live":"polite",children:[c.jsx("b",{children:we(o)})," · ",e("路面積水 ","Water "),ot(l)]}),r>1&&c.jsxs("div",{children:[c.jsx("button",{"data-prev-site":!0,onClick:()=>h(a[(i+r-1)%r]),"aria-label":e("上一處","Previous site"),children:c.jsx(xs,{})}),i>=0&&c.jsxs("small",{children:[i+1,"/",r]}),c.jsx("button",{"data-next-site":!0,onClick:()=>h(a[(i+1)%r]),"aria-label":e("下一處","Next site"),children:c.jsx(ia,{})})]})]})}function Vl({f:s,t:e,ground:t}){const o=s.state;return c.jsxs("div",{className:"track floodTime",children:[c.jsx("button",{className:"islandKey","data-forecast-play":!0,"aria-label":s.playing?e("暫停預測","Pause timeline"):e("播放預測","Play timeline"),onClick:s.playback,children:s.playing?c.jsx(ca,{}):c.jsx(ds,{})}),c.jsxs("span",{children:[c.jsx("small",{children:o.validation?e("模擬複查","Simulated"):e("合成預測","Simulated")}),c.jsx("b",{"data-offset":s.second,children:s.second?"+"+Us(s.second):e("現在","Now")}),s.frame&&ot(s.frame.maxDepth)]}),c.jsxs("div",{children:[c.jsx("input",{type:"range",min:0,max:s.horizon,step:1,"data-forecast-time":!0,value:s.second,"aria-label":e("未來三十分鐘","Next 30 minutes"),"aria-valuetext":"+"+Us(s.second),onChange:a=>s.scrub(+a.currentTarget.value)}),c.jsx("span",{className:"forecastStops",children:[0,5,10,15,20,25,30].map(a=>c.jsx("i",{style:{left:a/30*100+"%"},children:a===0?e("現在","Now"):a===30?"+30 min":a},a))})]}),o.validation?t:!!o.comparison&&c.jsx("button",{className:"inlineAction","data-compare":!0,"aria-pressed":s.before,onClick:s.flip,children:s.before?e("看處理後","After"):e("看不處理","No action")})]})}function Ul({t:s,f:e,sim:t,motion:o,start:a,reset:i,home:r,details:h,scan:d,closeNote:l}){const f=e.state,u=f?.agent,n=f?.validation,m=ht(t.event),v=m.some(T=>T.clog<35),b=So(s,m.map(T=>we(T.site)),!0),k=!!e.busy,x=e.chosen,M=u?.count??0,z=x&&x.id===f?.forecast?.recommended,y=u&&["uncertain","conflict"].includes(u.status),g=u?.status==="located",p=u?.points?Mt(u.points.map(we),s,"clog"):"",w=f?.pending?.kind==="district"||e.check.shot!=="network",S=w?s("區域初查","District sweep"):e.inspecting>=0?we(e.inspecting):s("區域初查","District"),j=!!n&&e.before,N=e.error?s("請同步狀態","Refresh required"):f?j?s("疏通前","Before clearing"):n?n.remaining.length?s("仍有 ","")+n.remaining.length+s(" 處堵塞"," still blocked"):n.flagged.length?s("複查讀數異常","Check readings"):s("複查正常","Clear on recheck"):x?y?s("位置未確定","Inconclusive"):g?p:s("未見堵塞","No clog"):e.auto?w?S:S+s(" · AI 檢查中"," · Checking"):s("檢查已暫停","Check paused"):b.head,C=e.error?e.error==="stale"?s("狀態已更新","State changed"):s("檢查本機連線","Check local service"):f?n?j?Mt((n.points??[]).map(T=>we(T.site)),s,"clog"):n.remaining.length?Mt(n.remaining.map(we),s,"clog"):s("最高積水 ","Peak ")+ot(n.untreated.peak)+" → "+ot(n.actual.peak):x?Hs(s,M,u.confidence):w?M?s("雙井水位降幅 · 10 秒","Paired drop · 10 sec"):s("雨量 · 水位 · 流量","Rain · Level · Flow"):Hs(s,M)+(f.pending?" · "+qo(f.pending.purpose,s):""):v?s("輕微堵塞可能漏判","Weak signals can be missed"):b.sub,P=x&&!n&&!e.error?(z?s("AI 建議 · ","AI · "):s("已選 · ","Selected · "))+Wo(x.id,s)+(x.eligible===!1?s(" · 可能殘留"," · Partial risk"):""):void 0,L=f?e.surface:t.surface,I=()=>{l(),f?e.ground():t.above(!t.surface)},_=c.jsxs("button",{className:"islandKey switchGround","data-switch-ground":!0,title:s("切換地面與地下 (R)","Street or below (R)"),onClick:I,children:[c.jsx(mo,{}),L?s("地下","Below"):s("地面","Street")]}),R=e.auto?w?c.jsx("div",{className:"sectorCheck","data-sector-check":!0,role:"img","aria-label":s("讀取六組共用儀表","Reading six paired meters"),children:u?.pairs.map((T,A)=>c.jsx("span",{style:{animationDelay:A*.1+"s"}},T[0]))}):e.inspecting>=0?c.jsx(Bl,{f:e,t:s,motion:o}):null:w?null:c.jsxs(c.Fragment,{children:[!f&&c.jsxs("button",{className:"islandKey switchGround inspectInside","data-open-scan":!0,onClick:d,title:s("管內掃描 (C)","Inside pipe (C)"),children:[c.jsx(ft,{}),s("管內","Inside")]}),_]});return c.jsxs(zo,{t:s,home:r,details:h,start:a,count:M,busy:k,head:N,sub:C,proposal:P,tools:R,system:"drains",check:e.check,canStart:!!m.length,repair:e.repair,restart:i,verifyOnly:x?.kind==="wait"||!g,comparison:n?{before:e.before,toggle:e.flip}:void 0,onError:e.error?()=>void e.request(f?"sync":"ready"):void 0,warn:!!(e.error||!f&&v||n?.remaining.length||y||!n&&x?.eligible===!1),children:[!f&&c.jsx(Wl,{t:s,sim:t,disabled:k,closeNote:l}),f?.forecast&&c.jsx(Ol,{f:e,t:s,closeNote:l}),f?.forecast&&c.jsx(Vl,{f:e,t:s,ground:_})]})}function Hl({t:s,f:e,close:t}){const o=e.state,a=o.agent,i=o.validation,r=h=>{t(),h.id!==o.selected&&e.request("preview",h.id)};return c.jsxs("div",{className:"jobDetails","data-drain-report":!0,children:[c.jsxs("div",{className:"finding",children:[c.jsx("strong",{children:a.status==="located"?ns(a.points??[]):a.status==="clear"?s("未發現堵塞","No clog detected"):a.status==="uncertain"||a.status==="conflict"?s("位置未確定","Inconclusive"):s("定位中","Locating")}),c.jsxs("p",{children:[s("整組信心 ","Set confidence "),Ve(a.confidence)," · ",a.count," ",s("次檢查","visits")," · ",V(a.spent)," ",s("點","credits")," · ",a.elapsed," s"]}),a.count>0&&c.jsxs("p",{children:[s("區域初查 ","District "),V(a.fixedCost)," · ",s("單井測試 ","Inlet tests "),V(a.spent-a.fixedCost)]}),c.jsx("p",{"data-sealed":!0,children:s("啟動時 AI 收到 0 筆讀數。設定和答案只留在模擬器。","The AI started with zero readings. Only the simulator holds the setup and answer.")})]}),i&&c.jsxs("div",{className:"finding","data-verified":!0,children:[c.jsx("h3",{children:s("處理後複查","Post-service check")}),c.jsxs("p",{children:[s("已疏通","Cleared"),"　",ns(i.clearedSites??[])]}),c.jsxs("p",{children:[s("仍有堵塞","Still blocked"),"　",ns(i.remaining)]}),c.jsxs("p",{children:[s("真實設定","Original setup"),"　",i.points?.map(h=>we(h.site)+" "+V(h.loss,0)+"%").join(" · ")||"—"]}),c.jsxs("p",{children:[s("整組定位","Location match"),"　",i.matched===null?s("未確定","Inconclusive"):i.matched?s("一致","Exact"):s("有偏差","Mismatch")]}),c.jsxs("p",{children:[s("處理前後最高積水","Peak with and without service"),"　",ot(i.untreated.peak)," → ",ot(i.actual.peak)]}),c.jsxs("p",{children:[s("峰值預測誤差","Peak error"),"　",ot(i.error)]}),c.jsxs("p",{children:[s("複查水位回落異常","Slow drawdown on recheck"),"　",ns(i.flagged)]}),c.jsxs("p",{children:[s("雨量估計平均絕對誤差","Mean absolute rain error"),"　",V(i.gaugeMae,2)," mm/h"]})]}),o.forecast&&c.jsxs("div",{className:"drainMethods",children:[c.jsx("h3",{children:i?s("疏通紀錄","Service record"):s("選擇疏通方式","Select a method")}),o.forecast.options.length>1&&c.jsxs("p",{children:[s("AI 只建議估計有至少 ","The AI requires at least "),Ve(o.forecast.minimumCompletion,0),s(" 機會清除所有目標堵塞的方式，再比較積水、道路影響、時間及成本。"," estimated chance of clearing all targets, then weighs flooding, road impact, time and cost.")]}),o.forecast.options.length===1&&c.jsx("p",{children:s("未取得確切堵塞證據，保留現況再檢查。","The evidence is inconclusive or clear. Verify without dispatching crews.")}),o.forecast.options.map(h=>c.jsxs("button",{"data-option":h.id,"aria-pressed":o.selected===h.id,disabled:!!i||!!e.busy,onClick:()=>r(h),children:[c.jsxs("strong",{children:[Wo(h.id,s),o.forecast?.recommended===h.id&&c.jsx("b",{children:s("AI 建議","AI pick")})]}),c.jsx("p",{children:ql(h,s)}),h.completion!=null&&c.jsxs("small",{"data-reliable":h.eligible,children:[s("估計目標全部疏通 ","Estimated full clearance "),h.completion===1?"100%":h.completion<.001?"<0.1%":Ve(h.completion),h.eligible===!1?s(" · 可能殘留堵塞"," · May leave clogs"):""]}),c.jsxs("small",{children:[s("最高積水 ","Peak "),ot(h.peak)," · ",V(h.roads,1)," ",s("條路","roads")," · ",h.delay," s · ",h.cost," ",s("點","cr")]})]},h.id)),c.jsx("p",{className:"muted",children:s("疏通效果為模擬假設。只計已定位的井口。排水恢復後，路面仍可能有積水。","Simulated effects apply to the identified targets. Surface water can remain after clearance.")})]}),a.count>0&&c.jsxs(c.Fragment,{children:[c.jsx("h3",{children:s("AI 檢查紀錄","AI inspection log")}),c.jsx("p",{className:"muted",children:s("兩井先共用一個儀表。AI 再單獨測試井口和對照井，比較第 3、6、10 秒的水位下降量。","Each meter covers two inlets. The AI then tests individual inlets and cross-checks the water level drop at 3, 6 and 10 seconds.")}),c.jsx("ol",{className:"probeTrail",children:a.history.map((h,d)=>c.jsxs("li",{"data-visit":h.purpose,children:[c.jsx("b",{children:d+1}),c.jsxs("div",{children:[c.jsxs("strong",{children:[h.site>=0?we(h.site)+" · ":"",qo(h.purpose,s)]}),h.site<0?c.jsx("small",{children:s("雨量計、主幹讀數、6 組雙井儀表","Gauges, trunk readings, 6 paired meters")}):c.jsxs("small",{children:[h.reading.map(l=>V(l,1)).join(" / ")," mm"]})]}),h.site>=0&&c.jsxs("span",{children:[Ve((d>0?a.history[d-1].posterior:a.initial)[h.site])," → ",Ve(h.posterior[h.site])]})]},d))}),c.jsxs("details",{className:"logger",children:[c.jsx("summary",{children:s("區域初查 · 57 個感測讀數","District sweep · 57 readings")}),c.jsx("p",{children:s("12 個雨量計各讀 3 次。D04 水位、D09 和出水口的流量用於安排檢查次序。6 組儀表各量測 3 次雙井合計降幅，仍須分別檢查才能定位。","Twelve rain gauges report three times. D04 level, D09 flow and outlet flow help order visits. Six shared meters each report three paired water-level drops. Local tests separate the two sides.")}),c.jsxs("table",{children:[c.jsx("thead",{children:c.jsxs("tr",{children:[c.jsx("th",{children:s("雙井","Pair")}),a.seconds.map(h=>c.jsxs("th",{children:[h," s"]},h))]})}),c.jsx("tbody",{children:a.paired.map((h,d)=>c.jsxs("tr",{children:[c.jsx("td",{children:a.pairs[d].map(we).join(" + ")}),h.map((l,f)=>c.jsx("td",{children:V(l,1)},f))]},d))})]}),c.jsx("p",{children:s("兩井合計水位下降量，單位為毫米。","Combined drop in millimetres.")}),c.jsxs("p",{children:["D04　",V(a.passive[0],1)," cm · D09　",V(a.passive[1],1)," L/s · OUT　",V(a.passive[2],1)," L/s"]}),c.jsxs("table",{children:[c.jsx("thead",{children:c.jsxs("tr",{children:[c.jsx("th",{children:"mm/h"}),[60,120,180].map(h=>c.jsxs("th",{children:[h," s"]},h))]})}),c.jsx("tbody",{children:a.rainRates.map((h,d)=>c.jsxs("tr",{children:[c.jsx("td",{children:we(d)}),a.gauges.map((l,f)=>c.jsx("td",{children:V(l[d],1)},f))]},d))})]})]}),c.jsx("h3",{children:s("逐井估計","Inlet estimates")}),c.jsxs("table",{children:[c.jsx("thead",{children:c.jsxs("tr",{children:[c.jsx("th",{children:s("井口","Site")}),c.jsx("th",{children:"mm/h"}),c.jsx("th",{children:s("估計堵塞","Est. loss")}),c.jsx("th",{children:i?s("複查","Recheck"):s("堵塞機率","Risk")})]})}),c.jsx("tbody",{children:a.rainRates.map((h,d)=>{const l=a.history.some(f=>f.site===d);return c.jsxs("tr",{children:[c.jsxs("td",{children:[we(d),l?" *":""]}),c.jsx("td",{children:V(h)}),c.jsx("td",{children:V(a.losses[d])+"%"}),c.jsx("td",{children:i?V(i.afterLoss[d])+"%":Ve(a.posterior[d])})]},d)})})]}),c.jsx("p",{className:"muted",children:s("* 已單獨量測。其餘為模型估計。","* Individually tested. Other values are model estimates.")}),i&&c.jsxs("details",{className:"logger",children:[c.jsx("summary",{children:s("處理後的獨立複查","Independent recheck after service")}),c.jsxs("table",{children:[c.jsx("thead",{children:c.jsxs("tr",{children:[c.jsx("th",{children:"mm"}),a.seconds.map(h=>c.jsxs("th",{children:[h," s"]},h))]})}),c.jsx("tbody",{children:i.recheck.map((h,d)=>c.jsxs("tr",{children:[c.jsx("td",{children:we(d)}),h.map((l,f)=>c.jsx("td",{children:V(l,1)},f))]},d))})]})]})]}),c.jsx("p",{className:"muted",children:s("微小堵塞可能漏判。這是合成模擬，不可用作實際防洪預報。","Mild clogs may be missed. This synthetic simulation cannot provide a real flood forecast.")})]})}const Ls=s=>({episode:s.episode,revision:s.revision,count:s.records.length,phase:s.phase??(s.result?"verified":s.recommended?"checking":"located")}),Ts={sites:[],severity:1,load:1,levels:{},editing:null};function Gl({net:s,state:e,send:t,busy:o,error:a,clear:i}){const{cn:r,language:h,t:d}=co(),l=jr(),[f,u]=E.useState("city"),[n,m]=E.useState(null),[v,b]=E.useState(!matchMedia("(prefers-reduced-motion: reduce)").matches),[k,x]=E.useState(!0),[M,z]=E.useState(!!document.fullscreenElement),[y,g]=E.useState(!1),[p,w]=E.useState(!1),[S,j]=E.useState(!1),[N,C]=E.useState(-1),[P,L]=E.useState(e.service?null:Ts),[I,_]=E.useState(!1),[R,T]=E.useState(!1),A=E.useRef(null),[,D]=E.useState(0),q=f==="city",W=f==="supply",B=f==="drains",O=pr(f),F=Lr(B,!n,v,O.close),H=Fl(B&&!F.state),te=e.service&&!P,J=!!(te&&e.result),ge=W&&te&&!J?e.recommended?.probe??null:null,K=wo({motion:v,enabled:W&&!n,busy:o||I,current:te?Ls(e):null,read:async()=>Ls(await t({op:"inspect",forRevision:e.revision})),onResume:()=>{O.close(),j(!1)}}),ie=K.auto||F.auto,se=B?!F.state:!!P,Q=B?(F.state?F.layer:H.layer)??Ir:void 0,ke=q?"city":B||P||!e.records.length?"network":J?"compare":"inference",Y=B?F.check.shot:K.shot,oe=Y==="sweep"||Y==="readings"||Y==="expand",be=W&&te&&!e.recommended,he=Y==="city"||!oe&&(B?!!Q?.surface:!!be&&!S),pe=he?"surface":oe?"lens":B?"drain":W&&!be&&S?"lens":"scan",Ie=E.useMemo(()=>oe?Pl(e,B?F.state:null,Y):void 0,[e,B,F.state,oe,Y]),pt=E.useMemo(()=>!se&&he&&Y!=="city"?Al(e,s,B?Q:void 0,B?F.state?.agent.losses:void 0,R,N):void 0,[e,s,Q,se,he,B,F.state,R,N,Y]),Ke=Q?.analysis&&F.state?.forecast?(l.minutes+Math.floor(F.second/60))%1440:l.minutes,rt=E.useMemo(()=>({compact:!0,immersive:y,state:e,view:ke,layer:pe,storm:Q,following:ie,shot:Y,district:Ie,dispatch:pt,showers:l.showers,flow:k,labels:!0,selected:K.auto&&Y==="network"?ge:null,cn:r,motion:v,minutes:Ke,valve:!1,summary:J&&e.result?{...e.summary,location:e.summary.location.map((U,Re)=>((R?e.result?.truth.sites:e.result?.verification?.remaining)??[]).includes(Re)?1:0)}:e.summary,repaired:J&&!R,reveal:J,step:se?0:e.records.length}),[e,ke,pe,Q,ie,Y,Ie,pt,l.showers,k,K.auto,ge,r,v,Ke,J,R,se,y]);function Je(){K.stop(),F.stop()}function We(){m(null)}function Qe(U){Je(),O.close(),m(U)}function mt(U){Je(),O.close(),We(),j(!1),C(-1),g(!1),w(!1),U!==f?u(U):A.current?.go("home")}function Rt(){Je(),O.close(),j(!S)}const Be=()=>mt("city");function gt(){g(!1),w(!1),A.current?.go("home")}function Xt(){(document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()).catch(()=>Nr.info(d("請按 F11 切換全螢幕","Use F11 for full screen")))}E.useEffect(()=>{const U=()=>z(!!document.fullscreenElement);return document.addEventListener("fullscreenchange",U),()=>document.removeEventListener("fullscreenchange",U)},[]),E.useEffect(()=>{!e.service&&!P&&L(Ts),e.service&&W&&e.result&&T(!1)},[e.episode]);function _t(U){!P||U<0||U>=s.probes.length||o||I||(O.close(),L(br(P,U)))}async function It(){if(!P?.sites.length||I||o||document.hidden)return;const U=P;O.clearMarks(),j(!1),C(-1),A.current?.go("home"),await K.launch(async()=>{_(!0);try{const Re=await t({op:"supply",forRevision:e.revision,settings:{mode:"map",site:U.sites.map(ve=>s.nodes[ve].code).join("+"),load:U.load,levels:Object.fromEntries(U.sites.map(ve=>[s.nodes[ve].code,U.levels[ve]]))}});return L(null),T(!1),Ls(Re)}finally{_(!1)}})}function bs(){!te||e.recommended||e.result||o||K.locked||document.hidden||(O.close(),j(!1),T(!1),t({op:"repair",forRevision:e.revision}).then(()=>A.current?.go("home")).catch(()=>{}))}function ws(){O.clearMarks(),j(!1),T(!1),L(Ts),A.current?.go("home")}function ks(){F.reset(),C(-1),O.clearMarks(),H.reset(),A.current?.go("home")}async function $t(){if(F.state||F.busy||!H.event.points?.length||document.hidden)return;O.clearMarks(),C(-1),A.current?.go("home");const U=H.event;await F.start(U)&&H.reset()}function Dt(U){U<0||U>=12||(O.close(),F.state?F.select(U):H.select(U))}function ga(U){F.state||F.busy||U<0||U>=12||(O.close(),H.toggleSite(U))}function Ms(U=H.focus){!B||F.state||F.busy||U<0||U>=12||(Dt(U),Qe("inside"))}function js(){O.close(),B&&F.state?.forecast&&F.focus!==-1?F.select(-1):A.current?.go("home")}function Bo(){O.close(),F.state?F.ground():H.above(!H.surface)}const Oo={...O,editing:se,enabled:!q&&!n&&!I&&!o&&!F.busy,draft:W?P?.sites??null:null,levels:W?P?.levels:void 0,editingLeak:W?P?.editing:void 0,leak:_t,focus:Dt,blocked:U=>Ee(H.event,U)>0,clog:ga,scan:Ms,rainfall:U=>{F.state||F.busy||(H.configure(Bt(H.event,U,"toggle")),Dt(U))},rainAt:(U,Re)=>{if(!B||F.state||F.busy)return;const ve=fr(H.event,U,Re);H.configure(ve),Dt(ve.centre)},choose:U=>{if(!U.edge&&W&&pt?.sites.includes(U.id)){O.close(),C(U.id);return}if(!U.edge&&B&&F.state?.forecast&&U.id<12&&(!F.surface||F.focus!==U.id)){F.street(U.id);return}if(!U.edge&&W&&P){_t(U.id);return}if(!U.edge&&B&&U.id<12&&!F.state){ga(U.id);return}if(O.target?.id===U.id&&O.target.edge===U.edge){O.close();return}Je(),B&&U.id<12&&Dt(U.id),O.show(U)}},Yt=ie&&Y==="network"?K.auto?ge:F.inspecting:null,Lt=E.useRef(!1);E.useEffect(()=>{if(q){Lt.current=!1;return}v&&(Yt!=null&&Yt>=0?(Lt.current=!0,A.current?.go(String(Yt))):(Lt.current&&!O.target&&!he&&A.current?.go("home"),Lt.current=!1))},[Yt,Y,ie,e.records.length,F.state?.agent.count,q,v,he]),E.useEffect(()=>{const U=Re=>{if(Re.defaultPrevented||Re.metaKey||Re.altKey||Re.ctrlKey||Re.repeat||document.querySelector("dialog[open]"))return;const ve=Re.key.toLowerCase(),xa=Re.target;if(ve==="escape"){O.target?O.close():y?gt():ie||F.playing?Je():S?j(!1):js();return}xa.closest("input,select,textarea,[contenteditable]")||(ve==="1"&&Be(),ve==="2"&&mt("supply"),ve==="3"&&mt("drains"),ve==="0"&&js(),ve==="l"&&W&&Y==="network"&&Rt(),ve==="r"&&B&&Y==="network"&&Bo(),ve==="r"&&be&&Rt(),ve==="c"&&B&&Ms(),ve==="p"&&q&&(y?gt():g(!0)),ve==="h"&&y&&w(!p),ve===" "&&!xa.closest("button")&&(Re.preventDefault(),W&&(P?It():e.recommended&&K.toggle()),B&&(F.state?F.state.forecast||F.check.toggle():$t())))};return window.addEventListener("keydown",U),()=>window.removeEventListener("keydown",U)}),Vi(v);const va=q||pe==="lens"||he;return c.jsxs("main",{className:"app serviceUI page-survey "+(r?"cn":"en")+(y?" photoMode":"")+(p?" photoHidden":"")+(va&&(Ke<375||Ke>=1110||B&&he)?" twilight":""),"data-view":ke,"data-route":f,"data-compact":"on","data-design":W&&P?"on":"off","data-quick":W?"on":"off","data-guided":ie?"on":"off","data-auto":ie?"on":"off","data-section":n==="inside"?"on":"off","data-drain":B?"on":"off","data-flood":B&&F.state?"on":"off","data-surface-active":he?"on":"off","data-shot":ie||Y!=="network"?Y:he?"result":q?"home":"network","data-detail-site":pt?.focus,"data-scan":q||he?"off":"on","data-lens":pe==="lens"?"on":"off",children:[c.jsx(Il,{net:s,d:rt,t:d,map:Oo,pinpoint:C,control:A,frame:D,choose:()=>{}}),q&&!y&&c.jsx(Ui,{t:d,route:mt,explore:()=>g(!0)}),y&&c.jsxs("div",{className:"photoTools",children:[c.jsxs("button",{className:"glassBacking exploreReturn","aria-label":d("退出漫遊","Leave explore mode"),title:"Esc",onClick:gt,children:[c.jsx(ra,{}),d("返回","Back")]}),c.jsx("button",{className:"subBtn glassBacking",onClick:U=>{U.currentTarget.blur(),w(!p)},children:p?d("顯示","Show"):d("隱藏","Hide")})]}),c.jsxs("div",{className:"brand","aria-label":d("Black Box 海隅灣","Black Box Victoria Reach"),children:[c.jsx("img",{src:"/icon.svg",alt:"",width:"38"}),c.jsx("div",{children:c.jsx("strong",{children:"BLACK BOX"})})]}),c.jsx("div",{className:"topActions",children:c.jsxs(ut,{className:"utilityGroup",label:d("工具","Utilities"),children:[va&&c.jsxs(c.Fragment,{children:[c.jsx(Sr,{t:d,clock:l,projected:B&&F.state?.forecast?Ke:void 0,open:()=>Qe("time")}),c.jsx(ya,{})]}),c.jsx(jt,{title:d("English","繁體中文"),"aria-label":d("English","繁體中文"),onClick:()=>h(!r),children:c.jsx("span",{className:"language",children:d("EN","繁")})}),!y&&c.jsxs(c.Fragment,{children:[c.jsx(ya,{}),c.jsx(jt,{"data-menu":!0,"aria-haspopup":"dialog","aria-expanded":n==="more",title:d("檢視選項","View options"),"aria-label":d("檢視選項","View options"),onClick:()=>Qe("more"),children:c.jsx(Jn,{})})]})]})}),!q&&c.jsx("div",{className:"surveyPane",children:B?c.jsx(Ul,{t:d,f:F,home:Be,motion:v,sim:H,start:$t,reset:ks,closeNote:O.close,scan:()=>Ms(),details:()=>Qe("details")}):c.jsx(kr,{d:rt,net:s,t:d,check:K,draft:P,home:Be,repair:bs,pending:I||o,customize:U=>{O.close(),L(U)},start:It,lens:Rt,details:()=>Qe("details"),restart:ws,before:()=>T(!R)})}),n==="more"&&c.jsx(Hi,{t:d,close:We,motion:v,flow:k,full:M,network:!q,play:()=>b(!v),animate:()=>x(!k),reset:js,fullscreen:Xt,help:()=>m("help")}),n==="time"&&c.jsx(Gs,{t:d,small:!0,title:d("城市時間","City time"),close:We,children:c.jsx(zr,{t:d,clock:l,weather:q||W})}),n==="details"&&c.jsx(Gs,{t:d,title:B&&F.state?.forecast?d("排水方案與複查","Drainage options and checks"):d("檢查詳情","Inspection details"),close:We,children:B&&F.state?c.jsx(Hl,{t:d,f:F,close:We}):c.jsx(Mr,{d:rt,t:d,net:s})}),n==="inside"&&B&&!F.state&&c.jsx(El,{t:d,sim:H,motion:v,language:()=>h(!r),close:()=>{H.seek(180),We()}}),n==="help"&&c.jsx(Kl,{t:d,close:We}),a&&c.jsxs("div",{className:"err",role:"alert",children:[vs(a,r),c.jsx("button",{"aria-label":d("關閉","Close"),onClick:i,children:c.jsx(Gt,{})})]})]})}function Kl({t:s,close:e}){return c.jsx(Gs,{t:s,close:e,title:s("操作提示","Controls"),children:c.jsxs("div",{className:"jobDetails",children:[c.jsx("h3",{children:s("1　城市","1　City")}),c.jsx("p",{children:s("點時鐘改時間。拖曳旋轉，雙指或滾輪縮放。P 漫遊，H 收起介面，0 回到全景。","Tap the clock to set the time. Drag to orbit, pinch or scroll to zoom. P explores, H hides controls, 0 resets the view.")}),c.jsx("h3",{children:s("2　供水","2　Supply")}),c.jsx("p",{children:s("點測點選擇漏水位置，再點移除。點管段可選端點或標記。左邊選單切換漏點，分別設定輕微、中等或嚴重。選「全部」可一併調整。右邊設定全區用水量。L 切換透視。","Tap leak sites to toggle them. Tap a pipe to pick one end or flag it. Choose a leak on the left to set its size, or select All to change them together. Demand applies to the whole network. L switches the X-ray lens.")}),c.jsx("h3",{children:s("3　雨水渠","3　Drains")}),c.jsx("p",{children:s("點井口設堵，再點取消。左邊調整堵塞率，用選單切換單井或全部。點地圖空地放雨心，右邊調雨勢。同一區重點可移動雨心。R 切換地面，C 查看管內。","Tap a well to toggle a clog. On the left, set the level for one well or all. Tap open ground to place rain and adjust the right slider. Tap within the same area to move its centre. R switches layers, C looks inside.")}),c.jsx("h3",{children:s("開始 AI 檢查","Start AI check")}),c.jsx("p",{children:s("AI 看不到設定、標記或答案，只能根據帶誤差的讀數推斷。空白鍵可開始、暫停或繼續。先在城市中用透鏡讀取分區儀表，再透視逐點量測。完成後點紅色標記看放大框，箭頭可切換位置。查看排隊車輛和煞車燈，判斷路口擁堵。雨水渠可拖動時間軸，點水深進入街景。點摘要查看讀數或選疏通方式。執行後自動複查。","The AI sees noisy readings only. Setup, flags and answers stay hidden from it. Space starts, pauses or resumes. A city lens shows paired meters before local X-ray visits. Tap a red pin for a close-up. Use the arrows to switch sites. Look for queues and brake lights at blocked junctions. Scrub to preview flooding or tap a depth for street view. Tap the summary for readings or methods. Confirm the work to run the follow-up check.")}),c.jsx("p",{className:"muted",children:s("虛構街區，僅供模擬。輕微堵塞可能漏判。","Fictional district. Simulation only. Mild blockages may be missed.")})]})})}function Xl({config:s,assign:e,t,cn:o,net:a,random:i=!0,mapped:r=!1}){function h(l){return l==="OK"?t("無洩漏","No leak"):l.split("+").map(f=>{const u=a.nodes.find(n=>n.code===f);return f+(u?" "+fs(u,o):"")}).join(" + ")}const d=s.site&&s.site!=="OK"&&!s.site.includes("+");return c.jsxs(c.Fragment,{children:[c.jsxs("label",{className:"field",children:[t("隱藏故障","Hidden fault"),c.jsxs("select",{value:s.site??"",onChange:l=>e({site:l.target.value||null}),children:[i&&c.jsx("option",{value:"",children:t("隨機密封，操作員也看不到答案","Blind draw, hidden from operator")}),a.sites.map(l=>c.jsx("option",{value:l,children:h(l)},l))]})]}),s.site&&!r&&c.jsxs("div",{className:"pairFields",children:[d&&c.jsxs("label",{className:"field",children:[t("洩漏強度","Leak strength"),c.jsx("select",{value:s.severity??1,onChange:l=>e({severity:+l.target.value}),children:[t("輕微","Small"),t("中等","Medium"),t("嚴重","Large")].map((l,f)=>c.jsx("option",{value:f,children:l},f))})]}),c.jsxs("label",{className:"field",children:[t("用水負荷","Demand"),c.jsx("select",{value:s.load??1,onChange:l=>e({load:+l.target.value}),children:a.loads.map(l=>c.jsxs("option",{value:l,children:[Math.round(l*100),"%"]},l))})]})]})]})}function $l({state:s,net:e,busy:t,live:o,send:a,error:i,clear:r}){const{cn:h,language:d,t:l}=co(),[f,u]=E.useState({...ur,site:"QB",load:1,severity:1}),[n,m]=E.useState(),[v,b]=E.useState("choose"),[k,x]=E.useState(-1),[M,z]=E.useState([]);E.useEffect(()=>{p&&s.episode!==p&&(b("choose"),x(-1),w(""),z([]))},[s.episode]);const[y,g]=E.useState(""),[p,w]=E.useState("");E.useEffect(()=>{vt("field").then(m).catch(_=>g(_.message))},[]);const S=n?.candidates.findIndex(_=>_.key===f.site&&_.load===f.load&&(_.level===f.severity||_.key==="OK"||_.key.includes("+")))??-1,j=v==="choose",N=s.episode===p&&v==="sealed",C=s.pending?.probe,P=!!s.pending||s.waiting,L=()=>{r(),b("choose"),x(-1),w(""),g("")};async function I(){if(!(S<0)){if(j||p!==s.episode){const _=await a({op:"fieldNew"});w(_.episode),z([])}!j&&s.episode===p&&(s.pending||s.waiting)||(x(S),b("sealed"))}}return c.jsx("main",{className:"judge",children:c.jsxs(Qs,{className:"judgeCard",tintAmount:.92,children:[c.jsxs("div",{className:"judgeBar",children:[c.jsx("img",{width:"38",src:"/icon.svg",alt:""}),c.jsx("strong",{children:"BLACK BOX"}),c.jsx(Es,{size:"md","aria-label":l("English","繁體中文"),onClick:()=>d(!h),children:h?"EN":"繁"})]}),c.jsx("h2",{children:l("評審控制台","Judge device")}),c.jsx("p",{children:o?l("本地連線正常","Connected"):l("正在連線…","Connecting…")}),y||i?c.jsx("p",{className:"alertBox",children:vs(y||i,h)}):null,n&&(N?s.result?c.jsxs(c.Fragment,{children:[c.jsxs("p",{className:"outcome good",children:[c.jsx(Wn,{}),l("已揭曉","Revealed")," · ",s.result.truth.key]}),c.jsx("button",{className:"uiBtn",onClick:L,children:l("新實驗","New experiment")})]}):c.jsxs(c.Fragment,{children:[c.jsxs("p",{className:"outcome",children:[c.jsx(Pi,{}),l("本機持有故障設定","Case sealed on this device")]}),c.jsxs("div",{className:"evidence",children:[c.jsx("span",{children:l("已回傳讀數","Visits answered")}),c.jsx("b",{children:s.records.length})]}),C!==void 0?c.jsxs("p",{children:[l("測點","Station")," ",e.nodes[C].code," · ",fs(e.nodes[C],h),c.jsx("br",{}),l("預測壓力","Predicted pressure")," ",V(s.pending.mean[0])," kPa"]}):null,s.waiting&&C!==void 0?c.jsx("button",{className:"uiBtn",disabled:t,onClick:()=>a({op:"reading",reading:n.grid[k][C]}).then(_=>z(R=>[...R.slice(0,_.records.length-1),k])).catch(()=>{}),children:l("只回傳三個讀數","Send the three readings")}):c.jsx("p",{children:l("等候主畫面請求測量。","Waiting for a measurement request.")}),!P&&s.records.length>0&&c.jsxs(c.Fragment,{children:[s.used<s.config.budget&&c.jsx(Es,{disabled:t,onClick:()=>{const _=n.candidates[k];u({...f,site:_.key,severity:_.level,load:_.load}),b("move")},children:l("秘密變更位置","Change the fault privately")}),M.length===s.records.length&&M.at(-1)===k?c.jsx(Xo,{className:"wide fieldReveal",pendingLabel:l("核對中","Checking"),successLabel:l("已揭曉","Revealed"),errorLabel:l("重試","Retry"),onConfirm:async()=>{await a({op:"fieldReveal",index:k,history:M})},children:l("滑動揭曉真值","Slide to reveal")},p):c.jsx("p",{children:l("請先完成新位置的測量，再揭曉。","Complete a reading at the new site before revealing.")})]})]}):c.jsxs("div",{children:[c.jsx("p",{children:v==="move"?l("秘密更改位置，只影響接下來的量測。","Change the case privately for future readings."):l("密封會重置主畫面。選擇只存於此分頁，揭曉前請勿重新整理。","Sealing resets the main view. The choice stays here. Keep this tab open until reveal.")}),c.jsx(Xl,{config:f,assign:_=>u({...f,..._}),t:l,cn:h,net:e,random:!1}),c.jsx("button",{className:"uiBtn",disabled:!o||t||S<0||v==="move"&&(P||S===k),onClick:()=>void I().catch(()=>{}),children:v==="move"?l("套用變更","Apply change"):l("密封並啟動","Seal and start")}),v==="move"&&c.jsx("button",{className:"subBtn",onClick:()=>b("sealed"),children:l("取消","Cancel")})]}))]})})}class Yl extends E.Component{state={issue:""};static getDerivedStateFromError(e){return{issue:e.message}}render(){return this.state.issue?c.jsxs("main",{className:"splash",children:[c.jsx("h2",{children:"BLACK BOX"}),c.jsx("p",{children:vs(this.state.issue,wt())}),c.jsx("button",{className:"uiBtn",onClick:()=>location.reload(),children:wt()?"重新載入":"Reload"})]}):this.props.children}}function Zl(){const s=gn();if(!s.state||!s.net)return c.jsxs("main",{className:"splash",children:[c.jsx("img",{width:56,src:"/icon.svg"}),c.jsx("h2",{children:"BLACK BOX"}),c.jsx("p",{children:s.error?vs(s.error,wt()):wt()?"正在載入海隅灣…":"Loading Victoria Reach…"}),s.error&&c.jsx("button",{className:"uiBtn",onClick:()=>location.reload(),children:wt()?"重新連接":"Retry"})]});const e={...s,state:s.state,net:s.net};return c.jsxs($o,{surface:Cr,children:[lo?c.jsx($l,{...e}):c.jsx(Gl,{...e}),c.jsx(Pr,{})]})}Vo.createRoot(document.getElementById("root")).render(c.jsx(Yl,{children:c.jsx(Zl,{})}));
