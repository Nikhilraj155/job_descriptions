REQUIRED_SKILLS_KEYWORDS = [
    # Technical
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Ruby", "Go", "Rust",
    "React", "Angular", "Vue.js", "Node.js", "Django", "Flask", "Spring Boot",
    "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch",
    "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform",
    "REST API", "GraphQL", "gRPC", "Microservices",
    "Git", "CI/CD", "Jenkins", "GitHub Actions",
    "Machine Learning", "Deep Learning", "NLP", "Computer Vision",
    "TensorFlow", "PyTorch", "Scikit-learn", "Pandas", "NumPy",
    "Agile", "Scrum", "Project Management",
    "Leadership", "Communication", "Problem Solving",
    # Medical
    "Patient Care", "Clinical Assessment", "Diagnosis", "Treatment Planning",
    "Prescription Management", "Medical Documentation", "Patient Evaluation",
    "Emergency Care", "Critical Care", "Patient Management",
    "Health Assessment", "Medical History", "Physical Examination",
    "Wound Care", "IV Therapy", "Medication Administration",
    "Teamwork", "Documentation", "EMR", "EHR",
    "Patient Diagnosis", "Healthcare Compliance", "Preventive Healthcare",
    "Compassionate Patient Care",
]

PREFERRED_SKILLS_KEYWORDS = [
    # Technical
    "Data Science", "Big Data", "Spark", "Hadoop", "Kafka",
    "LLM", "Generative AI", "LangChain", "Vector Databases",
    "System Design", "Architecture", "Distributed Systems",
    "DevOps", "SRE", "Monitoring", "Prometheus", "Grafana",
    "Tableau", "Power BI", "Looker",
    "A/B Testing", "Statistical Analysis",
    "Mobile Development", "iOS", "Android", "React Native", "Flutter",
    "Cybersecurity", "Penetration Testing",
    # Medical
    "Clinical Research", "Medical Research", "Public Health",
    "Telemedicine", "Medical Coding", "Healthcare Management",
    "Health Informatics", "Patient Education", "Preventive Care",
    "Communication Skills",
]

EMPLOYMENT_TYPES = [
    "Full-Time", "Part-Time", "Contract", "Temporary",
    "Internship", "Freelance", "Remote", "Hybrid",
    "On-site", "Permanent", "Fixed-term",
]

EDUCATION_DEGREES = [
    "High School", "Associate", "Bachelor's", "Bachelors", "B.Tech", "B.E.",
    "Master's", "Masters", "M.Tech", "M.E.", "MBA",
    "PhD", "Doctorate", "Post Doctorate",
    "Diploma", "Certificate",
    "MBBS", "MD", "MS", "DM", "MCh", "DNB", "BDS", "MDS",
    "BAMS", "BHMS", "BPT", "MPT", "BSc Nursing", "GNM", "ANM",
    "Bachelor of Medicine", "Bachelor of Surgery",
    "Doctor of Medicine", "Master of Surgery",
]

CERTIFICATION_KEYWORDS = [
    "AWS Certified", "Azure Certified", "GCP Certified",
    "PMP", "PRINCE2", "Scrum Master", "SAFe",
    "CISSP", "CISM", "CEH",
    "TOGAF", "ITIL",
    "Google Analytics", "HubSpot",
    "Six Sigma", "Lean",
    "CFA", "CPA", "FRM",
    "Medical License", "Medical Council Registration",
    "Board Certified", "BLS", "ACLS", "ATLS", "PALS", "NRP",
    "Valid License", "State License", "DEA License",
    "Fellowship", "FNB", "MRCP", "FRCS", "MRCS", "USMLE", "PLAB",
]

JOB_TITLE_KEYWORDS = [
    # Technical
    "Software Engineer", "Senior Software Engineer", "Staff Software Engineer",
    "Data Scientist", "Senior Data Scientist", "Principal Data Scientist",
    "Machine Learning Engineer", "ML Engineer",
    "Data Engineer", "Senior Data Engineer",
    "DevOps Engineer", "Site Reliability Engineer", "SRE",
    "Product Manager", "Senior Product Manager",
    "Engineering Manager", "Technical Lead",
    "Frontend Developer", "Backend Developer", "Full Stack Developer",
    "Cloud Architect", "Solutions Architect",
    "QA Engineer", "SDET", "Test Engineer",
    "Research Scientist", "Applied Scientist",
    "Business Analyst", "Data Analyst",
    "Consultant", "Senior Consultant",
    "Intern", "Fresher",
    "Tech Lead", "Architect",
    "AI Engineer", "AI/ML Engineer",
    "Platform Engineer", "Infrastructure Engineer",
    "Security Engineer", "Network Engineer",
    "Database Administrator", "DBA",
    "UX Designer", "UI Designer", "Product Designer",
    # Medical
    "Physician", "General Physician", "Medical Officer",
    "Consultant Physician", "Senior Resident", "Junior Resident",
    "Doctor", "Medical Practitioner", "Clinician",
    "Surgeon", "General Surgeon", "Cardiologist", "Neurologist",
    "Pediatrician", "Dermatologist", "Radiologist", "Oncologist",
    "Gynecologist", "Obstetrician", "Orthopedic Surgeon",
    "Anesthesiologist", "Psychiatrist", "Pathologist",
    "Ophthalmologist", "ENT Specialist", "Urologist",
    "Gastroenterologist", "Nephrologist", "Pulmonologist", "Endocrinologist",
    "Rheumatologist", "Hematologist", "Immunologist",
    "Dentist", "Dental Surgeon", "Physiotherapist", "Pharmacist",
    "Nurse", "Staff Nurse", "Nursing Officer", "Registered Nurse",
    "Lab Technician", "Medical Technologist", "Radiology Technician",
    "Hospital Administrator", "Healthcare Administrator",
]

MEDICAL_SECTION_HEADERS = [
    "responsibilities", "what you'll do", "key responsibilities",
    "role and responsibilities", "duties", "what you will do",
    "the role", "job description", "about the role",
    "qualifications", "requirements", "skills", "education",
    "benefits", "about you", "who you are",
]

INDUSTRY_KEYWORDS = {
    "Healthcare": [
        "Physician", "General Physician", "Medical Officer", "Consultant Physician",
        "Senior Resident", "Junior Resident", "Doctor", "Medical Practitioner",
        "Clinician", "Surgeon", "General Surgeon", "Cardiologist", "Neurologist",
        "Pediatrician", "Dermatologist", "Radiologist", "Oncologist",
        "Gynecologist", "Obstetrician", "Orthopedic Surgeon",
        "Anesthesiologist", "Psychiatrist", "Pathologist",
        "Ophthalmologist", "ENT Specialist", "Urologist",
        "Gastroenterologist", "Nephrologist", "Pulmonologist", "Endocrinologist",
        "Rheumatologist", "Hematologist", "Immunologist",
        "Dentist", "Dental Surgeon", "Physiotherapist", "Pharmacist",
        "Nurse", "Staff Nurse", "Nursing Officer", "Registered Nurse",
        "Lab Technician", "Medical Technologist", "Radiology Technician",
        "Hospital Administrator", "Healthcare Administrator",
    ],
    "Technology": [
        "Software Engineer", "Senior Software Engineer", "Staff Software Engineer",
        "Data Scientist", "Senior Data Scientist", "Principal Data Scientist",
        "Machine Learning Engineer", "ML Engineer",
        "Data Engineer", "Senior Data Engineer",
        "DevOps Engineer", "Site Reliability Engineer", "SRE",
        "Engineering Manager", "Technical Lead",
        "Frontend Developer", "Backend Developer", "Full Stack Developer",
        "Cloud Architect", "Solutions Architect",
        "QA Engineer", "SDET", "Test Engineer",
        "Research Scientist", "Applied Scientist",
        "Tech Lead", "Architect",
        "AI Engineer", "AI/ML Engineer",
        "Platform Engineer", "Infrastructure Engineer",
        "Security Engineer", "Network Engineer",
        "Database Administrator", "DBA",
    ],
    "Data & Analytics": [
        "Data Analyst", "Business Analyst",
    ],
    "Product & Design": [
        "Product Manager", "Senior Product Manager",
        "UX Designer", "UI Designer", "Product Designer",
    ],
}

SOFT_SKILLS = {
    "Communication", "Communication Skills", "Leadership", "Problem Solving",
    "Teamwork", "Documentation", "Patient Education", "Compassionate Care",
    "Compassionate Patient Care",
    "Interpersonal Skills", "Analytical Thinking", "Critical Thinking",
    "Time Management", "Attention to Detail", "Collaboration",
    "Patient Counseling", "Active Listening", "Empathy",
    "Organizational Skills", "Adaptability", "Creativity",
    "Decision Making", "Conflict Resolution", "Negotiation",
    "Presentation Skills", "Public Speaking", "Writing Skills",
    "Mentoring", "Coaching",
}

REQUIRED_CONTEXT_WORDS = [
    "must have", "required", "should hold", "essential", "minimum",
    "prerequisite", "need to", "shall have", "is required", "are required",
    "necessar", "mandatory", "compulsory",
]

PREFERRED_CONTEXT_WORDS = [
    "preferred", "nice to have", "good to have", "plus",
    "bonus points", "advantageous", "desirable", "beneficial",
    "not required but", "would be a plus",
]
