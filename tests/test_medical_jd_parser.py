import pytest
from app.services.jd_parser import JobDescriptionParserService
from app.constants.job_constants import (
    REQUIRED_SKILLS_KEYWORDS, JOB_TITLE_KEYWORDS,
    CERTIFICATION_KEYWORDS, SOFT_SKILLS,
)

parser = JobDescriptionParserService()

CRITICAL_CARE_JD = """
Emergency Physician – Critical Care

Location: Mumbai, India
Job Type: Full-Time, On-site

About the Role:
We operate in the hospital & acute-care healthcare sector, delivering 24/7 critical and emergency medical services across multidisciplinary settings. This on-site clinical role supports high-acuity patient care in ICU and Emergency Department environments and contributes to rapid, evidence-based decision-making and patient stabilization.

Role & Responsibilities:
- Provide direct clinical care to critically ill and emergency patients—conduct assessment, resuscitation, and stabilization at triage and in ICU.
- Perform emergency procedures including endotracheal intubation, central venous and arterial line insertions, and safe ventilator initiation and adjustments.
- Lead initial sepsis management, acute cardiac care, and trauma resuscitation following established protocols and escalation pathways.
- Use point-of-care ultrasound (POCUS) and ECG interpretation to inform rapid bedside decision-making and diagnostic plans.
- Document clinical findings, treatment plans, and handovers accurately in the hospital information system; communicate effectively with multidisciplinary teams.
- Participate in shift-based on-call rosters, rapid response teams, and continuous quality improvement activities focused on patient safety.

Skills & Qualifications:
Must-Have:
- MBBS degree with valid Indian medical registration
- Proven clinical exposure to ICU and Emergency Department patient care
- Certification in Advanced Cardiac Life Support (ACLS)
- Certification in Basic Life Support (BLS)
- Hands-on competency in ventilator management and emergency airway procedures
- Experience using point-of-care ultrasound (POCUS) and ECG interpretation in acute settings

Preferred:
- Advanced Trauma Life Support (ATLS) certification
- Neonatal Resuscitation Program (NRP) or pediatric advanced life support exposure
- Familiarity with Hospital Information Systems and electronic clinical documentation

Benefits & Culture Highlights:
- Structured shift rosters with clinical supervision and opportunities for procedural skill development.
- Access to ongoing clinical training, simulation workshops, and peer-led case reviews.
- Collaborative, patient-focused environment prioritizing safety, rapid learning, and career growth in acute care.
"""

GENERAL_DOCTOR_JD = """
Consultant Physician – General Medicine

Location: New Delhi, India
Employment Type: Full-Time

About the Position:
We are seeking a qualified and compassionate Doctor (MBBS/MD/MS) to provide high-quality patient care by diagnosing illnesses, prescribing treatments, monitoring patient progress, and maintaining accurate medical records. The ideal candidate should possess strong clinical knowledge, excellent communication and decision-making skills, and the ability to work collaboratively with healthcare teams.

Responsibilities:
- Conducting patient examinations and comprehensive health assessments
- Interpreting diagnostic tests and laboratory results
- Providing preventive healthcare guidance and treatment plans
- Handling emergency cases when required
- Ensuring compliance with medical ethics and hospital standards
- Maintaining accurate medical documentation and health records

Qualifications:
- MBBS degree from a recognized institution; MD/MS preferred
- Valid medical license/registration
- Strong skills in patient care, medical documentation, and treatment planning
- Excellent communication and decision-making abilities
- Prior clinical experience in a hospital setting preferred

Skills Required:
- Patient Care, Clinical Assessment, Diagnosis, Treatment Planning
- Medical Documentation, Health Records Management
- Emergency Care, Preventive Healthcare
- Communication, Teamwork, Clinical Decision-Making
"""


class TestCriticalCareJDExtraction:

    def test_job_title_extraction(self):
        title = parser._extract_job_title(CRITICAL_CARE_JD)
        assert title is not None
        assert any(kw.lower() in title.lower() for kw in ["emergency physician", "critical care"])

    def test_industry_extraction(self):
        title = parser._extract_job_title(CRITICAL_CARE_JD)
        industry = parser._extract_industry(title, CRITICAL_CARE_JD)
        assert industry == "Healthcare"

    def test_employment_type(self):
        etype = parser._extract_employment_type(CRITICAL_CARE_JD)
        assert etype is not None
        assert "full" in etype.lower() or etype == "On-site"

    def test_department(self):
        dept = parser._extract_department(CRITICAL_CARE_JD)
        assert dept is not None
        assert "critical care" in dept.lower() or "emergency" in dept.lower()

    def test_work_mode(self):
        mode = parser._extract_work_mode(CRITICAL_CARE_JD)
        assert mode == "On-site"

    def test_skills_extraction(self):
        tech, soft = parser.skill_extractor.extract_skills_categorized(CRITICAL_CARE_JD)
        critical_skills = {"POCUS", "ECG Interpretation", "Ventilator Management",
                           "Endotracheal Intubation", "Patient Stabilization",
                           "Sepsis Management", "Trauma Resuscitation",
                           "Acute Cardiac Care", "Rapid Response", "Triage"}
        found = set(s.lower() for s in tech)
        for skill in critical_skills:
            assert skill.lower() in found, f"Missing: {skill}"

    def test_certifications_extraction(self):
        certs = parser.skill_extractor.extract_licenses_certifications(CRITICAL_CARE_JD)
        cert_names = [c["name"].lower() for c in certs]
        assert any("acls" in c for c in cert_names)
        assert any("bls" in c for c in cert_names)
        assert any("atls" in c for c in cert_names)

    def test_education_extraction(self):
        edu = parser.skill_extractor.extract_education(CRITICAL_CARE_JD)
        degrees = [e["degree"].lower() for e in edu]
        assert any("mbbs" in d for d in degrees)

    def test_responsibilities_extraction(self):
        resp = parser.skill_extractor.extract_responsibilities(CRITICAL_CARE_JD)
        assert len(resp) > 0

    def test_benefits_extraction(self):
        benefits = parser._extract_benefits(CRITICAL_CARE_JD)
        assert len(benefits) > 0

    def test_full_parse(self):
        result = parser.parse_job_description(CRITICAL_CARE_JD)
        resp = result.response
        assert resp.job_title is not None
        assert resp.industry == "Healthcare"
        assert resp.department is not None
        assert resp.work_mode == "On-site"
        assert len(resp.technical_skills) > 0
        assert len(resp.certifications_required) > 0
        assert len(resp.education) > 0
        assert len(resp.responsibilities) > 0
        assert len(resp.keywords) > 0
        assert len(resp.benefits) > 0

    def test_no_safe_false_positive(self):
        result = parser.parse_job_description(CRITICAL_CARE_JD)
        all_certs = result.response.certifications_required + result.response.certifications_preferred
        cert_names = " ".join(all_certs).lower()
        assert "safe" not in cert_names or "safe" in cert_names and "lean" not in cert_names

    def test_cert_dedup(self):
        result = parser.parse_job_description(CRITICAL_CARE_JD)
        req = result.response.certifications_required
        pref = result.response.certifications_preferred
        all_certs = req + pref
        names = [c.split(" (")[0].upper() for c in all_certs]
        assert len(names) == len(set(names)), f"Duplicates found: {names}"


class TestGeneralDoctorJDExtraction:

    def test_job_title_extraction(self):
        title = parser._extract_job_title(GENERAL_DOCTOR_JD)
        assert title is not None
        assert any(kw.lower() in title.lower() for kw in ["physician", "doctor", "consultant"])

    def test_industry_extraction(self):
        title = parser._extract_job_title(GENERAL_DOCTOR_JD)
        industry = parser._extract_industry(title, GENERAL_DOCTOR_JD)
        assert industry == "Healthcare"

    def test_employment_type(self):
        etype = parser._extract_employment_type(GENERAL_DOCTOR_JD)
        assert etype is not None
        assert "full" in etype.lower()

    def test_location(self):
        loc = parser._extract_location(GENERAL_DOCTOR_JD)
        assert loc is not None
        assert "delhi" in loc.lower()

    def test_skills_extraction(self):
        tech, soft = parser.skill_extractor.extract_skills_categorized(GENERAL_DOCTOR_JD)
        general_skills = {"Patient Care", "Clinical Assessment", "Diagnosis",
                          "Treatment Planning", "Medical Documentation",
                          "Emergency Care", "Preventive Healthcare"}
        found = set(s.lower() for s in tech + soft)
        for skill in general_skills:
            assert skill.lower() in found, f"Missing: {skill}"

    def test_education_extraction(self):
        edu = parser.skill_extractor.extract_education(GENERAL_DOCTOR_JD)
        degrees = [e["degree"].lower() for e in edu]
        assert any("mbbs" in d for d in degrees)
        assert any("md" in d or "ms" in d for d in degrees)

    def test_responsibilities_extraction(self):
        resp = parser.skill_extractor.extract_responsibilities(GENERAL_DOCTOR_JD)
        assert len(resp) > 0

    def test_full_parse(self):
        result = parser.parse_job_description(GENERAL_DOCTOR_JD)
        resp = result.response
        assert resp.job_title is not None
        assert resp.industry == "Healthcare"
        assert len(resp.technical_skills) > 0
        assert len(resp.education) > 0
        assert len(resp.responsibilities) > 0
        assert len(resp.keywords) > 0


class TestMedicalConstants:

    def test_required_skills_include_critical_care(self):
        critical_care_skills = ["POCUS", "ECG Interpretation", "Ventilator Management",
                                "Endotracheal Intubation", "Sepsis Management",
                                "Trauma Resuscitation", "Rapid Response", "Triage"]
        for skill in critical_care_skills:
            assert skill in REQUIRED_SKILLS_KEYWORDS, f"Missing from REQUIRED_SKILLS_KEYWORDS: {skill}"

    def test_soft_skills_include_clinical(self):
        clinical_soft = ["Clinical Decision-making", "Rapid Decision Making",
                         "Clinical Documentation", "Emergency Response",
                         "Crisis Management"]
        for skill in clinical_soft:
            assert skill in SOFT_SKILLS, f"Missing from SOFT_SKILLS: {skill}"

    def test_job_titles_include_emergency(self):
        titles = ["Emergency Physician", "Critical Care Physician", "Intensivist",
                  "Acute Care Physician", "Emergency Medicine Physician"]
        for t in titles:
            assert t in JOB_TITLE_KEYWORDS, f"Missing from JOB_TITLE_KEYWORDS: {t}"

    def test_certifications_include_acls_bls(self):
        assert "ACLS" in CERTIFICATION_KEYWORDS
        assert "BLS" in CERTIFICATION_KEYWORDS
        assert "ATLS" in CERTIFICATION_KEYWORDS
        assert "NRP" in CERTIFICATION_KEYWORDS
        assert "PALS" in CERTIFICATION_KEYWORDS

    def test_education_includes_mbbs_md_ms(self):
        edu_keywords = ["MBBS", "MD", "MS", "DNB"]
        for kw in edu_keywords:
            assert kw in parser.skill_extractor.extract_education(
                f"We require a {kw} degree"
            )[0]["degree"], f"Degree {kw} not detected"
