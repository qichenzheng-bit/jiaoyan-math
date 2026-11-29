import type {ReactNode} from 'react'
export const sourceTypes=[['exam','试卷'],['handout','讲义'],['textbook','教材'],['other','其他']]
export const examCategories=['统考考研','专业课考研','期末考试','模拟考试','其他考试']
export const handoutCategories=['基础讲义','强化讲义','冲刺讲义','专题讲义','综合讲义','其他']
export const otherCategories=['网络资料','论文','习题集','个人原创','其他']
export const emptySourceMeta={category:'',institution:'',subject_code:'',author:'',publisher:'',volume:'',source_url:''}
export type SourceMeta=typeof emptySourceMeta
export const emptySourceFilters={catalog_type:'',catalog_name:'',catalog_institution:'',catalog_category:'',catalog_code:'',catalog_year:'',catalog_exam:'',catalog_author:'',catalog_publisher:'',catalog_edition:'',catalog_volume:''}
export type SourceFilters=typeof emptySourceFilters
const input=(label:string,value:string,onChange:(v:string)=>void,maxLength=180,disabled=false)=><label key={label}>{label}<input maxLength={maxLength} value={value} disabled={disabled} onChange={e=>onChange(e.target.value)}/></label>
const choice=(label:string,value:string,opts:string[],onChange:(v:string)=>void,required=false,disabled=false)=><label key={label}>{label}<select required={required} disabled={disabled} value={value} onChange={e=>onChange(e.target.value)}><option value="">不限 / 未填写</option>{Array.from(new Set([...(value?[value]:[]),...opts])).map(s=><option key={s}>{s}</option>)}</select></label>
export function SourceMetadataFields({type,meta,onChange,year,onYear,exam,onExam,edition,onEdition,disabled=false}:{type:string;meta:SourceMeta;onChange:(v:SourceMeta)=>void;year:string;onYear:(v:string)=>void;exam:string;onExam:(v:string)=>void;edition:string;onEdition:(v:string)=>void;disabled?:boolean}){
 const field=(k:keyof SourceMeta,label:string,max?:number)=>input(label,meta[k],v=>onChange({...meta,[k]:v}),max,disabled)
 return <div className="source-attribute-fields">{type==='exam'?<>{choice('考试类别',exam,examCategories,onExam,false,disabled)}{input('考试年份',year,onYear,12,disabled)}{field('institution','院校或机构',120)}{field('subject_code','考试科目代码',40)}</>:type==='handout'?<>{choice('讲义类别',meta.category,handoutCategories,v=>onChange({...meta,category:v}),false,disabled)}{field('author','作者或编写机构')}{input('年份',year,onYear,12,disabled)}</>:type==='textbook'?<>{field('author','作者或编者')}{field('publisher','出版社')}{input('版次',edition,onEdition,60,disabled)}{choice('分册',meta.volume,['全册','上册','下册','其他'],v=>onChange({...meta,volume:v}),false,disabled)}{input('出版年份',year,onYear,12,disabled)}</>:<>{choice('来源类别',meta.category,otherCategories,v=>onChange({...meta,category:v}),false,disabled)}{field('author','作者或出处')}{field('source_url','来源链接',1000)}</>}</div>
}
export function SourceFilterFields({value,onChange,fixedType,hideName=false,disabled=false}:{value:SourceFilters;onChange:(v:SourceFilters)=>void;fixedType?:string;hideName?:boolean;disabled?:boolean}){
 const t=fixedType??value.catalog_type
 const set=(k:keyof SourceFilters,v:string)=>onChange({...value,[k]:v})
 const field=(k:keyof SourceFilters,label:string,max?:number)=>input(label,value[k],v=>set(k,v),max,disabled)
 let specific:ReactNode=null
 if(t==='exam')specific=<>{choice('考试类别',value.catalog_exam,examCategories,v=>set('catalog_exam',v),false,disabled)}{field('catalog_institution','院校或机构',120)}{field('catalog_year','考试年份',12)}{field('catalog_code','考试科目代码',40)}</>
 if(t==='handout')specific=<>{choice('讲义类别',value.catalog_category,handoutCategories,v=>set('catalog_category',v),false,disabled)}{field('catalog_author','作者或编写机构')}{field('catalog_year','年份',12)}</>
 if(t==='textbook')specific=<>{field('catalog_author','作者或编者')}{field('catalog_publisher','出版社')}{field('catalog_edition','版次',60)}{choice('分册',value.catalog_volume,['全册','上册','下册','其他'],v=>set('catalog_volume',v),false,disabled)}{field('catalog_year','出版年份',12)}</>
 if(t==='other')specific=<>{choice('来源类别',value.catalog_category,otherCategories,v=>set('catalog_category',v),false,disabled)}{field('catalog_author','作者或出处')}</>
 return <div className="source-attribute-fields">{fixedType===undefined&&<label>来源类型<select aria-label="来源类型筛选" disabled={disabled} value={value.catalog_type} onChange={e=>onChange({...emptySourceFilters,catalog_name:value.catalog_name,catalog_type:e.target.value})}><option value="">全部来源</option>{sourceTypes.map(([v,n])=><option key={v} value={v}>{n}</option>)}</select></label>}{!hideName&&field('catalog_name','来源名称',200)}{specific}</div>
}
