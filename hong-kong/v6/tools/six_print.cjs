/* Re-render the two print editions from local, verified evaluation files.
 * Usage after VERIFY.bat: node tools/six_print.cjs
 * Optional development task. No inference worker imports these files.
 */
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const {chromium} = require('playwright-core')
const root = path.resolve(__dirname,'..')
const work = path.join(root,'.work')
const read = f=>fs.readFileSync(path.join(root,f))
const study = name=>'reports/autonomy/'+name+'.json'
const report = name=>JSON.parse(read(study(name)))
const uri = (mime,name)=>'data:'+mime+';base64,'+read(name).toString('base64')
const hash = name=>createHash('sha256').update(read(study(name))).digest('hex')
const proof = process.argv.length===3 && process.argv[2]==='--proof'
assert(process.argv.length===2||proof)
const data=proof?JSON.parse(read('.work/type-proof.json')):report('metrics')
const impact=report('impact').summary
const trains=['supply','drain'].map(m=>report(m+'-training'))
const captures=report('screens').trials
const sum=(seq,metric)=>seq.reduce((t,row)=>t+metric(row),0)
const modes=['supply','drain'],scales=['100','150','200']
if(!proof){
  assert(!data.development && !data.proof)
  assert.equal(data.protocol,hash('protocol'))
  assert.equal(data.observations,38704)
  assert.equal(data.runs,110432)
  assert.equal(data.format,6)
  for(const m of modes){
    assert(Object.values(data.goals[m]).every(t=>t.passed))
    for(const z of scales){
      assert.equal(data.trials.stress.networks[m]['noise-'+z].arms.v6.n,4096)
    }
  }
}else assert.equal(data.proof,true)
assert.equal(impact.protocol,hash('impact-protocol'))
assert.equal(impact.inspections,96)
assert.equal(impact.rechecks,81)

const mark=uri('image/svg+xml','web/mark.svg')
const font=uri('font/woff2','web/vendor/manrope.woff2')
const num=(x,k=0)=>x==null?'—':x.toLocaleString('en-US',{minimumFractionDigits:k,maximumFractionDigits:k})
const pct=x=>x==null?'—':num(100*x,2)+'%'
const pp=x=>(x>0?'+':'')+num(100*x,2)
const score=x=>num(x.exact)+' / '+num(x.n)
const fraction=(x,y)=>num(x)+' / '+num(y)
const highlight=x=>'<strong>'+x+'</strong>'
const range=x=>x.map(v=>num(100*v,2)).join(' ~ ')+'%'
const pair=(a,key,n=2)=>num(a.v5[key],n)+' → '+num(a.v6[key],n)
const table=(header,rows)=>{
  assert(rows.every(row=>row.length===header.length))
  return '<table><thead><tr>'+header.map(x=>'<th scope="col">'+x+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(row=>'<tr>'+row.map((x,i)=>i===0?'<th scope="row">'+x+'</th>':'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
}
const roll=(suite,mode,filter)=>data.trials[suite].networks[mode][filter]
const arms=(suite,mode,filter)=>roll(suite,mode,filter).arms
const full=proof?'regression':'stress'
const fullData=(mode,z)=>arms(full,mode,'noise-'+z)
const partial=mode=>arms('network',mode,'partial')
const article=(f,t)=>'<div class="brief"><h3>'+f+'</h3><p>'+t+'</p></div>'
const para=(s,k='sub')=>'<p class="'+k+'">'+s+'</p>'
const title=(msg,lead)=>'<h1>'+msg+'</h1>'+para(lead,'lead')
const h2=(s)=>'<h2>'+s+'</h2>'
function bars(label,a,b,max,fmt){
  const entry=(k,v)=>'<div class="barrow '+(k==='v6'?'new':'')+'"><span>'+k+'</span>'+
   '<div><em style="width:'+(max?100*v/max:0)+'%"></em></div><b>'+fmt(v)+'</b></div>'
  return '<div><h3>'+label+'</h3>'+entry('v5',a)+entry('v6',b)+'</div>'
}

const style=`
@font-face{font-family:Manrope;src:url(@FONT@);font-weight:200 850}
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
@page{size:210mm 297mm;margin:0}
:root{--blue:#005bcb;--ink:#092845;--mute:#425e76;--rule:#c8dae6;--teal:#007865;--bg:#eef6fc;--warn:#8c420b}
body,h1,h2,h3,p,figure{margin:0}
body{font:15px/1.62 Manrope,"Microsoft JhengHei",sans-serif;color:var(--ink);font-variant-numeric:tabular-nums;line-break:strict;text-wrap:pretty}
article{width:210mm;height:296.5mm;position:relative;break-after:page;padding:12mm 15mm 0}
article:last-child{break-after:auto}
header,footer,.label,.brief,.bars,.barrow,.prog,figcaption,.bar-pair{display:flex;align-items:center}
header{gap:10px;padding-bottom:15px;border-bottom:1px solid var(--rule);color:var(--mute);font-size:13px}
header img{width:31px;height:31px}
header b{color:var(--ink);font-size:21px;font-weight:820;letter-spacing:-.5px}
header sub{color:var(--blue);font-size:14px;vertical-align:4px}
header time{margin-left:auto;font-weight:670}
footer{position:absolute;left:15mm;right:15mm;bottom:10mm;padding-top:10px;border-top:1px solid var(--rule);gap:10px;font-size:11px;color:var(--mute)}
footer b{margin-left:auto;font-size:12px;color:var(--blue);white-space:nowrap}
h1{font-weight:800;font-size:33px;line-height:1.28;letter-spacing:-.65px;margin:20px 0 9px}
h2{font-weight:750;font-size:20px;line-height:1.4;margin:21px 0 6px;letter-spacing:-.22px}
h3{font-size:15px}
.lead{font-size:16px;line-height:1.7;color:#264765}
.lead b{color:var(--blue)}
.overview{color:var(--blue);font-size:14px;margin-top:12px;margin-bottom:4px}
.sub,small,figcaption{font-size:13px;line-height:1.6;color:var(--mute)}
table{width:100%;border-collapse:collapse;margin:9px 0;font-size:14px;line-height:1.55}
td,th{text-align:right;border-bottom:1px solid var(--rule);padding:7px 9px;white-space:nowrap}
th{font-weight:700;font-size:13px;background:var(--bg);border-top:1px solid var(--rule)}
td:first-child,th:first-child{text-align:left;padding-left:10px}
td strong{color:var(--blue)}
td b{font-weight:805}
i{font-style:normal;color:var(--mute);font-size:12px}
.special{background:#f7fbff}
figure{margin-top:9px}
.bars{gap:38px;margin:11px 0 5px}
.bars>div{flex:1}
.barrow{gap:9px;font-weight:660;font-size:13px;margin:5px 0}
.barrow>b{display:inline-block;text-align:right;width:29px}
.barrow div{flex:1;height:11px;border-left:1px solid #a7bed1;background:#eef4f9}
.barrow span{width:19px}
.barrow em{display:block;height:100%;background:#849eb4}
.barrow.new em{background:var(--blue)}
.barrow.new{color:var(--blue)}
figcaption{justify-content:space-between;gap:15px}
.rule{border-top:1px solid var(--rule);margin-top:18px}
.prog{height:11px;margin:14px 0 8px;background:#e3edf4}
.prog b,.prog i{height:100%;display:block}.prog b{background:var(--teal)}.prog i{background:#90d0c2}
.highlight{padding:11px 15px;margin-top:14px;background:#eef8f7;border-left:4px solid var(--teal);font-size:14px}
.highlight b{color:var(--teal)}
.alert{color:var(--warn)}
.caption{margin-top:8px;color:var(--mute);font-size:13px}
.brief{align-items:start;gap:20px;border-bottom:1px solid var(--rule);padding:13px 0}
.brief h3{flex:0 0 116px;color:var(--blue)}
.brief p{margin:0;flex:1;font-size:14px}
.scene{display:block;width:100%;height:auto;border:1px solid var(--rule);border-radius:10px}
.unit{white-space:nowrap}

  .barrow b{width:43px}.barrow{line-height:1.25;margin:7px 0}
  .sup{color:var(--blue);font-size:14px;text-transform:uppercase;letter-spacing:.07em;font-weight:780;margin-top:16px}
  table{margin:10px 0 9px}
  tbody th{font-size:14px;font-weight:660;background:none;border-top:0}
  tbody td.v{color:var(--blue);font-weight:740}
  thead th:first-child,tbody th{text-align:left}
  td,th{padding:5px 8px}
  .lead{line-height:1.6;margin:10px 0 15px}
  h1{font-size:32px;margin:17px 0 9px}
  h2{font-size:20px;margin:19px 0 7px}
  .brief h3{flex-basis:126px;line-height:1.45}
  .brief{padding-block:11px}
  .highlight{font-size:14px;line-height:1.6}
  .warn{background:#fff6ec;border-left:4px solid #d06922;padding:12px 16px;margin-top:14px;font-size:14px;color:#613408}
  .small .brief{padding-block:8px}
  .small table{font-size:13.6px;margin-top:8px;margin-bottom:7px}
  .action-table td,.action-table tbody th,.action-table thead th{padding-block:3px!important}
  .action-table h2{font-size:18px;margin-top:12px!important;margin-bottom:5px}
  .action-table .warn{padding:9px 14px;margin-top:10px;line-height:1.43}
  .action-table .lead{font-size:15.5px;line-height:1.48;margin:7px 0}
  .action-table .sub{line-height:1.46}
  :lang(en) .small table{margin-top:7px;margin-bottom:6px}
  :lang(en) .small td,:lang(en) .small tbody th,:lang(en) .small thead th{padding-block:3.4px}
  :lang(en) .small .lead{font-size:15.5px;line-height:1.45}
  :lang(en) .small .sub{line-height:1.43}
  :lang(en) .notes .brief{padding-block:10px}
  :lang(en) .notes .brief p{line-height:1.42}
  .small th,.small td{padding-block:4.5px}
  .small .sub{line-height:1.55}
  .small h2{margin-top:15px}
  .grand{padding-top:22px;display:flex;align-items:baseline;gap:16px;line-height:1.25}
  .grand b{font-size:45px;letter-spacing:-.04em;color:var(--blue)}
  .grand span{font-size:20px;color:var(--ink);font-weight:760}
  .scene{margin-top:18px}
  .notes .brief{padding:12px 0}
  .notes .highlight{margin-top:16px}
  body:lang(en){font-size:14.5px;line-height:1.5}
  :lang(en) h1{font-size:31px;letter-spacing:-.95px}
  :lang(en) .lead{font-size:16px;line-height:1.5}
  :lang(en) th, :lang(en) td{padding-inline:7px}
  :lang(en) .sub{line-height:1.52}
  :lang(en) h2{font-size:19px;margin-bottom:6px}
  :lang(en) .small h2{margin-top:15px}
  :lang(en) .highlight,:lang(en) .warn{font-size:14px;line-height:1.5}
  :lang(en) .brief p{line-height:1.5}
  table td, h1, h2, h3, .unit{word-break:keep-all}
  h1:lang(zh-HK),h2:lang(zh-HK),h3:lang(zh-HK){word-break:normal}
  .watermark{position:fixed;inset:45% 0;transform:rotate(-35deg);font-size:55px;letter-spacing:.04em;font-weight:850;text-align:center;color:#bc3a3155;z-index:99;pointer-events:none}
`.replace('@FONT@',font)

const packages=report('exports').concat(report('exports-standard'))
const challengeCount=report('challenge').cases.length
const changed=sum(packages,r=>r.negativeTests.length)
assert(packages.every(x=>x.replayed))
assert.equal(changed,260)
assert.equal(challengeCount,32)
const frozen=report('protocol').utc.slice(0,10)
const notice=proof?'<div class="watermark">LAYOUT PROOF ONLY</div>':''
function compose(en){
  const L=(zh,english)=>en?english:zh
  const system=m=>m==='supply'?L('供水','Supply'):L('雨水渠','Drains')
  const lang=L('zh-HK','en')
  const local=L('香港版','Hong Kong')
  const topic=L('香港版 v6 診斷評估','Hong Kong v6 diagnosis evaluation')
  const header=(n,label)=>'<article><header><img alt="" src="'+mark+'"><b>TIDE <sub>v6</sub></b>　'+local+'　/　'+label+'<time>'+L('規格固定','Protocol fixed')+'　'+frozen+'</time></header><main>'
  const end=(n,src)=>'</main><footer>'+L('香港合成測試','HK simulation')+'　·　reports/autonomy/　'+src+'<b>0'+n+'　/　04</b></footer></article>'
  const shells=[]
  const group=(m,z)=>system(m)+' · '+num(Number(z)/100,z==='150'?1:0)+'×'
  const doc=body=>'<!doctype html><html lang="'+lang+'"><head><meta charset="utf-8"><title>TIDE · '+topic+'</title><style>'+style+
    '</style></head><body>'+notice+body+'</body></html>'
  const high=m=>fullData(m,'200')
  const n=high('drain').v6.n
  const ci=L('v6 · 95% 區間','95% CI for v6')
  const label=L('管網','Network')
  const avg=L('平均到場 · v5 → v6','Visits · v5 → v6')
  const net=L('管網及雜訊','Network, noise')
  const groupings=modes.flatMap(m=>scales.map(z=>[m,z]))
  const pairRows=groupings.map(([m,z])=>{
    const a=fullData(m,z)
    return [group(m,z),pct(a.v5.strictRate),highlight(pct(a.v6.strictRate)),score(a.v6),range(a.v6.strict95),pair(a,'visits')]
  })
  const scale=Math.max(50,Math.ceil(Math.max(...modes.flatMap(m=>['v5','v6'].map(k=>n-high(m)[k].exact)))/50)*50)
  const chart='<div class="bars">'+modes.map(m=>{
    const a=high(m)
    return bars(system(m),n-a.v5.exact,n-a.v6.exact,scale,num)
  }).join('')+'</div>'
  const uncertain=sum(groupings, ([m,z])=>fullData(m,z).v6.inconclusiveMatch)
  const falseSites=sum(groupings, ([m,z])=>fullData(m,z).v6.false)
  const blankAlerts=sum(groupings, ([m,z])=>fullData(m,z).v6.negative.alerts)
  const fullLead=L('兩倍雜訊、全站回應時，供水有 <b>'+score(high('supply').v6)+'</b> 題完整成功，雨水渠有 <b>'+score(high('drain').v6)+'</b> 題完整成功。失聯時，兩網都多找回一些故障，但整片失聯仍會留下大範圍盲區。',
    'At twice the standard noise with all stations responding, supply passed <b>'+score(high('supply').v6)+'</b> cases and drains passed <b>'+score(high('drain').v6)+'</b>. Both networks recovered more faults under outages. Contiguous gaps still hid many faults.')
  shells.push(header(1,L('獨立測試','Independent tests'))+
    title(L('全站回應下，強干擾時表現如何？','How well does v6 handle high noise?'),fullLead)+
    h2(L('整題定位成功率和平均到場次數','Strict success and mean visits per case'))+
    para(L('每網 '+num(n)+' 道全新合成題，每題有 0 至 12 處異常。在三檔雜訊下重測，兩版共用同一組試題。','Each network has '+num(n)+' fresh synthetic incidents with 0 to 12 faults. Both versions use the same incidents at each noise level.'))+
    table([net,'v5','v6',L('v6 成功題數','v6 passes'),ci,avg],pairRows)+
    para(L('全中、無多報且揭曉前證據充分才算成功。空白題須判斷無異常。區間採 Wilson 方法，平均到場包含重測。v6 位置全中但證據不足共 '+num(uncertain)+' 次，多報 '+num(falseSites)+' 處，空白題出現誤報 '+num(blankAlerts)+' 次。',
      'A pass requires the exact set and a conclusive verdict before reveal. Empty cases require an all-clear. Intervals use Wilson 95%. Visits include repeats. v6 had '+num(uncertain)+' inconclusive set matches, '+num(falseSites)+' extra sites and '+num(blankAlerts)+' blank cases with a false alert.'))+
    h2(L('兩倍雜訊下未通過的題數','Cases that failed at 2× noise'))+
    chart+para(L('兩圖共用 0 至 '+num(scale)+' 題刻度，分母各為 '+num(n)+' 題。證據不足和判錯均保留。','Both charts run from 0 to '+num(scale)+' failures out of '+num(n)+' cases. Failures include inconclusive and wrong verdicts.'))+
    h2(L('更換三次取樣的時間有多大幫助？','Does sample timing matter?'))+
    table([L('兩倍雜訊','2× noise'),'v5',L('v6 固定時機','v6 fixed'),L('v6 自選時機','v6 adaptive'),L('平均到場差','Visit change')],modes.map(m=>{
      const a=high(m)
      return [system(m),pct(a.v5.strictRate),pct(a.v6fixed?.strictRate),highlight(pct(a.v6.strictRate)),num(a.v6.visits-a.v5.visits,2)]
    }))+
    para(L('固定時機的 v6 保持第 3、6、10 秒取樣。自選時機可改用第 8、9、10 秒，每次仍取 3 個水位讀數，雜訊、費用和上限不變。到場差為自選時機的 v6 減 v5。',
      'Fixed v6 samples at 3, 6 and 10 seconds. Adaptive v6 can choose 8, 9 and 10 seconds. Both use three level readings at the same noise, price and caps. Visit change compares adaptive v6 with v5.'))+
    end(1,'stress.jsonl.gz · metrics.json · protocol.json'))

  // Keep gap recovery and strict success separate. Only count an offline
  // site when the diagnosis proved it through a direct visit.
  const finding=m=>{
    const a=partial(m)
    return num(a.v6.recovered-a.v5.recovered)
  }
  const gapsLead=L('每網 1,728 題、7,992 處故障。v6 額外找回供水漏水 '+finding('supply')+' 處、雨水渠堵塞 '+finding('drain')+' 處。缺測時不判全網完整成功，兩網在這組測試都沒有多報。','Across 1,728 cases and 7,992 faults per network, v6 recovered '+finding('supply')+' more supply leaks and '+finding('drain')+' more drain blockages. No partial case earned a strict pass. Neither network reported an extra site.')
  const gaps=modes.map(m=>{
    const a=partial(m)
    const delta=roll('network',m,'partial').bootstrap.v5.hiddenRecall
    assert.equal(a.v6.false,0)
    assert.equal(a.v6.exact,0)
    return [system(m),num(a.v6.missing),pct(a.v5.hiddenRecall),highlight(pct(a.v6.hiddenRecall)),pp(delta.effect),delta.paired95.map(pp).join(' ~ ')]
  })
  const actCost=modes.map(m=>{
    const a=partial(m)
    return [system(m),pair(a,'mobile'),pair(a,'visits'),pair(a,'cost')]
  })
  const byLayout=modes.map(m=>{
    const s=k=>arms('network',m,'pct-37-'+k).v6
    const asPct=t=>fraction(t.hits,t.truth)+' · '+pct(t.recall)
    return [system(m),asPct(s('scattered')),asPct(s('cluster'))]
  })
  const zero=modes.map(m=>{
    const rates=partial(m).v6.byPoint['1-4']
    const a=p=>arms('layout',m,p).v6
    return [system(m),proof?'—':pct(a('scattered').hiddenRecall),proof?'—':pct(a('cluster').hiddenRecall),fraction(rates.recovered,rates.missing)]
  })
  shells.push(header(2,L('部分失聯','Outages'))+'<div class="small">'+
    title(L('哪裏仍有機會找回故障？','Which faults can still be found?'),gapsLead)+
    h2(L('只計初查時沒有回應的故障管段','Recovery among faults with no initial response'))+
    table([label,L('失聯故障數','Offline faults'),'v5','v6',L('差值','Δ pp'),L('配對 95% 區間','Paired 95% CI')],gaps)+
    para(L('合併 1、5、10、20、37、50、75、90、99% 回應率。差值及區間以百分點表示。按回應率和故障數分層，每次重抽整題，共 4,096 次。',
      'Response levels span 1, 5, 10, 20, 37, 50, 75, 90 and 99%. Differences and intervals are percentage points. Paired intervals use 4,096 resamples of whole cases within response and fault-count strata.'))+
    h2(L('供水多到場，雨水渠少到場','Visits rose for supply and fell for drains'))+
    table([label,L('平均補查','Extra visits'),L('平均到場','All visits'),L('平均模擬成本','Mean simulated cost')],actCost)+
    para(L('v5 → v6。到場包括補查及重測。成本另含所有遠端通道，每次到場 4.6 單位，每個遠端通道 3.6 單位。','v5 → v6. Visits include extra dispatches and repeats. Simulated costs include 4.6 units per visit and 3.6 per metered remote channel.'))+
    h2(L('37% 回應時，按全部故障計算逐點召回','At 37% response, recall across all faults'))+
    table([label,L('分散失聯','Scattered outages'),L('成片失聯','Clustered outages')],byLayout)+
    para(L('每格 96 題，分母包含有回應和沒有回應的故障。兩組使用不同事故，不能把全部差距歸因於測站分布。','Each cell covers 96 cases. Both online and offline faults count. The two layouts use different incidents, so the difference cannot be attributed to layout alone.'))+
    h2(L('同題改變失聯區，再看微弱故障','Paired layouts and weak signals'))+
    table([label,L('50% 分散','50% scattered'),L('50% 成片','50% clustered'),L('1–4% 微弱故障','Weak faults at 1–4%')],zero)+
    para(L('中間兩欄取每網 128 道相同舊題，更換失聯位置，分母只計失聯故障。末欄另取上方九檔新題的失聯故障，列出程度為 1 至 4% 時的找回數和總數。',
      'The middle columns measure recovery in gaps for the same 128 historical incidents per network at each layout. The last column separately counts weak offline faults recovered across the nine fresh response levels.'))+
    para(L('0% 回應時，兩套管網均沒有診斷點位、到場或水流預測。沒有測站回應的區域需留待另行查證。','At 0% response, neither network reports sites, dispatches a crew or issues a flow forecast. Silent areas remain unverified.'),'highlight')+'</div>'+
    end(2,'network.jsonl.gz · layout.jsonl.gz · metrics.json'))

  const strata=modes.flatMap(m=>['100','37'].map(k=>({name:system(m)+' · '+k+'%',t:impact.outcomes[m][k],a:impact.outcomes[m][k].interventions})))
  const wins=sum(strata,s=>s.a.better)
  const losses=sum(strata,s=>s.t.higherCostThanWaiting)
  const executed=sum(strata,s=>s.a.n)
  const least=sum(strata,s=>s.t.best)
  const impactRows=strata.map(({name,t,a})=>[name,t.n-a.n,a.n,a.better,t.higherCostThanWaiting,fraction(t.best,t.n)])
  const volumeRows=strata.map(({name,t,a})=>[name,num(t.baselineMAE,3),num(a.meanExpected,3),num(a.meanSaved,3),num(a.effectMAE,3)])
  const reviewRows=strata.map(({name,a})=>[name,fraction(a.exactAfter,a.n),a.residual,a.hitsAfter,a.falseAfter])
  assert.equal(executed,81)
  assert.equal(wins,78)
  assert.equal(losses,3)
  shells.push(header(3,L('處理成效','Outcomes'))+'<div class="small action-table">'+
    title(L('執行建議後，損失有沒有降低？','Did the recommended actions help?'),
      L('每網另抽 24 道題，分別在 100% 與 37% 回應下重測。揭曉前鎖定建議，揭曉後重算所有可選方案。與不處理相比，'+executed+' 組執行中有 <b>'+wins+' 組降低綜合損失</b>，'+losses+' 組損失增加。',
        'Each network has 24 additional incidents, repeated at 100% and 37% response. Recommendations were locked before opening. Of '+executed+' actions, <b>'+wins+' reduced overall simulated loss</b> versus waiting and '+losses+' raised it.'))+
    h2(L('同一事故的處理和監測對照','Treatment versus monitoring on the same incident'))+
    table([L('管網及回應率','Network, response'),L('監測','Wait'),L('執行','Act'),L('較好','Better'),L('較差','Worse'),L('事後最優','Best offered')],impactRows)+
    para(L('綜合損失計入水量影響、殘餘故障、成本與延誤。事後最優共 '+least+' / 96 組，只比較當時提供的方案，包含監測及並列最優。','Loss includes water impacts, residual faults, cost and delay. The chosen option had the lowest realized loss in '+least+' of 96 conditions, including ties and waiting. Only offered options were compared.'))+
    h2(L('30 分鐘內的水量變化，單位為 m³','Change in volume over 30 minutes · m³'))+
    table([label,L('監測 MAE','Wait MAE'),L('預計減量','Expected'),L('模擬減量','Realized'),L('減量 MAE','Effect MAE')],volumeRows)+
    para(L('供水計漏水，雨水渠計溢流。監測欄為所有情境的不處理預測誤差。其他欄只計執行題，用不處理減去處理後的水量。MAE 是逐題平均絕對誤差。',
      'Volume means leakage for supply and overflow for drains. Wait MAE covers all incidents. Other columns use actions only and measure untreated minus treated volume. MAE is mean absolute error.'))+
    h2(L('重新抽取量測誤差，獨立複查','New blind checks using fresh measurement errors'))+
    table([label,L('整題成功','Strict passes'),L('殘餘處數','Residuals'),L('複查命中','Found'),L('多報','Extra sites')],reviewRows)+
    para(L('<b>37% 回應的雨水渠仍有 45 處堵塞，複查命中 0 處。</b>這些位置兩輪都失聯。複查沿用相同測站佈局，沒有新發現仍不足以判定全網恢復。','<b>At 37% response, drain reinspections found 0 of 45 residual blockages.</b> All 45 were at offline stations in both rounds. Another quiet reading cannot establish that the network is clear.'),'warn')+
    h2(L('哪三組建議造成較高損失？','Where did the decisions fall short?'))+
    para(L('供水第 2 題兩次各少漏 0.341 m³，但計入成本和延誤後，損失各增加 0.0549 分。雨水渠第 18 題全站回應時，沖洗未減少溢流，損失增加 0.83 分。','Supply case 02 saved 0.341 m³ twice but cost and delay raised loss by 0.0549 points each time. In drain case 18 at full response, jetting left overflow unchanged and raised loss by 0.83 points.'))+
    '</div>'+end(3,'impact.json · impact-protocol.json'))

  const scene=uri('image/png','docs/v6-active-'+(en?'en':'zh')+'.png')
  const screenshots=sum(captures,q=>q.screens)
  const mini=(suite,k)=>modes.map(m=>proof?'—':score(arms(suite,m,k).v6)).join(L('、',' and '))
  const capacity=mini('capacity','pct-100-noise-200'),correlated=mini('correlated','noise-200')
  assert.equal(screenshots,264)
  assert(trains.every(t=>t.epochs===36))
  shells.push(header(4,L('盲查與邊界','Blinding and limits'))+'<div class="notes">'+
    title(L('AI 收到哪些資料？','What reaches the AI?'),
      L('評委保留故障、天氣、用水量、可用率、雜訊及隨機種子。隔離程序只收到公開管網、已固定的模型和量測規格，以及按要求回傳的整數讀數。回應比例和雜訊仍可從觀測估計。',
      'The judge holds the faults, weather, demand, availability, noise and random seed. The isolated observer receives the public network, fixed models, instrument rules and requested integer readings. It can estimate coverage and noise from the observations.'))+
    '<figure><img class="scene" alt="" src="'+scene+'"><figcaption>'+
      L('本機供水盲查。模型在 RTX 5050 上各訓練 36 輪，日常推理不需要獨立顯示卡。','Local supply inspection. Each model trained for 36 epochs on an RTX 5050. Inference runs on CPU.')+
    '</figcaption></figure>'+
    article(L('相同讀數對照','Same readings'),L('兩網更換封存設定並維持量測不變，檢查路徑、鎖定診斷和預測摘要均一致。揭曉後，無法對應量測的出題設定被拒絕。','With different sealed setups but identical readings, both networks produced the same paths, diagnoses and forecast digests. Inconsistent openings were rejected.'))+
    article(L('雙端核對','Verification'),L(challengeCount+' 組隔離挑戰、'+captures.length+' 組雙端流程及 '+screenshots+' 個畫面檢查點通過。'+packages.length+' 份驗證包能重播，全部 '+changed+' 份改動副本遭拒絕。均在同一部 Windows 電腦測試。',
      challengeCount+' isolation cases and '+captures.length+' two-client flows passed across '+screenshots+' screen checkpoints. All '+packages.length+' original records replayed and '+changed+' changed copies were rejected. These tests used one Windows computer.'))+
    article(L('額外壓力測試','Stress limits'),L('全站回應、96 處同時異常。1× 兩網各通過 8 / 8 題，2× 全部達 204 步上限，供水和雨水渠分別通過 '+capacity+' 題。另測 2× 時間相關雜訊，分別通過 '+correlated+' 題。','With 96 faults and full coverage, both passed 8 / 8 at 1×. At 2× all hit the 204-action limit. Supply and drains passed '+capacity+'. Separate 2× correlated tests yielded '+correlated+' passes.'))+
    para(L('採用渠務署公開的 135,248 段雨水渠線。供水沿道路建立代理網絡。故障、量測及水流都是合成。缺乏實地事故與跨機操作驗證，不能用於真實工程或防洪決策。',
      'The model uses 135,248 public drain links and a road-based supply proxy. Faults, readings and flows are synthetic. Field accuracy and operation on separate computers remain unverified. Do not use for repairs or flood warnings.'),'highlight')+
    '</div>'+end(4,'custody.json · challenge.json · screens.json'))
  return doc(shells.join(''))
}

async function print(){
  fs.mkdirSync(work,{recursive:true})
  const browser=await chromium.launch({headless:true,executablePath:process.env.TIDE_BROWSER,args:[
    '--disable-background-networking','--disable-sync','--no-first-run','--disable-component-update'
  ]})
  const failures=[]
  try{
    for(const en of [false,true]){
      const page=await browser.newPage({offline:true,reducedMotion:'reduce'})
      const lang=en?'en':'zh-HK'
      const errors=[]
      page.setDefaultTimeout(120000)
      page.on('pageerror',err=>errors.push(err.message))
      page.on('request',req=>{if(!req.url().startsWith('data:'))errors.push('remote request')})
      await page.emulateMedia({media:'print'})
      await page.setContent(compose(en))
      await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(el=>el.decode()))})
      const boxes=await page.evaluate(()=>[...document.querySelectorAll('article')].map(article=>({
        gap:Math.floor(article.querySelector('footer').getBoundingClientRect().top-article.querySelector('main').getBoundingClientRect().bottom),
        overflow:article.scrollWidth-article.clientWidth,
        leaks:[...article.querySelectorAll('th,td,header,footer,main,table')].filter(q=>q.scrollWidth>q.clientWidth+3).map(x=>x.tagName),
        invalid:/NaN|undefined|null|Infinity/.test(article.innerText)
      })))
      assert.deepEqual(errors,[])
      console.log(lang,proof?'layout proof':'release',JSON.stringify(boxes))
      assert.equal(boxes.length,4)
      if(!boxes.every(q=>q.gap>=8&&q.overflow<=1&&!q.invalid&&!q.leaks.length)){
        failures.push(lang)
        await page.close()
        continue
      }
      const out=path.join(proof?work:path.join(root,'docs'),(proof?'proof-':'')+'v6-evaluation-'+lang+'.pdf')
      await page.pdf({path:out,printBackground:true,preferCSSPageSize:true,tagged:true,outline:true,timeout:140000})
      assert(fs.statSync(out).size>100000)
      await page.close()
    }
    assert.deepEqual(failures,[],"Correct print layout before publishing")
  }finally{await browser.close()}
}
print().catch(err=>{console.error(err);process.exitCode=1})
