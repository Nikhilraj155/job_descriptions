import time
import psycopg2

conn = psycopg2.connect(
    "postgresql://neondb_owner:npg_ry6ViWMkf3Et@ep-flat-flower-at7n9xc5-pooler.c-9.us-east-1.aws.neon.tech/neondb?sslmode=require"
)
cur = conn.cursor()
job_id_str = "d30cd36d-c6cb-4244-90e4-08b52275fa36"

# Step 1: Query job
t0 = time.time()
cur.execute(
    """SELECT jd.id, jd.job_title, jd.experience_min, jd.experience_max,
              jd.embedding IS NOT NULL AS has_embedding
       FROM job_descriptions jd WHERE jd.id = %s""",
    (job_id_str,),
)
job_row = cur.fetchone()
t1 = time.time()
print(f"Step 1a - Query job:              {(t1-t0)*1000:>7.0f}ms")
print(f"  title={job_row[1]}, has_emb={job_row[4]}, exp_min={job_row[2]}, exp_max={job_row[3]}")

# Load skills and certs separately
t1a = time.time()
cur.execute("SELECT skill FROM job_skills WHERE job_id = %s", (job_id_str,))
skills = [r[0] for r in cur.fetchall()]
cur.execute("SELECT name FROM job_certifications WHERE job_id = %s", (job_id_str,))
certs = [r[0] for r in cur.fetchall()]
t1b = time.time()
print(f"Step 1b - Load skills+certs:      {(t1b-t1a)*1000:>7.0f}ms")
print(f"  skills={skills}, certs={certs}")

# Step 2: pgvector search
t2 = time.time()
cur.execute(
    """SELECT id, embedding <=> (SELECT embedding FROM job_descriptions WHERE id = %s)::vector AS dist
       FROM parsed_resumes WHERE embedding IS NOT NULL ORDER BY dist LIMIT 50""",
    (job_id_str,),
)
pgv_rows = cur.fetchall()
t3 = time.time()
print(f"Step 2 - pgvector search:         {(t3-t2)*1000:>7.0f}ms")
print(f"  candidates={len(pgv_rows)}")
for r in pgv_rows[:5]:
    print(f"    {r[0]}: dist={float(r[1]):.4f}")

# Step 3: Count resumes
t3a = time.time()
cur.execute("SELECT COUNT(*) FROM parsed_resumes")
resume_count = cur.fetchone()[0]
t3b = time.time()
print(f"Step 3a - Count resumes:          {(t3b-t3a)*1000:>7.0f}ms (total={resume_count})")

# Step 4: Full resume join query
resume_ids = tuple(str(r[0]) for r in pgv_rows)
placeholders = ",".join(["%s"] * len(pgv_rows))
t4 = time.time()
cur.execute(
    f"""SELECT pr.id, pi.first_name, pi.last_name, ex.experience_years, ex.specialization,
              array_agg(DISTINCT rs.skill) FILTER (WHERE rs.skill IS NOT NULL) as skills,
              array_agg(DISTINCT rc.certification) FILTER (WHERE rc.certification IS NOT NULL) as certs,
              array_agg(DISTINCT e.degree) FILTER (WHERE e.degree IS NOT NULL) as education
       FROM parsed_resumes pr
       LEFT JOIN personal_info pi ON pr.id = pi.resume_id
       LEFT JOIN experience ex ON pr.id = ex.resume_id
       LEFT JOIN resume_skills rs ON pr.id = rs.resume_id
       LEFT JOIN resume_certifications rc ON pr.id = rc.resume_id
       LEFT JOIN education e ON pr.id = e.resume_id
       WHERE pr.id IN ({placeholders})
       GROUP BY pr.id, pi.first_name, pi.last_name, ex.experience_years, ex.specialization
    """,
    resume_ids,
)
join_rows = cur.fetchall()
t5 = time.time()
print(f"Step 4 - Resume join query:       {(t5-t4)*1000:>7.0f}ms")
print(f"  resumes loaded={len(join_rows)}")
for r in join_rows:
    name = f"{r[1] or ''} {r[2] or ''}".strip() or "N/A"
    print(f"    {r[0]}: {name}, exp={r[3]}, spec={r[4]}")

# Total
print(f"{'─'*47}")
print(f"TOTAL DB time:                      {(t5-t0)*1000:>7.0f}ms")

cur.close()
conn.close()
