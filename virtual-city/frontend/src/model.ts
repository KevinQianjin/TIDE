export type Name = [string,string]
export type Site = {id:number;name:Name;code:string;x:number;z:number;depth:number;demand:number|null}
export type Edge = {a:number;b:number;diameter:number;length:number}
export type Probe = {site:number;meter:number;meters:number[];valve:number;cost:number;extra:boolean;code:string}
export type Network = {nodes:Site[];edges:Edge[];probes:Probe[];sites:string[];sourceHead:number;severity:number[];loads:number[];sigma:number[];worlds:number;classes:number;standard:number}
export type Guess = {grades?:number[];siteGrades?:number[][];loads?:number[];choice:string;confidence:number;risk:number;location:number[];healthy:number;top:{key:string;prob:number}[];worlds:number;entropy:number;classMass:number;classSize:number;ambiguous:boolean;stop:boolean;hazard:number;flow:number[];pressure:number[]}
export type Fault = {sites?:number[];levels?:Record<string,number>;site:number;level:number;load:number;secondary:number;key:string}
export type Truth = Fault & {pressure:number[];flow:number[];leaks:number[]}
export type Prediction = {restricted:{pressure:number[];flow:number[]};probe:number;mean:number[];interval:number[][];unused:boolean;cost:number;bits:number;recommended:boolean}
export type RecordRow = Prediction & {step:number;district?:number[];reading:number[];error:number[];alarm:boolean;before:number;summary:Guess}
export type Plan = {probe:number;bits:number;cost:number;value:number;improvement:number;monitor?:number;extra?:boolean;score?:number}
export type Strategy = 'adaptive'|'value'|'eig'|'random'|'fixed'|'horizon'
export type Config = {mode:'demo'|'challenge'|'lab'|'phone'|'map';strategy:Strategy;seed:number;budget:number;noise:number;monitor:boolean;site?:string|null;severity?:number;levels?:Record<string,number>;load?:number}
export type SupplyCheck={probe:number;readings:number[][];reference:number[];afterFlow:number;beforeFlow:number;beforePressure:number;afterPressure:number;restored:boolean;residualFlow:number;requested:number[];fixed:number[];remaining:number[]}
export type Result = {verification?:SupplyCheck;truth:Truth;repair:Truth;saved:number;unresolved:boolean;correct:boolean;equivalent:string[];changes:{after:number;previous:Fault;state:Fault;detected:number|null;recovered:number|null;located:number|null}[];rmse:number[];unseen:number;replay:boolean;penalty:number;initial:Fault|null}
export type State = {service?:boolean;phase?:import('./useInspection').Progress['phase'];revision:number;config:Config;episode:string;summary:Guess;records:RecordRow[];used:number;extra:boolean;allowed:number[];ranking:Plan[];recommended:Plan|null;advice:Plan[];cost:number;waiting:boolean;pending:Prediction|null;result:Result|null}
export type Command = {op:string;forRevision?:number;settings?:Partial<Config>;probe?:number;reading?:number[];index?:number;history?:number[]}
export type View = 'city'|'network'|'inference'|'compare'
export type ScanLayer='scan'|'lens'|'drain'|'surface'
export type DistrictView={pairs:number[][];values:number[];gauges?:number[];trunk?:number[]}
export type DispatchView={sites:number[];focus:number;leaks:number[];verified:boolean;priorLeaks?:number[]}
export type Display = {shot?:import('./useInspection').Shot;district?:DistrictView;dispatch?:DispatchView;compact?:boolean;following?:boolean;showers:boolean;layer:ScanLayer;storm?:import('./storm').StormLayer;valve:boolean;repaired:boolean;view:View;minutes:number;immersive:boolean;selected:number|null;state:State;summary:Guess;motion:boolean;labels:boolean;flow:boolean;cn:boolean;step:number;reveal:boolean}
export type Txt = (cn:string,en:string)=>string
export const pct=(p:number,d=1)=>p>=0.99995?'>99.99%':p>1-0.005*10**-d?'>'+((100-10**-d).toFixed(d))+'%':(p*100).toFixed(d)+'%'
export const fmt=(n:number,d=1)=>n.toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d})
export const siteName=(s:Site,cn:boolean)=>s.name[cn?1:0]
export const leakSize=(i:number,t:Txt)=>[t('輕微','Small'),t('中等','Medium'),t('嚴重','Large')][i]??t('無','None')
export const defaults:Config={mode:'demo',strategy:'adaptive',seed:0,budget:8,noise:1,monitor:true}
