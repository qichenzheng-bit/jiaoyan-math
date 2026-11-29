import {useState} from 'react'
import SourcePicker from './SourcePicker'
export type SourceValues={source_id?:string;title?:string;source_type?:string;exam_type?:string;year?:string;edition?:string}
export default function IntakeSourceBind({title,busy,onBind,initialSourceId,direct=false,submitLabel}:{title:string;busy:boolean;onBind:(v:SourceValues)=>void;initialSourceId?:string;direct?:boolean;submitLabel?:string}){
 const [id,setId]=useState(initialSourceId??'')
 return <section className="intake-commit-section"><h3>绑定来源资料</h3><small>{title}{direct?' · 确认后直接入库':''}</small><SourcePicker value={id} disabled={busy} onChange={setId}/><button className="primary" disabled={busy||!id} onClick={()=>onBind({source_id:id})}>{submitLabel??'确认绑定来源'}</button></section>
}
