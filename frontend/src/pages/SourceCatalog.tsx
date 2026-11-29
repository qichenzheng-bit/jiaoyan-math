import {useEffect,useState,type FormEvent} from 'react'
import {useParams,useNavigate} from 'react-router-dom'
import {api} from '../auth'
import {SourceMetadataFields,sourceTypes,emptySourceMeta,type SourceMeta} from '../components/SourceAttributes'
import {useWorkspaceGuard,WorkspaceLink as Link} from '../components/WorkspaceNavigation'
type Meta=SourceMeta&{source_id:string;title:string;code:string;source_type:string;year:string;exam_type:string;edition:string;series_key:string;archived:boolean;revision:number;resource_revision:number;subjects:string[];intake_status:string}
export default function SourceCatalog(){
 const {id=''}=useParams(),navigate=useNavigate()
 const [original,setOriginal]=useState<Meta>(),[draft,setDraft]=useState<Meta>(),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
 const path='/source-catalog/sources/'+encodeURIComponent(id)
 useEffect(()=>{const c=new AbortController();api<Meta>(path,{signal:c.signal}).then(r=>{if(!c.signal.aborted){setOriginal(r);setDraft({...emptySourceMeta,...r})}}).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[path])
 const dirty=!!original&&!!draft&&JSON.stringify(original)!==JSON.stringify(draft)
 useWorkspaceGuard({busy,dirty,message:'资料信息尚未保存，确认离开？'})
 function patch(v:Partial<Meta>){setDraft(d=>d&&({...d,...v}))}
 async function save(e:FormEvent){e.preventDefault();if(!draft||busy)return;setBusy(true);setError('');try{const r=await api<Meta>(path,{method:'PUT',body:JSON.stringify(draft)});setOriginal(r);setDraft(r);setNotice('资料信息已保存');navigate('/sources?q='+encodeURIComponent(r.code))}catch(e){setError(e instanceof Error?e.message:'保存失败')}finally{setBusy(false)}}
 return <div className="library-redesign source-catalog-editor"><div className="library-detail-heading"><h2>修改资料信息</h2><Link to={'/sources?q='+encodeURIComponent(original?.code??'')}>取消</Link></div>{error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}{draft&&<form className="panel resource-form" onSubmit={save}><label>来源名称<input required maxLength={200} value={draft.title} onChange={e=>patch({title:e.target.value})}/></label><label>来源类型<select value={draft.source_type} onChange={e=>patch({...emptySourceMeta,source_type:e.target.value,year:'',exam_type:'',edition:''})}>{sourceTypes.map(([k,n])=><option key={k} value={k}>{n}</option>)}</select></label><label>所属科目<input required value={draft.subjects.join('、')} onChange={e=>patch({subjects:e.target.value.split('、')})}/></label><SourceMetadataFields type={draft.source_type} meta={draft} onChange={v=>patch(v)} year={draft.year} onYear={v=>patch({year:v})} exam={draft.exam_type} onExam={v=>patch({exam_type:v})} edition={draft.edition} onEdition={v=>patch({edition:v})} disabled={busy||draft.archived}/><button className="primary" disabled={busy||draft.archived||!dirty||!draft.title.trim()||!draft.subjects.some(s=>s.trim())||draft.source_type==='exam'&&!draft.exam_type}>保存修改</button></form>}</div>
}
