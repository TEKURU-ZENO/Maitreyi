from typing import Literal

from pydantic import BaseModel, Field

ExpandedJobRole = Literal[
    "SDE",
    "Frontend",
    "Backend",
    "Full-Stack",
    "AI/ML",
    "Data Engineering",
    "DevOps",
    "Cybersecurity",
]


class SkillItem(BaseModel):
    skill: str = Field(..., min_length=1, max_length=80)
    proficiency: int = Field(default=3, ge=1, le=5)


class CandidatePreferencePayload(BaseModel):
    preferred_difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    preferred_duration_minutes: Literal[15, 30, 45, 60] = 30
    preferred_languages: list[Literal["python", "javascript", "java", "cpp"]] = Field(
        default_factory=lambda: ["python"]
    )


class CandidateDashboardStats(BaseModel):
    total_interviews: int
    completed_interviews: int
    total_submissions: int
    accepted_submissions: int
    acceptance_rate: float
    solved_questions_count: int


class CandidateProfileResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    target_role: str
    experience_level: str
    primary_language: str
    bio: str | None = None
    skills: list[SkillItem]
    preferences: CandidatePreferencePayload
    stats: CandidateDashboardStats


class CandidateProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    target_role: ExpandedJobRole | None = None
    experience_level: Literal["Fresher", "Junior", "Intermediate", "Senior"] | None = None
    primary_language: Literal["python", "javascript", "java", "cpp"] | None = None
    bio: str | None = Field(default=None, max_length=1000)
    skills: list[SkillItem] | None = None
    preferences: CandidatePreferencePayload | None = None
