from pydantic import BaseModel, EmailStr, Field
from datetime import datetime

class UserCreate(BaseModel):
    username: str = Field(..., example="john_doe")
    email: EmailStr = Field(..., example="john.doe@example.com")
    password: str = Field(..., example="strongpassword123")
    role: str = Field("Member", example="Member")
    
class Userlogin(BaseModel):
    username: str
    password: str = Field(min_length=8)
    