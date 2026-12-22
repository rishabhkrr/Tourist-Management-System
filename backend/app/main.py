import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pathlib import Path
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload
from .database import Base, engine, get_db, SessionLocal
from . import models, schemas
from .security import hash_password, verify_password, create_access_token, get_current_user, require_admin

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
