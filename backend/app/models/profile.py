from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

class ExperienceSchema(BaseModel):
    company: str
    role: str
    location: Optional[str] = ""
    startDate: Optional[str] = ""
    endDate: Optional[str] = ""  # "Present" or date string
    description: Optional[str] = ""
    achievements: List[str] = Field(default_factory=list)

class ProjectSchema(BaseModel):
    title: str
    description: Optional[str] = ""
    technologies: List[str] = Field(default_factory=list)
    githubLink: Optional[str] = ""
    liveLink: Optional[str] = ""

class EducationSchema(BaseModel):
    school: str
    degree: Optional[str] = ""
    fieldOfStudy: Optional[str] = ""
    startDate: Optional[str] = ""
    endDate: Optional[str] = ""

class CertificationSchema(BaseModel):
    name: str
    issuer: Optional[str] = ""
    date: Optional[str] = ""
    link: Optional[str] = ""

class CareerGoalsSchema(BaseModel):
    preferredRoles: List[str] = Field(default_factory=list)
    preferredSalary: Optional[str] = ""
    preferredLocations: List[str] = Field(default_factory=list)
    remotePreference: str = Field(default="any")  # enum: remote, hybrid, onsite, any
    summary: Optional[str] = ""

class PersonalInfoSchema(BaseModel):
    name: Optional[str] = ""
    title: Optional[str] = ""
    phone: Optional[str] = ""
    email: Optional[str] = ""
    location: Optional[str] = ""
    website: Optional[str] = ""
    github: Optional[str] = ""
    linkedin: Optional[str] = ""

class LearningProgressItem(BaseModel):
    skill: str
    status: str = Field(default="Not Started")  # enum: Not Started, In Progress, Completed
    resources: List[str] = Field(default_factory=list)

class ProfileInDB(BaseModel):
    userId: str  # MongoDB User ObjectId string
    personalInfo: PersonalInfoSchema = Field(default_factory=PersonalInfoSchema)
    skills: List[str] = Field(default_factory=list)
    experience: List[ExperienceSchema] = Field(default_factory=list)
    projects: List[ProjectSchema] = Field(default_factory=list)
    education: List[EducationSchema] = Field(default_factory=list)
    certifications: List[CertificationSchema] = Field(default_factory=list)
    careerGoals: CareerGoalsSchema = Field(default_factory=CareerGoalsSchema)
    resumeText: Optional[str] = ""
    atsScore: int = 0
    atsSuggestions: List[str] = Field(default_factory=list)
    learningProgress: List[LearningProgressItem] = Field(default_factory=list)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
