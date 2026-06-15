import os
from dotenv import load_dotenv
load_dotenv()

import pytest
from uuid import uuid4
from app.services.matching_engine import (
    _cosine_similarity,
    _jaccard_similarity,
    _experience_fit,
    _location_match,
    _build_candidate_name,
)
from app.models import PersonalInfoRef


class TestCosineSimilarity:
    def test_identical_vectors(self):
        assert _cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0

    def test_orthogonal_vectors(self):
        assert _cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0

    def test_similar_vectors(self):
        result = _cosine_similarity([1.0, 0.5, 0.0], [0.9, 0.4, 0.1])
        assert 0.9 < result <= 1.0

    def test_empty_vectors(self):
        assert _cosine_similarity([], [1.0, 0.0]) == 0.0
        assert _cosine_similarity([1.0, 0.0], []) == 0.0

    def test_clamps_to_zero_one(self):
        result = _cosine_similarity([-10.0], [10.0])
        assert 0.0 <= result <= 1.0


class TestJaccardSimilarity:
    def test_identical_sets(self):
        assert _jaccard_similarity({"a", "b"}, {"a", "b"}) == 1.0

    def test_disjoint_sets(self):
        assert _jaccard_similarity({"a", "b"}, {"c", "d"}) == 0.0

    def test_partial_overlap(self):
        result = _jaccard_similarity({"a", "b", "c"}, {"b", "c", "d"})
        assert result == pytest.approx(0.5)

    def test_one_empty_set(self):
        assert _jaccard_similarity(set(), {"a", "b"}) == 0.0
        assert _jaccard_similarity({"a", "b"}, set()) == 0.0


class TestExperienceFit:
    def test_exact_match(self):
        assert _experience_fit(5.0, 3.0, 7.0) == 1.0

    def test_below_minimum(self):
        score = _experience_fit(1.0, 3.0, 7.0)
        assert 0.0 <= score < 1.0

    def test_above_maximum(self):
        score = _experience_fit(10.0, 3.0, 7.0)
        assert 0.0 <= score < 1.0

    def test_no_resume_years(self):
        assert _experience_fit(None, 3.0, 7.0) == 0.0

    def test_no_jd_bounds(self):
        assert _experience_fit(5.0, None, None) == 0.5


class TestLocationMatch:
    def test_exact_city_match(self):
        assert _location_match("Mumbai", "Maharashtra", "Mumbai, India") == 1.0

    def test_state_match(self):
        assert _location_match("Pune", "Maharashtra", "Mumbai, Maharashtra") == 0.75

    def test_no_match(self):
        assert _location_match("New York", "NY", "Mumbai, India") == 0.0

    def test_no_resume_location(self):
        assert _location_match(None, None, "Mumbai, India") == 0.0

    def test_no_jd_location(self):
        assert _location_match("Mumbai", "Maharashtra", None) == 0.5


class TestBuildCandidateName:
    def test_full_name(self):
        pi = PersonalInfoRef(prefix="Dr.", first_name="John", last_name="Doe")
        assert _build_candidate_name(pi) == "Dr. John Doe"

    def test_no_prefix(self):
        pi = PersonalInfoRef(first_name="John", last_name="Doe")
        assert _build_candidate_name(pi) == "John Doe"

    def test_only_first_name(self):
        pi = PersonalInfoRef(first_name="John")
        assert _build_candidate_name(pi) == "John"

    def test_none_personal_info(self):
        assert _build_candidate_name(None) is None

    def test_no_name_parts(self):
        pi = PersonalInfoRef()
        assert _build_candidate_name(pi) is None


class TestMatchResumesIntegration:
    @pytest.fixture(autouse=True)
    def check_db(self):
        import os
        if not os.getenv("DATABASE_URL"):
            pytest.skip("DATABASE_URL not set, skipping integration test")

    def test_match_resumes_returns_empty_for_nonexistent_job(self):
        from app.services.matching_engine import match_resumes
        results, job_summary, total = match_resumes(uuid4(), top_k=5)
        assert results == []
        assert job_summary is None
        assert total == 0


class TestMatchingEndpoint:
    @pytest.fixture(autouse=True)
    def check_db(self):
        import os
        if not os.getenv("DATABASE_URL"):
            pytest.skip("DATABASE_URL not set, skipping integration test")

    def test_health_endpoint(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_match_endpoint_returns_422_for_missing_job_id(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        resp = client.post("/ai/match-resumes", json={})
        assert resp.status_code == 422

    def test_match_endpoint_returns_404_for_nonexistent_job(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        resp = client.post("/ai/match-resumes", json={"job_id": str(uuid4()), "top_k": 5})
        assert resp.status_code == 404
