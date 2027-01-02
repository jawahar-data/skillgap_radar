from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    country: str = Field(default="India", max_length=80)
    preferred_language: str = Field(default="English", max_length=40)
    otp_token: Optional[str] = None

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v


class LoginRequest(BaseModel):
    email: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=1, max_length=128)
    otp_token: Optional[str] = None


class RequestOtpRequest(BaseModel):
    email: EmailStr


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class RequestOtpResponse(BaseModel):
    message: str
    email_exists: bool
    smtp_sent: bool
    expires_in_minutes: int = 10


class FirebaseAuthRequest(BaseModel):
    id_token: str = Field(min_length=20)
    full_name: Optional[str] = Field(default=None, max_length=150)


class VerifyOtpResponse(BaseModel):
    message: str
    email: EmailStr
    email_exists: bool
    otp_verified_token: str


class RefreshRequest(BaseModel):
    refresh_token: str


class VerifyEmailRequest(BaseModel):
    token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info):
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: "UserSummary"
    dev_verification_token: Optional[str] = None


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    country: str
    preferred_language: str
    role: str
    is_verified: bool
    is_premium: bool = False
    created_at: datetime


class UserProfileSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    education: Optional[str] = None
    experience_level: str = "student"
    years_of_experience: float = 0.0
    target_role_id: Optional[uuid.UUID] = None
    target_role_title: Optional[str] = None
    preferred_location: Optional[str] = None
    work_mode: str = "any"
    employment_type: str = "any"
    weekly_hours: int = 10
    learning_budget: float = 0.0
    budget_currency: str = "INR"
    learning_language: str = "English"
    target_date: Optional[date] = None
    resume_consent: bool = False
    bio: Optional[str] = None


class UserMeResponse(BaseModel):
    user: UserSummary
    profile: UserProfileSchema
    skills_count: int = 0
    verified_skills_count: int = 0
    subscription_plan_code: str = "free"
    subscription_status: str = "active"


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    country: Optional[str] = Field(default=None, max_length=80)
    preferred_language: Optional[str] = Field(default=None, max_length=40)
    education: Optional[str] = Field(default=None, max_length=150)
    experience_level: Optional[str] = Field(default=None, max_length=40)
    years_of_experience: Optional[float] = Field(default=None, ge=0, le=60)
    target_role_id: Optional[uuid.UUID] = None
    preferred_location: Optional[str] = Field(default=None, max_length=120)
    work_mode: Optional[str] = Field(default=None, pattern="^(remote|onsite|hybrid|any)$")
    employment_type: Optional[str] = Field(default=None, pattern="^(internship|full_time|contract|any)$")
    weekly_hours: Optional[int] = Field(default=None, ge=1, le=80)
    learning_budget: Optional[float] = Field(default=None, ge=0)
    budget_currency: Optional[str] = Field(default=None, max_length=10)
    learning_language: Optional[str] = Field(default=None, max_length=40)
    target_date: Optional[date] = None
    resume_consent: Optional[bool] = None
    bio: Optional[str] = Field(default=None, max_length=1000)


class MessageResponse(BaseModel):
    message: str
    dev_token: Optional[str] = None


TokenResponse.model_rebuild()
