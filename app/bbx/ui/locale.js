// A local adapter for all three original board surfaces. Keep experiment JSON,
// canvas trajectories, scoring keys and the English source labels untouched.
(()=>{
 const dictionary = new Map(`Black Box · Episode replay|BLACK BOX · 棋盤實驗
BLACK BOX · observation inbox|BLACK BOX · 觀測投影
BLACK BOX · judge phone|BLACK BOX · 棋盤評審
Loading episode…|正在載入實驗…
Test an unseen probe|測試未使用的探針
Untried probe|未使用的探針
Predict|鎖定預測
Flip hidden switch|暗中改動棋盤
Reveal|揭曉
Beat the AI|挑戰 AI
Build a board, then explore its predictions.|先擺放棋子，再檢驗模型的預測。
Demo layout|示範佈局
Ambiguous layout|多解佈局
SEAL|密封棋盤
Three-dimensional view of the opened box and judge’s board|三維開箱與評審棋盤
The lid opens to show the judge’s hidden board.|打開盒蓋，就能看到評審密封的棋盤。
Judge’s board|評審棋盤
Most likely board|最可能的棋盤
Build another|重建棋盤
Real-world analogue|現實案例
Compare baselines · RESULTS.md|基準比較 · RESULTS.md
Analogue / synthetic|應用類比 / 模擬數據
Which service line should we investigate next?|下一條應該檢查哪條入戶水管？
Underground service-line surveys face a choice: gather another observation at a known cost, then decide whether a more intrusive investigation is justified.|檢查地下入戶水管時，可以先花費已知成本取得新讀數，再決定是否值得開挖。
Customer visual inspection|用戶目視檢查
Vacuum excavation|真空開挖
Mechanical excavation|機械開挖
EPA 2024, Exhibit 4-77 (printed p. 427; PDF p. 428). Mechanical cost is the pre-adjustment survey average.|美國環保署 2024 年表 4-77（印刷頁 427，PDF 頁 428）。機械開挖成本採用調整前的調查平均值。
Source [K11]|原始資料 [K11]
In the synthetic board evaluation, active probing reached the true observational equivalence class after|在棋盤模擬評估中，主動探測平均經過
probes on average. This is a board result, not field accuracy for service lines.|次探測後找到真值所屬的觀測等價類。這是棋盤結果，未評估真實入戶管線的準確度。
Decision:|決策
choose the next investigation and when to escalate. The field costs are an analogue for why probe choice matters.|選擇下一個檢查項目與升級時機。現實成本差異說明探測選擇為何重要。
Back to reveal|返回揭曉
Candidate worlds|候選世界
Overlaid candidate trajectories|候選世界的疊加軌跡
Candidate probabilities by world index|各個候選世界的概率
Each square is a world. Brighter squares have more weight.|每格代表一個世界，越亮表示概率越高。
Back|上一步
Next probe|下一次探測
Posterior · top worlds|後驗概率最高的世界
Expected information · bits|預期資訊量 · 位元
Gain|資訊增益
Expected uncertainty after|探測後預期剩餘不確定度
Investigation costs · analogue|調查成本類比
(pre-adjustment survey average)|（調整前的調查平均值）
EPA 2024 [K11] · field costs, not board prices|美國環保署 2024 [K11] · 實地成本，與棋盤定價無關
Entropy history · bits|資訊熵歷程 · 位元
Prior → latest probe|先驗 → 最近的探測
Why this probe?|為何選這個探針？
Why these probes?|為何選這些探針？
No selection reason was recorded.|沒有記錄選擇原因。
Unavailable|暫無
The real-world analogue|現實案例
EPA investigation costs are an analogue; the board result is synthetic.|環保署調查成本用作類比，棋盤結果來自模擬。
EPA 2024 [K11] / synthetic result|美國環保署 2024 [K11] / 模擬結果
Request failed. Check the board or reload the episode.|請求失敗，請檢查棋盤或重新載入實驗。
Judge / build|評審 / 佈局
Build the hidden world|建立隱藏世界
Place each object in a different position. Select an object again to move it.|把三件物件放在不同格子。再次選取物件即可移動。
Ready to seal|可以密封
Box sealed|棋盤已密封
Running probes…|正在探測…
Board replaced. Please reload.|棋盤已更換，請重新整理。
You fooled the AI|你成功誤導了 AI
The AI found the correct class|AI 找到了正確的等價類
Structural accuracy|結構準確率
Probes used|標準探測次數
Recovery probes|恢復所需探測次數
Confidence in guessed class|預測等價類的概率
Confidence in exact layout|預測完整佈局的概率
Indistinguishable layouts in guessed class|等價類中無法區分的佈局數
Exact layout matched|完整佈局吻合
Yes|是
No|否
Box opened|棋盤已揭曉
Structural accuracy counts objects placed in the correct position.|結構準確率按位置正確的物件佔比計算。
Beat the AI / result|挑戰 AI / 結果
Judge / reveal|評審 / 揭曉
Run probe|執行探測
All probes used|探針已全部使用
Exit position|出口位置
Exit speed|離開速度
Flight time|飛行時間
Actual · signed error|實測值 · 帶符號誤差
Both chosen before any observations|兩個探針都在首次觀測前選定
Missing candidate count or posterior history|缺少候選數量或後驗歷程
UNEXPECTED — model may be invalid. Rebuilding from this observation.|觀測出乎預期，模型可能失效。正根據這次觀測重建。
Leading candidates|最可能的候選世界
Predicted paths · playback by distance · striped areas slow the ball|預測軌跡按距離播放，條紋區讓球減速
Before probing, every world is equally likely.|探測前，每個世界的先驗概率都相同。
Advance to see the first selection.|按下一步查看第一次選擇。
Each estimate uses the same starting belief.|兩個估計使用相同的起始信念。
Selector|選擇策略
Test prediction|驗證預測
Restart|重新開始
Next pair|下一組
Judge’s hidden box|評審的密封棋盤
This phone holds the selected layout. The projector receives probe outcomes only until you reveal it.|棋盤保存在這個裝置。揭曉前，投影只會收到探測結果。
Build|建立
Seal on this phone|在本機密封
Send this probe’s outcome|傳送這次探測的讀數
Reveal the box|揭曉棋盤
Session changed or reading rejected. Reload both screens.|實驗已更換或讀數被拒絕，請重新整理兩邊畫面。
Box revealed. Start a new case to continue.|已揭曉棋盤，請開始新實驗。
Probe budget complete. Reveal when ready.|探測次數已用完，可以揭曉。
Box revealed|棋盤已揭曉
Choose three distinct positions.|請選擇三個不同位置。
The judge’s phone holds the layout. This screen receives probe outcomes.|評審裝置保存棋盤。此畫面接收每次的探測結果。
Observation inbox:|觀測投影
probe → outcome only. No hidden layout arrives before reveal.|只顯示探測與結果。揭曉前不會收到密封的棋盤。
Waiting for the phone to seal a box|等待評審裝置密封棋盤
Same-screen fallback:|單機模式
open the local judge builder|開啟本機評審佈局
Phone session unavailable|評審裝置尚未連線
3D view unavailable; the boards below show the reveal.|無法啟用 3D，請查看下方棋盤。
Lid open. The judge’s board is visible in 3D and below.|盒蓋已打開，可在 3D 視圖和下方查看評審的棋盤。
Opening the box…|正在開箱…
Additional sensor|額外感測器
Extra cost|額外成本
Run extra sensor|執行額外探測
Entropy before / after|資訊熵變化
Peak probability before / after|最高概率變化
entropy before|探測前資訊熵
expected info bits|預期資訊量
expected entropy after|探測後預期資訊熵
entropy after|探測後資訊熵
info per cost|單位成本資訊量
spread x|出口位置分散程度
cost|成本
criterion|準則
index|編號
random|隨機
fixed|固定
baseline|基準策略
map_only|最大後驗
disagreement|分歧最大
eig|預期資訊增益
probes_to_decision|達到決策的探測次數
accuracy|準確率
class_accuracy|等價類準確率
structure|結構
recovery|恢復`.split('\n').map(s=>s.split('|')))
 function translate(value){
   const s=value.trim()
   if(!s||!/[a-z]/i.test(s))return value
   const exact=dictionary.get(s)
   if(exact)return value.replace(s,exact)
   const out=s
    .replace(/Choose a board you think will fool the AI\. It gets (\d+) probes\..*/,'AI 可以探測 $1 次。若最後的推斷不屬於真值的等價類，你就獲勝。無法區分的佈局視為正確。')
    .replace(/This probe offers the most expected information per unit of cost \((.+)\)\./,'此探針每單位成本的預期資訊增益最高，為 $1。')
    .replace(/We expect this probe to reduce uncertainty about the world by (.+)\./,'預期這個探針可減少 $1 的不確定度。')
    .replace(/The worlds disagree most about where this probe will exit, with a spread of (.+)\./,'各世界對這個探針的出口位置分歧最大，分散程度為 $1。')
    .replace(/We chose at random while (.+) of uncertainty remained\./,'隨機選擇時，仍有 $1 的不確定度。')
    .replace(/The fixed schedule calls for the probe at index (\d+)\./,'依固定順序選取第 $1 號探針。')
    .replace(/Striped positions have less than (.+) support for the state shown\./,'條紋格內，模型對顯示狀態的支持度低於 $1。')
    .replace(/Every position has at least (.+) support for the state shown\./,'模型對每一格顯示狀態的支持度都達到 $1。')
    .replace(/No probe in the (\d+) separates these (\d+) worlds\./,'全部 $1 個標準探針都無法區分這 $2 個世界。')
    .replace(/Exit RMSE · (\d+) unseen probes/,'出口位置均方根誤差 · $1 個未用探針')
    .replace(/Both chosen after probe (\d+)/,'兩個探針都在第 $1 次探測後選定')
    .replace(/Model recovered after probe (\d+).*/,'模型在第 $1 次探測後恢復。')
    .replace(/([\d,]+) worlds? in play/,'仍有 $1 個候選世界')
    .replace(/Worlds with at least 0.01% probability after probe (\d+)/,'第 $1 次探測後，概率達到 0.01% 的候選世界')
    .replace(/Worlds with nonzero probability after probe (\d+)/,'第 $1 次探測後，概率大於零的候選世界')
    .replace(/Box sealed · (\d+) outcomes received/,'棋盤已密封 · 收到 $1 組讀數')
    .replace(/Outcomes sent: /,'已送出讀數 ')
    .replace(/Forecast sensor (\d+)/,'預測第 $1 個額外探針')
    .replace(/Extra entry=(\d+), angle=(.+), speed=(.+)/,'額外探針 · 入口 $1 · $2° · 速度 $3')
    .replace(/(\d+)% interval/,'$1% 區間')
    .replace(/^(\w+) \/ (fixture|replay)$/,(_,n,h)=>(n==='all'?'完整實驗':n)+' / '+(h==='replay'?'回放':'範例'))
    .replace('Revealed world: ','揭曉棋盤 ').replaceAll(' at slot ',' 位於格號 ')
    .replace('Place the ','請放置').replace('Position ','位置 ').replace(' unresolved',' 尚未確定')
    .replace(/peg|wall|friction/gi,v=>({peg:'圓釘',wall:'方牆',friction:'摩擦區'}[v.toLowerCase()]))
    .replace('Committed · ','已鎖定 · ').replace('Next probe: ','下次探測 · ')
    .replace('Probe ','探測 ').replace('Pair ','組別 ').replace('World ','世界 ')
    .replace('exit speed ','離開速度 ').replace('Exit ·','離開 ·').replace(/timeout/gi,'逾時')
    .replace('time ','耗時 ').replace(/entry /i,'入口 ').replace('angle ','角度 ').replace('speed ','速度 ')
    .replace(/\bbits?\b/g,'位元')
   return value.replace(s,out)
 }
 let zh=new URL(location.href).searchParams.get('lang')==='zh-Hant'
 const tools=document.createElement('div')
 tools.id='language-tools'
 tools.style.cssText='display:flex;align-items:center;justify-content:flex-end;gap:1rem;flex-wrap:wrap;margin:0 0 12px;font-size:14px'
 const button=document.createElement('button')
 button.className='secondary'
 button.style.cssText='font-size:14px;padding:6px 12px;min-height:38px;border-radius:15px'
 tools.append(button)
 const home=document.createElement('a')
 home.style.cssText='color:inherit;text-decoration:underline;text-underline-offset:4px'
 if(location.pathname==='/board'||location.pathname==='/board/')tools.prepend(home)
 document.body.prepend(tools)
 const saved=new WeakMap()
 const observer=new MutationObserver(changes=>{
   observer.disconnect()
   for(const c of changes){
     if(c.type==='childList'){for(const added of c.addedNodes)visit(added)}
     else visit(c.target)
   }
   watch()
 })
 function watch(){observer.observe(document.documentElement,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['aria-label']})}
 function visit(node){
   if(node===tools||tools.contains(node))return
   if(node.nodeType===Node.TEXT_NODE){
     if(['SCRIPT','STYLE','NOSCRIPT'].includes(node.parentElement?.tagName))return
     const previous=saved.get(node)
     const raw=previous&&node.data===previous.output?previous.raw:node.data
     const output=zh?translate(raw):raw
     saved.set(node,{raw,output})
     if(output!==node.data)node.data=output
   }else if(node.nodeType===Node.ELEMENT_NODE&&!['SCRIPT','STYLE','NOSCRIPT'].includes(node.tagName)){
     if(node.hasAttribute('aria-label')){
       const current=node.getAttribute('aria-label')
       const previous=saved.get(node)
       const raw=previous&&current===previous.output?previous.raw:current
       const output=zh?translate(raw):raw
       saved.set(node,{raw,output})
       if(current!==output)node.setAttribute('aria-label',output)
     }
     for(const child of node.childNodes)visit(child)
   }
 }
 function display(){
   observer.disconnect()
   const lang=zh?'zh-Hant':'en'
   document.documentElement.lang=lang
   const url=new URL(location.href)
   url.searchParams.set('lang',lang)
   history.replaceState(history.state,'',url.href)
   button.textContent=zh?'English':'繁體中文'
   home.textContent=zh?'返回海隅灣':'Back to Victoria Reach'
   home.href='/?lang='+lang
   visit(document.documentElement)
   watch()
 }
 button.onclick=()=>{zh=!zh;display()}
 display()
})()
