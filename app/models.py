import uuid
from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, String, Float, Boolean, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base


class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    original_text = Column(Text, nullable=False)
    job_title = Column(String(300), nullable=True)
    company_name = Column(String(300), nullable=True)
    location = Column(String(300), nullable=True)
    employment_type = Column(String(100), nullable=True)
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    salary_currency = Column(String(10), nullable=True)
    experience_min = Column(Float, nullable=True)
    experience_max = Column(Float, nullable=True)
    summary = Column(Text, nullable=True)
    industry = Column(String(100), nullable=True)
    requirements = Column(Text, nullable=True)
    keywords = Column(Text, nullable=True)
    created_at = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=True)

    skills = relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")
    education_requirements = relationship("JobEducationRequirement", back_populates="job", cascade="all, delete-orphan")
    certifications = relationship("JobCertification", back_populates="job", cascade="all, delete-orphan")
    responsibilities = relationship("JobResponsibility", back_populates="job", cascade="all, delete-orphan")


class JobSkill(Base):
    __tablename__ = "job_skills"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False)
    skill = Column(String(200), nullable=False)
    is_required = Column(Boolean, default=True)
    category = Column(String(20), nullable=True)

    job = relationship("JobDescription", back_populates="skills")


class JobEducationRequirement(Base):
    __tablename__ = "job_education_requirements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False)
    degree = Column(String(200), nullable=True)
    required = Column(Boolean, default=True)

    job = relationship("JobDescription", back_populates="education_requirements")


class JobCertification(Base):
    __tablename__ = "job_certifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(300), nullable=True)
    required = Column(Boolean, default=True)

    job = relationship("JobDescription", back_populates="certifications")


class JobResponsibility(Base):
    __tablename__ = "job_responsibilities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False)
    responsibility = Column(Text, nullable=True)

    job = relationship("JobDescription", back_populates="responsibilities")


# ── Resume Reference Models (read-only, map to ai-service tables) ──────────────


class ParsedResumeRef(Base):
    __tablename__ = "parsed_resumes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(255), nullable=False)
    created_at = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=True)

    personal_info = relationship("PersonalInfoRef", uselist=False, back_populates="resume")
    education = relationship("EducationRef", back_populates="resume")
    experience = relationship("ExperienceRef", uselist=False, back_populates="resume")
    skills = relationship("ResumeSkillRef", back_populates="resume")
    certifications = relationship("ResumeCertificationRef", back_populates="resume")
    languages = relationship("ResumeLanguageRef", back_populates="resume")


class PersonalInfoRef(Base):
    __tablename__ = "personal_info"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    prefix = Column(String(20), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)

    resume = relationship("ParsedResumeRef", back_populates="personal_info")


class EducationRef(Base):
    __tablename__ = "education"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    degree = Column(String(100), nullable=True)
    specialization = Column(String(200), nullable=True)
    college = Column(String(300), nullable=True)
    start_year = Column(String(10), nullable=True)
    end_year = Column(String(10), nullable=True)

    resume = relationship("ParsedResumeRef", back_populates="education")


class ExperienceRef(Base):
    __tablename__ = "experience"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    specialization = Column(String(200), nullable=True)
    experience_years = Column(Float, nullable=True)
    current_designation = Column(String(300), nullable=True)
    current_hospital = Column(String(300), nullable=True)
    registration_number = Column(String(100), nullable=True)

    resume = relationship("ParsedResumeRef", back_populates="experience")
    work_history = relationship("WorkHistoryRef", back_populates="experience", cascade="all, delete-orphan")


class WorkHistoryRef(Base):
    __tablename__ = "work_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("experience.id", ondelete="CASCADE"), nullable=False)
    designation = Column(String(300), nullable=True)
    employer = Column(String(300), nullable=True)
    start_date = Column(String(50), nullable=True)
    end_date = Column(String(50), nullable=True)

    experience = relationship("ExperienceRef", back_populates="work_history")


class ResumeSkillRef(Base):
    __tablename__ = "resume_skills"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    skill = Column(String(200), nullable=False)

    resume = relationship("ParsedResumeRef", back_populates="skills")


class ResumeCertificationRef(Base):
    __tablename__ = "resume_certifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    certification = Column(String(300), nullable=False)

    resume = relationship("ParsedResumeRef", back_populates="certifications")


class ResumeLanguageRef(Base):
    __tablename__ = "resume_languages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    language = Column(String(100), nullable=False)

    resume = relationship("ParsedResumeRef", back_populates="languages")
