"""Test append-only DSE persistence and integrity verification."""

import json
import sys
import tempfile
import unittest

from copy import deepcopy
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

from dse_record import (
    build_dse_record,
    build_source_reference,
    timestamp,
)

from dse_transaction import (
    create_dse_transaction,
    append_dse_record,
    close_dse_transaction,
)

from dse_evidence_gap import (
    register_evidence_gap,
    resolve_evidence_gap,
)

from dse_persistence import (
    calculate_hash,
    persist_dse_transaction,
    persist_dse_assessment,
    load_dse_transaction,
    load_dse_history,
    verify_dse_store,
)


class DSEPersistenceTests(unittest.TestCase):

    def setUp(self):

        self.temporary_directory = (
            tempfile.TemporaryDirectory()
        )

        self.addCleanup(
            self.temporary_directory.cleanup
        )

        self.store = (
            Path(self.temporary_directory.name)
            / "dse-store"
        )

        self.transaction = create_dse_transaction(
            "TX-001"
        )

        self.record = self.build_record(
            "REC-001"
        )

        self.transaction = append_dse_record(
            self.transaction,
            self.record,
        )

    def build_record(
        self,
        record_id,
        transaction_id="TX-001",
    ):

        return build_dse_record(
            transaction_id=transaction_id,
            evidence_category="CONTENT",
            payload={
                "transaction_id": transaction_id,
                "content": "Test evidence",
            },
            source_references=[
                build_source_reference(
                    "USER_REQUEST",
                    transaction_id,
                )
            ],
            record_id=record_id,
        )

    def save(self, transaction=None):

        if transaction is None:

            transaction = self.transaction

        return persist_dse_transaction(
            self.store,
            transaction,
        )

    def verify(self, **options):

        return verify_dse_store(
            self.store,
            **options,
        )

    def read_entry(self, sequence):

        path = self.store / (
            f"{sequence:012d}.json"
        )

        return json.loads(
            path.read_text(encoding="utf-8")
        )

    def write_entry(self, sequence, entry):

        path = self.store / (
            f"{sequence:012d}.json"
        )

        path.write_text(
            json.dumps(
                entry,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def rehash_entry(self, entry):

        entry["payload_hash"] = calculate_hash(
            entry["payload"]
        )

        entry.pop("entry_hash", None)

        entry["entry_hash"] = calculate_hash(
            entry
        )

        return entry

    def build_assessment(
        self,
        transaction=None,
        assessment_id="ASSESS-001",
    ):

        if transaction is None:

            transaction = self.transaction

        return {
            "assessment_id": assessment_id,
            "transaction_id": transaction[
                "transaction_id"
            ],
            "assessment_type": "DSE_COMPLETENESS",
            "checked_at": timestamp(),
            "resulting_assessment": deepcopy(
                transaction["evidence_completeness"]
            ),
            "resulting_evidence_gaps": deepcopy(
                transaction["evidence_gaps"]
            ),
            "assessed_record_ids": [
                record["record_id"]
                for record in transaction["records"]
            ],
            "execution_authorized": False,
            "operational_use_authorized": False,
            "implementation_environment": (
                "REFERENCE_IMPLEMENTATION"
            ),
        }

    # --------------------------------------------------
    # Basic persistence
    # --------------------------------------------------

    def test_store_creation(self):

        result = self.save()

        self.assertTrue(
            self.store.is_dir()
        )

        self.assertEqual(
            result["persistence_status"],
            "STORED",
        )

        self.assertEqual(
            result["sequence"],
            1,
        )

    def test_transaction_round_trip(self):

        self.save()

        loaded = load_dse_transaction(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            loaded,
            self.transaction,
        )

    def test_original_transaction_preserved(self):

        original = deepcopy(
            self.transaction
        )

        self.save()

        self.assertEqual(
            self.transaction,
            original,
        )

    def test_loaded_transaction_is_independent(self):

        self.save()

        loaded = load_dse_transaction(
            self.store,
            "TX-001",
        )

        loaded["records"].clear()

        reloaded = load_dse_transaction(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            reloaded,
            self.transaction,
        )

    def test_unknown_transaction_rejected(self):

        self.save()

        with self.assertRaises(KeyError):

            load_dse_transaction(
                self.store,
                "UNKNOWN",
            )

    def test_unavailable_store(self):

        result = self.verify()

        self.assertEqual(
            result["integrity_status"],
            "UNDETERMINED",
        )

    def test_empty_store(self):

        self.store.mkdir()

        result = self.verify()

        self.assertEqual(
            result["integrity_status"],
            "VALID",
        )

        self.assertEqual(
            result["verified_entry_count"],
            0,
        )

        self.assertIsNone(
            result["head_hash"]
        )

    # --------------------------------------------------
    # Append-only transaction snapshots
    # --------------------------------------------------

    def test_append_new_evidence(self):

        self.save()

        updated = append_dse_record(
            self.transaction,
            self.build_record("REC-002"),
        )

        self.save(updated)

        self.assertEqual(
            load_dse_transaction(
                self.store,
                "TX-001",
            ),
            updated,
        )

    def test_previous_snapshot_not_overwritten(self):

        first = self.save()

        path = self.store / first["filename"]

        original_bytes = path.read_bytes()

        updated = append_dse_record(
            self.transaction,
            self.build_record("REC-002"),
        )

        self.save(updated)

        self.assertEqual(
            path.read_bytes(),
            original_bytes,
        )

    def test_transaction_history_preserved(self):

        self.save()

        updated = append_dse_record(
            self.transaction,
            self.build_record("REC-002"),
        )

        self.save(updated)

        history = load_dse_history(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            len(history),
            2,
        )

        self.assertEqual(
            history[0]["payload"],
            self.transaction,
        )

        self.assertEqual(
            history[1]["payload"],
            updated,
        )

    def test_identical_snapshot_appended_not_replaced(self):

        first = self.save()

        second = self.save()

        self.assertNotEqual(
            first["filename"],
            second["filename"],
        )

        self.assertEqual(
            second["sequence"],
            2,
        )

        self.assertEqual(
            first["payload_hash"],
            second["payload_hash"],
        )

    def test_previous_evidence_removal_rejected(self):

        self.save()

        updated = deepcopy(
            self.transaction
        )

        updated["records"].clear()

        with self.assertRaises(ValueError):

            self.save(updated)

        self.assertEqual(
            self.verify()["verified_entry_count"],
            1,
        )

    def test_previous_evidence_modification_rejected(self):

        self.save()

        updated = deepcopy(
            self.transaction
        )

        updated["records"][0]["payload"][
            "content"
        ] = "Modified evidence"

        with self.assertRaises(ValueError):

            self.save(updated)

    def test_previous_evidence_reordering_rejected(self):

        updated = append_dse_record(
            self.transaction,
            self.build_record("REC-002"),
        )

        self.save(updated)

        reordered = deepcopy(updated)

        reordered["records"].reverse()

        with self.assertRaises(ValueError):

            self.save(reordered)

    def test_duplicate_evidence_identifier_rejected(self):

        updated = deepcopy(
            self.transaction
        )

        updated["records"].append(
            deepcopy(self.record)
        )

        with self.assertRaises(ValueError):

            self.save(updated)

    def test_transaction_creation_time_change_rejected(self):

        self.save()

        updated = deepcopy(
            self.transaction
        )

        updated["created_at"] = (
            "2020-01-01T00:00:00+00:00"
        )

        with self.assertRaises(ValueError):

            self.save(updated)

    def test_transaction_closure_preserved(self):

        self.save()

        closed = close_dse_transaction(
            self.transaction
        )

        self.save(closed)

        loaded = load_dse_transaction(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            loaded["transaction_status"],
            "CLOSED",
        )

    def test_closed_transaction_reopening_rejected(self):

        closed = close_dse_transaction(
            self.transaction
        )

        self.save(closed)

        reopened = deepcopy(closed)

        reopened["transaction_status"] = "OPEN"

        with self.assertRaises(ValueError):

            self.save(reopened)

    def test_multiple_transactions(self):

        self.save()

        other = create_dse_transaction(
            "TX-002"
        )

        self.save(other)

        self.assertEqual(
            load_dse_transaction(
                self.store,
                "TX-002",
            ),
            other,
        )

        self.assertEqual(
            len(load_dse_history(
                self.store,
                "TX-001",
            )),
            1,
        )

    # --------------------------------------------------
    # Assessment persistence
    # --------------------------------------------------

    def test_assessment_saved(self):

        self.save()

        result = persist_dse_assessment(
            self.store,
            self.build_assessment(),
        )

        self.assertEqual(
            result["entry_type"],
            "ASSESSMENT_RECORD",
        )

        self.assertEqual(
            result["sequence"],
            2,
        )

    def test_assessment_snapshot_reference(self):

        snapshot = self.save()

        persist_dse_assessment(
            self.store,
            self.build_assessment(),
        )

        entry = self.read_entry(2)

        self.assertEqual(
            entry["assessment_snapshot_hash"],
            snapshot["entry_hash"],
        )

    def test_assessment_history_preserved(self):

        self.save()

        first = self.build_assessment(
            assessment_id="ASSESS-001"
        )

        second = self.build_assessment(
            assessment_id="ASSESS-002"
        )

        persist_dse_assessment(
            self.store,
            first,
        )

        persist_dse_assessment(
            self.store,
            second,
        )

        history = load_dse_history(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            len(history),
            3,
        )

        self.assertEqual(
            history[1]["payload"],
            first,
        )

        self.assertEqual(
            history[2]["payload"],
            second,
        )

    def test_assessment_without_snapshot_rejected(self):

        with self.assertRaises(ValueError):

            persist_dse_assessment(
                self.store,
                self.build_assessment(),
            )

    def test_duplicate_assessment_rejected(self):

        self.save()

        assessment = self.build_assessment()

        persist_dse_assessment(
            self.store,
            assessment,
        )

        with self.assertRaises(ValueError):

            persist_dse_assessment(
                self.store,
                assessment,
            )

    def test_assessment_state_mismatch_rejected(self):

        self.save()

        assessment = self.build_assessment()

        assessment["resulting_assessment"][
            "status"
        ] = "COMPLETE"

        with self.assertRaises(ValueError):

            persist_dse_assessment(
                self.store,
                assessment,
            )

    def test_assessed_record_mismatch_rejected(self):

        self.save()

        assessment = self.build_assessment()

        assessment["assessed_record_ids"] = [
            "UNKNOWN"
        ]

        with self.assertRaises(ValueError):

            persist_dse_assessment(
                self.store,
                assessment,
            )

    def test_assessment_gap_mismatch_rejected(self):

        self.save()

        assessment = self.build_assessment()

        assessment["resulting_evidence_gaps"] = [
            {"gap_id": "UNKNOWN"}
        ]

        with self.assertRaises(ValueError):

            persist_dse_assessment(
                self.store,
                assessment,
            )

    def test_assessment_original_preserved(self):

        self.save()

        assessment = self.build_assessment()

        original = deepcopy(assessment)

        persist_dse_assessment(
            self.store,
            assessment,
        )

        self.assertEqual(
            assessment,
            original,
        )

    # --------------------------------------------------
    # Evidence gap history
    # --------------------------------------------------

    def transaction_with_gap(self):

        return register_evidence_gap(
            self.transaction,
            gap_type="MISSING_REQUIRED_RECORD",
            description="Required evidence is missing.",
            evidence_category="CONTENT",
            gap_id="GAP-001",
        )

    def test_gap_registration_preserved(self):

        self.save()

        updated = self.transaction_with_gap()

        self.save(updated)

        loaded = load_dse_transaction(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            loaded["evidence_gaps"],
            updated["evidence_gaps"],
        )

    def test_gap_removal_rejected(self):

        updated = self.transaction_with_gap()

        self.save(updated)

        removed = deepcopy(updated)

        removed["evidence_gaps"].clear()

        with self.assertRaises(ValueError):

            self.save(removed)

    def test_open_gap_modification_rejected(self):

        updated = self.transaction_with_gap()

        self.save(updated)

        modified = deepcopy(updated)

        modified["evidence_gaps"][0][
            "description"
        ] = "Modified description"

        with self.assertRaises(ValueError):

            self.save(modified)

    def test_gap_resolution_history_preserved(self):

        updated = self.transaction_with_gap()

        self.save(updated)

        updated = append_dse_record(
            updated,
            self.build_record("REC-002"),
        )

        resolved = resolve_evidence_gap(
            updated,
            "GAP-001",
            ["REC-002"],
        )

        self.save(resolved)

        history = load_dse_history(
            self.store,
            "TX-001",
        )

        self.assertEqual(
            history[0]["payload"][
                "evidence_gaps"
            ][0]["gap_status"],
            "OPEN",
        )

        self.assertEqual(
            history[1]["payload"][
                "evidence_gaps"
            ][0]["gap_status"],
            "RESOLVED",
        )

    def test_resolved_gap_modification_rejected(self):

        updated = self.transaction_with_gap()

        resolved = resolve_evidence_gap(
            updated,
            "GAP-001",
            ["REC-001"],
        )

        self.save(resolved)

        modified = deepcopy(resolved)

        modified["evidence_gaps"][0][
            "description"
        ] = "Modified resolved gap"

        with self.assertRaises(ValueError):

            self.save(modified)

    # --------------------------------------------------
    # Hash calculation and integrity
    # --------------------------------------------------

    def test_canonical_hash_independent_of_key_order(self):

        self.assertEqual(
            calculate_hash({"a": 1, "b": 2}),
            calculate_hash({"b": 2, "a": 1}),
        )

    def test_hash_changes_with_payload(self):

        self.assertNotEqual(
            calculate_hash({"value": 1}),
            calculate_hash({"value": 2}),
        )

    def test_valid_hash_chain(self):

        first = self.save()

        second = self.save()

        self.assertEqual(
            second["previous_entry_hash"],
            first["entry_hash"],
        )

        result = self.verify()

        self.assertEqual(
            result["integrity_status"],
            "VALID",
        )

        self.assertEqual(
            result["verified_entry_count"],
            2,
        )

        self.assertEqual(
            result["head_hash"],
            second["entry_hash"],
        )

    def test_payload_tampering_detected(self):

        self.save()

        entry = self.read_entry(1)

        entry["payload"]["records"][0][
            "payload"
        ]["content"] = "Tampered"

        self.write_entry(1, entry)

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    def test_entry_metadata_tampering_detected(self):

        self.save()

        entry = self.read_entry(1)

        entry["stored_at"] = (
            "2020-01-01T00:00:00+00:00"
        )

        self.write_entry(1, entry)

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    def test_broken_hash_chain_detected(self):

        self.save()

        self.save()

        entry = self.read_entry(2)

        entry["previous_entry_hash"] = (
            "0" * 64
        )

        self.write_entry(
            2,
            self.rehash_entry(entry),
        )

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    def test_middle_entry_deletion_detected(self):

        self.save()

        self.save()

        self.save()

        (
            self.store / "000000000002.json"
        ).unlink()

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    def test_invalid_json_detected(self):

        self.save()

        path = (
            self.store / "000000000001.json"
        )

        path.write_text(
            "{invalid json",
            encoding="utf-8",
        )

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    def test_duplicate_json_key_detected(self):

        self.save()

        path = (
            self.store / "000000000001.json"
        )

        original = path.read_text(
            encoding="utf-8"
        )

        path.write_text(
            '{"sequence":1,' + original[1:],
            encoding="utf-8",
        )

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    def test_invalid_store_rejects_append(self):

        self.save()

        entry = self.read_entry(1)

        entry["payload_hash"] = "invalid"

        self.write_entry(1, entry)

        with self.assertRaises(ValueError):

            self.save()

    def test_invalid_store_rejects_loading(self):

        self.save()

        entry = self.read_entry(1)

        entry["entry_hash"] = "invalid"

        self.write_entry(1, entry)

        with self.assertRaises(ValueError):

            load_dse_transaction(
                self.store,
                "TX-001",
            )

    def test_rehashed_evidence_replacement_detected(self):

        self.save()

        self.save()

        entry = self.read_entry(2)

        entry["payload"]["records"][0][
            "payload"
        ]["content"] = "Replaced evidence"

        self.write_entry(
            2,
            self.rehash_entry(entry),
        )

        self.assertEqual(
            self.verify()["integrity_status"],
            "INVALID",
        )

    # --------------------------------------------------
    # External checkpoints
    # --------------------------------------------------

    def test_matching_checkpoint(self):

        saved = self.save()

        result = self.verify(
            expected_head_hash=saved["entry_hash"],
            expected_entry_count=1,
        )

        self.assertEqual(
            result["integrity_status"],
            "VALID",
        )

        self.assertTrue(
            result["checkpoint_comparison_performed"]
        )

    def test_head_hash_mismatch_detected(self):

        self.save()

        result = self.verify(
            expected_head_hash="0" * 64,
        )

        self.assertEqual(
            result["integrity_status"],
            "INVALID",
        )

    def test_entry_count_mismatch_detected(self):

        self.save()

        result = self.verify(
            expected_entry_count=2,
        )

        self.assertEqual(
            result["integrity_status"],
            "INVALID",
        )

    def test_tail_deletion_detected_with_checkpoint(self):

        self.save()

        second = self.save()

        (
            self.store / second["filename"]
        ).unlink()

        result = self.verify(
            expected_head_hash=second["entry_hash"],
            expected_entry_count=2,
        )

        self.assertEqual(
            result["integrity_status"],
            "INVALID",
        )

    def test_tail_deletion_limitation_without_checkpoint(self):

        self.save()

        second = self.save()

        (
            self.store / second["filename"]
        ).unlink()

        result = self.verify()

        self.assertEqual(
            result["integrity_status"],
            "VALID",
        )

        self.assertFalse(
            result["checkpoint_comparison_performed"]
        )

    def test_rehashed_store_detected_with_checkpoint(self):

        saved = self.save()

        entry = self.read_entry(1)

        entry["payload"]["records"][0][
            "payload"
        ]["content"] = "Rewritten history"

        self.write_entry(
            1,
            self.rehash_entry(entry),
        )

        self.assertEqual(
            self.verify()["integrity_status"],
            "VALID",
        )

        result = self.verify(
            expected_head_hash=saved["entry_hash"],
        )

        self.assertEqual(
            result["integrity_status"],
            "INVALID",
        )

    def test_invalid_expected_entry_count(self):

        self.save()

        result = self.verify(
            expected_entry_count=-1,
        )

        self.assertEqual(
            result["integrity_status"],
            "INVALID",
        )

    # --------------------------------------------------
    # Writer locking and operational restrictions
    # --------------------------------------------------

    def test_existing_writer_lock_rejected(self):

        self.save()

        lock = self.store / ".write.lock"

        lock.touch()

        with self.assertRaises(FileExistsError):

            self.save()

        self.assertTrue(lock.exists())

    def test_writer_lock_removed_after_success(self):

        self.save()

        self.assertFalse(
            (self.store / ".write.lock").exists()
        )

    def test_writer_lock_removed_after_failure(self):

        self.save()

        updated = deepcopy(
            self.transaction
        )

        updated["records"].clear()

        with self.assertRaises(ValueError):

            self.save(updated)

        self.assertFalse(
            (self.store / ".write.lock").exists()
        )

    def test_invalid_transaction_schema_rejected(self):

        updated = deepcopy(
            self.transaction
        )

        updated["schema_id"] = "UNKNOWN"

        with self.assertRaises(ValueError):

            self.save(updated)

    def test_operational_authorization_rejected(self):

        updated = deepcopy(
            self.transaction
        )

        updated["operational_use_authorized"] = True

        with self.assertRaises(ValueError):

            self.save(updated)

    def test_assessment_execution_authorization_rejected(self):

        self.save()

        assessment = self.build_assessment()

        assessment["execution_authorized"] = True

        with self.assertRaises(ValueError):

            persist_dse_assessment(
                self.store,
                assessment,
            )

    def test_reference_implementation_restrictions(self):

        saved = self.save()

        result = self.verify()

        for field in (
            "external_checkpoint_authenticity_verified",
            "evidence_completeness_assessed",
            "evidence_coverage_assessed",
            "independent_validation_completed",
            "execution_authorized",
            "operational_use_authorized",
        ):

            self.assertIs(
                result[field],
                False,
                field,
            )

        self.assertIs(
            saved["execution_authorized"],
            False,
        )

        self.assertIs(
            saved["operational_use_authorized"],
            False,
        )


if __name__ == "__main__":
    unittest.main()
