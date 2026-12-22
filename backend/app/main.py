import os
import json
import re
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pathlib import Path
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload
from .database import Base, engine, get_db, SessionLocal
from . import models, schemas
from .security import hash_password, verify_password, create_access_token, get_current_user, get_optional_user, require_admin
from .assistant_ai import model_config, recommend_packages, generate_reply, fallback_reply

SAMPLE_PACKAGES = [
 dict(name="Himalayan Escape",package_type="Adventure",location="Manali, India",duration="5 days / 4 nights",price=18999,image_url="https://images.unsplash.com/photo-1626621341517-bbf3d9990a23?w=1200",features="Mountain views • Solang Valley • Local experiences",details="A refreshing mountain escape with guided sightseeing, comfortable stays and time to explore Old Manali.",rating=4.9),
 dict(name="Serene Kerala Backwaters",package_type="Nature",location="Alleppey, India",duration="4 days / 3 nights",price=22999,image_url="https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?w=1200",features="Houseboat • Breakfast • Backwater cruise",details="Cruise through palm-lined canals, enjoy Kerala cuisine and unwind in a traditional houseboat.",rating=4.8),
 dict(name="Royal Rajasthan Trail",package_type="Culture",location="Jaipur & Udaipur, India",duration="6 days / 5 nights",price=27999,image_url="https://images.unsplash.com/photo-1599661046827-dacff0c0f09a?w=1200",features="Heritage forts • City palace • Guided tour",details="Discover vibrant bazaars, majestic forts and lakeside architecture on this cultural journey.",rating=4.8),
 dict(name="Goa Coast & Calm",package_type="Beach",location="Goa, India",duration="4 days / 3 nights",price=15999,image_url="https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?w=1200",features="Beach stay • Sunset cruise • Breakfast",details="A relaxed coastal break with beach time, local food and a sunset cruise.",rating=4.7),
 dict(name="The Taj & Agra Experience",package_type="Culture",location="Agra, India",duration="2 days / 1 night",price=8999,image_url="https://images.unsplash.com/photo-1564507592333-c60657eea523?w=1200",features="Taj Mahal • Fort visit • Local guide",details="See India's iconic marble monument and explore the history of Mughal Agra.",rating=4.9),
 dict(name="Meghalaya Cloud Country",package_type="Nature",location="Shillong & Cherrapunji, India",duration="5 days / 4 nights",price=21999,image_url="https://images.unsplash.com/photo-1511497584788-876760111969?w=1200",features="Waterfalls • Living root bridges • Scenic drives",details="Explore misty hills, lush valleys and spectacular waterfalls in Northeast India.",rating=4.8),
]

@asynccontextmanager
async def lifespan(app: FastAPI):
 Base.metadata.create_all(bind=engine)
 db=SessionLocal()
 try:
  if (db.scalar(select(func.count(models.Package.id))) or 0)==0:
   db.add_all([models.Package(**x) for x in SAMPLE_PACKAGES])
  # Development-only demo users. Production admins must be explicitly configured
  # with ADMIN_EMAIL and ADMIN_PASSWORD; no public default admin is seeded.
  app_env = os.getenv("APP_ENV", "development").lower()
  admin_email = os.getenv("ADMIN_EMAIL")
  admin_password = os.getenv("ADMIN_PASSWORD")
  if app_env != "production":
   admin_email = admin_email or "admin@wanderly.local"
   admin_password = admin_password or "Admin123!"
  if admin_email and admin_password and not db.scalar(select(models.User).where(models.User.email == admin_email.lower())):
   db.add(models.User(full_name="Wanderly Admin",email=admin_email.lower(),password_hash=hash_password(admin_password),is_admin=True))
  if app_env != "production" and not db.scalar(select(models.User).where(models.User.email=="traveler@example.com")):
   db.add(models.User(full_name="Alex Morgan",email="traveler@example.com",password_hash=hash_password("Traveler123!")))
  db.commit()
 finally: db.close()
 yield

app=FastAPI(title="Wanderly Travel API",version="1.0.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=os.getenv("CORS_ORIGINS","http://localhost:5173").split(","),allow_credentials=True,allow_methods=["*"],allow_headers=["*"])

@app.get("/api/health")
def health(): return {"status":"ok","service":"Wanderly API"}

@app.post("/api/auth/register",response_model=schemas.TokenOut,status_code=201)
def register(data:schemas.UserCreate,db:Session=Depends(get_db)):
 email=data.email.lower()
 if db.scalar(select(models.User).where(models.User.email==email)): raise HTTPException(409,"An account with this email already exists")
 user=models.User(full_name=data.full_name,email=email,mobile=data.mobile,password_hash=hash_password(data.password))
 db.add(user);db.commit();db.refresh(user)
 return {"access_token":create_access_token(user.id),"user":user}

@app.post("/api/auth/login",response_model=schemas.TokenOut)
def login(data:schemas.LoginInput,db:Session=Depends(get_db)):
 user=db.scalar(select(models.User).where(models.User.email==data.email.lower()))
 if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Email or password is incorrect")
 return {"access_token":create_access_token(user.id),"user":user}

@app.get("/api/auth/me",response_model=schemas.UserOut)
def me(user:models.User=Depends(get_current_user)): return user

@app.get("/api/packages",response_model=list[schemas.PackageOut])
def packages(search:str="",category:str="",db:Session=Depends(get_db)):
 stmt=select(models.Package).where(models.Package.is_active.is_(True))
 if search:
  term=f"%{search.strip()}%";stmt=stmt.where(models.Package.name.ilike(term)|models.Package.location.ilike(term))
 if category and category!="All": stmt=stmt.where(models.Package.package_type==category)
 return db.scalars(stmt.order_by(models.Package.created_at.desc())).all()

@app.get("/api/packages/{package_id}",response_model=schemas.PackageOut)
def package_detail(package_id:int,db:Session=Depends(get_db)):
 item=db.get(models.Package,package_id)
 if not item or not item.is_active: raise HTTPException(404,"Package not found")
 return item

@app.post("/api/bookings",response_model=schemas.BookingOut,status_code=201)
def create_booking(data:schemas.BookingIn,user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
 package=db.get(models.Package,data.package_id)
 if not package or not package.is_active: raise HTTPException(404,"Package not found")
 booking=models.Booking(**data.model_dump(),user_id=user.id);db.add(booking);db.commit();db.refresh(booking)
 return booking

@app.get("/api/bookings/mine")
def my_bookings(user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
 rows=db.scalars(select(models.Booking).options(joinedload(models.Booking.package)).where(models.Booking.user_id==user.id).order_by(models.Booking.created_at.desc())).unique().all()
 return [{"id":b.id,"package_id":b.package_id,"package_name":b.package.name,"location":b.package.location,"image_url":b.package.image_url,"from_date":b.from_date,"to_date":b.to_date,"travelers":b.travelers,"status":b.status,"created_at":b.created_at} for b in rows]

@app.post("/api/enquiries",status_code=201)
def create_enquiry(data:schemas.EnquiryIn,db:Session=Depends(get_db)):
 row=models.Enquiry(**data.model_dump());db.add(row);db.commit();db.refresh(row)
 return {"id":row.id,"message":"Your enquiry has been received"}

@app.post("/api/issues",status_code=201)
def create_issue(data:schemas.IssueIn,user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
 row=models.SupportIssue(**data.model_dump(),user_id=user.id);db.add(row);db.commit();db.refresh(row)
 return {"id":row.id,"message":"Support ticket created"}

@app.get("/api/issues/mine")
def my_issues(user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
 return db.scalars(select(models.SupportIssue).where(models.SupportIssue.user_id==user.id).order_by(models.SupportIssue.created_at.desc())).all()

@app.get("/api/admin/overview")
def admin_overview(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 return {
  "packages":db.scalar(select(func.count(models.Package.id))) or 0,
  "active_packages":db.scalar(select(func.count(models.Package.id)).where(models.Package.is_active.is_(True))) or 0,
  "hidden_packages":db.scalar(select(func.count(models.Package.id)).where(models.Package.is_active.is_(False))) or 0,
  "bookings":db.scalar(select(func.count(models.Booking.id))) or 0,
  "confirmed_bookings":db.scalar(select(func.count(models.Booking.id)).where(models.Booking.status=="Confirmed")) or 0,
  "pending_bookings":db.scalar(select(func.count(models.Booking.id)).where(models.Booking.status=="Pending")) or 0,
  "users":db.scalar(select(func.count(models.User.id)).where(models.User.is_admin.is_(False))) or 0,
  "pending_enquiries":db.scalar(select(func.count(models.Enquiry.id)).where(models.Enquiry.status=="Pending")) or 0,
  "open_issues":db.scalar(select(func.count(models.SupportIssue.id)).where(models.SupportIssue.status!="Resolved")) or 0,
  "revenue":db.scalar(select(func.coalesce(func.sum(models.Package.price*models.Booking.travelers),0)).join(models.Booking,models.Booking.package_id==models.Package.id).where(models.Booking.status=="Confirmed")) or 0
 }

@app.get("/api/admin/bookings")
def admin_bookings(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 rows=db.scalars(select(models.Booking).options(joinedload(models.Booking.package),joinedload(models.Booking.user)).order_by(models.Booking.created_at.desc())).unique().all()
 return [{
  "id":b.id,"package_id":b.package_id,"package_name":b.package.name,
  "location":b.package.location,"image_url":b.package.image_url,"package_price":b.package.price,
  "customer":b.user.full_name,"email":b.user.email,"mobile":b.user.mobile,
  "from_date":b.from_date,"to_date":b.to_date,"travelers":b.travelers,
  "comment":b.comment,"status":b.status,"created_at":b.created_at
 } for b in rows]

@app.patch("/api/admin/bookings/{booking_id}")
def update_booking(booking_id:int,status:str=Query(...,pattern="^(Pending|Confirmed|Cancelled)$"),_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 row=db.get(models.Booking,booking_id)
 if not row: raise HTTPException(404,"Booking not found")
 row.status=status;db.commit();return {"message":"Booking updated","status":status}

@app.get("/api/admin/packages",response_model=list[schemas.PackageOut])
def admin_packages(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 return db.scalars(select(models.Package).order_by(models.Package.created_at.desc())).all()

@app.post("/api/admin/packages",response_model=schemas.PackageOut,status_code=201)
def admin_create_package(data:schemas.PackageIn,_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 row=models.Package(**data.model_dump());db.add(row);db.commit();db.refresh(row);return row

@app.put("/api/admin/packages/{package_id}",response_model=schemas.PackageOut)
def admin_update_package(package_id:int,data:schemas.PackageIn,_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 row=db.get(models.Package,package_id)
 if not row: raise HTTPException(404,"Package not found")
 for key,value in data.model_dump().items(): setattr(row,key,value)
 db.commit();db.refresh(row);return row

@app.delete("/api/admin/packages/{package_id}",status_code=204)
def admin_delete_package(package_id:int,_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 row=db.get(models.Package,package_id)
 if not row: raise HTTPException(404,"Package not found")
 row.is_active=False;db.commit()

@app.get("/api/admin/users")
def admin_users(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 users=db.scalars(select(models.User).where(models.User.is_admin.is_(False)).order_by(models.User.created_at.desc())).all()
 result=[]
 for user in users:
  booking_count=db.scalar(select(func.count(models.Booking.id)).where(models.Booking.user_id==user.id)) or 0
  confirmed_value=db.scalar(
   select(func.coalesce(func.sum(models.Package.price*models.Booking.travelers),0))
   .join(models.Booking,models.Booking.package_id==models.Package.id)
   .where(models.Booking.user_id==user.id,models.Booking.status=="Confirmed")
  ) or 0
  result.append({
   "id":user.id,"full_name":user.full_name,"email":user.email,"mobile":user.mobile,
   "is_admin":user.is_admin,"created_at":user.created_at,
   "booking_count":booking_count,"confirmed_value":confirmed_value
  })
 return result

@app.get("/api/admin/enquiries")
def admin_enquiries(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 return db.scalars(select(models.Enquiry).order_by(models.Enquiry.created_at.desc())).all()

@app.patch("/api/admin/enquiries/{enquiry_id}")
def update_enquiry(enquiry_id:int,status:str=Query(...,pattern="^(Pending|Read|Resolved)$"),_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 row=db.get(models.Enquiry,enquiry_id)
 if not row: raise HTTPException(404,"Enquiry not found")
 row.status=status;db.commit();return {"status":status}

@app.get("/api/admin/issues")
def admin_issues(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 rows=db.scalars(select(models.SupportIssue).options(joinedload(models.SupportIssue.user)).order_by(models.SupportIssue.created_at.desc())).unique().all()
 return [{
  "id":x.id,"customer":x.user.full_name,"email":x.user.email,"mobile":x.user.mobile,
  "subject":x.subject,"description":x.description,"status":x.status,"created_at":x.created_at
 } for x in rows]

@app.patch("/api/admin/issues/{issue_id}")
def update_issue(issue_id:int,status:str=Query(...,pattern="^(Open|In Progress|Resolved)$"),_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 row=db.get(models.SupportIssue,issue_id)
 if not row: raise HTTPException(404,"Issue not found")
 row.status=status;db.commit();return {"status":status}


# ------------------------------------------------------------
# AI / SLM assistant and machine-learning recommendations
# ------------------------------------------------------------
@app.get("/api/assistant/status")
def assistant_status():
 cfg=model_config()
 return {"configured":cfg["configured"],"provider":cfg["provider"],"model":cfg["model"]}

@app.get("/api/assistant/history")
def assistant_history(session_id:str=Query(...,min_length=20,max_length=80),user:models.User|None=Depends(get_optional_user),db:Session=Depends(get_db)):
 session=db.scalar(select(models.AssistantSession).where(models.AssistantSession.session_key==session_id))
 if not session: return {"session_id":session_id,"messages":[]}
 if session.user_id is not None and (not user or session.user_id!=user.id):
  raise HTTPException(403,"This conversation belongs to another account")
 if session.user_id is None and user:
  session.user_id=user.id;db.commit()
 rows=db.scalars(select(models.AssistantMessage).where(models.AssistantMessage.session_id==session.id).order_by(models.AssistantMessage.created_at.asc()).limit(80)).all()
 return {"session_id":session_id,"messages":[{"id":m.id,"role":m.role,"content":m.content,"helpful":m.helpful,"created_at":m.created_at} for m in rows]}

@app.post("/api/assistant/chat")
def assistant_chat(data:schemas.AssistantChatIn,user:models.User|None=Depends(get_optional_user),db:Session=Depends(get_db)):
 message=data.message.strip()
 if not message: raise HTTPException(422,"Please enter a message")
 session=db.scalar(select(models.AssistantSession).where(models.AssistantSession.session_key==data.session_id))
 if session and session.user_id is not None and (not user or session.user_id!=user.id):
  raise HTTPException(403,"This conversation belongs to another account")
 if not session:
  session=models.AssistantSession(session_key=data.session_id,user_id=user.id if user else None)
  db.add(session);db.commit();db.refresh(session)
 elif session.user_id is None and user:
  session.user_id=user.id;db.commit()

 db.add(models.AssistantMessage(session_id=session.id,role="user",content=message))
 session.updated_at=datetime.utcnow()
 db.commit()
 history_rows=db.scalars(
  select(models.AssistantMessage).where(models.AssistantMessage.session_id==session.id)
  .order_by(models.AssistantMessage.created_at.desc(),models.AssistantMessage.id.desc()).limit(12)
 ).all()
 history=[{"role":m.role,"content":m.content} for m in reversed(history_rows)]
 packages=db.scalars(select(models.Package).where(models.Package.is_active.is_(True))).all()
 budget_match=re.search(r"(?:under|below|within|max(?:imum)?|budget(?: of)?|less than)\s*(?:₹|rs\.?\s*)?([\d,]+)",message.lower())
 budget_max=float(budget_match.group(1).replace(",","")) if budget_match else None
 recommendation_rows=recommend_packages(packages,message,budget_max=budget_max,limit=4)
 bookings=[]
 if user:
  own=db.scalars(
   select(models.Booking).options(joinedload(models.Booking.package))
   .where(models.Booking.user_id==user.id).order_by(models.Booking.created_at.desc()).limit(5)
  ).unique().all()
  bookings=[{"id":b.id,"package_name":b.package.name,"status":b.status,"from_date":str(b.from_date),"to_date":str(b.to_date),"travelers":b.travelers} for b in own]

 catalogue_context=[{"id":p["id"],"name":p["name"],"destination":p["location"],"category":p["package_type"],"duration":p["duration"],"price_inr":p["price"],"rating":p["rating"],"highlights":p["features"]} for p in recommendation_rows]
 system_prompt=(
  "You are Wanderly's friendly travel assistant. Be concise, warm, and useful. "
  "Use only the supplied live catalogue and authenticated traveller booking data for factual claims. "
  "Never invent package availability, inclusions, prices, discounts, booking status, transport, visa rules, or payment status. "
  "If a detail is absent, say the travel team must confirm it. Do not claim a booking has been made or changed. "
  "You may recommend packages and draft day-wise itineraries as suggestions, clearly labelling estimates. "
  "Never ask for passwords, OTPs, card numbers, government IDs, or other payment credentials. "
  "For booking actions, direct the traveller to the package page and explain that a request is only confirmed by the travel team. "
  "For support issues, direct signed-in users to /support. Use the same language as the traveller when practical. "
  "Do not output private chain-of-thought; provide only the final answer.\n\n"
  "LIVE PACKAGE CATALOGUE MATCHES (INR per traveller):\n"+json.dumps(catalogue_context,ensure_ascii=False)+"\n\n"
  "AUTHENTICATED TRAVELLER BOOKINGS (only this account):\n"+json.dumps(bookings,ensure_ascii=False)
 )
 ai_used=False
 try:
  reply=generate_reply(system_prompt,history)
  ai_used=True
 except Exception as exc:
  reply=fallback_reply(message,recommendation_rows,bookings)
  if str(exc)!="AI_MODEL_NOT_CONFIGURED":
   reply+=" The AI service is temporarily unavailable; I have kept the live package suggestions below."
 assistant_message=models.AssistantMessage(session_id=session.id,role="assistant",content=reply)
 db.add(assistant_message);session.updated_at=datetime.utcnow();db.commit();db.refresh(assistant_message)
 return {
  "session_id":data.session_id,"message_id":assistant_message.id,"reply":reply,
  "recommended_packages":recommendation_rows,"ai_used":ai_used,
  "model":model_config()["model"] if ai_used else None,
  "quick_replies":["Find trips under ₹20,000","Plan a 5-day family trip","How do I book a package?","Check my booking status"]
 }

@app.delete("/api/assistant/conversations/{session_id}")
def delete_assistant_conversation(session_id:str,user:models.User|None=Depends(get_optional_user),db:Session=Depends(get_db)):
 session=db.scalar(select(models.AssistantSession).where(models.AssistantSession.session_key==session_id))
 if not session: return {"deleted":True}
 if session.user_id is not None and (not user or session.user_id!=user.id):
  raise HTTPException(403,"This conversation belongs to another account")
 if session.user_id is None and user:
  session.user_id=user.id
 db.delete(session);db.commit()
 return {"deleted":True}

@app.post("/api/assistant/feedback")
def assistant_feedback(data:schemas.AssistantFeedbackIn,user:models.User|None=Depends(get_optional_user),db:Session=Depends(get_db)):
 session=db.scalar(select(models.AssistantSession).where(models.AssistantSession.session_key==data.session_id))
 if not session: raise HTTPException(404,"Conversation not found")
 if session.user_id is not None and (not user or session.user_id!=user.id):
  raise HTTPException(403,"This conversation belongs to another account")
 item=db.get(models.AssistantMessage,data.message_id)
 if not item or item.session_id!=session.id or item.role!="assistant":
  raise HTTPException(404,"Assistant response not found")
 item.helpful=data.helpful;db.commit()
 return {"saved":True}

@app.post("/api/ai/recommendations")
def ai_recommendations(data:schemas.RecommendationIn,db:Session=Depends(get_db)):
 packages=db.scalars(select(models.Package).where(models.Package.is_active.is_(True))).all()
 results=recommend_packages(packages,data.query,data.budget_min,data.budget_max,data.category,data.limit)
 return {"results":results,"method":"TF-IDF content similarity + preference and rating rerank","model":"Wanderly package recommender v1"}

@app.get("/api/admin/ai/insights")
def admin_ai_insights(_:models.User=Depends(require_admin),db:Session=Depends(get_db)):
 cfg=model_config()
 bookings=db.scalars(select(models.Booking).options(joinedload(models.Booking.package))).all()
 packages=db.scalars(select(models.Package)).all()
 sessions_count=db.scalar(select(func.count(models.AssistantSession.id))) or 0
 messages_count=db.scalar(select(func.count(models.AssistantMessage.id))) or 0
 now=datetime.utcnow()
 months=[]
 for offset in range(5,-1,-1):
  month_index=now.month-offset
  year=now.year+(month_index-1)//12
  month=((month_index-1)%12)+1
  months.append(f"{year:04d}-{month:02d}")
 monthly_counts={m:0 for m in months}
 package_counts={}
 destination_counts={}
 for b in bookings:
  month=b.created_at.strftime("%Y-%m")
  if month in monthly_counts: monthly_counts[month]+=1
  package_counts[b.package.name]=package_counts.get(b.package.name,0)+1
  destination_counts[b.package.location]=destination_counts.get(b.package.location,0)+1
 values=[monthly_counts[m] for m in months]
 if len(values)>=3:
  xbar=(len(values)-1)/2
  ybar=sum(values)/len(values)
  denom=sum((i-xbar)**2 for i in range(len(values))) or 1
  slope=sum((i-xbar)*(v-ybar) for i,v in enumerate(values))/denom
  forecast=max(0,round(ybar+slope*len(values),1))
  forecast_method="Linear trend over recent monthly booking counts"
 else:
  forecast=round(sum(values)/max(1,len(values)),1)
  forecast_method="Historical average; not enough months for a stable trend"
 total=len(bookings)
 cancelled=sum(1 for b in bookings if b.status=="Cancelled")
 confirmed=sum(1 for b in bookings if b.status=="Confirmed")
 popular=sorted([{"name":name,"bookings":count} for name,count in package_counts.items()],key=lambda x:x["bookings"],reverse=True)[:6]
 destinations=sorted([{"name":name,"bookings":count} for name,count in destination_counts.items()],key=lambda x:x["bookings"],reverse=True)[:6]
 return {
  "model":{"provider":cfg["provider"],"name":cfg["model"],"configured":cfg["configured"]},
  "metrics":{"total_bookings":total,"confirmed_bookings":confirmed,"cancelled_bookings":cancelled,
             "cancellation_rate":round(cancelled/total*100,1) if total else 0,
             "catalogue_packages":len(packages),"active_packages":sum(1 for p in packages if p.is_active),
             "assistant_conversations":sessions_count,"assistant_messages":messages_count},
  "demand":{"months":months,"booking_counts":values,"next_month_forecast":forecast,"method":forecast_method,
            "sample_size":total,"confidence":"low" if total<12 else "moderate"},
  "popular_packages":popular,"popular_destinations":destinations
 }

@app.post("/api/admin/ai/test")
def admin_ai_test(_:models.User=Depends(require_admin)):
 cfg=model_config()
 if not cfg["configured"]:
  raise HTTPException(409,"Wanderly SLM is not trained or installed yet. Train it with the slm/ scripts, then install checkpoint.pt and tokenizer.json in the configured model directory.")
 try:
  answer=generate_reply("You are a health-check assistant. Reply with exactly: Wanderly AI connection successful.",[{"role":"user","content":"Test the connection."}])
  return {"connected":True,"provider":cfg["provider"],"model":cfg["model"],"sample":answer[:240]}
 except Exception as exc:
  raise HTTPException(502,str(exc)[:500])


# Serve the compiled React SPA from the same origin when packaged in Docker.
# During local development, Vite serves the frontend and proxies /api to FastAPI.
STATIC_DIR = Path(__file__).resolve().parent / "static"

if STATIC_DIR.exists():
    @app.get("/", include_in_schema=False)
    def frontend_home():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    def frontend_routes(full_path: str):
        candidate = (STATIC_DIR / full_path).resolve()
        if candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
