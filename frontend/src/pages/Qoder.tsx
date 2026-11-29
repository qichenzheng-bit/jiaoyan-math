import {confirmAction} from '../components/WorkspaceConfirm'
import {useEffect,useRef,useState,type FormEvent} from 'react'
import {api} from '../auth'
import {getModelCatalog,invalidateModelCatalog,clearModelChoices} from '../components/modelCatalog'
import {effortOptions as sharedEffortOptions,effortLabel as sharedEffortLabel,type ModelCatalog} from '../components/ReasoningEffort'
import './QoderCompact.css'
import {useSearchParams} from 'react-router-dom'
import QoderUsage from '../components/QoderUsage'
import CreditLedger from '../components/CreditLedger'
type Login={state:string;url:string;detail:string}
type Status={available:boolean;detail:string;verified_at?:number|null;login?:Login;auth_ui?:boolean;model_discovery?:boolean;worker_version?:number;cross_session_memory_disabled?:boolean;retained_auth?:boolean;user_disconnected?:boolean;busy?:boolean}
type Catalog=ModelCatalog
const date=(s:number)=>new Date(s*1000).toLocaleString()
function officialUrl(value?:string){try{const u=new URL(value??'');return u.protocol==='https:'&&!u.username&&!u.password&&['qoder.cn','qoder.com.cn','qoder.com','aliyun.com','alibabacloud.com'].some(d=>u.hostname===d||u.hostname.endsWith('.'+d))?u.href:''}catch{return ''}}

export default function Qoder(){
 const [params]=useSearchParams()
 const [status,setStatus]=useState<Status>(),[catalog,setCatalog]=useState<Catalog>(),[saved,setSaved]=useState('Auto'),[draft,setDraft]=useState('Auto'),[editing,setEditing]=useState(false),[videoSaved,setVideoSaved]=useState('Auto'),[videoDraft,setVideoDraft]=useState('Auto')
 const [effort,setEffort]=useState('default'),[videoEffort,setVideoEffort]=useState('default'),[savedEffort,setSavedEffort]=useState('default'),[savedVideoEffort,setSavedVideoEffort]=useState('default')
 const [message,setMessage]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(''),[tab,setTab]=useState<'accounts'|'models'|'usage'>(()=>params.get('tab')==='usage'?'usage':params.get('tab')==='models'?'models':'accounts')
 const [showQuota,setShowQuota]=useState(false)
 const alive=useRef(true), pending=useRef(false), loginRevision=useRef(0), autoDiscovered=useRef(false), authInput=useRef<HTMLInputElement>(null)
 const authUrl=officialUrl(status?.login?.url)
 const legacyWorker=Boolean(status?.available&&status.auth_ui&&Number(status.worker_version??0)<6)
 const waiting=status?.login?.state==='starting'||status?.login?.state==='waiting'
 useEffect(()=>{setTab(params.get('tab')==='usage'?'usage':params.get('tab')==='models'?'models':'accounts')},[params])
 const options=catalog?.models??[]
 const selected=options.find(m=>m.id===saved)
 const effortOptions=(id:string,video=false)=>sharedEffortOptions(catalog,id,video)
 const effortLabel=(e:string)=>e==='default'?'模型默认':sharedEffortLabel(e)
 const connected=status?.user_disconnected?'已退出':waiting?'等待授权':status?.retained_auth?(status.verified_at?'已登录':'已保留授权'):status?.verified_at?'已验证':status?.login?.state==='finished'?'授权完成':status?.available?'尚未验证':status?'未连接':'检测中'
 async function refresh(){if(pending.current)return;pending.current=true;const revision=loginRevision.current;try{const r=await api<Status>('/qoder/status',{signal:AbortSignal.timeout(10000)});if(alive.current&&revision===loginRevision.current)setStatus(r)}catch(e){if(alive.current&&revision===loginRevision.current)setError(e instanceof Error?e.message:'连接失败')}finally{pending.current=false}}
 useEffect(()=>{alive.current=true;const c=new AbortController();const revision=loginRevision.current;void refresh();Promise.all([getModelCatalog(),api<{model:string;video_model?:string;effort?:string;video_effort?:string}>('/qoder/preferences',{signal:c.signal})]).then(([m,p])=>{if(!c.signal.aborted){if(revision===loginRevision.current)setCatalog(m);setSaved(p.model);setDraft(p.model);setVideoSaved(p.video_model??'Auto');setVideoDraft(p.video_model??'Auto');setEffort(p.effort??'default');setSavedEffort(p.effort??'default');setVideoEffort(p.video_effort??'default');setSavedVideoEffort(p.video_effort??'default')}}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>{alive.current=false;c.abort()}},[])
 useEffect(()=>{if(!waiting)return;const t=window.setInterval(()=>void refresh(),2000);return()=>window.clearInterval(t)},[waiting])
 useEffect(()=>{
   if(busy||waiting)return
   let cancelled=false
   const sync=()=>{const revision=loginRevision.current;getModelCatalog(false,true).then(m=>{if(!cancelled&&revision===loginRevision.current)setCatalog(m)}).catch(()=>{})}
   const timer=window.setInterval(sync,60000)
   window.addEventListener('focus',sync)
   return()=>{cancelled=true;window.clearInterval(timer);window.removeEventListener('focus',sync)}
 },[busy,waiting])
 async function copyAuthorization(){
   if(!authUrl)return
   setError('')
   try{if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(authUrl);setMessage('授权链接已复制，请粘贴到手机浏览器完成登录。');return}}catch{/* HTTP and embedded browsers may deny clipboard access. */}
   const field=authInput.current
   if(field){field.focus();field.select();field.setSelectionRange(0,authUrl.length)
     try{if(document.execCommand('copy')){setMessage('授权链接已复制，请粘贴到手机浏览器完成登录。');return}}catch{/* Keep the text selected for manual copying. */}
   }
   setMessage('已选中授权链接，请长按选择复制，再粘贴到浏览器打开。')
 }
 async function action(key:string,fn:()=>Promise<void>){if(busy)return;setBusy(key);setError('');setMessage('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'操作失败')}finally{setBusy('')}}
 async function authorize(kind:'start'|'cancel'){
  if(busy)return
  if(kind==='start'){
    if(!status){setError('正在检测 Qoder CN 执行服务，请刷新状态后重试。');void refresh();return}
    if(!status.available){setError('Qoder CN 暂不可用：'+status.detail+'。请检查服务器独立执行服务和 CLI 是否已安装、启动。');void refresh();return}
    if(!status.auth_ui){setError('服务器 Qoder CN 执行服务版本过旧，尚不支持网页授权，请升级并重启独立执行服务。');return}
  }
  await action(kind,async()=>{
    loginRevision.current++
    if(kind==='start'){autoDiscovered.current=false;invalidateModelCatalog()}
    setMessage(kind==='start'?'正在生成本次授权链接…':'正在取消授权…')
    try{
      const login=await api<Login>('/qoder/login/'+kind,{method:'POST',signal:AbortSignal.timeout(15000)})
      if(!login||typeof login.state!=='string')throw new Error('授权接口未返回有效状态，请检查服务器执行服务。')
      if(kind==='start')setCatalog({models:[],source:'pending'})
      setStatus(prev=>prev?{...prev,login,verified_at:kind==='start'?null:prev.verified_at}:prev)
      setMessage(kind==='cancel'?'已取消本次授权':login.detail||'已发起授权，正在获取链接')
      await refresh()
    }catch(e){setMessage('');throw e}
  })
 }
 async function disconnect(){if(!await confirmAction('退出本系统 AI？聊天、录入与视频模型调用将停止，直到你主动重新登录。官方 CLI 凭据不会被删除。'))return;await action('disconnect',async()=>{loginRevision.current++;const login=await api<Login>('/qoder/login/disconnect',{method:'POST'});setStatus(prev=>prev?{...prev,login,verified_at:null,retained_auth:false,user_disconnected:true}:prev);invalidateModelCatalog();setCatalog(undefined);setMessage('已退出本系统 AI');await refresh()})}
 async function discover(automatic=false){await action('models',async()=>{
   setMessage(automatic?'授权完成，正在拉取最新模型…':'正在拉取最新模型…')
   try{
     const r=await getModelCatalog(true,true)
     if(r.source!=='cli'||!Array.isArray(r.models))throw new Error('未取得 CLI 实际模型清单')
     setCatalog(r)
     if(!r.models.some(m=>m.id===draft))setDraft(r.models[0]?.id??'');if(!r.models.some(m=>m.id===videoDraft))setVideoDraft(r.models[0]?.id??'')
     setMessage(r.models.length?'最新模型清单已更新（'+r.models.length+' 个）'+(r.models.some(m=>m.id===saved)?'':'，原默认模型已不可用，请重新选择。'):'授权完成，但 CLI 当前未返回可用模型。')
   }catch(e){setMessage('');throw new Error((automatic?'授权已完成，自动拉取模型失败：':'拉取模型失败：')+(e instanceof Error?e.message:'未知错误')+'。可点击刷新模型重试。')}
 })}
 useEffect(()=>{
   // The worker clears its catalog on each new login. On return to this page,
   // also recover a completed authorization whose catalog was not yet fetched.
   if(!busy&&status?.available&&!status.user_disconnected&&status.model_discovery&&(status.retained_auth||status.login?.state==='finished')&&catalog&&catalog.source!=='cli'&&!autoDiscovered.current){
     autoDiscovered.current=true
     void discover(true)
   }
 },[busy,status?.available,status?.model_discovery,status?.login?.state,catalog])
 async function save(e:FormEvent){e.preventDefault();await action('save',async()=>{const r=await api<{model:string;video_model:string;effort:string;video_effort:string}>('/qoder/preferences',{method:'PUT',body:JSON.stringify({model:draft,video_model:videoDraft,effort,video_effort:videoEffort})});setSaved(r.model);setVideoSaved(r.video_model);setSavedEffort(r.effort);setSavedVideoEffort(r.video_effort);setEditing(false);clearModelChoices();setMessage('模型设置已保存')})}
 const disabled=Boolean(busy||waiting||!status?.available||status?.user_disconnected)
 return <div className="model-center qoder-compact">
  <nav className="model-tabs" aria-label="模型管理功能">{([{id:'accounts',label:'账号授权'},{id:'models',label:'模型配置'},{id:'usage',label:'积分流水'}] as const).map(t=><button key={t.id} aria-pressed={tab===t.id} onClick={()=>{setTab(t.id);setMessage('');setError('')}}>{t.label}</button>)}</nav>
  {error&&<div className="model-feedback inline-error" role="alert">{error}</div>}{message&&<div className="model-feedback" role="status">{message}</div>}
  {status?.available&&status.cross_session_memory_disabled!==true&&<p role="alert">独立 Qoder Worker 需要升级至版本 25，才能启用无跨会话记忆的聊天与工作模式。</p>}
  {tab==='accounts'&&<>
   <div className="model-account-grid">
    <section className="qoder-account"><div className="provider-head"><strong>Qoder CN</strong><span className={'provider-state '+(status?.verified_at?'is-verified':'')}>{connected}</span></div><div className="qoder-facts"><span>{status?.detail??'正在检测'}</span><span>常驻授权</span><span>最近验证：{status?.verified_at?date(status.verified_at):'—'}</span></div>
     {status?.available&&!status.model_discovery&&<p className="muted">独立执行服务需要升级，以支持动态模型探测。</p>}
     {status&&!status.available&&<p className="inline-error" role="status">Qoder CN 暂不可用：{status.detail}。点击获取授权链接可查看处理提示。</p>}{status?.available&&!status.auth_ui&&<p className="inline-error" role="status">服务器执行服务版本过旧，不支持网页授权。</p>}{status?.login&&status.login.state!=='idle'&&status.login.state!=='finished'&&<p role="status" className={['failed','expired'].includes(status.login.state)?'inline-error':'muted'}>{status.login.detail}</p>}
     {legacyWorker&&!authUrl&&<p className="muted">当前独立授权服务版本过旧，尚未支持 qoder.cn 新域名，请更新服务器上的 Qoder 服务后重新获取链接。</p>}{waiting&&<div className="auth-inline-area">{authUrl?<div className="auth-inline-row"><input ref={authInput} className="auth-inline-field" aria-label="授权链接" value={authUrl} readOnly spellCheck={false} onFocus={e=>e.currentTarget.select()}/><button type="button" className="primary auth-copy-button" aria-label="复制授权链接" onClick={()=>void copyAuthorization()}>复制</button></div>:<p className="muted" role="status">正在获取授权链接…</p>}<button type="button" className="auth-cancel-link" disabled={Boolean(busy)} onClick={()=>void authorize('cancel')}>取消本次授权</button></div>}
     <div className="provider-actions"><button className="primary" disabled={Boolean(busy||waiting)} onClick={()=>void authorize('start')}>{busy==='start'?'正在生成…':status?.retained_auth?'重新授权':'获取授权链接'}</button><button disabled={Boolean(busy)} onClick={()=>void refresh()}>刷新状态</button>{status?.retained_auth&&Number(status.worker_version??0)>=11&&<button type="button" disabled={Boolean(busy||waiting||status.busy)} onClick={()=>void disconnect()}>退出本系统 AI</button>}{!status?.user_disconnected&&(status?.retained_auth||status?.login?.state==='finished')&&<button disabled={disabled||!status.model_discovery} onClick={()=>void discover()}>{busy==='models'?'正在拉取…':'刷新模型'}</button>}</div>
    </section>

   </div>
   <section className="qoder-summary"><div className="qoder-summary-head"><strong>当前配置</strong><button type="button" onClick={()=>setTab('models')}>配置模型</button></div><dl><div><dt>AI 助手</dt><dd>{saved} · {effortLabel(savedEffort)}</dd></div><div><dt>视频制作与微调</dt><dd>{videoSaved} · {effortLabel(savedVideoEffort)}</dd></div></dl><div className="qoder-facts"><span>可用模型：{catalog?.source==='cli'?options.length:'待探测'}</span><span>每 24 小时更新</span><span>上次更新：{catalog?.source==='cli'&&catalog.updated_at?date(catalog.updated_at):'尚未更新'}</span></div></section>
   <details className="qoder-usage-fold" onToggle={e=>setShowQuota(e.currentTarget.open)}><summary>AI 账号积分（独立查询）</summary>{showQuota&&<QoderUsage/>}</details>
  </>}
  {tab==='usage'&&<><QoderUsage/><CreditLedger/></>}
  {tab==='models'&&<section className="model-config qoder-config"><div className="panel-heading"><div><h2>默认模型</h2><p>来源：{catalog?.source==='cli'?'CLI 实际探测':catalog?.source==='pending'?'等待授权后探测':'兼容档位（尚未探测）'}</p></div><button disabled={disabled||!status?.model_discovery} onClick={()=>void discover()}>{busy==='models'?'正在探测…':'刷新模型'}</button></div>
   {catalog?.updated_at&&<p className="muted">上次成功更新：{date(catalog.updated_at)}</p>}
   {!selected&&catalog&&<p className="inline-error">当前保存的模型已不在清单中，请重新选择。</p>}
   <form className="model-config-form resource-form" onSubmit={save}><label>AI 助手模型<select aria-label="AI 助手模型" value={editing?draft:saved} disabled={!editing||Boolean(busy)} onChange={e=>{setDraft(e.target.value);setEffort('default')}}>{!options.some(m=>m.id===(editing?draft:saved))&&<option value={editing?draft:saved}>{editing?draft:saved}（待确认）</option>}{options.map(m=><option key={m.id} value={m.id}>{m.label}</option>)}</select></label><label>视频制作与微调模型<select aria-label="视频制作与微调模型" value={editing?videoDraft:videoSaved} disabled={!editing||Boolean(busy)} onChange={e=>{setVideoDraft(e.target.value);setVideoEffort('default')}}>{!options.some(m=>m.id===(editing?videoDraft:videoSaved))&&<option value={editing?videoDraft:videoSaved}>{editing?videoDraft:videoSaved}（待确认）</option>}{options.map(m=><option key={m.id} value={m.id}>{m.label}</option>)}</select></label><label>AI 助手推理强度<select aria-label="AI 助手推理强度" value={editing?effort:savedEffort} disabled={!editing||Boolean(busy)} onChange={e=>setEffort(e.target.value)}>{effortOptions(editing?draft:saved).map(e=><option key={e} value={e}>{effortLabel(e)}</option>)}</select></label><label>视频制作与微调推理强度<select aria-label="视频制作与微调推理强度" value={editing?videoEffort:savedVideoEffort} disabled={!editing||Boolean(busy)} onChange={e=>setVideoEffort(e.target.value)}>{effortOptions(editing?videoDraft:videoSaved,true).map(e=><option key={e} value={e}>{effortLabel(e)}</option>)}</select></label><div className="button-row">{editing?<><button type="button" onClick={()=>{setDraft(saved);setVideoDraft(videoSaved);setEffort(savedEffort);setVideoEffort(savedVideoEffort);setEditing(false)}}>取消</button><button className="primary" disabled={Boolean(busy)||!options.some(m=>m.id===draft)||!options.some(m=>m.id===videoDraft)||!effortOptions(draft).includes(effort)||!effortOptions(videoDraft,true).includes(videoEffort)}>保存</button></>:<button type="button" disabled={Boolean(busy)||!options.length} onClick={()=>{setDraft(saved);setVideoDraft(videoSaved);setEffort(savedEffort);setVideoEffort(savedVideoEffort);setEditing(true)}}>修改</button>}</div></form>{status?.available&&Number(status.worker_version??0)<10?<p className="notice">当前执行服务版本 V{status.worker_version??0}，推理能力读取需升级至 V10；普通默认调用不受影响。</p>:catalog?.source!=='cli'?<p className="muted">尚未获取实际模型清单，请刷新模型。</p>:!options.some(m=>(m.efforts??[]).some(e=>e!=='default'))?<p className="notice">{catalog?.capability_source==='sdk_missing'?'尚未安装官方模型能力 SDK。':catalog?.capability_source==='sdk'?'官方 SDK 未报告可选推理档位。':'模型能力探测未取得档位（'+(catalog?.capability_source??'未知')+'）。'} 请检查官方 /model 参数面板；不会虚构档位。</p>:<p className="muted">仅列出当前模型真实返回的档位；无档位时由模型自动决定。</p>}<small className="muted">AI 助手与智能录入共用模型；视频生成与微调共用视频模型。</small>
  </section>}
 </div>
}
