import {useEffect,useState} from 'react'
import {api} from '../auth'
import './CreditLedger.css'
const names:Record<string,string>={all:'全部业务',video_generate:'视频制作',video_edit:'视频微调',video_other:'视频其他调用',intake:'题目录入',knowledge:'知识单元录入',mixed_intake:'综合录入',chat:'AI 聊天/答疑',work:'AI 工作',vision:'图像识别'}
type Call={id:string;kind:string;model:string;effort:string;started:number;finished:number|null;state:string;credits:number|null}
type Group={group_id:string;kind:string;started:number;finished:number|null;calls:number;known_calls:number;known_credits:number|null;credits:number|null;running:number;unsuccessful:number;details:Call[]}
type Data={available:boolean;reason?:string;rows:Group[];total:number;known_credits:number|null;unknown_calls:number}
const fmt=(n:number|null|undefined)=>n==null?'未获取':n.toLocaleString('zh-CN',{maximumFractionDigits:4})+' 积分'
const date=(n:number)=>new Date(n*1000).toLocaleString('zh-CN',{hour12:false})
function since(period:string){const now=new Date();now.setHours(0,0,0,0);if(period==='all')return 0;if(period==='month')now.setDate(1);if(period==='week')now.setDate(now.getDate()-6);return Math.floor(now.getTime()/1000)}
export default function CreditLedger(){
 const [kind,setKind]=useState('all'),[period,setPeriod]=useState('month'),[page,setPage]=useState(0),[data,setData]=useState<Data>(),[error,setError]=useState(''),[refresh,setRefresh]=useState(0),[busy,setBusy]=useState(false)
 useEffect(()=>{let alive=true;const c=new AbortController();let pending=false
 const load=async()=>{if(pending)return;pending=true;setBusy(true);try{const result=await api<Data>('/qoder/credit-ledger?'+new URLSearchParams({kind,since:String(since(period)),offset:String(page*30)}),{signal:c.signal});if(alive){setData(result);setError('')}}catch(e){if(alive)setError(e instanceof Error?e.message:'读取流水失败')}finally{pending=false;if(alive)setBusy(false)}}
 setData(undefined);void load();const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void load()},15000);return()=>{alive=false;c.abort();window.clearInterval(timer)}
 },[kind,period,page,refresh])
 return <section className="panel credit-ledger"><div className="button-row"><h2>积分流水</h2><button type="button" disabled={busy} onClick={()=>setRefresh(v=>v+1)}>{busy?'读取中…':'刷新流水'}</button></div>
 <div className="credit-filters"><label>业务<select value={kind} onChange={e=>{setKind(e.target.value);setPage(0)}}>{Object.entries(names).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label><label>时间<select value={period} onChange={e=>{setPeriod(e.target.value);setPage(0)}}><option value="today">今天</option><option value="week">最近7天</option><option value="month">本月</option><option value="all">全部时间</option></select></label></div>
 {error&&<p role="alert" className="inline-error">{error}</p>}{data&&!data.available&&<p role="status">积分流水暂不可用，请升级或检查独立 Qoder 执行服务。</p>}
 {data?.available&&<><div className="credit-total"><small>筛选范围 · 已确认消耗</small><strong>{fmt(data.known_credits)}</strong><small>{data.total} 次业务操作{data.unknown_calls>0?' · '+data.unknown_calls+' 次调用积分未获取（不计入已确认合计）':''}</small></div>
 {data.rows.length===0&&<p className="muted">暂无流水。启用后新的 AI 调用将自动记录。</p>}
 {data.rows.map(row=><details className="credit-record" key={row.group_id}><summary><span><strong>{names[row.kind]??row.kind}</strong><small>{date(row.started)} · {row.calls} 次 AI 调用 · {row.running?'执行中':row.unsuccessful?'含失败/停止':'调用结束'}</small></span><strong className="credit-amount">{row.credits==null?(row.known_credits==null?'未获取':'已确认 '+fmt(row.known_credits)+' + 未知'):fmt(row.credits)}</strong></summary><div className="credit-detail"><small>业务编号：{row.group_id}</small>{row.details.map(call=><div key={call.id}><span>{call.model} · {call.effort}<small>{date(call.started)} · {call.state==='done'?'成功':call.state==='running'?'执行中':call.state==='stopped'?'停止':'失败'}</small></span><strong>{fmt(call.credits)}</strong></div>)}{row.calls>row.details.length&&<small>仅显示前 {row.details.length} 次调用，合计包含全部调用。</small>}</div></details>)}
 <div className="button-row"><button disabled={page===0||busy} onClick={()=>setPage(v=>v-1)}>上一页</button><small>第 {page+1} 页</small><button disabled={(page+1)*30>=data.total||busy} onClick={()=>setPage(v=>v+1)}>下一页</button></div></>}
 <p className="muted">根据 Qoder 官方返回的 Credits 记录；缺失值不估算为零。视频生成、微调及其内部修复按任务合并；这里只统计 AI 调用，不代表渲染状态。手动操作不产生积分流水。</p></section>
}
