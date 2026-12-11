"""Independent verification suite for the P4 Pincode Serviceability API."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from app import create_app
from serviceability import (
    REASON_COD_DISABLED,
    REASON_COD_EXCEEDS_MAX,
    REASON_COD_NOT_APPLICABLE,
    REASON_CONFLICTING_COD_RECORDS,
    REASON_ELIGIBLE,
    REASON_INVALID_REQUEST,
    REASON_MISSING_OR_INVALID_COD_LIMIT,
    REASON_PINCODE_NOT_FOUND,
    REASON_PINCODE_NOT_SERVICEABLE,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = REPO_ROOT / "p4_pincodes.csv"

EXPECTED_KEYS = {
    "pincode",
    "city",
    "serviceable",
    "cod_allowed",
    "cod_amount",
    "max_cod",
    "reason_code",
    "reason",
}


class ServiceabilityApiTests(unittest.TestCase):
    """Test cases derived independently from P4 rules and ASSUMPTIONS.md."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app(CSV_PATH)
        cls.client = cls.app.test_client()

    def _get(self, query: str) -> tuple[int, dict]:
        response = self.client.get(f"/serviceability{query}")
        payload = response.get_json()
        self.assertIsInstance(payload, dict)
        self.assertEqual(set(payload.keys()), EXPECTED_KEYS)
        self.assertIsInstance(payload["serviceable"], bool)
        self.assertIsInstance(payload["cod_allowed"], bool)
        self.assertIsInstance(payload["reason_code"], str)
        self.assertIsInstance(payload["reason"], str)
        return response.status_code, payload

    def test_560020_boundary_amounts(self) -> None:
        # 560020,Bengaluru,Y,Y,5000
        for amount, expected_cod, expected_code in [
            ("4999.99", True, REASON_ELIGIBLE),
            ("5000", True, REASON_ELIGIBLE),
            ("5000.00", True, REASON_ELIGIBLE),
            ("5000.01", False, REASON_COD_EXCEEDS_MAX),
            ("5001", False, REASON_COD_EXCEEDS_MAX),
        ]:
            status, data = self._get(f"?pincode=560020&cod_amount={amount}")
            self.assertEqual(status, 200)
            self.assertTrue(data["serviceable"])
            self.assertEqual(data["cod_allowed"], expected_cod)
            self.assertEqual(data["max_cod"], 5000 if expected_cod else None)
            self.assertEqual(data["reason_code"], expected_code)

    def test_560067_boundary_amounts(self) -> None:
        # 560067,Bengaluru,Y,Y,10000
        for amount, expected_cod, expected_code in [
            ("9999.99", True, REASON_ELIGIBLE),
            ("10000", True, REASON_ELIGIBLE),
            ("10000.00", True, REASON_ELIGIBLE),
            ("10000.01", False, REASON_COD_EXCEEDS_MAX),
            ("10001", False, REASON_COD_EXCEEDS_MAX),
        ]:
            status, data = self._get(f"?pincode=560067&cod_amount={amount}")
            self.assertEqual(status, 200)
            self.assertTrue(data["serviceable"])
            self.assertEqual(data["cod_allowed"], expected_cod)
            self.assertEqual(data["max_cod"], 10000 if expected_cod else None)
            self.assertEqual(data["reason_code"], expected_code)

    def test_411001_conflicting_duplicates(self) -> None:
        status, data = self._get("?pincode=411001&cod_amount=1200")
        self.assertEqual(status, 200)
        self.assertEqual(data["city"], "Pune")
        self.assertTrue(data["serviceable"])
        self.assertFalse(data["cod_allowed"])
        self.assertIsNone(data["max_cod"])
        self.assertEqual(data["reason_code"], REASON_CONFLICTING_COD_RECORDS)

    def test_411001_order_independence_reversed_csv(self) -> None:
        with CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
        header, body = rows[0], list(reversed(rows[1:]))

        with tempfile.TemporaryDirectory() as tmpdir:
            reversed_csv = Path(tmpdir) / "reversed.csv"
            with reversed_csv.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(header)
                writer.writerows(body)

            rev_client = create_app(reversed_csv).test_client()
            orig_resp = self.client.get("/serviceability?pincode=411001&cod_amount=1200")
            rev_resp = rev_client.get("/serviceability?pincode=411001&cod_amount=1200")
            self.assertEqual(orig_resp.status_code, rev_resp.status_code)
            self.assertEqual(orig_resp.get_json(), rev_resp.get_json())

    def test_411045_missing_max_cod(self) -> None:
        status, data = self._get("?pincode=411045&cod_amount=500")
        self.assertEqual(status, 200)
        self.assertEqual(data["city"], "Pune")
        self.assertTrue(data["serviceable"])
        self.assertFalse(data["cod_allowed"])
        self.assertIsNone(data["max_cod"])
        self.assertEqual(data["reason_code"], REASON_MISSING_OR_INVALID_COD_LIMIT)

    def test_contradictory_serviceable_n_with_cod_y(self) -> None:
        for pincode in ("560023", "560999"):
            status, data = self._get(f"?pincode={pincode}&cod_amount=500")
            self.assertEqual(status, 200)
            self.assertFalse(data["serviceable"])
            self.assertFalse(data["cod_allowed"])
            self.assertIsNone(data["max_cod"])
            self.assertEqual(data["reason_code"], REASON_PINCODE_NOT_SERVICEABLE)

    def test_560014_and_all_serviceable_cod_disabled_records(self) -> None:
        disabled_serviceable = [
            "560014",
            "560047",
            "560082",
            "560059",
            "560091",
            "560108",
            "560094",
            "560084",
            "560035",
            "560102",
            "560042",
            "560012",
        ]
        for pincode in disabled_serviceable:
            status, data = self._get(f"?pincode={pincode}&cod_amount=100")
            self.assertEqual(status, 200, msg=f"Failed for {pincode}")
            self.assertTrue(data["serviceable"], msg=f"Failed for {pincode}")
            self.assertFalse(data["cod_allowed"], msg=f"Failed for {pincode}")
            self.assertIsNone(data["max_cod"], msg=f"Failed for {pincode}")
            self.assertEqual(data["reason_code"], REASON_COD_DISABLED, msg=f"Failed for {pincode}")

    def test_unknown_pincode_560034(self) -> None:
        status, data = self._get("?pincode=560034&cod_amount=1200")
        self.assertEqual(status, 200)
        self.assertIsNone(data["city"])
        self.assertFalse(data["serviceable"])
        self.assertFalse(data["cod_allowed"])
        self.assertIsNone(data["max_cod"])
        self.assertEqual(data["reason_code"], REASON_PINCODE_NOT_FOUND)

    def test_zero_amount_prepaid_and_precedence(self) -> None:
        # Serviceable pincodes return COD_NOT_APPLICABLE for 0 / 0.00
        for pincode in ("560020", "560014", "411001", "411045"):
            for zero_str in ("0", "0.00"):
                status, data = self._get(f"?pincode={pincode}&cod_amount={zero_str}")
                self.assertEqual(status, 200)
                self.assertTrue(data["serviceable"])
                self.assertFalse(data["cod_allowed"])
                self.assertIsNone(data["max_cod"])
                self.assertEqual(data["reason_code"], REASON_COD_NOT_APPLICABLE)

        # Unserviceable pincode with cod_amount=0 must still report PINCODE_NOT_SERVICEABLE
        status, data = self._get("?pincode=560023&cod_amount=0")
        self.assertEqual(status, 200)
        self.assertFalse(data["serviceable"])
        self.assertFalse(data["cod_allowed"])
        self.assertEqual(data["reason_code"], REASON_PINCODE_NOT_SERVICEABLE)

        # Unknown pincode with cod_amount=0 must still report PINCODE_NOT_FOUND
        status, data = self._get("?pincode=560034&cod_amount=0")
        self.assertEqual(status, 200)
        self.assertEqual(data["reason_code"], REASON_PINCODE_NOT_FOUND)

    def test_valid_decimal_amounts(self) -> None:
        status, data = self._get("?pincode=560020&cod_amount=1200.5")
        self.assertEqual(status, 200)
        self.assertTrue(data["cod_allowed"])
        self.assertEqual(data["cod_amount"], "1200.5")
        self.assertEqual(data["reason_code"], REASON_ELIGIBLE)

        status, data = self._get("?pincode=560020&cod_amount=1200.75")
        self.assertEqual(status, 200)
        self.assertTrue(data["cod_allowed"])
        self.assertEqual(data["cod_amount"], "1200.75")

    def test_huge_decimal_does_not_emit_non_finite_json(self) -> None:
        huge = "9" * 400 + ".1"
        response = self.client.get(f"/serviceability?pincode=560020&cod_amount={huge}")
        self.assertEqual(response.status_code, 200)
        raw_text = response.get_data(as_text=True)
        self.assertNotIn("Infinity", raw_text)
        data = response.get_json()
        self.assertEqual(data["reason_code"], REASON_COD_EXCEEDS_MAX)
        self.assertEqual(data["cod_amount"], huge)

    def test_invalid_requests_return_400(self) -> None:
        bad_queries = [
            "",  # missing both
            "?pincode=560020",  # missing cod_amount
            "?cod_amount=1200",  # missing pincode
            "?pincode=&cod_amount=1200",  # blank pincode
            "?pincode=560020&cod_amount=",  # blank cod_amount
            "?pincode=560020&pincode=560067&cod_amount=1200",  # repeated pincode
            "?pincode=560020&cod_amount=100&cod_amount=200",  # repeated cod_amount
            "?pincode=56002&cod_amount=100",  # 5 digits
            "?pincode=5600201&cod_amount=100",  # 7 digits
            "?pincode=56002a&cod_amount=100",  # non-digit
            "?pincode=%20560020&cod_amount=100",  # leading space
            "?pincode=560020%20&cod_amount=100",  # trailing space
            "?pincode=%D9%A5%D9%A6%D9%A0%D9%A0%D9%A2%D9%A0&cod_amount=100",  # non-ASCII digits
            "?pincode=560020&cod_amount=-1",  # negative
            "?pincode=560020&cod_amount=-0.01",  # negative decimal
            "?pincode=560020&cod_amount=1200.555",  # >2 decimal places
            "?pincode=560020&cod_amount=0.001",  # >2 decimal places
            "?pincode=560020&cod_amount=NaN",  # NaN
            "?pincode=560020&cod_amount=Infinity",  # Infinity
            "?pincode=560020&cod_amount=-Infinity",  # -Infinity
            "?pincode=560020&cod_amount=abc",  # non-numeric
            "?pincode=560020&cod_amount=1e3",  # scientific notation
            "?pincode=560020&cod_amount=+100",  # leading plus
            "?pincode=560020&cod_amount=%20100",  # leading space
            "?pincode=560020&cod_amount=100%20",  # trailing space
            "?pincode=560020&cod_amount=100$",  # trailing invalid char
        ]
        for query in bad_queries:
            status, data = self._get(query)
            self.assertEqual(status, 400, msg=f"Expected 400 for {query!r}")
            self.assertFalse(data["serviceable"])
            self.assertFalse(data["cod_allowed"])
            self.assertEqual(data["reason_code"], REASON_INVALID_REQUEST)

    def test_invariants_across_all_csv_records(self) -> None:
        with CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))

        all_pincodes = {row["pincode"].strip() for row in rows}
        for pincode in sorted(all_pincodes):
            matching_rows = [r for r in rows if r["pincode"].strip() == pincode]
            for amount in ("1", "5000", "10000", "25000", "50000"):
                status, data = self._get(f"?pincode={pincode}&cod_amount={amount}")
                self.assertEqual(status, 200)

                # Invariant 1: COD never approved for unserviceable pincode
                if any(r["serviceable"].strip().upper() != "Y" for r in matching_rows):
                    self.assertFalse(data["serviceable"])
                    self.assertFalse(data["cod_allowed"])

                # Invariant 2: COD never approved when explicitly disabled in any row
                if any(r["cod_allowed"].strip().upper() != "Y" for r in matching_rows):
                    self.assertFalse(data["cod_allowed"])

                # Invariant 3 & 4: Unknown/missing/conflicting limits never approve COD,
                # and COD never approved above valid max_cod
                if data["cod_allowed"]:
                    self.assertIsNotNone(data["max_cod"])
                    self.assertLessEqual(float(amount), float(data["max_cod"]))


if __name__ == "__main__":
    unittest.main()
