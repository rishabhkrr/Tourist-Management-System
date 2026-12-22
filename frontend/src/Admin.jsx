import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity, ArrowDownUp, ArrowLeft, ArrowRight, BarChart3, CalendarDays, Check, Bot, Cpu, Sparkles, TrendingUp, Target,
  CheckCircle2, ChevronDown, CircleAlert, Clock3, Compass, Download, Eye,
  FileText, Filter, LayoutDashboard, Mail, MapPin, MessageSquare, Pencil, Plus,
  RefreshCw, Search, ShieldCheck, Ticket, Trash2, Users, Wallet, X, XCircle
} from 'lucide-react'
import api from './api'

const money = value => new Intl.NumberFormat('en-IN', { style:'currency', currency:'INR', maximumFractionDigits:0 }).format(Number(value)||0)
const dateLabel = value => value ? new Date(value).toLocaleDateString('en-IN',{day:'2-digit',month:'short',year:'numeric'}) : '—'
const apiError = (error, fallback='Something went wrong') => {
  const detail=error?.response?.data?.detail
  if(typeof detail==='string') return detail
  if(Array.isArray(detail)) return detail.map(x=>x?.msg||'Invalid input').join('. ')
  return fallback
}
const modules = [
  {id:'Overview',label:'Overview',icon:LayoutDashboard,description:'Your business at a glance'},
  {id:'Packages',label:'Packages',icon:Compass,description:'Manage the travel catalogue'},
  {id:'Bookings',label:'Bookings',icon:Ticket,description:'Review and confirm reservations'},
  {id:'Users',label:'Travellers',icon:Users,description:'Customer accounts and activity'},
  {id:'Enquiries',label:'Enquiries',icon:Mail,description:'Website enquiries and leads'},
  {id:'Issues',label:'Support tickets',icon:MessageSquare,description:'Customer support and resolution'},
  {id:'AI',label:'AI & Insights',icon:Sparkles,description:'Small-model assistant and ML intelligence'}
]
const endpoints={Packages:'/admin/packages',Bookings:'/admin/bookings',Users:'/admin/users',Enquiries:'/admin/enquiries',Issues:'/admin/issues'}
const statusOptions={Bookings:['Pending','Confirmed','Cancelled'],Enquiries:['Pending','Read','Resolved'],Issues:['Open','In Progress','Resolved']}
const statusClass=value=>{
  const v=String(value||'').toLowerCase()
  if(['confirmed','resolved','active'].includes(v))return 'good'
  if(['cancelled','hidden'].includes(v))return 'bad'
  if(['in progress','read'].includes(v))return 'info'
  return 'pending'
}

function StatusPill({value}){return <span className={'adm-status '+statusClass(value)}><i/>{value||'—'}</span>}
function EmptyState({title,description,action}){return <div className="adm-empty"><span><FileText size={24}/></span><h3>{title}</h3><p>{description}</p>{action}</div>}
function AdminModal({title,subtitle,onClose,children,wide=false}){return <div className="adm-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)onClose()}}><section className={'adm-modal '+(wide?'wide':'')} role="dialog" aria-modal="true"><header><div><h2>{title}</h2>{subtitle&&<p>{subtitle}</p>}</div><button className="adm-icon-button" onClick={onClose} aria-label="Close dialog"><X size={19}/></button></header><div className="adm-modal-body">{children}</div></section></div>}
function ConfirmModal({item,onCancel,onConfirm,busy}){return <AdminModal title={item.title} subtitle={item.subtitle||'Please review this action before continuing.'} onClose={onCancel}><div className="adm-confirm-symbol"><CircleAlert size={24}/></div><p className="adm-confirm-copy">{item.message}</p><div className="adm-modal-actions"><button className="adm-btn secondary" onClick={onCancel} disabled={busy}>Cancel</button><button className={'adm-btn '+(item.danger?'danger':'primary')} onClick={onConfirm} disabled={busy}>{busy?'Working…':item.confirmLabel||'Confirm action'}</button></div></AdminModal>}
function Field({label,children,required=false,help}){return <label className="adm-field"><span>{label}{required&&<b> *</b>}</span>{children}{help&&<small>{help}</small>}</label>}
function PackageEditor({record,onCancel,onSave,busy}) {
  const [form,setForm]=useState(()=>({
    name:record?.name||'',location:record?.location||'',package_type:record?.package_type||'Adventure',
    duration:record?.duration||'4 days / 3 nights',price:record?.price??'',rating:record?.rating??4.7,
    image_url:record?.image_url||'',features:record?.features||'',details:record?.details||'',
    is_active:record?.is_active!==false
  }))
  const set=(key,value)=>setForm(old=>({...old,[key]:value}))
  const submit=e=>{e.preventDefault();onSave({...form,price:Number(form.price),rating:Number(form.rating),is_active:!!form.is_active})}
  return <form className="adm-form" onSubmit={submit}>
    <div className="adm-form-grid">
      <Field label="Package name" required><input value={form.name} onChange={e=>set('name',e.target.value)} required minLength="3" maxLength="180" placeholder="e.g. Himalayan Escape"/></Field>
      <Field label="Destination / location" required><input value={form.location} onChange={e=>set('location',e.target.value)} required placeholder="Manali, India"/></Field>
      <Field label="Category"><select value={form.package_type} onChange={e=>set('package_type',e.target.value)}>{['Adventure','Nature','Culture','Beach','Luxury','Family','Honeymoon','Other'].map(x=><option key={x}>{x}</option>)}</select></Field>
      <Field label="Duration"><input value={form.duration} onChange={e=>set('duration',e.target.value)} placeholder="5 days / 4 nights"/></Field>
      <Field label="Price per traveller (₹)" required><input type="number" min="1" step="1" value={form.price} onChange={e=>set('price',e.target.value)} required placeholder="18999"/></Field>
      <Field label="Display rating"><input type="number" min="0" max="5" step="0.1" value={form.rating} onChange={e=>set('rating',e.target.value)}/></Field>
      <div className="adm-form-span"><Field label="Cover image URL"><input type="url" value={form.image_url} onChange={e=>set('image_url',e.target.value)} placeholder="https://…"/></Field></div>
      <div className="adm-form-span"><Field label="Highlights / inclusions"><textarea rows="2" value={form.features} onChange={e=>set('features',e.target.value)} placeholder="Hotel stay • Breakfast • Guided tour"/></Field></div>
      <div className="adm-form-span"><Field label="Full description"><textarea rows="4" value={form.details} onChange={e=>set('details',e.target.value)} placeholder="Describe the experience, itinerary and key details…"/></Field></div>
    </div>
    {form.image_url&&<div className="adm-image-preview"><img src={form.image_url} alt="Package preview" onError={e=>{e.currentTarget.style.display='none'}}/><span>Cover preview</span></div>}
    <label className="adm-check"><input type="checkbox" checked={form.is_active} onChange={e=>set('is_active',e.target.checked)}/><span><b>Visible in public catalogue</b><small>Turn off to hide this package without deleting its booking history.</small></span></label>
    <div className="adm-modal-actions"><button type="button" className="adm-btn secondary" onClick={onCancel} disabled={busy}>Cancel</button><button className="adm-btn primary" disabled={busy}>{busy?'Saving…':record?.id?'Save changes':'Create package'}</button></div>
  </form>
}

export default function Admin({user,openAuth,setToast}) {
  const [tab,setTab]=useState('Overview')
  const [overview,setOverview]=useState(null)
  const [aiInsights,setAiInsights]=useState(null)
  const [mlQuery,setMlQuery]=useState('nature getaway under ₹25,000')
  const [mlResults,setMlResults]=useState([])
  const [mlBusy,setMlBusy]=useState(false)
  const [aiTesting,setAiTesting]=useState(false)
  const [aiTestResult,setAiTestResult]=useState(null)
  const [data,setData]=useState({Packages:[],Bookings:[],Users:[],Enquiries:[],Issues:[]})
  const [loading,setLoading]=useState(false)
  const [refreshing,setRefreshing]=useState(false)
  const [error,setError]=useState('')
  const [search,setSearch]=useState('')
  const [filter,setFilter]=useState('All')
  const [sort,setSort]=useState('newest')
  const [modal,setModal]=useState(null)
  const [confirm,setConfirm]=useState(null)
  const [busy,setBusy]=useState(false)

  const load=async(target=tab,quiet=false)=>{
    if(target==='AI'){
      if(!quiet)setLoading(true)
      setError('')
      try{const r=await api.get('/admin/ai/insights');setAiInsights(r.data)}
      catch(err){setError(apiError(err,'Unable to load AI insights'))}
      finally{setLoading(false);setRefreshing(false)}
      return
    }
    if(target==='Overview'){
      if(!quiet)setLoading(true)
      setError('')
      try{
        const [o,p,b,u,e,i]=await Promise.all([
          api.get('/admin/overview'),api.get(endpoints.Packages),api.get(endpoints.Bookings),
          api.get(endpoints.Users),api.get(endpoints.Enquiries),api.get(endpoints.Issues)
        ])
        setOverview(o.data)
        setData({Packages:p.data,Bookings:b.data,Users:u.data,Enquiries:e.data,Issues:i.data})
      }catch(err){setError(apiError(err,'Unable to load dashboard data'))}
      finally{setLoading(false);setRefreshing(false)}
      return
    }
    if(!quiet)setLoading(true)
    setError('')
    try{const r=await api.get(endpoints[target]);setData(old=>({...old,[target]:r.data}))}
    catch(err){setError(apiError(err,'Unable to load '+target.toLowerCase()))}
    finally{setLoading(false);setRefreshing(false)}
  }
  useEffect(()=>{if(user?.is_admin)load(tab)},[tab,user?.id])
  useEffect(()=>{const close=e=>{if(e.key==='Escape'){setModal(null);setConfirm(null)}};window.addEventListener('keydown',close);return()=>window.removeEventListener('keydown',close)},[])

  const rows=data[tab]||[]
  const categories=[...new Set(data.Packages.map(x=>x.package_type).filter(Boolean))]
  const filtered=useMemo(()=>{
    let list=[...rows]
    const term=search.trim().toLowerCase()
    if(term)list=list.filter(x=>JSON.stringify(x).toLowerCase().includes(term))
    if(filter!=='All'){
      if(tab==='Packages')list=list.filter(x=>filter==='Active'?x.is_active:!x.is_active)
      else list=list.filter(x=>x.status===filter)
    }
    list.sort((a,b)=>{
      const av=new Date(a.created_at||0).getTime(),bv=new Date(b.created_at||0).getTime()
      if(sort==='oldest')return av-bv
      if(sort==='name')return String(a.name||a.full_name||a.customer||a.subject||'').localeCompare(String(b.name||b.full_name||b.customer||b.subject||''))
      if(sort==='price-low')return (a.price||0)-(b.price||0)
      if(sort==='price-high')return (b.price||0)-(a.price||0)
      return bv-av
    })
    return list
  },[rows,search,filter,sort,tab])

  const exportRows=(target=tab,source=filtered)=>{
    if(!source?.length){setToast('There is no data to export');return}
    const columns=target==='Packages'?['id','name','package_type','location','duration','price','rating','is_active','created_at']
      :target==='Bookings'?['id','customer','email','mobile','package_name','from_date','to_date','travelers','status','comment','created_at']
      :target==='Users'?['id','full_name','email','mobile','booking_count','created_at']
      :target==='Enquiries'?['id','full_name','email','mobile','subject','description','status','created_at']
      :['id','customer','email','subject','description','status','created_at']
    const esc=v=>'"'+String(v??'').replaceAll('"','""')+'"'
    const csv=[columns.join(','),...source.map(row=>columns.map(k=>esc(row[k])).join(','))].join('\r\n')
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'}))
    const a=document.createElement('a');a.href=url;a.download='wanderly-'+target.toLowerCase()+'-'+new Date().toISOString().slice(0,10)+'.csv';a.click();URL.revokeObjectURL(url)
    setToast('CSV export downloaded')
  }

  const savePackage=async body=>{
    setBusy(true)
    try{
      if(modal.record?.id)await api.put('/admin/packages/'+modal.record.id,body)
      else await api.post('/admin/packages',body)
      setModal(null);await load('Packages',true);setToast(modal.record?.id?'Package updated successfully':'New package created')
    }catch(err){setToast(apiError(err,'Could not save package'))}
    finally{setBusy(false)}
  }
  const updateStatus=(type,record,status)=>{
    if(status===record.status)return
    setConfirm({
      title:'Change '+type.slice(0,-1).toLowerCase()+' status?',
      message:'Update '+(record.subject||record.package_name||('item #'+record.id))+' from “'+record.status+'” to “'+status+'”?',
      confirmLabel:'Update status',danger:status==='Cancelled',
      action:async()=>{await api.patch('/admin/'+type.toLowerCase()+'/'+record.id+'?status='+encodeURIComponent(status));await load(tab,true);setToast('Status updated successfully')}
    })
  }
  const hidePackage=record=>setConfirm({
    title:'Hide this package?',
    message:'“'+record.name+'” will no longer appear in the public catalogue. Existing booking records will remain available. You can restore the package later.',
    confirmLabel:'Hide package',danger:true,
    action:async()=>{await api.delete('/admin/packages/'+record.id);await load('Packages',true);setToast('Package hidden from catalogue')}
  })
  const restorePackage=record=>setConfirm({
    title:'Restore this package?',
    message:'“'+record.name+'” will become visible in the public travel catalogue again.',
    confirmLabel:'Restore package',
    action:async()=>{const {id,created_at,...body}=record;await api.put('/admin/packages/'+record.id,{...body,is_active:true});await load('Packages',true);setToast('Package restored')}
  })
  const runConfirm=async()=>{if(!confirm?.action)return;setBusy(true);try{await confirm.action();setConfirm(null)}catch(err){setToast(apiError(err,'Action could not be completed'))}finally{setBusy(false)}}

  if(!user)return <main className="adm-access"><div className="adm-access-card"><span><ShieldCheck size={28}/></span><h1>Admin workspace</h1><p>Sign in with your administrator account to manage Wanderly.</p><button className="adm-btn primary" onClick={openAuth}>Admin sign in <ArrowRight size={16}/></button></div></main>
  if(!user.is_admin)return <main className="adm-access"><div className="adm-access-card"><span><ShieldCheck size={28}/></span><h1>Access restricted</h1><p>This workspace is available to administrators only.</p><Link className="adm-btn secondary" to="/">Back to website</Link></div></main>

  const title=modules.find(m=>m.id===tab)
  const stats=[
    {label:'Travel packages',value:overview?.packages??data.Packages.length,icon:Compass,meta:(data.Packages.filter(x=>x.is_active).length)+' active',tone:'green'},
    {label:'Total bookings',value:overview?.bookings??data.Bookings.length,icon:Ticket,meta:(data.Bookings.filter(x=>x.status==='Pending').length)+' need review',tone:'blue'},
    {label:'Travellers',value:overview?.users??data.Users.length,icon:Users,meta:'Registered customers',tone:'violet'},
    {label:'Confirmed value',value:money(overview?.revenue),icon:Wallet,meta:'Confirmed booking value',tone:'amber'}
  ]
  const quickAction=(label,target,Icon)=> <button key={target} className="adm-quick" onClick={()=>{setTab(target);setSearch('');setFilter('All')}}><span><Icon size={17}/></span><b>{label}</b><ArrowRight size={15}/></button>
  const renderOverview=()=>{
    const pending=data.Bookings.filter(x=>x.status==='Pending')
    const recent=[...data.Bookings].sort((a,b)=>new Date(b.created_at||0)-new Date(a.created_at||0)).slice(0,5)
    const active=data.Packages.filter(x=>x.is_active).length
    const openIssues=data.Issues.filter(x=>x.status!=='Resolved').length
    const pendingEnquiries=data.Enquiries.filter(x=>x.status==='Pending').length
    const statuses=['Pending','Confirmed','Cancelled'].map(s=>({name:s,count:data.Bookings.filter(x=>x.status===s).length}))
    const total=Math.max(1,data.Bookings.length)
    return <div className="adm-overview">
      <div className="adm-welcome"><div><div className="adm-kicker">BUSINESS OVERVIEW</div><h2>Good to see you, {user.full_name?.split(' ')[0]||'Admin'}.</h2><p>Here’s what’s happening across your travel business.</p></div><div className="adm-date"><CalendarDays size={16}/>{new Date().toLocaleDateString('en-IN',{weekday:'long',day:'numeric',month:'long',year:'numeric'})}</div></div>
      <div className="adm-stat-grid">{stats.map((s,i)=><article className={'adm-stat '+s.tone} key={s.label}><span className="adm-stat-icon"><s.icon size={19}/></span><small>{s.label}</small><strong>{s.value}</strong><p>{s.meta}</p></article>)}</div>
      <div className="adm-overview-grid">
        <section className="adm-panel adm-wide-panel"><div className="adm-panel-head"><div><h3>Recent bookings</h3><p>Latest customer reservations</p></div><button className="adm-text-action" onClick={()=>setTab('Bookings')}>View all <ArrowRight size={14}/></button></div>
          {recent.length?<div className="adm-recent-list">{recent.map(b=><button className="adm-recent-row" key={b.id} onClick={()=>setModal({type:'detail',kind:'Bookings',record:b})}><span className="adm-avatar">{(b.customer||'T').slice(0,1).toUpperCase()}</span><span className="adm-recent-main"><b>{b.customer||'Traveller'}</b><small>{b.package_name||'Travel package'} · {b.travelers||1} traveller(s)</small></span><span className="adm-recent-end"><StatusPill value={b.status}/><small>{dateLabel(b.created_at)}</small></span></button>)}</div>:<EmptyState title="No bookings yet" description="New customer reservations will appear here." action={<button className="adm-btn secondary" onClick={()=>setTab('Bookings')}>Open bookings</button>}/>}
        </section>
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>Booking status</h3><p>Current reservation pipeline</p></div><BarChart3 size={18}/></div><div className="adm-status-bars">{statuses.map(s=><div key={s.name}><div className="adm-bar-label"><span>{s.name}</span><b>{s.count}</b></div><div className="adm-bar-track"><i className={statusClass(s.name)} style={{width:(s.count/total*100)+'%'}}/></div></div>)}</div><p className="adm-panel-foot">{data.Bookings.length} total booking requests</p></section>
      </div>
      <div className="adm-overview-grid lower">
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>Needs your attention</h3><p>Items waiting for an action</p></div><Activity size={18}/></div><div className="adm-attention-list"><button onClick={()=>{setTab('Bookings');setFilter('Pending')}}><span className="attention-icon amber"><Ticket size={16}/></span><span><b>{pending.length} pending bookings</b><small>Review customer requests</small></span><ChevronDown size={15}/></button><button onClick={()=>{setTab('Enquiries');setFilter('Pending')}}><span className="attention-icon blue"><Mail size={16}/></span><span><b>{pendingEnquiries} new enquiries</b><small>Follow up with prospective travellers</small></span><ChevronDown size={15}/></button><button onClick={()=>{setTab('Issues');setFilter('All')}}><span className="attention-icon rose"><MessageSquare size={16}/></span><span><b>{openIssues} open support tickets</b><small>Keep customer issues moving</small></span><ChevronDown size={15}/></button></div></section>
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>Quick actions</h3><p>Jump into your daily workflow</p></div><Plus size={18}/></div><div className="adm-quick-grid">{quickAction('Add a package','Packages',Plus)}{quickAction('Manage bookings','Bookings',Ticket)}{quickAction('View travellers','Users',Users)}{quickAction('Open support','Issues',MessageSquare)}</div><div className="adm-catalogue-note"><span><Compass size={16}/></span><b>{active} packages live in the catalogue</b></div></section>
      </div>
    </div>
  }

  const openDetails=(kind,record)=>setModal({type:'detail',kind,record})
  const renderTable=()=>{
    if(loading)return <div className="adm-loading"><span/><b>Loading {tab.toLowerCase()}…</b></div>
    if(error)return <EmptyState title="Couldn’t load this section" description={error} action={<button className="adm-btn primary" onClick={()=>load(tab)}>Try again</button>}/>
    if(!filtered.length)return <EmptyState title={search||filter!=='All'?'No matching records':'Nothing here yet'} description={search||filter!=='All'?'Try changing the search or filters.':'Records will appear here as your website receives activity.'} action={(search||filter!=='All')&&<button className="adm-btn secondary" onClick={()=>{setSearch('');setFilter('All')}}>Clear filters</button>}/>
    return <div className="adm-table-wrap"><table className="adm-table"><thead><tr>
      {tab==='Packages'&&<><th>PACKAGE</th><th>DESTINATION</th><th>PRICE</th><th>VISIBILITY</th><th>CREATED</th><th></th></>}
      {tab==='Bookings'&&<><th>BOOKING</th><th>TRAVELLER</th><th>TRIP DATES</th><th>PEOPLE</th><th>STATUS</th><th></th></>}
      {tab==='Users'&&<><th>TRAVELLER</th><th>CONTACT</th><th>BOOKINGS</th><th>JOINED</th><th></th></>}
      {tab==='Enquiries'&&<><th>ENQUIRY</th><th>CONTACT</th><th>RECEIVED</th><th>STATUS</th><th></th></>}
      {tab==='Issues'&&<><th>SUPPORT TICKET</th><th>CUSTOMER</th><th>CREATED</th><th>STATUS</th><th></th></>}
    </tr></thead><tbody>{filtered.map(r=><tr key={r.id}>
      {tab==='Packages'&&<><td><div className="adm-package-cell">{r.image_url?<img src={r.image_url} alt=""/>:<span><Compass size={16}/></span>}<div><b>{r.name}</b><small>{r.package_type} · {r.duration}</small></div></div></td><td>{r.location}</td><td><b>{money(r.price)}</b><small className="adm-muted">per traveller</small></td><td><StatusPill value={r.is_active?'Active':'Hidden'}/></td><td>{dateLabel(r.created_at)}</td><td><div className="adm-row-actions"><button title="View package" onClick={()=>openDetails('Packages',r)}><Eye size={16}/></button><button title="Edit package" onClick={()=>setModal({type:'edit-package',record:r})}><Pencil size={16}/></button>{r.is_active?<button className="danger" title="Hide package" onClick={()=>hidePackage(r)}><Trash2 size={16}/></button>:<button className="restore" title="Restore package" onClick={()=>restorePackage(r)}><Check size={16}/></button>}</div></td></>}
      {tab==='Bookings'&&<><td><b className="adm-id">#BK-{String(r.id).padStart(4,'0')}</b><small>{r.package_name}</small></td><td><b>{r.customer}</b><small>{r.email}</small></td><td>{dateLabel(r.from_date)} <span className="adm-date-sep">→</span> {dateLabel(r.to_date)}</td><td>{r.travelers||1} traveller(s)</td><td><StatusPill value={r.status}/></td><td><div className="adm-row-actions"><button title="View booking" onClick={()=>openDetails('Bookings',r)}><Eye size={16}/></button><button title="Update status" onClick={()=>setModal({type:'status',kind:'Bookings',record:r})}><Pencil size={16}/></button></div></td></>}
      {tab==='Users'&&<><td><div className="adm-user-cell"><span className="adm-avatar">{(r.full_name||'T').slice(0,1).toUpperCase()}</span><div><b>{r.full_name}</b><small>Customer #{r.id}</small></div></div></td><td>{r.email}<small>{r.mobile||'No mobile added'}</small></td><td><b>{r.booking_count??'—'}</b></td><td>{dateLabel(r.created_at)}</td><td><div className="adm-row-actions"><button title="View traveller" onClick={()=>openDetails('Users',r)}><Eye size={16}/></button></div></td></>}
      {tab==='Enquiries'&&<><td><b>#{r.id} · {r.subject}</b><small className="adm-truncate">{r.description}</small></td><td><b>{r.full_name}</b><small>{r.email}</small></td><td>{dateLabel(r.created_at)}</td><td><StatusPill value={r.status}/></td><td><div className="adm-row-actions"><button title="View enquiry" onClick={()=>openDetails('Enquiries',r)}><Eye size={16}/></button><button title="Update status" onClick={()=>setModal({type:'status',kind:'Enquiries',record:r})}><Pencil size={16}/></button></div></td></>}
      {tab==='Issues'&&<><td><b>#{r.id} · {r.subject}</b><small className="adm-truncate">{r.description}</small></td><td><b>{r.customer}</b><small>{r.email}</small></td><td>{dateLabel(r.created_at)}</td><td><StatusPill value={r.status}/></td><td><div className="adm-row-actions"><button title="View support ticket" onClick={()=>openDetails('Issues',r)}><Eye size={16}/></button><button title="Update status" onClick={()=>setModal({type:'status',kind:'Issues',record:r})}><Pencil size={16}/></button></div></td></>}
    </tr>)}</tbody></table></div>
  }


  const runAiTest=async()=>{
    setAiTesting(true);setAiTestResult(null)
    try{const r=await api.post('/admin/ai/test');setAiTestResult({ok:true,message:r.data.sample||'Connection successful'})}
    catch(err){setAiTestResult({ok:false,message:apiError(err,'AI connection test failed')})}
    finally{setAiTesting(false)}
  }
  const runMlTest=async e=>{
    e.preventDefault();setMlBusy(true)
    try{const r=await api.post('/ai/recommendations',{query:mlQuery,limit:5});setMlResults(r.data.results||[])}
    catch(err){setToast(apiError(err,'Recommendation test failed'))}
    finally{setMlBusy(false)}
  }
  const renderAI=()=>{
    if(loading&&!aiInsights)return <div className="adm-loading"><span/><b>Loading AI intelligence…</b></div>
    if(!aiInsights)return <EmptyState title="AI insights are unavailable" description={error||'Try refreshing the AI workspace.'} action={<button className="adm-btn primary" onClick={()=>load('AI')}>Try again</button>}/>
    const m=aiInsights.metrics||{},d=aiInsights.demand||{},model=aiInsights.model||{}
    const maxBar=Math.max(1,...(d.booking_counts||[]))
    return <div className="adm-ai-page">
      <div className="adm-section-heading"><div><div className="adm-kicker">INTELLIGENCE CENTRE</div><h2>AI & ML Insights</h2><p>Travel assistant health, package matching and demand intelligence.</p></div><button className="adm-btn secondary" onClick={()=>{setRefreshing(true);load('AI',true)}}><RefreshCw size={14} className={refreshing?'spin':''}/> Refresh insights</button></div>
      <div className="adm-ai-hero"><div className="adm-ai-hero-icon"><Sparkles size={22}/></div><div className="adm-ai-hero-copy"><div className="adm-kicker">WANDERLY INTELLIGENCE LAYER</div><h3>From traveller questions to smarter trip discovery.</h3><p>Conversational SLM, catalogue-grounded answers and a TF-IDF content recommender. Booking demand trends are calculated from your database.</p></div><span className={'adm-ai-connection '+(model.configured?'online':'offline')}><i/>{model.configured?'Wanderly SLM loaded':'Own SLM training required'}</span></div>
      <div className="adm-ai-stat-grid">
        <article className="adm-ai-stat"><span><Bot size={17}/></span><small>Assistant conversations</small><b>{m.assistant_conversations??0}</b><em>{m.assistant_messages??0} messages stored</em></article>
        <article className="adm-ai-stat"><span><Ticket size={17}/></span><small>Total bookings analysed</small><b>{m.total_bookings??0}</b><em>{m.confirmed_bookings??0} confirmed</em></article>
        <article className="adm-ai-stat"><span><Target size={17}/></span><small>Cancellation rate</small><b>{m.cancellation_rate??0}%</b><em>{m.cancelled_bookings??0} cancelled bookings</em></article>
        <article className="adm-ai-stat"><span><Compass size={17}/></span><small>Active packages</small><b>{m.active_packages??0}</b><em>Of {m.catalogue_packages??0} catalogue entries</em></article>
      </div>
      <div className="adm-ai-grid">
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>Wanderly SLM</h3><p>Own Transformer model · random initialization · local inference</p></div><Cpu size={18}/></div>
          <div className="adm-ai-model"><div className="adm-ai-model-logo"><Bot size={22}/></div><div><b>{model.name||'Wanderly-SLM-v1'}</b><small>{model.provider||'self_hosted'} · PyTorch local model runtime</small></div></div>
          <div className="adm-ai-env"><div><span>Model checkpoint</span><b>{model.configured?'Installed':'Not trained / installed'}</b></div><div><span>Weight origin</span><b>Random initialization</b></div><div><span>Inference</span><b>Self-hosted · no LLM API</b></div></div>
          {!model.configured&&<div className="adm-ai-setup"><b>Train our own model — no external model/API key</b><p>On a GPU training machine, install <code>slm/requirements.txt</code>, add approved travel corpus files under <code>slm/data/raw/</code>, then run <code>python -m slm.prepare_data</code>, <code>python -m slm.train_tokenizer</code> and <code>python -m slm.train</code>. This creates our own random-init Transformer checkpoint. Copy <code>slm/artifacts/checkpoint.pt</code> and <code>tokenizer.json</code> to the private inference machine's model directory.</p><a href="https://github.com/rishabhkrr/Tourist-Management-System/tree/modernization/react-python/slm" target="_blank" rel="noreferrer">Open our SLM source and training guide <ArrowRight size={13}/></a></div>}
          <div className="adm-ai-actions"><button className="adm-btn primary" onClick={runAiTest} disabled={!model.configured||aiTesting}>{aiTesting?'Testing…':'Test model connection'} <ArrowRight size={14}/></button>{aiTestResult&&<span className={aiTestResult.ok?'adm-ai-test-ok':'adm-ai-test-error'}>{aiTestResult.ok?'Connected: ':'Test failed: '}{aiTestResult.message}</span>}</div>
        </section>
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>Booking demand trend</h3><p>Monthly booking requests from stored records</p></div><TrendingUp size={18}/></div>
          <div className="adm-ai-forecast"><div><small>Next-month trend estimate</small><b>{d.next_month_forecast??0}</b><span>booking requests</span></div><span className={'adm-ai-confidence '+(d.confidence==='low'?'low':'')}>{d.confidence||'low'} confidence</span></div>
          <div className="adm-ai-chart">{(d.months||[]).map((month,i)=><div className="adm-ai-chart-col" key={month}><div className="adm-ai-chart-value">{d.booking_counts?.[i]||0}</div><div className="adm-ai-chart-track"><i style={{height:Math.max(4,((d.booking_counts?.[i]||0)/maxBar)*100)+'%'}}/></div><small>{month.slice(5)}</small></div>)}</div>
          <p className="adm-ai-method">{d.method||'Trend estimate'} · {d.sample_size??0} source records</p>
        </section>
      </div>
      <div className="adm-ai-grid">
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>ML package matcher</h3><p>Test content-based recommendations using TF-IDF similarity</p></div><Target size={18}/></div>
          <form className="adm-ai-reco-form" onSubmit={runMlTest}><input value={mlQuery} onChange={e=>setMlQuery(e.target.value)} placeholder="e.g. beach holiday under ₹20,000" minLength="2" required/><button className="adm-btn primary" disabled={mlBusy}>{mlBusy?'Matching…':'Run match'} <ArrowRight size={14}/></button></form>
          {mlResults.length>0?<div className="adm-ai-reco-results">{mlResults.map(x=><div key={x.id}><span><b>{x.name}</b><small>{x.location} · {x.match_reason}</small></span><strong>{money(x.price)}</strong></div>)}</div>:<div className="adm-ai-placeholder">Try a destination, travel mood or budget to inspect the recommendation ranking.</div>}
        </section>
        <section className="adm-panel"><div className="adm-panel-head"><div><h3>Most booked packages</h3><p>Ranking calculated from booking records</p></div><BarChart3 size={18}/></div>
          {(aiInsights.popular_packages||[]).length?<div className="adm-ai-ranking">{aiInsights.popular_packages.map((x,i)=><div key={x.name}><span className="adm-ai-rank">{i+1}</span><b>{x.name}</b><strong>{x.bookings} bookings</strong></div>)}</div>:<div className="adm-ai-placeholder">Package popularity will appear when booking activity is recorded.</div>}
        </section>
      </div>
      <div className="adm-panel adm-ai-disclaimer"><CircleAlert size={16}/><span><b>Forecasting note:</b> demand estimates are statistical trend projections, not guaranteed future bookings. Confidence is marked low when the dataset is small. The package matcher ranks catalogue text and stated preferences; it does not promise availability.</span></div>
    </div>
  }

  const renderSection=()=>{
    if(tab==='Overview')return renderOverview()
    if(tab==='AI')return renderAI()
    const filters=tab==='Packages'?['All','Active','Hidden']:tab==='Users'?[]:['All',...(statusOptions[tab]||[])]
    return <div className="adm-section">
      <div className="adm-section-heading"><div><div className="adm-kicker">{tab==='Users'?'CUSTOMER DIRECTORY':'MANAGEMENT'}</div><h2>{title?.label}</h2><p>{title?.description}</p></div>{tab==='Packages'&&<button className="adm-btn primary" onClick={()=>setModal({type:'edit-package',record:null})}><Plus size={16}/> Add package</button>}</div>
      <div className="adm-toolbar"><div className="adm-search"><Search size={17}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder={'Search '+tab.toLowerCase()+'…'}/>{search&&<button onClick={()=>setSearch('')} aria-label="Clear search"><X size={15}/></button>}</div>
        {filters.length>0&&<label className="adm-filter"><Filter size={15}/><select value={filter} onChange={e=>setFilter(e.target.value)}>{filters.map(x=><option key={x}>{x}</option>)}</select></label>}
        <label className="adm-filter"><ArrowDownUp size={15}/><select value={sort} onChange={e=>setSort(e.target.value)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option>{tab==='Packages'&&<><option value="price-low">Price: low to high</option><option value="price-high">Price: high to low</option></>}<option value="name">Name A–Z</option></select></label>
        <button className="adm-btn secondary export" onClick={()=>exportRows()}><Download size={15}/> Export CSV</button>
        <button className="adm-icon-button refresh" title="Refresh data" onClick={()=>{setRefreshing(true);load(tab,true)}}><RefreshCw size={17} className={refreshing?'spin':''}/></button>
      </div>
      <div className="adm-list-summary"><span><b>{filtered.length}</b> of {rows.length} records</span><span>{filter==='All'?'All statuses':filter}</span></div>
      {renderTable()}
    </div>
  }

  const renderDetail=()=>{
    const r=modal.record,k=modal.kind
    if(k==='Packages')return <div className="adm-detail"><div className="adm-detail-cover">{r.image_url?<img src={r.image_url} alt={r.name}/>:<span><Compass size={36}/></span>}<StatusPill value={r.is_active?'Active':'Hidden'}/></div><div className="adm-detail-title"><div><small>{r.package_type} · Package #{r.id}</small><h3>{r.name}</h3><p><MapPin size={14}/>{r.location} · {r.duration}</p></div><b>{money(r.price)}<small>per traveller</small></b></div><div className="adm-detail-grid"><div><small>Rating</small><b>{r.rating||'—'} / 5</b></div><div><small>Created</small><b>{dateLabel(r.created_at)}</b></div></div><h4>Highlights</h4><p>{r.features||'No highlights provided.'}</p><h4>Package description</h4><p>{r.details||'No description provided.'}</p><div className="adm-modal-actions"><button className="adm-btn secondary" onClick={()=>setModal({type:'edit-package',record:r})}><Pencil size={15}/> Edit package</button><button className="adm-btn primary" onClick={()=>setModal(null)}>Done</button></div></div>
    if(k==='Bookings')return <div className="adm-detail"><div className="adm-detail-number"><span>BOOKING REFERENCE</span><b>#BK-{String(r.id).padStart(4,'0')}</b><StatusPill value={r.status}/></div><h3>{r.package_name}</h3><div className="adm-detail-grid"><div><small>Traveller</small><b>{r.customer}</b></div><div><small>Email</small><b>{r.email}</b></div><div><small>Mobile</small><b>{r.mobile||'Not provided'}</b></div><div><small>Travellers</small><b>{r.travelers||1}</b></div><div><small>Departure</small><b>{dateLabel(r.from_date)}</b></div><div><small>Return</small><b>{dateLabel(r.to_date)}</b></div><div><small>Requested on</small><b>{dateLabel(r.created_at)}</b></div></div><h4>Customer note</h4><p>{r.comment||'No additional note from the traveller.'}</p><div className="adm-modal-actions"><button className="adm-btn secondary" onClick={()=>setModal({type:'status',kind:'Bookings',record:r})}><Pencil size={15}/> Update status</button><button className="adm-btn primary" onClick={()=>setModal(null)}>Close</button></div></div>
    if(k==='Users')return <div className="adm-detail"><div className="adm-profile"><span>{(r.full_name||'T').slice(0,1).toUpperCase()}</span><div><h3>{r.full_name}</h3><p>Traveller account · #{r.id}</p></div></div><div className="adm-detail-grid"><div><small>Email address</small><b>{r.email}</b></div><div><small>Mobile number</small><b>{r.mobile||'Not provided'}</b></div><div><small>Registered on</small><b>{dateLabel(r.created_at)}</b></div><div><small>Total bookings</small><b>{r.booking_count??'—'}</b></div><div><small>Confirmed booking value</small><b>{r.confirmed_value!=null?money(r.confirmed_value):'—'}</b></div></div><div className="adm-modal-actions"><a className="adm-btn secondary" href={'mailto:'+r.email}><Mail size={15}/> Email traveller</a><button className="adm-btn primary" onClick={()=>setModal(null)}>Done</button></div></div>
    if(k==='Enquiries')return <div className="adm-detail"><div className="adm-detail-number"><span>ENQUIRY #{r.id}</span><StatusPill value={r.status}/></div><h3>{r.subject}</h3><div className="adm-detail-grid"><div><small>Name</small><b>{r.full_name}</b></div><div><small>Email</small><b>{r.email}</b></div><div><small>Mobile</small><b>{r.mobile||'Not provided'}</b></div><div><small>Received</small><b>{dateLabel(r.created_at)}</b></div></div><h4>Message</h4><p className="adm-message">{r.description}</p><div className="adm-modal-actions"><a className="adm-btn secondary" href={'mailto:'+r.email+'?subject='+encodeURIComponent('Re: '+r.subject)}><Mail size={15}/> Reply by email</a><button className="adm-btn primary" onClick={()=>setModal({type:'status',kind:'Enquiries',record:r})}>Update status</button></div></div>
    return <div className="adm-detail"><div className="adm-detail-number"><span>SUPPORT TICKET #{r.id}</span><StatusPill value={r.status}/></div><h3>{r.subject}</h3><div className="adm-detail-grid"><div><small>Traveller</small><b>{r.customer}</b></div><div><small>Email</small><b>{r.email}</b></div><div><small>Created</small><b>{dateLabel(r.created_at)}</b></div></div><h4>Issue description</h4><p className="adm-message">{r.description}</p><div className="adm-modal-actions"><a className="adm-btn secondary" href={'mailto:'+r.email+'?subject='+encodeURIComponent('Support ticket #'+r.id)}><Mail size={15}/> Contact customer</a><button className="adm-btn primary" onClick={()=>setModal({type:'status',kind:'Issues',record:r})}>Update status</button></div></div>
  }

  return <main className="adm-shell">
    <aside className="adm-sidebar"><Link to="/" className="adm-brand"><span><Compass size={18}/></span>wanderly<em>.</em></Link><div className="adm-sidebar-caption">WORKSPACE</div><nav>{modules.map(m=><button key={m.id} className={tab===m.id?'active':''} onClick={()=>{setTab(m.id);setSearch('');setFilter('All')}}><m.icon size={18}/><span>{m.label}</span>{m.id==='Bookings'&&data.Bookings.some(x=>x.status==='Pending')&&<i>{data.Bookings.filter(x=>x.status==='Pending').length}</i>}</button>)}</nav><div className="adm-sidebar-bottom"><div className="adm-secure"><ShieldCheck size={16}/><span><b>Secure workspace</b><small>Administrator access</small></span></div><div className="adm-admin-profile"><span>{(user.full_name||'A').slice(0,1).toUpperCase()}</span><div><b>{user.full_name||'Administrator'}</b><small>{user.email}</small></div></div><Link to="/" className="adm-back"><ArrowLeft size={15}/> Back to website</Link></div></aside>
    <section className="adm-main"><header className="adm-topbar"><div className="adm-breadcrumb">WANDERLY <span>/</span> ADMIN <span>/</span> <b>{tab.toUpperCase()}</b></div><div className="adm-top-actions"><span className="adm-live"><i/> System online</span><button className="adm-icon-button" onClick={()=>{setRefreshing(true);load(tab,true)}} title="Refresh workspace"><RefreshCw size={17} className={refreshing?'spin':''}/></button><span className="adm-top-user">{user.full_name||'Admin'}</span></div></header>
      <div className="adm-content">{error&&tab==='Overview'&&<div className="adm-inline-error"><CircleAlert size={16}/>{error}<button onClick={()=>load('Overview')}>Retry</button></div>}{renderSection()}</div>
      <footer className="adm-footer"><span>Wanderly Management Workspace</span><span>Secure admin access · {new Date().getFullYear()}</span></footer>
    </section>
    {modal?.type==='edit-package'&&<AdminModal title={modal.record?.id?'Edit package':'Create a travel package'} subtitle="Keep every detail accurate before publishing it to the catalogue." onClose={()=>setModal(null)} wide><PackageEditor record={modal.record} onCancel={()=>setModal(null)} onSave={savePackage} busy={busy}/></AdminModal>}
    {modal?.type==='detail'&&<AdminModal title={modal.kind==='Users'?'Traveller details':modal.kind==='Packages'?'Package details':modal.kind==='Bookings'?'Booking details':modal.kind==='Enquiries'?'Enquiry details':'Support ticket details'} subtitle="Record overview and available actions." onClose={()=>setModal(null)} wide={modal.kind==='Packages'}>{renderDetail()}</AdminModal>}
    {modal?.type==='status'&&<AdminModal title={"Update "+modal.kind.slice(0,-1).toLowerCase()+" status"} subtitle="Choose the next state. You will confirm the change before it is saved." onClose={()=>setModal(null)}><div className="adm-status-picker">{statusOptions[modal.kind].map(s=><button key={s} className={(modal.record.status===s?'selected ':'')+statusClass(s)} onClick={()=>setModal({...modal,nextStatus:s})}><StatusPill value={s}/>{modal.record.status===s?<CheckCircle2 size={17}/>:<span/>}</button>)}</div><div className="adm-modal-actions"><button className="adm-btn secondary" onClick={()=>setModal(null)}>Cancel</button><button className="adm-btn primary" disabled={!modal.nextStatus||modal.nextStatus===modal.record.status} onClick={()=>{updateStatus(modal.kind,modal.record,modal.nextStatus);setModal(null)}}>Continue <ArrowRight size={15}/></button></div></AdminModal>}
    {confirm&&<ConfirmModal item={confirm} onCancel={()=>setConfirm(null)} onConfirm={runConfirm} busy={busy}/>}
  </main>
}
