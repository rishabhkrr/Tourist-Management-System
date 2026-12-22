from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    mobile: str = Field(default="", max_length=20)
    password: str = Field(min_length=8, max_length=128)

class LoginInput(BaseModel):
    # Internal admin aliases may use non-public domains such as .local.
    email: str = Field(min_length=3, max_length=254)
    password: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    # Return stored login identifier as-is; this includes internal admin aliases.
    email: str
    mobile: str
    is_admin: bool

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class PackageIn(BaseModel):
    name: str = Field(min_length=3, max_length=180)
    package_type: str = "Adventure"
    location: str
    duration: str = "4 days / 3 nights"
    price: float = Field(gt=0)
    image_url: str = ""
    features: str = ""
    details: str = ""
    is_active: bool = True

class PackageOut(PackageIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    rating: float
    created_at: datetime

class BookingIn(BaseModel):
    package_id: int
    from_date: date
    to_date: date
    travelers: int = Field(default=1, ge=1, le=30)
    comment: str = ""
    @model_validator(mode="after")
    def valid_dates(self):
        if self.to_date <= self.from_date:
            raise ValueError("End date must be after start date")
        if self.from_date < date.today():
            raise ValueError("Start date cannot be in the past")
        return self

class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    package_id: int
    from_date: date
    to_date: date
    travelers: int
    comment: str
    status: str
    created_at: datetime

class EnquiryIn(BaseModel):
    full_name: str
    email: EmailStr
    mobile: str = ""
    subject: str
    description: str

class IssueIn(BaseModel):
    subject: str
    description: str


class AssistantChatIn(BaseModel):
    session_id: str = Field(min_length=20, max_length=80)
    message: str = Field(min_length=1, max_length=2000)

class AssistantFeedbackIn(BaseModel):
    session_id: str = Field(min_length=20, max_length=80)
    message_id: int
    helpful: bool

class RecommendationIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    budget_min: float | None = Field(default=None, ge=0)
    budget_max: float | None = Field(default=None, gt=0)
    category: str | None = Field(default=None, max_length=80)
    limit: int = Field(default=4, ge=1, le=8)
