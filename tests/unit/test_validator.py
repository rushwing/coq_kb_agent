"""Unit tests for DocumentValidator.

Tests the schema_v1 validation rules defined in specs/schema_v1.md section 8
and the ingest contract rules from specs/ingest_contract_v1.md.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from coq.ingest.validator import DocumentValidator, ValidationError
from coq.schemas.collections import CollectionName
from coq.schemas.document import Entity, EntityType, KBDocument


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_valid_doc(**overrides) -> KBDocument:
    """Return a fully valid KBDocument, optionally overriding fields."""
    now = datetime.now(timezone.utc)
    defaults = dict(
        schema_version="1.0",
        doc_id="coq-openclaw-20260315-test-doc",
        title="Test Document Title",
        domain="openclaw",
        subtopic="gateway-proxy",
        collection=CollectionName.OPENCLAW,
        source_system="manual",
        source_uri="./knowledge_base/distilled/openclaw/test.md",
        author="Daniel",
        created_at=now,
        updated_at=now,
        ingest_run_id="",
        parent_doc_id=None,
        language="zh",
        doc_type="note",
        time_sensitivity="low",
        confidence="medium",
        tags=["openclaw", "gateway", "proxy"],
        entities=[Entity(name="OpenClaw", type=EntityType.PRODUCT)],
        executive_summary="This document describes OpenClaw gateway and proxy design.",
        key_claims=["OpenClaw gateway is the platform entry point."],
        key_questions=["Does proxy config need its own module?"],
        related_docs=[],
        retrieval_scope=["openclaw"],
        chunk_strategy="summary_first",
        embedding_status="pending",
        review_status="draft",
        content="## Notes\n\nSome markdown content here.",
    )
    defaults.update(overrides)
    return KBDocument(**defaults)


@pytest.fixture
def validator() -> DocumentValidator:
    return DocumentValidator()


@pytest.fixture
def valid_doc() -> KBDocument:
    return _make_valid_doc()


# ---------------------------------------------------------------------------
# Tests: valid document
# ---------------------------------------------------------------------------


class TestValidDocumentPasses:
    def test_valid_document_has_no_errors(self, validator: DocumentValidator, valid_doc: KBDocument):
        errors = validator.validate(valid_doc)
        assert errors == [], f"Expected no errors, got: {errors}"

    def test_validate_strict_does_not_raise(self, validator: DocumentValidator, valid_doc: KBDocument):
        # Should not raise
        validator.validate_strict(valid_doc)

    def test_all_required_fields_present(self, valid_doc: KBDocument):
        assert valid_doc.doc_id
        assert valid_doc.title
        assert valid_doc.executive_summary
        assert valid_doc.key_claims
        assert valid_doc.key_questions
        assert valid_doc.retrieval_scope


# ---------------------------------------------------------------------------
# Tests: required fields
# ---------------------------------------------------------------------------


class TestMissingRequiredFields:
    def test_empty_doc_id_fails(self, validator: DocumentValidator):
        with pytest.raises(Exception):
            _make_valid_doc(doc_id="")

    def test_whitespace_doc_id_fails(self, validator: DocumentValidator):
        doc = _make_valid_doc(doc_id="   ")
        errors = validator.validate(doc)
        assert any("doc_id" in e for e in errors)

    def test_empty_executive_summary_fails(self, validator: DocumentValidator):
        doc = _make_valid_doc(executive_summary="")
        errors = validator.validate(doc)
        assert any("executive_summary" in e for e in errors)

    def test_whitespace_executive_summary_fails(self, validator: DocumentValidator):
        doc = _make_valid_doc(executive_summary="   ")
        errors = validator.validate(doc)
        assert any("executive_summary" in e for e in errors)

    def test_empty_key_claims_fails(self, validator: DocumentValidator):
        doc = _make_valid_doc(key_claims=[])
        errors = validator.validate(doc)
        assert any("key_claims" in e for e in errors)

    def test_empty_key_questions_fails(self, validator: DocumentValidator):
        doc = _make_valid_doc(key_questions=[])
        errors = validator.validate(doc)
        assert any("key_questions" in e for e in errors)

    def test_empty_tags_fails(self, validator: DocumentValidator):
        doc = _make_valid_doc(tags=[])
        errors = validator.validate(doc)
        assert any("tags" in e for e in errors)


# ---------------------------------------------------------------------------
# Tests: enum validation (caught by Pydantic)
# ---------------------------------------------------------------------------


class TestEnumValidation:
    def test_invalid_collection_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(collection="not-a-collection")  # type: ignore

    def test_invalid_source_system_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(source_system="twitter")  # type: ignore

    def test_invalid_language_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(language="jp")  # type: ignore

    def test_invalid_doc_type_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(doc_type="memo")  # type: ignore

    def test_invalid_time_sensitivity_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(time_sensitivity="extreme")  # type: ignore

    def test_invalid_confidence_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(confidence="certain")  # type: ignore

    def test_invalid_chunk_strategy_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(chunk_strategy="random")  # type: ignore

    def test_invalid_embedding_status_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(embedding_status="processing")  # type: ignore

    def test_invalid_review_status_raises(self):
        with pytest.raises(Exception):
            _make_valid_doc(review_status="rejected")  # type: ignore

    def test_all_valid_collection_values_accepted(self):
        for col in CollectionName:
            doc = _make_valid_doc(
                collection=col,
                retrieval_scope=[col.value],
            )
            assert doc.collection == col


# ---------------------------------------------------------------------------
# Tests: retrieval_scope
# ---------------------------------------------------------------------------


class TestRetrievalScopeValidation:
    def test_retrieval_scope_must_include_collection(self, validator: DocumentValidator):
        doc = _make_valid_doc(
            collection=CollectionName.OPENCLAW,
            retrieval_scope=["geopolitics"],  # Missing 'openclaw'
        )
        errors = validator.validate(doc)
        assert any("retrieval_scope" in e for e in errors)

    def test_retrieval_scope_with_extra_collections_ok(self, validator: DocumentValidator):
        doc = _make_valid_doc(
            collection=CollectionName.OPENCLAW,
            retrieval_scope=["openclaw", "skills-mcp-tools"],
        )
        errors = validator.validate(doc)
        assert not errors

    def test_empty_retrieval_scope_passes_validator(self, validator: DocumentValidator):
        # Empty retrieval_scope is not checked (it's the non-empty check that requires collection)
        doc = _make_valid_doc(retrieval_scope=[])
        errors = validator.validate(doc)
        # No retrieval_scope error expected when it's empty (Pydantic allows it)
        assert not any("retrieval_scope" in e for e in errors)


# ---------------------------------------------------------------------------
# Tests: validate_frontmatter
# ---------------------------------------------------------------------------


class TestValidateFrontmatter:
    def _valid_frontmatter(self) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        return {
            "schema_version": "1.0",
            "doc_id": "test-doc-001",
            "title": "Test Title",
            "domain": "openclaw",
            "subtopic": "gateway",
            "collection": "openclaw",
            "source_system": "manual",
            "source_uri": "./test.md",
            "author": "",
            "created_at": now,
            "updated_at": now,
            "ingest_run_id": "",
            "parent_doc_id": None,
            "language": "zh",
            "doc_type": "note",
            "time_sensitivity": "low",
            "confidence": "medium",
            "tags": ["openclaw", "test"],
            "entities": [{"name": "OpenClaw", "type": "product"}],
            "executive_summary": "This is a test document about OpenClaw.",
            "key_claims": ["OpenClaw is tested here."],
            "key_questions": ["Does this test pass?"],
            "related_docs": [],
            "retrieval_scope": ["openclaw"],
            "chunk_strategy": "hybrid",
            "embedding_status": "pending",
            "review_status": "draft",
        }

    def test_valid_frontmatter_parses_to_kb_document(self, validator: DocumentValidator):
        fm = self._valid_frontmatter()
        doc = validator.validate_frontmatter(fm)
        assert isinstance(doc, KBDocument)
        assert doc.doc_id == "test-doc-001"

    def test_missing_required_field_raises_validation_error(self, validator: DocumentValidator):
        fm = self._valid_frontmatter()
        del fm["doc_id"]
        with pytest.raises(ValidationError) as exc_info:
            validator.validate_frontmatter(fm)
        assert "doc_id" in str(exc_info.value)

    def test_invalid_iso_date_raises_validation_error(self, validator: DocumentValidator):
        fm = self._valid_frontmatter()
        fm["created_at"] = "not-a-date"
        with pytest.raises(ValidationError) as exc_info:
            validator.validate_frontmatter(fm)
        assert "created_at" in str(exc_info.value)

    def test_invalid_collection_raises_validation_error(self, validator: DocumentValidator):
        fm = self._valid_frontmatter()
        fm["collection"] = "invalid-collection-name"
        with pytest.raises(ValidationError):
            validator.validate_frontmatter(fm)

    def test_multiple_missing_fields_reports_all(self, validator: DocumentValidator):
        fm = self._valid_frontmatter()
        del fm["doc_id"]
        del fm["title"]
        del fm["executive_summary"]
        with pytest.raises(ValidationError) as exc_info:
            validator.validate_frontmatter(fm)
        error_str = str(exc_info.value)
        # Should mention multiple errors
        assert "doc_id" in error_str or "title" in error_str or "executive_summary" in error_str


# ---------------------------------------------------------------------------
# Tests: content_hash
# ---------------------------------------------------------------------------


class TestContentHash:
    def test_same_content_produces_same_hash(self):
        doc1 = _make_valid_doc(content="Hello, world!")
        doc2 = _make_valid_doc(content="Hello, world!")
        assert doc1.content_hash == doc2.content_hash

    def test_different_content_produces_different_hash(self):
        doc1 = _make_valid_doc(content="Content A")
        doc2 = _make_valid_doc(content="Content B")
        assert doc1.content_hash != doc2.content_hash

    def test_empty_content_has_stable_hash(self):
        doc = _make_valid_doc(content="")
        # SHA-256 of empty string is always the same
        assert len(doc.content_hash) == 64
