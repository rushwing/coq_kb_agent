"""Document validator for schema_v1 compliance.

Validates KBDocument instances and raw YAML frontmatter dicts against the
rules defined in specs/schema_v1.md and specs/ingest_contract_v1.md.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from pydantic import ValidationError as PydanticValidationError

from coq.schemas.collections import CollectionName
from coq.schemas.document import KBDocument

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Raised when a document fails schema validation."""

    def __init__(self, message: str, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors = errors or [message]

    def __str__(self) -> str:
        if len(self.errors) == 1:
            return self.errors[0]
        return f"{len(self.errors)} validation errors:\n" + "\n".join(
            f"  - {e}" for e in self.errors
        )


class DocumentValidator:
    """Validates KBDocument instances against schema_v1 rules.

    Implements all minimum validation rules from schema_v1.md section 8:
    1. YAML frontmatter parseable
    2. Required fields present
    3. Enum field values legal
    4. collection in taxonomy freeze list
    5. retrieval_scope includes primary collection
    6. doc_id not empty
    7. executive_summary not empty
    8. key_claims at least 1
    9. key_questions at least 1
    10. created_at / updated_at valid ISO format
    """

    # Fields required by schema_v1.md section 5
    REQUIRED_FIELDS: frozenset[str] = frozenset(
        {
            "schema_version",
            "doc_id",
            "title",
            "domain",
            "subtopic",
            "collection",
            "source_system",
            "source_uri",
            "created_at",
            "updated_at",
            "language",
            "doc_type",
            "time_sensitivity",
            "confidence",
            "tags",
            "entities",
            "executive_summary",
            "key_claims",
            "key_questions",
            "related_docs",
            "retrieval_scope",
            "chunk_strategy",
            "embedding_status",
            "review_status",
        }
    )

    def validate(self, doc: KBDocument) -> list[str]:
        """Validate a KBDocument instance.

        Returns a list of validation error messages. An empty list means the
        document is valid.

        Args:
            doc: The document to validate.

        Returns:
            List of human-readable error strings. Empty if valid.
        """
        errors: list[str] = []

        # doc_id must not be empty
        if not doc.doc_id.strip():
            errors.append("doc_id must not be empty or whitespace")

        # executive_summary must not be empty
        if not doc.executive_summary.strip():
            errors.append("executive_summary must not be empty")

        # key_claims: at least 1
        if not doc.key_claims:
            errors.append("key_claims must contain at least 1 entry")

        # key_questions: at least 1
        if not doc.key_questions:
            errors.append("key_questions must contain at least 1 entry")

        # retrieval_scope must include primary collection
        col_value = doc.collection.value
        if doc.retrieval_scope and col_value not in doc.retrieval_scope:
            errors.append(
                f"retrieval_scope must include the primary collection '{col_value}'"
            )

        # collection must be in the taxonomy freeze list (already enforced by enum,
        # but double-check for belt-and-suspenders)
        valid_collections = {c.value for c in CollectionName}
        if doc.collection.value not in valid_collections:
            errors.append(
                f"collection '{doc.collection.value}' is not in the v1 taxonomy freeze list"
            )

        # tags: at least 1 (schema says "not empty array")
        if not doc.tags:
            errors.append("tags must contain at least 1 entry (schema_v1.md 6.17)")

        return errors

    def validate_strict(self, doc: KBDocument) -> None:
        """Validate a KBDocument and raise ValidationError if invalid.

        Args:
            doc: The document to validate.

        Raises:
            ValidationError: If any validation rule is violated.
        """
        errors = self.validate(doc)
        if errors:
            raise ValidationError(
                f"Document '{doc.doc_id}' failed {len(errors)} validation check(s)",
                errors=errors,
            )

    def validate_frontmatter(self, raw_yaml: dict[str, Any]) -> KBDocument:
        """Parse and validate a raw YAML frontmatter dict into a KBDocument.

        Performs Pydantic model validation first, then applies the additional
        business-logic rules from schema_v1.md.

        Args:
            raw_yaml: Dict of YAML frontmatter fields (as parsed by python-frontmatter).

        Returns:
            A validated KBDocument instance.

        Raises:
            ValidationError: If the frontmatter fails Pydantic or business-logic validation.
        """
        # Check required keys present before Pydantic parsing
        missing = self.REQUIRED_FIELDS - set(raw_yaml.keys())
        if missing:
            sorted_missing = sorted(missing)
            raise ValidationError(
                f"Missing required frontmatter fields: {sorted_missing}",
                errors=[f"Missing required field: '{f}'" for f in sorted_missing],
            )

        # Parse timestamps — accept strings and convert to datetime
        for ts_field in ("created_at", "updated_at"):
            value = raw_yaml.get(ts_field)
            if isinstance(value, str):
                try:
                    datetime.fromisoformat(value)
                except ValueError as exc:
                    raise ValidationError(
                        f"'{ts_field}' is not a valid ISO-8601 timestamp: {value!r}"
                    ) from exc

        # Pydantic parsing
        try:
            doc = KBDocument.model_validate(raw_yaml)
        except PydanticValidationError as exc:
            pydantic_errors = [
                f"{' -> '.join(str(loc) for loc in e['loc'])}: {e['msg']}"
                for e in exc.errors()
            ]
            raise ValidationError(
                f"Pydantic validation failed with {len(pydantic_errors)} error(s)",
                errors=pydantic_errors,
            ) from exc

        # Business-logic validation
        self.validate_strict(doc)

        return doc
