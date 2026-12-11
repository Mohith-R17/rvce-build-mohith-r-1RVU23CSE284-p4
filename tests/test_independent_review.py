"""Expected outcomes transcribed from original CSV and declared assumptions.

Do not import production reason constants or aggregation helpers as an oracle.
"""

import csv
import json
import random
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from app import create_app

ROOT = Path(__file__).resolve().parents[1]

# All 29 rows, representing 28 distinct pincodes. Values are manual expectations.
DISABLED = {
    "560014", "560047", "560082", "560059", "560091", "560108",
    "560094", "560084", "560035", "560102", "560042", "560012",
}
UNSERVICEABLE = {
    "560056", "560023", "560079", "560069", "560062", "560060",
    "560032", "560999",
}
LIMITS = {
    "560020": 5000, "560067": 10000, "560076": 10000,
    "560097": 5000, "560036": 10000, "560058": 10000,
}


class IndependentReviewTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_every_original_record_against_manual_expectations(self):
        with (ROOT / "p4_pincodes.csv").open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        expected_pincodes = DISABLED | UNSERVICEABLE | set(LIMITS) | {"411001", "411045"}
        self.assertEqual(len(rows), 29)
        self.assertEqual({r["pincode"] for r in rows}, expected_pincodes)
        for pincode in sorted(expected_pincodes | {"560034", "000001"}):
            for amount in ("0", "0.01", "4999.99", "5000", "5000.01", "10000", "10000.01"):
                with self.subTest(pincode=pincode, amount=amount):
                    serviceable = pincode in expected_pincodes - UNSERVICEABLE
                    allowed = False
                    if pincode not in expected_pincodes:
                        reason = "PINCODE_NOT_FOUND"
                    elif not serviceable:
                        reason = "PINCODE_NOT_SERVICEABLE"
                    elif Decimal(amount) == 0:
                        reason = "COD_NOT_APPLICABLE"
                    elif pincode == "411001":
                        reason = "CONFLICTING_COD_RECORDS"
                    elif pincode in DISABLED:
                        reason = "COD_DISABLED"
                    elif pincode == "411045":
                        reason = "MISSING_OR_INVALID_COD_LIMIT"
                    elif Decimal(amount) > LIMITS[pincode]:
                        reason = "COD_EXCEEDS_MAX"
                    else:
                        reason = "ELIGIBLE"
                        allowed = True
                    response = self.client.get("/serviceability", query_string={
                        "pincode": pincode, "cod_amount": amount,
                    })
                    self.assertEqual(response.status_code, 200)
                    data = response.get_json()
                    self.assertIs(data["serviceable"], serviceable)
                    self.assertIs(data["cod_allowed"], allowed)
                    self.assertEqual(data["reason_code"], reason)
                    self.assertEqual(data["cod_amount"], amount)
                    self.assertEqual(data["max_cod"], LIMITS[pincode] if allowed else None)
                    self.assertEqual(data["city"], None if pincode not in expected_pincodes
                                     else "Pune" if pincode.startswith("411") else "Bengaluru")

    def test_rejected_cod_has_no_effective_limit(self):
        data = self.client.get("/serviceability?pincode=560020&cod_amount=5000.01").get_json()
        self.assertEqual(data["reason_code"], "COD_EXCEEDS_MAX")
        self.assertIsNone(data["max_cod"])

    def test_decimal_echo_preserves_cents_and_consistent_string_type(self):
        for amount in ("0", "0.00", "0.01", "1200.50", "9007199254740992.01", "9" * 400 + ".1"):
            with self.subTest(amount=amount):
                response = self.client.get("/serviceability", query_string={
                    "pincode": "560020", "cod_amount": amount,
                })
                self.assertEqual(response.status_code, 200)
                data = json.loads(response.data, parse_float=Decimal)
                self.assertIsInstance(data["cod_amount"], str)
                self.assertEqual(Decimal(data["cod_amount"]), Decimal(amount))

    def test_large_valid_integer_does_not_return_500(self):
        amount = "9" * 5000
        response = self.client.get("/serviceability", query_string={
            "pincode": "560020", "cod_amount": amount,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["cod_amount"], amount)
        self.assertEqual(response.get_json()["reason_code"], "COD_EXCEEDS_MAX")

    def test_invalid_input_precedes_unknown_and_unserviceable(self):
        invalid = ("", " ", "1.001", "1e2", "NaN", "sNaN", "Infinity", "-0",
                   "+1", "1.", ".5", "1\n", "1_000", "١", "1,000", "1\x00")
        for pincode in ("560020", "560023", "560034", "411001", "411045"):
            for amount in invalid:
                with self.subTest(pincode=pincode, amount=amount):
                    response = self.client.get("/serviceability", query_string={
                        "pincode": pincode, "cod_amount": amount,
                    })
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(response.get_json()["reason_code"], "INVALID_REQUEST")
        for query in ("pincode=560020&pincode=560020&cod_amount=1",
                      "pincode=560020&cod_amount=1&cod_amount=1",
                      "pincode=560020%0A&cod_amount=1"):
            self.assertEqual(self.client.get("/serviceability?" + query).status_code, 400)

    def test_shuffle_preserves_all_pincode_outcomes(self):
        with (ROOT / "p4_pincodes.csv").open(newline="", encoding="utf-8") as source:
            reader = csv.reader(source)
            header, rows = next(reader), list(reader)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shuffled.csv"
            random.Random(411001).shuffle(rows)
            with path.open("w", newline="", encoding="utf-8") as destination:
                writer = csv.writer(destination)
                writer.writerow(header)
                writer.writerows(rows)
            shuffled = create_app(path).test_client()
            for pincode in {row[0] for row in rows}:
                for amount in ("0", "1", "10000.01"):
                    query = {"pincode": pincode, "cod_amount": amount}
                    self.assertEqual(self.client.get("/serviceability", query_string=query).get_json(),
                                     shuffled.get("/serviceability", query_string=query).get_json())

    def test_default_dataset_loads_outside_repository_cwd(self):
        script = (
            "import sys; sys.path.insert(0, sys.argv[1]); from app import app; "
            "r=app.test_client().get('/serviceability?pincode=560020&cod_amount=5000'); "
            "assert r.status_code == 200; assert r.get_json()['reason_code'] == 'ELIGIBLE'"
        )
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-c", script, str(ROOT)], cwd=directory,
                                    capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_http_routing_status_codes(self):
        self.assertEqual(self.client.post("/serviceability").status_code, 405)
        self.assertEqual(self.client.get("/missing").status_code, 404)


if __name__ == "__main__":
    unittest.main()
