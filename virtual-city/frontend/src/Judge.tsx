import {explain,useLocale} from './Locale'
import {useEffect,useState} from 'react'
import {GlassButton,GlassCard,GlassSlideToConfirm} from '@/components/liquid-glass'
import {Smartphone,ShieldCheck, CircleCheck} from 'lucide-react'
import type {Room} from './Console'
import {get} from './api'
import {defaults,type Config,type Fault,type Txt,siteName,fmt} from './model'
import {ScenarioFields} from './Tools'

export function Judge({state:s,net,busy,live,send,error,clear}:Room){
 const {cn,language,t}=useLocale()
 const [config,set]=useState<Config>({...defaults,site:'QB',load:1,severity:1})
 const [data,load]=useState<{candidates:Fault[];grid:number[][][]}>()
 const [stage,edit]=useState<'choose'|'sealed'|'move'>('choose')
 const [index,keep]=useState(-1)
 const [history,log]=useState<number[]>([])
 useEffect(()=>{
   if(room&&s.episode!==room){edit('choose');keep(-1);bind('');log([])}
 },[s.episode])
 const [reason,fail]=useState('')
 const [room,bind]=useState('')
 useEffect(()=>{get<{candidates:Fault[];grid:number[][][]}>('field').then(load).catch(e=>fail(e.message))},[])
 const selected=data?.candidates.findIndex(c=>c.key===config.site&&c.load===config.load&&(c.level===config.severity||c.key==='OK'||c.key.includes('+')))??-1
 const choose=stage==='choose'
 const sealed=s.episode===room&&stage==='sealed'
 const k=s.pending?.probe
 const active=!!s.pending||s.waiting
 const fresh=()=>{
   clear();edit('choose');keep(-1);bind('');fail('')
 }
 async function seal(){
   if(selected<0)return
   if(choose||room!==s.episode){const next=await send({op:'fieldNew'});bind(next.episode);log([])}
   if(!choose&&s.episode===room&&(s.pending||s.waiting))return
   keep(selected);edit('sealed')
 }
 return <main className="judge">
  <GlassCard className="judgeCard" tintAmount={.92}>
   <div className="judgeBar">
    <img width="38" src="/icon.svg" alt=""/>
    <strong>BLACK BOX</strong>
    <GlassButton size="md" aria-label={t('English','繁體中文')} onClick={()=>language(!cn)}>{cn?'EN':'繁'}</GlassButton>
   </div>
   <h2>{t('評審控制台','Judge device')}</h2>
   <p>{live?t('本地連線正常','Connected'):t('正在連線…','Connecting…')}</p>
   {reason||error?<p className="alertBox">{explain(reason||error,cn)}</p>:null}
   {data&&(!sealed?<div>
     <p>{stage==='move'?t('秘密更改位置，只影響接下來的量測。','Change the case privately for future readings.'):t('密封會重置主畫面。選擇只存於此分頁，揭曉前請勿重新整理。','Sealing resets the main view. The choice stays here. Keep this tab open until reveal.')}</p>
     <ScenarioFields config={config} assign={a=>set({...config,...a})} t={t} cn={cn} net={net} random={false}/>
     <button className="uiBtn" disabled={!live||busy||selected<0||(stage==='move'&&(active||selected===index))} onClick={()=>void seal().catch(()=>{})}>{stage==='move'?t('套用變更','Apply change'):t('密封並啟動','Seal and start')}</button>
     {stage==='move'&&<button className="subBtn" onClick={()=>edit('sealed')}>{t('取消','Cancel')}</button>}
    </div>:s.result?<>
     <p className="outcome good"><CircleCheck/>{t('已揭曉','Revealed')} · {s.result.truth.key}</p>
     <button className="uiBtn" onClick={fresh}>{t('新實驗','New experiment')}</button>
    </>:<>
     <p className="outcome"><ShieldCheck/>{t('本機持有故障設定','Case sealed on this device')}</p>
     <div className="evidence"><span>{t('已回傳讀數','Visits answered')}</span><b>{s.records.length}</b></div>
     {k!==undefined?<p>{t('測點','Station')} {net.nodes[k].code} · {siteName(net.nodes[k],cn)}<br/>{t('預測壓力','Predicted pressure')} {fmt(s.pending!.mean[0])} kPa</p>:null}
     {s.waiting&&k!==undefined?<button className="uiBtn" disabled={busy} onClick={()=>send({op:'reading',reading:data.grid[index][k]}).then(next=>log(prev=>[...prev.slice(0,next.records.length-1),index])).catch(()=>{})}>{t('只回傳三個讀數','Send the three readings')}</button>:<p>{t('等候主畫面請求測量。','Waiting for a measurement request.')}</p>}
     {!active&&s.records.length>0&&<>
      {s.used<s.config.budget&&<GlassButton disabled={busy} onClick={()=>{const c=data.candidates[index];set({...config,site:c.key,severity:c.level,load:c.load});edit('move')}}>{t('秘密變更位置','Change the fault privately')}</GlassButton>}
      {history.length===s.records.length&&history.at(-1)===index?<GlassSlideToConfirm className="wide fieldReveal" pendingLabel={t('核對中','Checking')} successLabel={t('已揭曉','Revealed')} errorLabel={t('重試','Retry')} key={room} onConfirm={async()=>{await send({op:'fieldReveal',index,history})}}>{t('滑動揭曉真值','Slide to reveal')}</GlassSlideToConfirm>:<p>{t('請先完成新位置的測量，再揭曉。','Complete a reading at the new site before revealing.')}</p>}
     </>}
    </>)}
  </GlassCard>
 </main>
}
