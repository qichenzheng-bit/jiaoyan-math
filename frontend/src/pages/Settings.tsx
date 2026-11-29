import { useEffect,useState,type FormEvent } from 'react'
import { api,PasswordSettings } from '../auth'
import {Icon} from '../components/Icon'
import {useWorkspaceBack,WorkspaceLink} from '../components/WorkspaceNavigation'
const sections=[{id:'model',name:'AI 模型配置',description:'默认模型与推理强度',icon:'spark',to:'/qoder?tab=models'},{id:'ai-account',name:'AI 账号管理',description:'授权、额度及签到',icon:'user',to:'/qoder?tab=accounts'},{id:'credits',name:'积分流水',description:'按业务查看 AI 实际消耗',icon:'info',to:'/qoder?tab=usage'},{id:'appearance',name:'外观与显示',description:'系统名称与主题',icon:'settings'},{id:'account',name:'账号与安全',description:'登录密码',icon:'user'},{id:'storage',name:'数据与存储',description:'自动备份及存储检查',icon:'files'},{id:'about',name:'关于系统',description:'系统版本与运行状态',icon:'info'}] as const
export type Preferences={display_name:string;theme:'light'|'dark'|'system'}
export const defaults:Preferences={display_name:'微光数学',theme:'light'}
type Status={version:string;release:string;disk:{total:number;free:number}|null}
type BackupRecord={state?:string;at?:string;commit?:string;entries?:number;error?:string;video_state?:string;snapshot_cipher_bytes?:number}
type BackupState={configured:boolean;timer_active:boolean;running:boolean;schedule:string;latest:BackupRecord|null;last_success:BackupRecord|null}
type Audit={id:number;action:string;created_at:number}
export default function Settings({preferences,onChange,onLogout}:{preferences:Preferences;onChange:(p:Preferences)=>void;onLogout:()=>void}){
  const [section,setSection]=useState('')
  const active=sections.find(s=>s.id===section)
  useWorkspaceBack(()=>{if(!section)return false;setSection('');return true},10)
  const [draft,setDraft]=useState(preferences)
  const [status,setStatus]=useState<Status>()
  const [backup,setBackup]=useState<BackupState>()
  const [orphanAudit,setOrphanAudit]=useState<{candidate_count:number;candidate_bytes:number}>()
  const [orphanBusy,setOrphanBusy]=useState(false)
  const [orphanError,setOrphanError]=useState("")
  const [backupError,setBackupError]=useState('')
  const [backupBusy,setBackupBusy]=useState(false)
  const [backupRequested,setBackupRequested]=useState(false)
  const [logs,setLogs]=useState<Audit[]>([])
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  useEffect(()=>{setDraft(preferences)},[preferences])
  useEffect(()=>{const c=new AbortController();Promise.all([api<Status>('/settings/status',{signal:c.signal}),api<Audit[]>('/settings/audit',{signal:c.signal})]).then(([s,a])=>{setStatus(s);setLogs(a)}).catch(e=>{if(!c.signal.aborted)setMessage(e.message)});return()=>c.abort()},[])
  useEffect(()=>{if(section!=='storage')return;let alive=true,active=false;const c=new AbortController()
    const load=async()=>{if(active)return;active=true;try{const value=await api<BackupState>('/settings/backup',{signal:c.signal});if(alive){setBackup(value);setBackupError('')}}catch(e){if(alive)setBackupError(e instanceof Error?e.message:'读取备份状态失败')}finally{active=false}}
    void load();const timer=window.setInterval(()=>void load(),5000)
    return()=>{alive=false;c.abort();window.clearInterval(timer)}
  },[section])
  async function auditStorage(){setOrphanBusy(true);setOrphanError("");try{setOrphanAudit(await api<{candidate_count:number;candidate_bytes:number}>("/settings/storage-audit"))}catch(e){setOrphanError(e instanceof Error?e.message:"检查失败")}finally{setOrphanBusy(false)}}
  async function requestBackup(){setBackupBusy(true);setBackupError('');setBackupRequested(false);try{await api('/settings/backup/run',{method:'POST'});setBackupRequested(true)}catch(e){setBackupError(e instanceof Error?e.message:'提交失败')}finally{setBackupBusy(false)}}
  async function save(e:FormEvent){e.preventDefault();setBusy(true);setMessage('')
    try{const p=await api<Preferences>('/settings',{method:'PUT',body:JSON.stringify(draft)});onChange(p);setMessage('已保存')}
    catch(e){setMessage(e instanceof Error?e.message:'保存失败')}finally{setBusy(false)}
  }
  const menu=<nav className="settings-new-menu" aria-label="设置分类">{sections.map(s=>{const content=<><span className="settings-icon"><Icon name={s.icon} size={21}/></span><span className="settings-menu-copy"><strong>{s.name}</strong><small>{s.description}</small></span><Icon name="chevron" size={16}/></>;return 'to' in s?<WorkspaceLink key={s.id} to={s.to} className="settings-menu-row">{content}</WorkspaceLink>:<button key={s.id} type="button" className="settings-menu-row" aria-pressed={section===s.id} onClick={()=>{setSection(s.id);setMessage('')}}>{content}</button>})}</nav>
  return <div className={'legacy-settings settings-new'+(section?' settings-subpage':'')}><aside className="settings-new-sidebar"><div className="settings-profile"><span className="settings-icon"><Icon name="user" size={24}/></span><span><strong>{preferences.display_name}</strong><small>管理员</small></span></div>{menu}<button className="settings-logout" onClick={onLogout}>退出登录</button><small className="settings-build">微光数学 · V1</small></aside><div className="settings-content">{!section?<section className="settings-desktop-welcome panel"><h2>系统设置</h2><p className="muted">选择左侧项目修改设置。</p></section>:<><div className="settings-subhead"><h2>{active?.name}</h2><button type="button" onClick={()=>setSection('')}>返回设置</button></div>{section==='appearance'&&<form id="settings-appearance" className="login-card" onSubmit={save}>
      <label>系统名称<input required maxLength={60} value={draft.display_name} onChange={e=>setDraft({...draft,display_name:e.target.value})}/></label>
      <label>主题<select value={draft.theme} onChange={e=>setDraft({...draft,theme:e.target.value as Preferences['theme']})}><option value="light">浅色 · 松石绿</option><option value="dark">深色模式</option><option value="system">跟随系统</option></select></label>
      <button disabled={busy}>保存设置</button>{message&&<p role="status">{message}</p>}
    </form>}
    {section==='account'&&<div id="settings-account"><PasswordSettings/></div>}
    {section==='storage'&&<section className="login-card" id="settings-storage"><h3>存储空间</h3><p>磁盘剩余：{status?.disk?(status.disk.free/1073741824).toFixed(1)+' GiB':'未配置'}</p>{status?.disk&&status.disk.free/status.disk.total<0.15&&<p role="alert">磁盘可用容量低于 15%，请检查资料和缓存。</p>}<button type="button" disabled={orphanBusy} onClick={()=>void auditStorage()}>{orphanBusy?"检查中":"检查异常残留文件"}</button>{orphanAudit&&<p>待人工核对：{orphanAudit.candidate_count} 项 · {(orphanAudit.candidate_bytes/1048576).toFixed(2)} MB（仅检查，不删除）</p>}{orphanError&&<p role="alert">{orphanError}</p>}<h3>数据备份与恢复</h3><p>计划：每天北京时间 24:00</p><p>自动备份：{!backup?'读取中':backup.timer_active?'已启用':backup.configured?'尚未启用定时器':'等待服务器管理员配置'}</p><p>最近状态：{backup?.running?'正在备份':backup?.latest?.state==='failed'?'失败':backup?.latest?.state==='success'?'成功':backup?.latest?.state==='unchanged'?'无变化，已核验':backup?.latest?.state==='running'?'等待确认':'尚无记录'}</p><p>最近成功：{backup?.last_success?.at?new Date(backup.last_success.at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}):'—'}</p>{backup?.last_success?.commit&&<p><a href={'https://github.com/qichenzheng-bit/jiaoyan-data/commit/'+backup.last_success.commit} target="_blank" rel="noreferrer">查看备份提交</a></p>}<button type="button" onClick={()=>void requestBackup()} disabled={!backup?.timer_active||backup.running||backupBusy}>立即备份</button>{backupRequested&&<p role="status">已提交，请查看最新备份状态。</p>}{(backupError||backup?.latest?.error)&&<p role="alert">{backupError||backup?.latest?.error}</p>}<p>视频备份：{backup?.last_success?.video_state==='included'?'已纳入私有仓库':backup?.last_success?.video_state==='stale'?'快照过期，保留上次视频备份':'未确认接入'}</p>{backup?.last_success?.snapshot_cipher_bytes!==undefined&&<p>当前加密快照：{(backup.last_success.snapshot_cipher_bytes/1073741824).toFixed(2)} GiB{backup.last_success.snapshot_cipher_bytes>=1073741824?'（注意仓库长期容量与单次推送限制）':''}</p>}<p className="muted">数据恢复需在独立空数据库演练，由服务器管理员执行。</p></section>}
    {section==='about'&&<section className="login-card" id="settings-audit"><p>系统名称：{preferences.display_name}</p><p>版本：{status?.version??'读取中'}</p><p>提交：{status?.release.slice(0,12)??'—'}</p><details><summary>最近操作</summary>{logs.length===0?<p>暂无记录</p>:<ul className="audit-list">{logs.map(l=><li key={l.id}>{new Date(l.created_at*1000).toLocaleString()} · {l.action}</li>)}</ul>}</details></section>}</>}
  </div></div>
}
