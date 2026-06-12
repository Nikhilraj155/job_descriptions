import uuid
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
