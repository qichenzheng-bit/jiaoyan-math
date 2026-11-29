import {useEffect,useState} from 'react'
import {api} from '../auth'
import {Link,useParams} from 'react-router-dom'
import {Icon} from '../components/Icon'
import {workspaceGroups,modules} from '../navigation'
type RecentDoc={id:string;kind:string;title:string;updated_at:number;revision:number;production_state?:'draft'|'completed'}
type RecentWork={id:string;kind:string;title:string;updated_at:number;current_version:number|null}
const recentKinds=['paper','handout','textbook'] as const
const recentRoutes={paper:'/papers',handout:'/handouts',textbook:'/textbooks'}
const recentNames={paper:'试卷',handout:'讲义',textbook:'教材'}
const intro:Record<string,string>={intake:'AI 整理或手动录入来源；在卡片工作台编辑题目与知识单元。',teaching:'管理数学教学资源、知识体系及自编资料。',creation:'制作视频、组卷、组讲义和组教材，完成后导出。',publishing:'管理教学作品，设计并导出教学内容封面。'}
export default function ProjectHub(){
 const {id}=useParams(),group=workspaceGroups.find(g=>g.id===id),[counts,setCounts]=useState<Record<string,string>>({})
 useEffect(()=>{if(id!=='teaching')return;const c=new AbortController();const pairs=[['/resources','/resources?kind=question&limit=1','道题'],['/knowledge-library','/resources?kind=knowledge&limit=1','个知识单元'],['/sources','/resources?kind=source&limit=1','份来源'],['/graph','/knowledge/points?limit=1','个知识标签']];void Promise.all(pairs.map(async ([key,url,unit])=>{try{const v=await api<{total:number}>(url,{signal:c.signal});if(!c.signal.aborted&&typeof v.total==='number')setCounts(old=>({...old,[key]:v.total+' '+unit}))}catch{}}));return()=>c.abort()},[id])
 const [recent,setRecent]=useState<RecentDoc[]>([]),[works,setWorks]=useState<RecentWork[]>([]),[tab,setTab]=useState<'draft'|'completed'>('draft'),[recentState,setRecentState]=useState('正在读取…')
 useEffect(()=>{if(id!=='creation')return;const c=new AbortController();setRecentState('正在读取…');setRecent([]);setWorks([]);Promise.all([Promise.all(recentKinds.map(kind=>api<{items:RecentDoc[]}>('/documents?kind='+kind+'&production_state=draft&limit=5',{signal:c.signal}))),api<{items:RecentWork[]}>('/teaching-works?limit=10',{signal:c.signal})]).then(([rs,w])=>{if(!c.signal.aborted){setRecent(rs.flatMap(r=>r.items).filter(d=>d.production_state!=='completed').sort((a,b)=>b.updated_at-a.updated_at).slice(0,5));setWorks(w.items.filter(x=>x.kind==='video'||x.current_version).slice(0,5));setRecentState('')}}).catch(()=>{if(!c.signal.aborted)setRecentState('教学资料读取失败，请打开资料库重试')});return()=>c.abort()},[id])
 if(group?.id==='creation')return <div className="project-hub project-creation production-home production-simple">
  <div className="production-grid">
    {[{path:'/videos',name:'视频制作',icon:'film',desc:'例题与知识单元讲解'},{path:'/papers',name:'组卷',icon:'works',desc:'选题与试卷排版'},{path:'/handouts',name:'组讲义',icon:'files',desc:'知识单元与例题'},{path:'/textbooks',name:'组教材',icon:'book',desc:'章节与教学内容'}].map((item,i)=><Link key={item.path} to={item.path} className={'project-link '+(i===0?'production-video':'production-document')} aria-label={item.name}><span className="production-symbol"><Icon name={item.icon} size={24}/></span><div className="production-info"><strong>{item.name}</strong><small>{item.desc}</small></div></Link>)}
  </div>
  <section className="panel production-materials"><div className="library-detail-heading"><h2>我的教学资料</h2><Link className="production-library" to={tab==='draft'?'/teaching-library':'/works'}>查看全部</Link></div><div className="library-graph-tabs"><button aria-pressed={tab==='draft'} onClick={()=>setTab('draft')}>草稿</button><button aria-pressed={tab==='completed'} onClick={()=>setTab('completed')}>已完成</button></div>{recentState?<p className="muted">{recentState}</p>:tab==='draft'?<>{recent.map(d=><Link key={d.id} className="production-recent-item" to={(recentRoutes[d.kind as keyof typeof recentRoutes]??'/teaching-library')+'?doc='+encodeURIComponent(d.id)}><Icon name="files" size={20}/><span><strong>{d.title}</strong><small>{recentNames[d.kind as keyof typeof recentNames]??'教学资料'} · 草稿</small></span><small>继续编辑</small></Link>)}{!recent.length&&<p className="muted">暂无草稿</p>}<Link className="production-draft-video" to="/videos">查看视频项目（含未完成）</Link></>:<>{works.map(w=><Link key={w.id} className="production-recent-item" to={'/works?work='+encodeURIComponent(w.id)}><Icon name={w.kind==='video'?'film':'files'} size={20}/><span><strong>{w.title}</strong><small>{recentNames[w.kind as keyof typeof recentNames]??(w.kind==='video'?'视频':'教学资料')} · 已完成</small></span><Icon name="chevron" size={15}/></Link>)}{!works.length&&<p className="muted">暂无已完成作品</p>}</>}</section>
 </div>
 if(!group)return <section className="panel"><h1>项目不存在</h1><Link to="/">返回首页</Link></section>
 return <div className={"project-hub project-"+group.id}>
   <header className="project-hub-heading"><span className="project-hub-icon"><Icon name={group.icon} size={30}/></span><h1>{group.name}</h1><p className="muted">{intro[group.id]}</p></header>
   {group.sections.map(section=><section className="project-section" key={section.id}><h2>{section.name}</h2><div className="project-links">{section.entries.map(entry=>{const mod=modules.find(m=>m.path===entry.path.split('?')[0]);return <Link to={entry.path} key={entry.path} className="project-link" aria-label={entry.name}><Icon name={entry.icon} size={21}/><span><strong>{entry.name}</strong>{mod&&<small>{mod.desc}</small>}{counts[entry.path]&&<small>{counts[entry.path]}</small>}</span><Icon name="chevron" size={15}/></Link>})}</div></section>)}
 </div>
}
