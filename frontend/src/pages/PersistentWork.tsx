import {createPortal} from 'react-dom'
import {usePhoneLayout} from '../hooks/usePhoneLayout'
import {useEffect,useLayoutEffect,useRef,useState} from 'react'
import {useNavigate,useSearchParams} from 'react-router-dom'
import {api} from '../auth'
import {WorkspaceLink as Link,useWorkspaceGuard} from '../components/WorkspaceNavigation'
import {WorkspaceFeedback} from '../components/WorkspaceFeedback'
import {MathText} from '../components/MathText'
import {RichChat} from '../components/RichChat'
import {Icon} from '../components/Icon'
import ComposerInference from '../components/ComposerInference'
import {getModelCatalog,modelChoice,rememberModelChoice} from '../components/modelCatalog'
import {validModelChoice,type ModelCatalog,type ModelPreferences} from '../components/ReasoningEffort'
import {confirmAction} from '../components/WorkspaceConfirm'
import {AttachmentDialog,AttachmentMenu,AttachmentStrip,ResourceAttachmentPicker,type AttachmentItem} from '../components/ComposerAttachments'
import {OriginalPicker,type OriginalFile} from '../components/OriginalPicker'
type AgentPlan={action:'recognize'|'open_batch'|'organize'|'review'|'attach'|'clarify';file_id?:string;file_name?:string;batch_id?:string;job_id?:string;start?:number;end?:number;unit?:string;focus?:string;goal?:'recognition'|'review'|'document';match_fields?:string[];explanation:string;note?:string;references?:{id:string;name:string}[]}
type WorkflowProgress={stage:string;detail:string;goal?:string;material_id?:string;batch_id?:string;job_id?:string;document_id?:string;recognized?:number;total?:number;verified?:boolean;image_unit?:number;image_total?:number;image_completed?:number;image_review?:number;image_current?:number|null;reviewed?:number;item_count?:number;references?:{id:string;name:string;ready:boolean;available:boolean}[]}
type ToolStep={duration_ms?:number;step_index?:number;id:string;tool:string;state:string;detail:string;result?:unknown;args?:Record<string,unknown>}
type AgentRecord={native?:boolean;native_answer?:string;single_review?:boolean;outline?:string[];chat_session_id?:string;amendments?:{text:string;at:number}[];auto?:boolean;phase?:string;steps?:ToolStep[];id:string;instruction:string;model:string;effort:string;state:string;detail:string;plan?:AgentPlan;workflow?:WorkflowProgress;result?:{material_id:string;action:AgentPlan['action'];batch_id?:string;job_id?:string}}
type RecognitionPlan={file_id:string;file_name:string;start:number;end:number;batch_id?:string;blocked?:boolean;note:string;total_units:number|null;verified_units:number}
type Unit={unit:number;state:string;text?:string;method?:string;warnings?:string[];error?:string;image_total?:number;image_completed?:number;image_review?:number;image_current?:number|null}
type Batch={id:string;material_id:string;start:number;end:number;units:Unit[];verified:boolean;verified_text?:string;job_id?:string;job_state?:string;document_id?:string}
type Material={id:string;file:{id:string;name:string;media_type:string;archived?:boolean;purged_at?:number|null;purge_pending?:boolean};total_units:number|null;verified_units:number;next_unit:number;batches:Batch[]}
type Workspace={id:string;title:string;materials:Material[]}
const base=(id:string)=>'/workspaces/'+encodeURIComponent(id)
const batchText=(b:Batch)=>b.verified_text??b.units.filter(u=>u.state==='done').map(u=>'【原文位置 '+u.unit+'】\n'+u.text).join('\n\n')
function WorkflowStatus({progress:p,compact=false}:{progress:WorkflowProgress;compact?:boolean}){
 const done=[p.recognized!==undefined&&p.recognized===p.total,!!p.verified,!!p.job_id&&!['organizing','review_failed'].includes(p.stage),['document','registered'].includes(p.stage),p.stage==='registered']
 const names=['原文识别','人工核对','AI 整理','逐条审核与文档','正式入库']
 if(compact){const extracted=['review','document','registered'].includes(p.stage);return <div className="agent-workflow phone-work-progress" aria-label="实际工作进度"><strong>{extracted?'资料整理完成':p.stage==='organizing'?'正在提取题目':p.stage==='recognizing'?'正在识别资料':'工作进度'}</strong><p role="status">{p.detail}</p>{p.total!==undefined&&<div className="agent-progress"><progress max={p.total||1} value={p.recognized??0}/><small>已识别 {p.recognized??0}/{p.total}</small></div>}{extracted&&p.item_count!==undefined&&<div className="phone-work-counts">{[[p.item_count,'已提取条目'],[p.reviewed??0,'已审核'],[Math.max(0,p.item_count-(p.reviewed??0)),'待审核']].map(([n,label])=><div key={label}><strong>{n}</strong><small>{label}</small></div>)}</div>}<details><summary>查看执行详情</summary><ol>{['理解要求','识别与提取','逐题审核','正式入库'].map((label,i)=><li key={label}><Icon name={(i===0||i===1&&extracted||i===2&&['document','registered'].includes(p.stage)||i===3&&p.stage==='registered')?'check':'clock'} size={15}/><span>{label}</span></li>)}</ol></details></div>}
 return <div className="agent-workflow" aria-label="实际工作进度"><strong>实际工作进度</strong><p role="status">{p.detail}</p>{p.total!==undefined&&<div className="agent-progress"><progress max={p.total||1} value={p.recognized??0}/><small>已识别 {p.recognized??0}/{p.total}</small></div>}{p.image_total!==undefined&&<div className="agent-progress"><progress max={p.image_total||1} value={(p.image_completed??0)+(p.image_review??0)}/><small>第 {p.image_unit} 段：图片 {p.image_completed??0}/{p.image_total} 已识别{p.image_review?'，'+p.image_review+' 张待人工核对':''}</small></div>}<ol>{names.map((name,i)=><li key={name} data-complete={!!done[i]}><Icon name={done[i]?'check':'circle'} size={15}/><span>{name}</span><small>{done[i]?'完成':i===2&&p.stage==='organizing'?'进行中':i===3&&p.stage==='review'?((p.reviewed??0)+'/'+(p.item_count??0)+' 已审核'):'待处理'}</small></li>)}</ol>{!!p.references?.length&&<details><summary>参考资料准备情况</summary>{p.references.map(r=><p key={r.id}><MathText compact content={r.name}/> · {!r.available?'原件不可用':r.ready?'已有核对批次，可匹配':'待识别与核对'}</p>)}</details>}</div>
}
const toolNames:Record<string,string>={intake_status:'查询审核草稿',native_batch_context:'读取已有批次',native_read_detail:'读取业务详情',native_page:'读取原图或正文',native_workspace:'读取当前工作资料',native_attach:'关联原始资料',native_intake_review:'生成题目审核草稿',native_text_review:'生成文字审核草稿',plan:"建立任务安排",cover_create:'生成封面草稿',formula_search:'公式结构检索',question_search:'检索题库',knowledge_search:'检索知识单元',tag_search:'检索知识标签',source_search:'查询来源',source_statistics:'统计知识标签',original_search:'查找原始资料',resource_read:'读取资源',resource_methods:'读取解法',source_questions:'读取来源题目',document_search:'查询教学资料',document_read:'读取文档',selection_create:'创建教学资料',book_create:'创建教材',chapter_create:'创建章节',document_patch:'局部修改文档',layout_read:'读取排版配置',layout_update:'修改排版配置',template_search:'读取排版模板',video_create:'创建视频项目',video_generate:'提交视频生成',video_render:'提交渲染',video_read:'读取视频状态',video_edit:'提交视频微调',describe_tool:'读取工具参数',decision:'检查执行指令'}
function StepResults({steps,workspace}:{steps:ToolStep[];workspace:string}){
 return <div className="agent-workflow" aria-label="工具执行记录"><strong>工作步骤 · {steps.filter(x=>x.state==='done'&&!['describe_tool','plan'].includes(x.tool)).length}/{steps.filter(x=>!['describe_tool','plan'].includes(x.tool)).length}</strong><ol>{steps.filter(x=>!['describe_tool','plan'].includes(x.tool)).map(s=>{
 const result=s.result&&typeof s.result==='object'&&!Array.isArray(s.result)?s.result as Record<string,unknown>:undefined
 const id=typeof result?.id==='string'?result.id:'',kind=String(result?.kind??'')
 const href=id&&s.tool==='cover_create'?'/covers?draft='+encodeURIComponent(id):id&&['selection_create','book_create','chapter_create','document_patch','document_read'].includes(s.tool)?('/'+(kind==='paper'?'papers':kind==='textbook'?'textbooks':'handouts')+'?doc='+encodeURIComponent(id)):id&&s.tool==='video_create'?'/videos?project='+encodeURIComponent(id):id&&['intake_text','native_intake_review','native_text_review'].includes(s.tool)?'/work?job='+encodeURIComponent(id)+'&review=1&fromWorkspace='+encodeURIComponent(workspace):''
 const rows=Array.isArray(s.result)?s.result:Array.isArray(result?.items)?result.items:[]
 return <li key={s.id} data-complete={s.state==='done'}><Icon name={s.state==='done'?'check':'circle'} size={15}/><div><details><summary>{toolNames[s.tool]??s.tool} · {s.state==='done'?'完成':s.state==='failed'?'失败':'执行中'}</summary><MathText content={s.detail}/>{typeof result?.total==='number'&&<small>实际查询：{result.total} 条</small>}{rows.slice(0,10).map((v,i)=>{const row=v&&typeof v==='object'?v as Record<string,unknown>:null;return row?<div key={String(row.id??i)}><MathText compact content={String(row.title??row.name??row.code??'记录')}/>{typeof row.question_count==='number'&&<small> · {row.question_count} 道</small>}</div>:null})}{result?.truncated===true&&<small>仅展示部分查询结果</small>}{href&&<Link to={href}>打开实际成果</Link>}</details></div></li>
 })}</ol></div>
}
const reviewTools=new Set(['native_intake_review','native_text_review','intake_text'])
function ReviewArtifacts({record,workspace}:{record:AgentRecord;workspace:string}){
 const drafts=new Map<string,number|undefined>()
 for(const step of record.steps??[]){
  if(step.state!=='done'||!reviewTools.has(step.tool)||!step.result||typeof step.result!=='object')continue
  const data=step.result as Record<string,unknown>
  if(typeof data.id==='string'&&data.id)drafts.set(data.id,typeof data.item_count==='number'?data.item_count:undefined)
 }
 const workflowJob=record.workflow?.stage==='review'?record.workflow.job_id??record.result?.job_id:record.result?.action==='review'?record.result.job_id:undefined
 if(workflowJob&&!drafts.has(workflowJob))drafts.set(workflowJob,record.workflow?.item_count)
 if(!drafts.size)return null
 return <div className="phone-agent-results" aria-label="已生成审核成果">{Array.from(drafts.entries()).map(([job,count],i)=><Link key={job} className="phone-agent-artifact" to={'/work?job='+encodeURIComponent(job)+'&review=1&fromWorkspace='+encodeURIComponent(workspace)}><Icon name="files" size={20}/><span><strong>打开题目审核{drafts.size>1?' · 第 '+(i+1)+' 批':''}</strong><small>{typeof count==='number'?count+' 个条目 · ':''}已生成审核草稿</small></span><Icon name="chevron" size={16}/></Link>)}</div>
}
function PhoneSteps({steps,running}:{steps:ToolStep[];running:boolean}){
 const visible=steps.filter(s=>!['describe_tool','plan'].includes(s.tool))
 const groups=new Map<string,ToolStep[]>()
 for(const step of visible){const group=groups.get(step.tool)??[];group.push(step);groups.set(step.tool,group)}
 const failures=visible.filter(s=>s.state==='failed')
 const pageCount=new Set(visible.filter(s=>s.tool==='native_page'&&s.state==='done'&&s.result&&typeof s.result==='object'&&(s.result as Record<string,unknown>).image_index==null).map(s=>{const r=s.result as Record<string,unknown>;return String(r.file_id)+':'+String(r.page)})).size
 const current=[...visible].reverse().find(s=>['running','queued'].includes(s.state))
 const label=running?(failures.length?'正在处理异常':current?toolNames[current.tool]??'正在执行业务操作':visible.length?'等待 AI 返回下一步':'正在理解录入要求'):failures.length?'存在未完成操作':'工作记录'
 return <div className="phone-agent-results"><details className="phone-agent-trace"><summary>{running?<span className="phone-work-spinner" aria-hidden="true"/>:<Icon name={failures.length?'more':'check'} size={16}/>}<span>{label}{pageCount?' · 已读取 '+pageCount+' 页或段':''}</span><Icon name="chevron-down" size={13}/></summary><div className="phone-agent-groups">{Array.from(groups.entries()).map(([tool,rows])=>{const failed=rows.filter(x=>x.state==='failed'),active=rows.some(x=>['running','queued'].includes(x.state));return <details key={tool}><summary>{active?<span className="phone-work-spinner small" aria-hidden="true"/>:<Icon name={failed.length?'more':'check'} size={14}/>}<span>{toolNames[tool]??'业务操作'}{rows.length>1?' × '+rows.length:''}</span><small>{failed.length?(running?'待处理':'未完成'):active?'执行中':'已完成'}</small></summary>{rows.map((x,i)=><div className="phone-agent-entry" key={x.id}><span>{i+1}. {x.state==='recovered'?'已恢复':x.state==='failed'?'未完成':x.state==='done'?'完成':'执行中'}{x.duration_ms!==undefined?' · '+(x.duration_ms/1000).toFixed(1)+'秒':''}</span>{x.state==='failed'&&<MathText content={x.detail}/>}</div>)}</details>})}</div></details></div>
}
function phoneReply(content:string){
 // Hide only standalone internal bookkeeping fields; preserve mathematical content.
 return content.split('\n').filter(line=>!/^\s*[-*]?\s*(?:\*\*)?(?:任务ID|批次ID|任务 ID|批次 ID)\s*[:：]/i.test(line)).join('\n').replace(/\breview_note\b/g,'审核备注')
}
function WordOriginal({workspace,material,unit}:{workspace:string;material:string;unit:number}){
 const prefix=base(workspace)+'/materials/'+encodeURIComponent(material),[value,setValue]=useState<{text:string;images:{index:number;media_type:string}[];warnings:string[]}>(),[error,setError]=useState(''),[imagePage,setImagePage]=useState(0)
 useEffect(()=>{const c=new AbortController();setValue(undefined);setError('');api<{text:string;images:{index:number;media_type:string}[];warnings:string[]}>(prefix+'/word-block?unit='+unit,{signal:c.signal}).then(v=>{if(!c.signal.aborted)setValue(v)}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[prefix,unit])
 return <div className="persistent-page"><small>Word 原始正文与内嵌图片（原版式请下载原件核对）</small>{error?<p role="alert">{error}</p>:!value?<p role="status">读取原始段落…</p>:<><MathText content={value.text}/>{value.images.slice(imagePage*12,(imagePage+1)*12).map(img=><figure key={img.index}><figcaption>Word原图 {img.index}</figcaption><img loading="lazy" src={'/api'+prefix+'/word-image?'+new URLSearchParams({unit:String(unit),index:String(img.index)})} alt={'Word原图 '+img.index}/></figure>)}{value.images.length>12&&<div className="button-row"><button disabled={imagePage===0} onClick={()=>setImagePage(p=>p-1)}>上一组</button><small>第 {imagePage+1}/{Math.ceil(value.images.length/12)} 组 · 共 {value.images.length} 张原图</small><button disabled={(imagePage+1)*12>=value.images.length} onClick={()=>setImagePage(p=>p+1)}>下一组</button></div>}{value.warnings.map((w,i)=><small className="muted" key={i}>{w}</small>)}</>}</div>
}
export default function PersistentWork({id}:{id:string}){
 const phone=usePhoneLayout()
 const [resumeParams]=useSearchParams(),resumeMaterial=resumeParams.get('material'),resumeBatch=resumeParams.get('batch')
 const navigate=useNavigate(),[work,setWork]=useState<Workspace>(),[title,setTitle]=useState(''),[selected,setSelected]=useState(''),[active,setActive]=useState<Batch>(),[text,setText]=useState(''),[baseline,setBaseline]=useState(''),[start,setStart]=useState(1),[end,setEnd]=useState(10),[page,setPage]=useState(1),[busy,setBusy]=useState(false),[error,setError]=useState(''),[loading,setLoading]=useState(id!=='new'),[command,setCommand]=useState(''),[catalog,setCatalog]=useState<ModelCatalog>(),[model,setModel]=useState('Auto'),[effort,setEffort]=useState('default'),[zoom,setZoom]=useState(false),[picker,setPicker]=useState(false),[adding,setAdding]=useState(false),[plans,setPlans]=useState<RecognitionPlan[]>([]),[planMore,setPlanMore]=useState(false),[agent,setAgent]=useState<AgentRecord|null>(null),[agentError,setAgentError]=useState(''),[agentFocus,setAgentFocus]=useState('mixed'),[history,setHistory]=useState<AgentRecord[]>([]),[historyError,setHistoryError]=useState(''),[historyAttempt,setHistoryAttempt]=useState(0),[manualOpen,setManualOpen]=useState(false),[jump,setJump]=useState(false),[resourcePicker,setResourcePicker]=useState<'question'|'knowledge'>()
 useEffect(()=>{const update=(e:Event)=>{const v=(e as CustomEvent<{kind:string;id:string;title:string}>).detail;if(v?.kind==='workspace'&&v.id===id)setWork(w=>w?{...w,title:v.title}:w)};window.addEventListener('wg-work-title-updated',update);return()=>window.removeEventListener('wg-work-title-updated',update)},[id])
 useEffect(()=>{const open=()=>setManualOpen(true);window.addEventListener('wg-work-material-open',open);return()=>window.removeEventListener('wg-work-material-open',open)},[])
 const [processing,setProcessing]=useState(false)
 const [pendingAttachments,setPendingAttachments]=useState<AttachmentItem[]>([])
 const preparedAttachments=useRef<{key:string;selectedId:string}|null>(null)
 const attachmentSerial=useRef(0)
 const hasPendingAttachments=pendingAttachments.length>0
 const canCompose=Boolean(command.trim()||hasPendingAttachments)
 const pauseBatch=useRef(false),materialSheet=useRef<HTMLDialogElement>(null)
 const [rawEditing,setRawEditing]=useState(false)
 useEffect(()=>{if(phone&&manualOpen&&materialSheet.current&&!materialSheet.current.open)materialSheet.current.showModal()},[phone,manualOpen])
 const plus=useRef<HTMLButtonElement>(null),inFlight=useRef(false),upload=useRef<HTMLInputElement>(null),scroll=useRef<HTMLDivElement>(null),thread=useRef<HTMLDivElement>(null),nearBottom=useRef(true),composer=useRef<HTMLTextAreaElement>(null),activeMaterial=work?.materials.find(m=>m.id===selected)
 const unitName=activeMaterial?.file.media_type==='application/pdf'?'页':activeMaterial?.file.media_type.includes('wordprocessingml')?'段':'份'
 const max=unitName==='页'?10:unitName==='段'?100:1
 async function refreshAgent(){try{setAgent(await api<AgentRecord|null>(base(id)+'/agent'));setAgentError('')}catch(e){setAgentError(e instanceof Error?e.message:'工作进度读取失败')}}
 async function refresh(){const w=await api<Workspace>(base(id));setWork(w);await refreshAgent();return w}
 const jobUrl=(job:string,review=false)=>'/work?job='+encodeURIComponent(job)+(review?'&review=1':'')+'&fromWorkspace='+encodeURIComponent(id)
 useEffect(()=>{if(id==='new')return;const c=new AbortController();setLoading(true);api<Workspace>(base(id),{signal:c.signal}).then(async w=>{if(c.signal.aborted)return;setWork(w);if(w.materials.length){const m=w.materials.find(m=>m.id===resumeMaterial)??w.materials[0];setSelected(m.id);range(m);if(resumeMaterial)setManualOpen(true);if(resumeBatch&&m.batches.some(b=>b.id===resumeBatch)){const b=await api<Batch>(base(id)+'/batches/'+encodeURIComponent(resumeBatch),{signal:c.signal});if(!c.signal.aborted)show(b)}}}).catch(e=>{if(!c.signal.aborted)setError(e.message)}).finally(()=>{if(!c.signal.aborted)setLoading(false)});return()=>c.abort()},[id,resumeMaterial,resumeBatch])
 useEffect(()=>{const c=new AbortController();Promise.all([getModelCatalog(),api<ModelPreferences>('/qoder/preferences',{signal:c.signal})]).then(([m,p])=>{if(c.signal.aborted)return;setCatalog(m);const saved=modelChoice('work',p.model,p.effort??'default');setModel(saved.model);setEffort(saved.effort)}).catch(()=>{});return()=>c.abort()},[])
 useEffect(()=>{if(id==='new')return;const ctrl=new AbortController();api<AgentRecord|null>(base(id)+'/agent',{signal:ctrl.signal}).then(r=>{if(!ctrl.signal.aborted)setAgent(r)}).catch(e=>{if(!ctrl.signal.aborted)setAgentError(e.message)});return()=>ctrl.abort()},[id])
 useEffect(()=>{if(!agent||!(agent.state==='running'||agent.auto&&['ready','confirmed','dispatched'].includes(agent.state)))return;const ctrl=new AbortController();let fetching=false;const tick=()=>{if(fetching)return;fetching=true;api<AgentRecord|null>(base(id)+'/agent',{signal:ctrl.signal}).then(r=>{if(!ctrl.signal.aborted){setAgent(r);setAgentError('')}}).catch(e=>{if(!ctrl.signal.aborted)setAgentError(e.message)}).finally(()=>{fetching=false})};const t=window.setInterval(tick,1500);return()=>{clearInterval(t);ctrl.abort()}},[id,agent?.id,agent?.state])
 useEffect(()=>{if(id==='new')return;const ctrl=new AbortController();api<AgentRecord[]>(base(id)+'/agent/history',{signal:ctrl.signal}).then(rows=>{if(!ctrl.signal.aborted){setHistory(rows);setHistoryError('')}}).catch(e=>{if(!ctrl.signal.aborted)setHistoryError(e.message)});return()=>ctrl.abort()},[id,agent?.id,agent?.state,historyAttempt])
 useLayoutEffect(()=>{const el=scroll.current,body=thread.current;if(!el||!body)return;const follow=()=>{if(nearBottom.current){el.scrollTop=el.scrollHeight;setJump(false)}};follow();const observer=new ResizeObserver(follow);observer.observe(body);observer.observe(el);return()=>observer.disconnect()},[work?.id])
 function followLatest(){nearBottom.current=true;const el=scroll.current;if(el)el.scrollTop=el.scrollHeight;setJump(false)}
 useEffect(()=>{if(!adding)return;const close=(e:KeyboardEvent)=>{if(e.key==='Escape')setAdding(false)};document.addEventListener('keydown',close);return()=>document.removeEventListener('keydown',close)},[adding])
 useWorkspaceGuard({busy,dirty:text!==baseline||!!command.trim()||hasPendingAttachments,message:'当前原文或工作要求尚未保存，确认离开？'})
 async function act(fn:()=>Promise<void>){if(inFlight.current)return;inFlight.current=true;setBusy(true);setError('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'操作失败')}finally{inFlight.current=false;setBusy(false)}}
 function range(m:Material){setAgentFocus('mixed');const n=m.next_unit,limit=m.file.media_type==='application/pdf'?10:m.file.media_type.includes('wordprocessingml')?10:1;setStart(n);setEnd(Math.min(m.total_units??10000,n+limit-1,...m.batches.filter(b=>b.start>n).map(b=>b.start-1)));setPage(n);setActive(undefined);setText('');setBaseline('')}
 async function choose(m:Material){if(text!==baseline&&!await confirmAction('当前原文修改尚未确认，切换后将丢失修改。'))return;setSelected(m.id);range(m);setManualOpen(true)}
 function show(b:Batch){setRawEditing(false);setManualOpen(true);setActive(b);const t=batchText(b);setText(t);setBaseline(t);setPage(b.start)}
 async function open(b:Batch){if(text!==baseline&&!await confirmAction('当前原文修改尚未确认，切换批次？'))return;await act(async()=>show(await api<Batch>(base(id)+'/batches/'+b.id)))}
 async function process(b:Batch){
   show(b);pauseBatch.current=false;setProcessing(true)
   const signature=(batch:Batch)=>JSON.stringify(batch.units.map(u=>[u.unit,u.state,u.image_completed,u.image_review,u.image_current]))
   try{
     while(!pauseBatch.current&&b.units.filter(u=>u.state==='done').length<b.end-b.start+1){
       const before=signature(b)
       b=await api<Batch>(base(id)+'/batches/'+b.id+'/step'+('?'+new URLSearchParams({model,effort})),{method:'POST'})
       show(b)
       const pending=b.units.find(u=>u.state==='partial'||u.state==='failed')
       if(pending)setPage(pending.unit)
       if(b.units.some(u=>u.state==='failed'))break
       if(before===signature(b))throw new Error('识别进度未变化，已暂停，请重新打开本批')
     }
     await refresh()
   }finally{setProcessing(false)}
 }
 async function deferWordImage(b:Batch){
   if(!await confirmAction('仅将当前失败的图片标记为人工核对，其他图片继续识别。确认后仍需对照原图补充正文。','人工核对当前图片','确认'))return
   const result=await api<Batch>(base(id)+'/batches/'+b.id+'/step?manual_review=true',{method:'POST'})
   await process(result)
 }
 async function createBatch(){if(!activeMaterial)return;if(text!==baseline&&!await confirmAction('当前原文修改尚未确认，继续？'))return;await act(async()=>{const b=await api<Batch>(base(id)+'/materials/'+activeMaterial.id+'/batches',{method:'POST',body:JSON.stringify({start,end})});await process(b)})}
 async function linkAttachments(items:AttachmentItem[]){
   const ids:string[]=[]
   for(const item of items){
     if(item.id){ids.push(item.id);continue}
     if(!item.file)throw Error('附件不可用：'+item.name)
     const r=await fetch('/api/files?name='+encodeURIComponent(item.name),{method:'POST',body:item.file,credentials:'same-origin'})
     if(!r.ok)throw Error(item.name+' 上传失败：'+r.status)
     const fid=(await r.json()).id as string
     ids.push(fid)
     setPendingAttachments(prev=>prev.map(f=>f.key===item.key?{...f,id:fid}:f))
   }
   const w=await api<Workspace>(base(id)+'/materials',{method:'POST',body:JSON.stringify({file_ids:ids,image_sequence:ids.length>1&&items.every(f=>f.media_type?.startsWith('image/')||/\.(png|jpe?g|webp|gif)$/i.test(f.name))})})
   setWork(w)
   const sequence=w.materials.find(m=>m.id===(w as Workspace & {sequence_material_id?:string}).sequence_material_id)
   const next=sequence??w.materials.find(m=>m.file.id===ids[ids.length-1])
   if(next&&text===baseline){setSelected(next.id);range(next)}
   window.dispatchEvent(new Event('wg-recent-changed'))
   return next?.id??selected
 }
 function stageAttachments(items:AttachmentItem[]){
   const unique=items.filter(f=>!pendingAttachments.some(p=>p.key===f.key))
   if(pendingAttachments.length+unique.length>20){setError('每次最多发送20份资料，请分次添加。');return}
   setError('');setPendingAttachments(prev=>[...prev,...unique]);preparedAttachments.current=null
 }
 async function add(files:FileList|null){
   if(!files?.length||inFlight.current)return
   const list=Array.from(files)
   if(list.length>20){setError('每次最多上传20份文件，请分次添加。');return}
   if(list.some(f=>f.size>200*1024*1024)){setError('单文件不能超过200 MB');return}
   const items=list.map(file=>({key:'work-upload-'+(++attachmentSerial.current),name:file.name,media_type:file.type,file}))
   if(manualOpen){await act(async()=>{await linkAttachments(items)});return}
   stageAttachments(items)
 }
 async function attachLibrary(ids:string[],files:OriginalFile[]){
   const items=files.filter(f=>ids.includes(f.id)).map(f=>({key:'library-'+f.id,id:f.id,name:f.name,media_type:f.media_type}))
   if(manualOpen){await act(async()=>{await linkAttachments(items);setPicker(false);setAdding(false)});return}
   stageAttachments(items);setPicker(false);setAdding(false)
 }
 function removePendingAttachment(key:string){if(busy)return;setPendingAttachments(prev=>prev.filter(f=>f.key!==key));preparedAttachments.current=null}
 async function askAgent(){
   if(busy||!canCompose||agent?.state==='running'&&!agent.auto||!validModelChoice(catalog,model,effort))return
   if(!agent?.auto&&['ready','confirmed'].includes(agent?.state??'')&&!await confirmAction('上一计划尚未执行，发送新要求后原计划将成为历史记录。继续？'))return
   const instruction=command.trim()||('请读取本次新增资料（'+pendingAttachments.map(f=>f.name).join('、').slice(0,1600)+'），结合前文继续当前工作，不要重复处理已完成的内容。')
   nearBottom.current=true;setAgentError('');setPlans([]);setAdding(false)
   await act(async()=>{
     let selectedId=selected
     if(pendingAttachments.length){
       const key=pendingAttachments.map(f=>f.key).join('|')
       if(preparedAttachments.current?.key===key)selectedId=preparedAttachments.current.selectedId
       else{selectedId=await linkAttachments(pendingAttachments);preparedAttachments.current={key,selectedId}}
     }
     const r=await api<AgentRecord>(base(id)+'/agent',{method:'POST',body:JSON.stringify({instruction,model,effort,selected_id:selectedId||null,single_review:true})})
     if(agent&&agent.id!==r.id)setHistory(rows=>rows.some(old=>old.id===agent.id)?rows.map(old=>old.id===agent.id?agent:old):[...rows,agent])
    setAgent(r);setCommand('');setPendingAttachments([]);preparedAttachments.current=null;if(text===baseline)setManualOpen(false)
   })
 }
 async function retryAgent(){if(!agent)return;await act(async()=>{setAgent(await api<AgentRecord>(base(id)+'/agent/retry',{method:'POST',body:JSON.stringify({plan_id:agent.id})}))})}
 async function cancelAgent(){if(!agent)return;await act(async()=>{setAgent(await api<AgentRecord>(base(id)+'/agent/cancel',{method:'POST',body:JSON.stringify({plan_id:agent.id})}))})}
 async function executeAgent(){if(!agent||!agent.plan)return;if(text!==baseline&&!await confirmAction('当前原文修改尚未确认，切换会丢失修改。继续？'))return;await act(async()=>{
 let r=agent
 if(r.state==='ready'){r=await api<AgentRecord>(base(id)+'/agent/confirm',{method:'POST',body:JSON.stringify({plan_id:r.id})});setAgent(r)}
 if(r.state==='confirmed'){r=await api<AgentRecord>(base(id)+'/agent/dispatch',{method:'POST',body:JSON.stringify({plan_id:r.id})});setAgent(r)}
 const p=r.plan,result=r.result;if(!p||!result)throw Error('执行记录缺失，请刷新工作记录')
 const w=await refresh();const m=w.materials.find(x=>x.id===result.material_id);if(!m)throw Error('资料不可用');setSelected(m.id);range(m);setAgentFocus(p.focus??'mixed');setManualOpen(true)
 if(result.action==='attach')return
 const latestJob=r.workflow?.job_id??result.job_id
 if(latestJob){window.dispatchEvent(new Event('wg-recent-changed'));navigate(jobUrl(latestJob,r.workflow?.stage==='review'));return}
 if(!result.batch_id)throw Error('执行记录缺少识别批次')
 const b=await api<Batch>(base(id)+'/batches/'+result.batch_id);setStart(b.start);setEnd(b.end);show(b)
 if(!agent.auto&&result.action==='recognize'&&!b.verified&&!m.file.archived)await process(b)
 })}
 async function advanceAgent(){if(!agent||agent.workflow?.stage!=='organize')return;if(text!==baseline&&!await confirmAction('当前有未确认的原文修改，继续会离开该页面。继续？'))return;await act(async()=>{const r=await api<AgentRecord>(base(id)+'/agent/advance',{method:'POST',body:JSON.stringify({plan_id:agent.id})});setAgent(r);const job=r.workflow?.job_id??r.result?.job_id;if(!job)throw Error('未返回整理任务');window.dispatchEvent(new Event('wg-recent-changed'));navigate(jobUrl(job))})}
 async function planCommand(){if(!work||!command.trim())return;setPlans([]);setPlanMore(false);await act(async()=>{const p=await api<{candidates:RecognitionPlan[];more:boolean}>(base(id)+'/recognition-plan?'+new URLSearchParams({instruction:command.trim(),...(selected?{selected_id:selected}:{})}));setPlans(p.candidates);setPlanMore(p.more);if(!p.candidates.length)throw Error('未找到匹配的PDF，请指定资料名称或从资料库选择。')})}
 async function usePlan(p:RecognitionPlan){if(p.blocked)return;if(text!==baseline&&!await confirmAction('当前原文尚未确认，切换资料？'))return;await act(async()=>{const w=await api<Workspace>(base(id)+'/materials',{method:'POST',body:JSON.stringify({file_ids:[p.file_id]})});setWork(w);const m=w.materials.find(x=>x.file.id===p.file_id);if(!m||m.file.archived)throw Error('资料不可用');setSelected(m.id);range(m);setManualOpen(true);if(p.batch_id)show(await api<Batch>(base(id)+'/batches/'+p.batch_id));else{setStart(p.start);setEnd(p.end);setPage(p.start)}setPlans([]);setCommand('')})}
 if(id==='new')return <section className="persistent-work"><h1>新建持续资料工作</h1><p className="muted">原始文件、识别范围和核对进度将保存到服务器。</p><form onSubmit={e=>{e.preventDefault();void act(async()=>{const s=await api<{id:string}>('/workspaces',{method:'POST',body:JSON.stringify({title})});window.dispatchEvent(new Event('wg-recent-changed'));navigate('/work?workspace='+s.id,{replace:true})})}}><label>工作名称<input value={title} maxLength={200} required onChange={e=>setTitle(e.target.value)}/></label><button className="primary" disabled={busy||!title.trim()}>创建工作</button></form>{error&&<p role="alert">{error}</p>}<Link to="/work">返回工作首页</Link></section>
 if(!work)return <WorkspaceFeedback state={loading?'loading':'error'} title={loading?'读取工作记录…':'读取失败'} detail={error} onRetry={()=>void act(async()=>{await refresh()})}/>
 const complete=active&&active.units.filter(u=>u.state==='done').length===active.end-active.start+1
 const pdf=activeMaterial?.file.media_type==='application/pdf',image=activeMaterial?.file.media_type.startsWith('image/'),word=activeMaterial?.file.media_type.includes('wordprocessingml')
 return <section className="persistent-work agent-conversation" data-chat-layout="v3"><header className="agent-conversation-head"><h1><MathText compact content={work.title}/></h1><button type="button" disabled={busy} aria-expanded={manualOpen} onClick={()=>{setManualOpen(v=>!v);if(!manualOpen)void refresh().catch(e=>setError(e.message))}}><Icon name="files" size={17}/> <span>资料与识别</span> <small>{work.materials.length}</small></button></header>
 <div className="agent-workspace-body" data-panel-open={manualOpen}>
 <div className="agent-chat-column">
 <div className="agent-conversation-scroll" ref={scroll} onScroll={()=>{const el=scroll.current;if(el){nearBottom.current=el.scrollHeight-el.scrollTop-el.clientHeight<100;setJump(!nearBottom.current)}}}><div className="agent-conversation-thread" ref={thread}>
 {historyError&&<p role="alert">历史记录读取失败：{historyError} <button onClick={()=>setHistoryAttempt(v=>v+1)}>重试</button></p>}
 {history.filter(r=>r.id!==agent?.id).map(r=><div key={r.id} className="agent-turn"><div className="agent-user-message"><MathText content={r.instruction}/></div><div className="agent-assistant-message"><small className="muted">{r.model} · {r.effort} · 历史计划</small><ReviewArtifacts record={r} workspace={id}/><details className="agent-historical"><summary>{r.detail}</summary>{r.plan&&<><MathText content={r.plan.explanation}/>{r.plan.file_name&&<small>{r.plan.file_name}{r.plan.start!==undefined?' · '+r.plan.start+'–'+r.plan.end+' '+r.plan.unit:''}</small>}</>}{!!r.steps?.length&&<StepResults steps={r.steps} workspace={id}/>} {r.result?.job_id&&<Link to={jobUrl(r.result.job_id)}>查看原整理任务</Link>}<small>历史计划不可重复执行，已生成的审核成果可继续打开。</small></details></div></div>)}
 {agentError&&<p role="alert">{agentError} <button disabled={busy} onClick={()=>void refreshAgent()}>重试</button></p>}
 {!agent&&!history.length&&<div className="agent-empty"><h2>今天需要完成什么工作？</h2><p className="muted">直接描述工作要求，AI 会理解要求、建立任务步骤并直接执行。</p><div className="button-row"><button disabled={busy} onClick={()=>{setPicker(true);setAdding(false)}}>从资料库选择</button><button disabled={busy} onClick={()=>upload.current?.click()}>上传资料</button></div></div>}
 {agent&&<div className="agent-turn"><div className="agent-user-message">{phone&&work.materials.length>0&&<AttachmentStrip items={work.materials.filter(m=>!m.file.archived).map(m=>({key:m.id,id:m.file.id,name:m.file.name,media_type:m.file.media_type}))}/>}<MathText content={agent.instruction}/>{agent.chat_session_id&&<Link to={'/chat?session='+encodeURIComponent(agent.chat_session_id)}>查看关联聊天</Link>}{agent.amendments?.map((a,i)=><div key={i}><small>追加要求</small><MathText content={a.text}/></div>)}</div><section className="agent-assistant-message" aria-label="AI工作计划"><strong className={phone&&agent.state==="running"?"phone-work-running-title":undefined}>{phone&&agent.state==="running"&&<span className="phone-work-spinner" aria-hidden="true"/>}{agent.state==="running"?(phone?'正在执行工作':'AI 正在理解'):agent.state==="clarify"?"需要进一步确认":agent.state==="failed"?"工作未完成":agent.state==="cancelled"?"工作已停止":agent.state==="done"?"工作完成":"AI 工作计划"}</strong><small className="muted" role="status">{phone?(agent.state==='failed'?'部分工作未完成，已保留成果':agent.state==='running'?'':agent.state==='done'?'':agent.detail):`${agent.model} · ${agent.effort} · ${agent.detail}`}</small>{agent.native_answer&&(phone?<RichChat content={phoneReply(agent.native_answer)} complete={agent.state!=='running'}/>:<MathText content={agent.native_answer}/>)} {agent.plan&&<details open={!phone||agent.state==="clarify"} className="phone-plan-detail"><summary>查看工作计划</summary><MathText content={agent.plan.explanation}/>{agent.plan.file_name&&<p><MathText compact content={agent.plan.file_name}/> · {({recognize:"识别原文",open_batch:"打开已有批次",organize:"AI整理",review:"进入审核",attach:"关联资料",clarify:"澄清"})[agent.plan.action]}{agent.plan.start!==undefined?" · "+agent.plan.start+"–"+agent.plan.end+" "+agent.plan.unit:""}</p>}{agent.plan.note&&<small>{agent.plan.note}</small>}{!!agent.plan.match_fields?.length&&<small>后续参考匹配：{agent.plan.match_fields.map(k=>({answer:'答案',solution:'解析',analysis:'说明',proof:'证明'} as Record<string,string>)[k]??k).join('、')} · 在审核页确认执行</small>}{!!agent.plan.references?.length&&<small>关联参考资料：{agent.plan.references.map(x=>x.name).join("、")}（匹配仍需人工审核）</small>}</details>}<div className="agent-plan-actions"><ReviewArtifacts record={agent} workspace={id}/>{!!agent.outline?.length&&<details open={!phone} className="agent-historical"><summary>本次任务安排</summary><ol>{agent.outline.map((item,i)=><li key={i}><MathText content={item}/></li>)}</ol><small>安排自动执行，下方显示真实执行结果。</small></details>}{agent.auto&&agent.state==='failed'&&<button disabled={busy||agent.phase==='executing'} onClick={()=>void retryAgent()}>继续未完成工作</button>}{!!agent.steps?.length&&(phone?<PhoneSteps steps={agent.steps} running={agent.state==='running'}/>:<StepResults steps={agent.steps} workspace={id}/>)} {(!agent.auto&&["ready","confirmed"].includes(agent.state)||agent.state==="dispatched"&&(!phone||!agent.single_review||!["recognizing","organizing","organize","review","document","registered"].includes(agent.workflow?.stage??"")))&&<button className="primary" disabled={busy} onClick={()=>void executeAgent()}>{agent.state==="ready"?"确认并进入流程":agent.state==="confirmed"?"继续执行已确认计划":"打开执行结果 / 继续本批"}</button>}{agent.state==="confirmed"&&<small>已确认，尚未完成调度；可以恢复同一计划。</small>}{agent.state==="dispatched"&&(!phone||!agent.single_review)&&<small>实际批次或任务已保存，可重新打开；不会自动开始下一批。</small>}{(!phone||!agent.single_review)&&agent.plan?.goal&&agent.plan.goal!=='recognition'&&<small>目标：{agent.plan.goal==='document'?'审核后形成录入文档':'整理并人工审核'}</small>}{agent.workflow&&<WorkflowStatus progress={agent.workflow} compact={phone&&!!agent.single_review}/>} {phone&&agent.single_review&&agent.workflow?.stage==="review"&&agent.workflow.job_id&&<Link className="button-link primary phone-review-enter" to={jobUrl(agent.workflow.job_id,true)}>开始逐题核对</Link>}{phone&&agent.single_review&&["document","registered"].includes(agent.workflow?.stage??"")&&agent.workflow?.document_id&&<Link className="button-link primary" to={"/intake?doc="+encodeURIComponent(agent.workflow.document_id)}>打开录入文档</Link>}{!agent.auto&&agent.workflow?.stage==='organize'&&<button className="primary" disabled={busy} onClick={()=>void advanceAgent()}>按计划继续 AI 整理</button>}{["ready","running","clarify","confirmed"].includes(agent.state)||agent.auto&&agent.state==="dispatched"&&["recognizing","organize","organizing"].includes(agent.workflow?.stage??"")?(!phone||agent.state!=='running'||!agent.auto?<button disabled={busy} onClick={()=>void cancelAgent()}>{agent.auto?"停止工作":"取消计划"}</button>:null):null}</div></section></div>}
 {plans.length>0&&<section className="original-picker"><strong>识别计划 · 请确认资料与范围</strong>{plans.map(p=><div key={p.file_id} className="original-row"><div><MathText compact content={p.file_name}/><small>第 {p.start}–{p.end} 页 · 已核对 {p.verified_units}/{p.total_units??'未知'}</small><small>{p.note}</small></div><button disabled={busy||p.blocked} onClick={()=>void usePlan(p)}>{p.batch_id?'打开已有批次':'使用此范围'}</button></div>)}{planMore&&<small>候选过多，仅显示前20份，请提供更具体的名称。</small>}</section>}

 {error&&<p className="inline-error" role="alert">{error}</p>}
 {picker&&<AttachmentDialog title="资料库" onClose={()=>setPicker(false)}><OriginalPicker disabled={busy} onCancel={()=>setPicker(false)} onChoose={(ids,files)=>void attachLibrary(ids,files)}/></AttachmentDialog>}{resourcePicker&&<ResourceAttachmentPicker kind={resourcePicker} onClose={()=>setResourcePicker(undefined)} onChoose={refs=>{setCommand(v=>[v,'引用'+(resourcePicker==='question'?'题目':'知识单元')+'（请按编号查询）：'+refs.map(r=>r.code+' '+r.title).join('；')].filter(Boolean).join('\n'));setResourcePicker(undefined)}}/>}
 </div></div>
 {jump&&<button type="button" className="agent-jump" onClick={followLatest}>回到最新消息</button>}
 <form className="agent-composer" onSubmit={e=>{e.preventDefault();void askAgent()}}>
   {hasPendingAttachments&&<div className="work-pending-attachments"><AttachmentStrip items={pendingAttachments} onRemove={removePendingAttachment} disabled={busy}/>{busy&&<small role="status">正在提交资料…</small>}</div>}
   {!hasPendingAttachments&&(phone?(!agent&&work.materials.some(m=>!m.file.archived))&&<details className="phone-material-summary"><summary><Icon name="files" size={17}/><span>已关联 {work.materials.filter(m=>!m.file.archived).length} 份资料</span><Icon name="chevron" size={15}/></summary><AttachmentStrip items={work.materials.filter(m=>!m.file.archived).map(m=>({key:m.id,id:m.file.id,name:m.file.name,media_type:m.file.media_type}))}/></details>:<AttachmentStrip items={work.materials.filter(m=>!m.file.archived).map(m=>({key:m.id,id:m.file.id,name:m.file.name,media_type:m.file.media_type}))}/>)}
  <textarea ref={composer} aria-label="继续识别指令" maxLength={2000} rows={phone?1:2} placeholder={agent?.state==='running'&&agent.auto?'追加要求，调整后续步骤…':'告诉 AI 要做什么…'} value={command} onChange={e=>{setCommand(e.target.value);setPlans([]);setPlanMore(false)}} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing&&e.nativeEvent.keyCode!==229){e.preventDefault();if(!busy&&(agent?.state!=='running'||agent.auto)&&canCompose&&validModelChoice(catalog,model,effort))void askAgent()}}}/>
  <div className="chat-compose-tools compact-tools agent-composer-tools"><input ref={upload} aria-label="选择上传资料" type="file" multiple hidden accept=".pdf,.docx,.png,.jpg,.jpeg,.webp,.gif,.txt,.tex,.md,.csv" onChange={e=>{void add(e.target.files);e.target.value=''}}/><button ref={plus} type="button" className="composer-plus" aria-label="添加资料" disabled={busy} aria-expanded={adding} onClick={()=>setAdding(v=>!v)}><Icon name="plus" size={23}/></button>
  {adding&&<AttachmentMenu anchor={plus.current} onClose={()=>setAdding(false)} onFiles={list=>void add(list)} onLibrary={()=>{setPicker(true);nearBottom.current=true}} onQuestions={()=>setResourcePicker("question")} onKnowledge={()=>setResourcePicker("knowledge")} disabled={busy}/>}
  <ComposerInference models={catalog?.models??[]} catalog={catalog} model={model} effort={effort} onModel={v=>{setModel(v);setEffort("default");rememberModelChoice("work",v,"default")}} onEffort={v=>{setEffort(v);rememberModelChoice("work",model,v)}} onCatalog={setCatalog} onOpen={()=>setAdding(false)} disabled={busy||agent?.state==="running"}/>
  {phone&&agent?.state==='running'&&agent.auto&&!canCompose?<button type="button" className="primary composer-send" aria-label="停止工作" disabled={busy} onClick={()=>void cancelAgent()}><Icon name="stop" size={21}/></button>:<button type="submit" className="primary composer-send" aria-label="发送给 AI" disabled={busy||!canCompose||agent?.state==="running"&&!agent.auto||!validModelChoice(catalog,model,effort)}><Icon name={busy?'clock':'send-up'} size={21}/></button>}</div>
 </form>
 </div>
 {manualOpen&&(()=>{const panel=<section className="agent-manual">
 <div className="persistent-head"><strong>{phone?"工作资料":"资料与识别"}</strong><button type="button" disabled={busy||!command.trim()||command.length>500} onClick={()=>void planCommand()}>手动解析范围</button><Link to="/original-library">管理资料库</Link><button type="button" disabled={busy} onClick={()=>setManualOpen(false)}>收起</button></div>{phone&&<div className="phone-material-actions"><AttachmentStrip items={work.materials.filter(m=>!m.file.archived).map(m=>({key:m.id,id:m.file.id,name:m.file.name,media_type:m.file.media_type}))}/><div className="button-row"><button disabled={busy} onClick={()=>upload.current?.click()}>添加资料</button><button disabled={busy} onClick={()=>setPicker(true)}>从资料库选择</button></div></div>} <details open className="persistent-materials"><summary>当前资料 · {work.materials.length} 份</summary>{work.materials.map(m=><button key={m.id} disabled={busy} aria-pressed={selected===m.id} onClick={()=>void choose(m)}><MathText compact content={m.file.name}/><small>{m.file.purged_at?'原件已永久清理 · ':m.file.archived?'原件在回收区 · ':''}已核对 {m.verified_units} / {m.total_units??'未知'} · {m.batches.length} 批</small></button>)}</details>
 {activeMaterial?.file.archived&&<p role="status">{activeMaterial.file.purged_at?"原件已永久清理，历史识别及教学成果仍保留，不可继续识别。":"原件已移入回收区。历史成果仍保留；恢复原件后可继续识别。"}</p>}{activeMaterial&&<><div className="persistent-range">{(!phone||pdf||word)&&<><label>起始{unitName}<input type="number" min={1} max={10000} value={start} disabled={busy} onChange={e=>setStart(Number(e.target.value))}/></label><label>结束{unitName}<input type="number" min={start} max={Math.min(activeMaterial.total_units??10000,start+max-1)} value={end} disabled={busy} onChange={e=>setEnd(Number(e.target.value))}/></label></>}<button className="primary" disabled={busy||activeMaterial.file.archived||end<start||end-start+1>max||start<1||end>(activeMaterial.total_units??10000)} onClick={()=>void createBatch()}>识别本批</button></div>
 <div className="persistent-batches">{activeMaterial.batches.map(b=><button disabled={busy} key={b.id} aria-pressed={active?.id===b.id} onClick={()=>void open(b)}>{b.start}–{b.end} {unitName} · {b.verified?'已核对':b.units.some(u=>u.state==='failed')?'有失败':'待核对'}{b.job_state?' · '+({running:'整理中',review:'待审核',converted:'已生成文档',failed:'整理失败',stopped:'已停止'}[b.job_state]??b.job_state):''}</button>)}</div>
 {active&&<><div className="persistent-compare"><div className="persistent-original"><div className="persistent-head"><strong>原始资料</strong>{!activeMaterial.file.purged_at&&<a href={'/api/files/'+activeMaterial.file.id+'/download'}>下载原件</a>}{(pdf||word)&&<><button disabled={page<=active.start} onClick={()=>setPage(v=>v-1)}>{word?'上一段':'上一页'}</button><span>{page}</span><button disabled={page>=active.end} onClick={()=>setPage(v=>v+1)}>{word?'下一段':'下一页'}</button>{pdf&&<button onClick={()=>setZoom(v=>!v)}>{zoom?'缩小':'放大'}</button>}</>}</div>{activeMaterial.file.archived?<div className="persistent-page">{activeMaterial.file.purged_at?"原件已永久清理":"原件在回收区"}</div>:pdf?<div className="persistent-page"><img style={{width:zoom?'180%':'100%'}} src={'/api'+base(id)+'/materials/'+activeMaterial.id+'/page?unit='+page} alt={'原始PDF第 '+page+' 页'}/></div>:image?<div className="persistent-page"><img src={'/api/files/'+activeMaterial.file.id+'/preview'} alt="原始图片"/></div>:word?<WordOriginal key={activeMaterial.id+":"+page} workspace={id} material={activeMaterial.id} unit={page}/>:<div className="persistent-page"><MathText content={active.units.find(u=>u.unit===page)?.text??'文本原文，请下载核对'}/></div>}</div><div className="persistent-editor"><strong>本批识别结果 · {active.units.filter(u=>u.state==='done').length}/{active.end-active.start+1}</strong>{active.units.filter(u=>u.image_total!==undefined&&u.image_total>0).map(u=><div className="agent-progress" key={"images-"+u.unit}><small>第 {u.unit} 段：图片 {u.image_completed??0}/{u.image_total} 已识别{u.image_review?'，'+u.image_review+' 张待人工核对':''}</small><progress max={u.image_total} value={(u.image_completed??0)+(u.image_review??0)}/>{u.state!=='done'&&u.image_current&&<small>当前图片 {u.image_current}</small>}</div>)}{active.units.filter(u=>u.state==='failed').map(u=><p role="alert" key={u.unit}>第 {u.unit} {unitName}：{u.error}</p>)}{active.units.filter(u=>u.state==='done').map(u=><div className="recognition-method" key={u.unit}><small>第 {u.unit} {unitName} · {u.method==='qoder_vision'?'AI 视觉识别':u.method==='docx_vision'?'Word 正文 + AI 图片识别':u.method==='docx_ocr'?'Word 正文 + 本地图片 OCR':u.method==='image_ocr'||u.method==='pdf_ocr'?'本地 OCR':u.method==='pdf_text'?'PDF 文字提取':'原文提取'}</small>{u.warnings?.map((warning,index)=><small className="muted" key={index}>{warning}</small>)}</div>)}{phone&&!rawEditing?<><div className="phone-transcript-preview"><MathText content={text}/></div><button disabled={busy||active.verified||!complete} onClick={()=>setRawEditing(true)}>修改原文</button></>:<><textarea aria-label="核对识别正文" rows={12} value={text} disabled={busy||active.verified||!complete} onChange={e=>setText(e.target.value)}/>{phone&&<button onClick={()=>setRawEditing(false)}>查看公式预览</button>}</>}{!complete&&<button disabled={busy||activeMaterial.file.archived} onClick={()=>void act(()=>process(active))}>继续 / 重试本批</button>}{processing&&<button type="button" onClick={()=>{pauseBatch.current=true}}>暂停（当前识别完成后）</button>}{!complete&&word&&active.units.some(u=>u.state==='failed'&&u.image_current)&&<button disabled={busy||activeMaterial.file.archived} onClick={()=>void act(()=>deferWordImage(active))}>当前失败图片转人工核对</button>}{phone&&complete&&!active.verified&&!active.job_id&&text===baseline&&<button className="primary" disabled={busy||activeMaterial.file.archived||!validModelChoice(catalog,model,effort)} onClick={()=>void act(async()=>{const job=await api<{id:string}>(base(id)+"/batches/"+active.id+"/draft",{method:"POST",body:JSON.stringify({model,effort,intent:agentFocus})});window.dispatchEvent(new Event("wg-recent-changed"));navigate(jobUrl(job.id))})}>提取题目并逐题核对</button>}{complete&&!active.verified&&(!phone||rawEditing)&&<button className="primary" disabled={busy||activeMaterial.file.archived||!text.trim()||text.length>24000} onClick={()=>void act(async()=>{if(!await confirmAction('已对照原件核对本批全部识别内容？','确认本批原文','确认'))return;show(await api<Batch>(base(id)+'/batches/'+active.id+'/verify',{method:'POST',body:JSON.stringify({text})}));await refresh()})}>确认本批原文</button>}{text.length>24000&&<p role="alert">正文超过 24000 字，当前不能提交整理。</p>}{active.verified&&<small>本批已核对并保存</small>}</div></div>
 {active.job_id?<Link className="button-link" to={jobUrl(active.job_id)}>查看本批 AI 整理与审核</Link>:active.verified&&<div className="persistent-organize"><small className="muted">使用底部所选模型</small><button className="primary" disabled={busy||activeMaterial.file.archived||!validModelChoice(catalog,model,effort)} onClick={()=>void act(async()=>{const job=await api<{id:string}>(base(id)+'/batches/'+active.id+'/organize',{method:'POST',body:JSON.stringify({model,effort,intent:agent?.result?.batch_id===active.id?agent.plan?.focus??'mixed':agentFocus})});window.dispatchEvent(new Event('wg-recent-changed'));navigate(jobUrl(job.id))})}>发送 AI 整理</button></div>}</>}
 </>}
 </section>;return phone?createPortal(<dialog ref={materialSheet} className="phone-work-material-sheet agent-workspace-panel" aria-label="资料工作区" onCancel={e=>{e.preventDefault();setManualOpen(false)}} onClick={e=>{if(e.target===e.currentTarget)setManualOpen(false)}}>{panel}</dialog>,document.body):<aside className="agent-workspace-panel" aria-label="资料工作区">{panel}</aside>})()}
 </div>
 </section>
}