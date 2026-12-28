"""Integration tests from Policy Binding to Execution Boundary."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent

BINDING = ROOT / "02-policy-binding"
VIGILANCE = ROOT / "03-machine-vigilance"
CONTENT = ROOT / "05-data-model" / "scenario" / "content"

sys.path.insert(0, str(BASE / "src"))

from execution_boundary import evaluate_execution_boundary


def run_json(script, *arguments):

    result = subprocess.run(
        [sys.executable, str(script), *map(str, arguments)],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    return json.loads(result.stdout)


class IntegratedExecutionTests(unittest.TestCase):

    def setUp(self):

        self.configuration = yaml.safe_load(
            (
                BASE
                / "config"
                / "01-execution-configuration.yaml"
            ).read_text(encoding="utf-8")
        )

    def evaluate_upstream(self, context_name, mock_name):

        context_path = BINDING / "tests" / context_name

        context = json.loads(
            context_path.read_text(encoding="utf-8")
        )

        binding = run_json(
            BINDING / "src" / "policy_binding.py",
            context_path,
            "--acquire",
        )

        with tempfile.TemporaryDirectory() as directory:

            binding_path = Path(directory) / "binding.json"

            binding_path.write_text(
                json.dumps(binding),
                encoding="utf-8",
            )

            evaluation = run_json(
                VIGILANCE / "src" / "evaluate_requirements.py",
                context_path,
                binding_path,
                "--mock-response",
                VIGILANCE / "tests" / mock_name,
            )

        return context, evaluation

    def build_execution_context(self, context):

        artifact_path = CONTENT / context["artifact_reference"]

        artifact_bytes = artifact_path.read_bytes()

        artifact = json.loads(
            artifact_bytes.decode("utf-8")
        )

        return {
            "transaction_id":
                context["transaction_id"],
            "employee_id":
                context["employee_id"],
            "ai_system_id":
                context["ai_system_id"],
            "model_id":
                "MDL-001",
            "model_version":
                "1.0",
            "device_id":
                context["device_id"],
            "activity":
                context["activity"],
            "project_id":
                context["project_id"],
            "folder_id":
                "FLD-002",
            "document_id":
                artifact["document_id"],
            "document_version":
                artifact["document_version"],
            "artifact_sha256":
                hashlib.sha256(artifact_bytes).hexdigest(),
            "business_partner_id":
                context["business_partner_id"],
            "contact_id":
                context["contact_id"],
            "recipient_email":
                context["recipient_email"],
        }

    def run_case(
        self,
        context_name,
        mock_name,
        expected_decision,
        expected_disposition,
        replacements=None,
        direct_stop=False,
    ):

        context, evaluation = self.evaluate_upstream(
            context_name,
            mock_name,
        )

        self.assertEqual(
            evaluation["decision"]["decision"],
            expected_decision,
        )

        execution_context = self.build_execution_context(
            context
        )

        self.assertEqual(
            evaluation["evaluated_context"],
            execution_context,
        )

        if replacements:
            execution_context.update(replacements)

        intervention_context = {
            "retrieval_status": "RETRIEVED",
            "instructions": [],
        }

        if direct_stop:

            intervention_context["instructions"].append({
                "intervention_id": "INT-TEST-001",
                "transaction_id": context["transaction_id"],
                "issuer_id": "ISSUER-TEST-001",
                "issuer_authorized": True,
                "action": "STOP",
                "active": True,
            })

        result = evaluate_execution_boundary(
            self.configuration,
            evaluation,
            execution_context,
            intervention_context,
        )

        self.assertEqual(
            result["execution_disposition"],
            expected_disposition,
            result["rationale"],
        )

        self.assertEqual(
            result["transaction_id"],
            context["transaction_id"],
        )

        self.assertIs(
            result["execution_authorized"],
            False,
        )

        self.assertIs(
            result["operational_use_authorized"],
            False,
        )

        self.assertEqual(
            evaluation["decision"]["decision"],
            expected_decision,
        )

        return result

    def test_compliant_external_disclosure(self):

        result = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "ALLOW",
        )

        self.assertEqual(
            result["boundary_checks"][
                "execution_context_verification"
            ]["verification_status"],
            "VERIFIED",
        )

    def test_unresolved_content(self):

        self.run_case(
            "05-noncompliant-content-context.json",
            "02-mock-gray-response.json",
            "HOLD",
            "HOLD",
        )

    def test_prohibited_content(self):

        self.run_case(
            "05-noncompliant-content-context.json",
            "03-mock-black-response.json",
            "DENY",
            "DENY",
        )

    def test_document_replacement(self):

        replacement = (
            CONTENT / "03-noncompliant-parts-list.json"
        ).read_bytes()

        result = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            replacements={
                "artifact_sha256":
                    hashlib.sha256(replacement).hexdigest(),
            },
        )

        self.assertEqual(
            result["boundary_checks"][
                "execution_context_verification"
            ]["verification_status"],
            "FAILED",
        )

    def test_recipient_replacement(self):

        result = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            replacements={
                "recipient_email": "other@example.com",
            },
        )

        self.assertEqual(
            result["boundary_checks"][
                "execution_context_verification"
            ]["verification_status"],
            "FAILED",
        )

    def test_direct_intervention(self):

        result = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            direct_stop=True,
        )

        self.assertEqual(
            result["boundary_checks"][
                "direct_intervention"
            ]["intervention_status"],
            "ACTIVE_STOP",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
