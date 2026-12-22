import { useEffect, useRef, useState } from 'react'
import { ArrowUp, Bot, Check, ChevronDown, Compass, ExternalLink, MessageCircle, Minus, Plus, RotateCcw, Send, Sparkles, ThumbsDown, ThumbsUp, X } from 'lucide-react'
import api from './api'

const INTRO = "Hi! I’m Wanderly AI. Tell me where you want to go, your budget, dates or travel style. I can recommend packages, help plan an itinerary and guide you through booking."
const STARTERS = ["Find trips under ₹20,000","Plan a 5-day family trip","Suggest a nature getaway","How do I book a package?"]

function createSessionId(){
  try{return window.crypto.randomUUID()}catch{return 'wly-'+Date.now()+'-'+Math.random().toString(36).slice(2)}
}

export default function AssistantWidget({user}){
  const [open,setOpen]=useState(false)
  const [sessionId,setSessionId]=useState('')
  const [messages,setMessages]=useState([{role:'assistant',content:INTRO}])
  const [input,setInput]=useState('')
  const [busy,setBusy]=useState(false)
  const [configured,setConfigured]=useState(false)
  const [quickReplies,setQuickReplies]=useState(STARTERS)
  const scrollRef=useRef(null)
  const scope=user?.id||'guest'

  useEffect(()=>{
    const storageKey='wanderly_ai_session_'+scope
    let id=localStorage.getItem(storageKey)
    if(!id){id=createSessionId();localStorage.setItem(storageKey,id)}
    setSessionId(id)
    setMessages([{role:'assistant',content:INTRO}])
    api.get('/assistant/status').then(r=>setConfigured(!!r.data?.configured)).catch(()=>setConfigured(false))
    api.get('/assistant/history',{params:{session_id:id}}).then(r=>{
      if(r.data?.messages?.length){
        setMessages(r.data.messages.map(m=>({id:m.id,role:m.role,content:m.content,helpful:m.helpful})))
      }
    }).catch(()=>{})
  },[scope])

  useEffect(()=>{
    if(scrollRef.current)scrollRef.current.scrollTop=scrollRef.current.scrollHeight
  },[messages,busy,open])

  const send=async(raw=input)=>{
    const text=String(raw||'').trim()
    if(!text||busy||!sessionId)return
    setInput('')
    setMessages(old=>[...old,{role:'user',content:text}])
    setBusy(true)
    try{
      const r=await api.post('/assistant/chat',{session_id:sessionId,message:text})
      const msg={id:r.data.message_id,role:'assistant',content:r.data.reply,recommended_packages:r.data.recommended_packages||[],ai_used:r.data.ai_used}
      setMessages(old=>[...old,msg])
      if(r.data.quick_replies?.length)setQuickReplies(r.data.quick_replies)
    }catch(err){
      const detail=typeof err.response?.data?.detail==='string'?err.response.data.detail:'I couldn’t reach the assistant service. Please try again.'
      setMessages(old=>[...old,{role:'assistant',content:detail+' You can still browse the travel catalogue or contact our support team.'}])
    }finally{setBusy(false)}
  }
  const feedback=async(messageId,helpful)=>{
    try{
      await api.post('/assistant/feedback',{session_id:sessionId,message_id:messageId,helpful})
      setMessages(old=>old.map(m=>m.id===messageId?{...m,helpful}:m))
    }catch{}
  }
  const reset=async()=>{
    if(!window.confirm('Clear this conversation?'))return
    try{await api.delete('/assistant/conversations/'+sessionId)}catch{}
    const id=createSessionId()
    localStorage.setItem('wanderly_ai_session_'+scope,id)
    setSessionId(id);setMessages([{role:'assistant',content:INTRO}]);setQuickReplies(STARTERS)
  }
  const submit=e=>{e.preventDefault();send()}
  const onKeyDown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}}

  return <>
    {!open&&<button className="wly-ai-launcher" onClick={()=>setOpen(true)} aria-label="Open Wanderly AI assistant"><span className="wly-ai-launcher-icon"><Sparkles size={21}/></span><span>Ask Wanderly AI</span><i/></button>}
    {open&&<section className="wly-ai-window" aria-label="Wanderly AI chat">
      <header className="wly-ai-header"><div className="wly-ai-avatar"><Compass size={19}/><i/></div><div className="wly-ai-header-title"><b>Wanderly AI</b><small><span/> Travel assistant · {configured?'AI connected':'Catalogue mode'}</small></div><div className="wly-ai-header-actions"><button onClick={reset} title="New conversation" aria-label="New conversation"><RotateCcw size={16}/></button><button onClick={()=>setOpen(false)} title="Minimize chat" aria-label="Minimize chat"><Minus size={18}/></button><button onClick={()=>setOpen(false)} title="Close chat" aria-label="Close chat"><X size={18}/></button></div></header>
      <div className="wly-ai-context"><Sparkles size={13}/><span>Recommendations are matched against Wanderly’s live package catalogue.</span></div>
      <div className="wly-ai-messages" ref={scrollRef}>
        <div className="wly-ai-day"><span>YOUR TRAVEL CONCIERGE</span></div>
        {messages.map((m,i)=><div className={'wly-ai-message '+(m.role==='user'?'user':'assistant')} key={m.id||i}>
          {m.role==='assistant'&&<span className="wly-ai-mini-avatar"><Bot size={14}/></span>}
          <div className="wly-ai-bubble">
            <div className="wly-ai-copy">{m.content}</div>
            {m.recommended_packages?.length>0&&<div className="wly-ai-package-list">{m.recommended_packages.slice(0,3).map(p=><a className="wly-ai-package" href={'/package/'+p.id} key={p.id}><img src={p.image_url||'https://images.unsplash.com/photo-1470770841072-f978cf4d019e?w=320'} alt=""/><span><b>{p.name}</b><small>{p.location} · {p.duration}</small><strong>₹{Number(p.price).toLocaleString('en-IN')} / traveller</strong></span><ExternalLink size={14}/></a>)}</div>}
            {m.role==='assistant'&&m.id&&<div className="wly-ai-feedback"><span>Was this helpful?</span><button className={m.helpful===true?'chosen':''} onClick={()=>feedback(m.id,true)} aria-label="Helpful"><ThumbsUp size={13}/></button><button className={m.helpful===false?'chosen':''} onClick={()=>feedback(m.id,false)} aria-label="Not helpful"><ThumbsDown size={13}/></button></div>}
          </div>
        </div>)}
        {busy&&<div className="wly-ai-message assistant"><span className="wly-ai-mini-avatar"><Bot size={14}/></span><div className="wly-ai-bubble"><div className="wly-ai-typing"><i/><i/><i/></div></div></div>}
        {messages.length===1&&!busy&&<div className="wly-ai-starters">{STARTERS.map(s=><button key={s} onClick={()=>send(s)}>{s}<ArrowUp size={12}/></button>)}</div>}
      </div>
      {quickReplies.length>0&&messages.length>1&&!busy&&<div className="wly-ai-quick-replies">{quickReplies.slice(0,3).map(s=><button key={s} onClick={()=>send(s)}>{s}</button>)}</div>}
      <form className="wly-ai-compose" onSubmit={submit}><textarea value={input} onChange={e=>setInput(e.target.value)} onKeyDown={onKeyDown} rows="1" maxLength="2000" placeholder="Ask about destinations, budget, bookings…" disabled={busy}/><button type="submit" disabled={!input.trim()||busy} aria-label="Send message"><ArrowUp size={18}/></button></form>
      <div className="wly-ai-disclaimer">AI suggestions can be imperfect. Booking requests are confirmed by our travel team.</div>
    </section>}
  </>
}
