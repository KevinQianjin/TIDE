import {initialChinese,explain} from './Locale'
import { createRoot } from 'react-dom/client'
import { Component, type ReactNode } from 'react'
import { useRoom,field } from './api'
import { Console } from './Console'
import { Judge } from './Judge'
import { GlassSurfaceProvider } from '@/components/liquid-glass'
import {Notifications,surface} from './Materials'
import './style.css'
import './focus.css'
import './flood.css'
import './navigation.css'
import './service.css'
import './glass.css'

class Guard extends Component<{children:ReactNode},{issue:string}> {
  state={issue:''}
  static getDerivedStateFromError(e:Error){return {issue:e.message}}
  render(){
    return this.state.issue?<main className="splash"><h2>BLACK BOX</h2><p>{explain(this.state.issue,initialChinese())}</p><button className="uiBtn" onClick={()=>location.reload()}>{initialChinese()?'重新載入':'Reload'}</button></main>:this.props.children
  }
}
function Main(){
  const room=useRoom()
  if(!room.state||!room.net)return <main className="splash"><img width={56} src="/icon.svg"/><h2>BLACK BOX</h2><p>{room.error?explain(room.error,initialChinese()):initialChinese()?'正在載入海隅灣…':'Loading Victoria Reach…'}</p>{room.error&&<button className="uiBtn" onClick={()=>location.reload()}>{initialChinese()?'重新連接':'Retry'}</button>}</main>
  const props={...room,state:room.state,net:room.net}
  return <GlassSurfaceProvider surface={surface}>
    {field?<Judge {...props}/>:<Console {...props}/>}
    <Notifications/>
  </GlassSurfaceProvider>
}
createRoot(document.getElementById('root')!).render(<Guard><Main/></Guard>)
