# Business Assumptions & Policy Decisions

This document declares all business, data-interpretation, and API contract decisions for the **Shadowfax P4 Pincode Serviceability API** prior to implementation. All line numbers below refer to `p4_pincodes.csv` (1-indexed, where line 1 is the header `pincode,city,serviceable,cod_allowed,max_cod` and lines 2–30 are data rows).

---

## 1. Conflicting Duplicate Records (`411001`)
* **Observation:** Pincode `411001` (Pune) appears twice with conflicting COD policies:
  * **Line 27:** `411001,Pune,Y,Y,10000` (`serviceable=Y`, `cod_allowed=Y`, `max_cod=10000`)
  * **Line 28:** `411001,Pune,Y,N,0` (`serviceable=Y`, `cod_allowed=N`, `max_cod=0`)
* **Decision:** Apply the **most restrictive** eligibility rules across duplicate records, independent of CSV row order:
  * Delivery remains `serviceable: true` because both records permit delivery (`Y`).
  * COD is denied (`cod_allowed: false`) because one record explicitly disables COD (`N`).
  * Do not use arbitrary first-row or last-row precedence; results must remain identical if CSV rows are reordered.
  * Reason code when COD is requested: `CONFLICTING_COD_RECORDS` (or `COD_DISABLED` if another non-conflicting rule already disables it, following the precedence below).

## 2. Missing `max_cod` Value (`411045`)
* **Observation:** **Line 29** (`411045,Pune,Y,Y,`) has `serviceable=Y` and `cod_allowed=Y`, but `max_cod` is blank.
* **Decision:** Allow delivery (`serviceable: true`), but **deny COD** (`cod_allowed: false`) with reason code `MISSING_OR_INVALID_COD_LIMIT` because the financial limit is unknown. Do not invent a default limit or assume unlimited COD.

## 3. Contradictory Serviceability and COD Flags (`560023`, `560999`)
* **Observation:**
  * **Line 10:** `560023,Bengaluru,N,Y,25000` (`serviceable=N`, `cod_allowed=Y`, `max_cod=25000`)
  * **Line 30:** `560999,Bengaluru,N,Y,5000` (`serviceable=N`, `cod_allowed=Y`, `max_cod=5000`)
* **Decision:** `serviceable=N` takes precedence over `cod_allowed=Y`. Both `serviceable` and `cod_allowed` must return `false`, with reason code `PINCODE_NOT_SERVICEABLE`.

## 4. `cod_allowed=N` Overrides Positive `max_cod`
* **Observation:**
  * Twelve serviceable rows have `serviceable=Y, cod_allowed=N` alongside a positive `max_cod`:
    * `560014` (line 2, `25000`), `560047` (line 4, `10000`), `560082` (line 5, `5000`), `560059` (line 6, `10000`), `560091` (line 7, `25000`), `560108` (line 9, `10000`), `560094` (line 11, `10000`), `560084` (line 13, `25000`), `560035` (line 14, `25000`), `560102` (line 19, `5000`), `560042` (line 22, `10000`), and `560012` (line 24, `5000`).
  * Six non-serviceable rows also have `serviceable=N, cod_allowed=N` with a positive `max_cod`: `560056` (line 3, `10000`), `560079` (line 15, `10000`), `560069` (line 16, `10000`), `560062` (line 17, `10000`), `560060` (line 18, `10000`), and `560032` (line 23, `5000`).
* **Decision:** `cod_allowed=N` overrides any positive `max_cod` value. A positive `max_cod` does not independently enable COD.

## 5. Inclusive `max_cod` Boundary (`560020`, `560067`)
* **Observation:** Valid COD-enabled rows such as `560020` (line 8, `max_cod=5000`) and `560067` (line 12, `max_cod=10000`) define upper limits. (Also applies to `560076` line 20, `560097` line 21, `560036` line 25, `560058` line 26.)
* **Decision:** Maximum COD limits are **inclusive**. COD is allowed when a valid positive `cod_amount` satisfies `cod_amount <= max_cod`, provided all other eligibility rules are satisfied. Amounts strictly greater than `max_cod` are denied with `COD_EXCEEDS_MAX`.

## 6. Zero COD Amount (`cod_amount=0`)
* **Decision:** A `cod_amount` of `0` represents a **prepaid shipment**. Delivery serviceability (`serviceable`) is evaluated normally, and `cod_allowed` returns `false`. When the pincode is serviceable, the reason code is `COD_NOT_APPLICABLE`.

## 7. Required Query Parameters
* **Decision:** Both `pincode` and `cod_amount` are required query parameters on `GET /serviceability`. Missing, blank/whitespace-only, or repeated query parameters return **HTTP 400** (`INVALID_REQUEST`).

## 8. Monetary Amount Validation & Precision
* **Decision:** Negative, non-numeric, `NaN`, `Infinity`/`-Infinity`, or malformed `cod_amount` values (including leading/trailing invalid characters) return **HTTP 400** (`INVALID_REQUEST`). Accept non-negative decimal amounts with **at most two fractional digits**. Use Python `decimal.Decimal` for all monetary parsing and comparisons.

## 9. Unknown Syntactically Valid Pincodes (`560034`)
* **Observation:** The prompt example `GET /serviceability?pincode=560034&cod_amount=1200` references `560034`, which is absent from `p4_pincodes.csv`.
* **Decision:** For unknown but syntactically valid 6-digit pincodes (such as `560034`), return **HTTP 200** with `serviceable: false`, `cod_allowed: false`, and reason code `PINCODE_NOT_FOUND`.

## 10. Pincode Format Validation
* **Decision:** Validate `pincode` as **exactly six ASCII digits** (`^[0-9]{6}$`). Missing, blank, or malformed pincodes return **HTTP 400** (`INVALID_REQUEST`). Treat pincodes as strings rather than integers so leading zeros and exact length are preserved.

## 11. HTTP Status Code Policy
* **Decision:** Valid requests with negative business outcomes (unserviceable pincode, unknown pincode, COD disabled, COD limit exceeded, prepaid shipment) return **HTTP 200**. Reserve **HTTP 400** strictly for invalid request parameters.

## 12. Deterministic Reason Precedence
Rules are evaluated in the following strict order:
1. **Invalid request** (`INVALID_REQUEST`, HTTP 400)
2. **Pincode not found** (`PINCODE_NOT_FOUND`, HTTP 200)
3. **Pincode not serviceable** (`PINCODE_NOT_SERVICEABLE`, HTTP 200)
4. **COD not applicable for prepaid shipment** (`COD_NOT_APPLICABLE`, HTTP 200)
5. **Conflicting duplicate COD records** (`CONFLICTING_COD_RECORDS`, HTTP 200)
6. **COD disabled** (`COD_DISABLED`, HTTP 200)
7. **Missing or invalid COD limit** (`MISSING_OR_INVALID_COD_LIMIT`, HTTP 200)
8. **COD amount exceeds maximum** (`COD_EXCEEDS_MAX`, HTTP 200)
9. **Eligible** (`ELIGIBLE`, HTTP 200)

## 13. Consistent JSON Response Schema
* **Decision:** Return a consistent JSON object for all valid requests containing:
  * `pincode` (string)
  * `city` (string or `null` when unknown/conflicting)
  * `serviceable` (JSON boolean)
  * `cod_allowed` (JSON boolean)
  * `cod_amount` (string or number formatted consistently; e.g., numeric/decimal representation)
  * `max_cod` (`null` when COD is rejected, unavailable, conflicting, or unknown; numeric value only when a valid effective limit applies)
  * `reason_code` (stable uppercase string)
  * `reason` (concise human-readable string; `null` or `"Eligible for delivery and COD"` — let's ensure `reason` is always a clear string or `null` when eligible, or consistent across responses)
* Use actual JSON booleans (`true`/`false`), never `"Y"` or `"N"`. Do not expose misleading effective `max_cod` limits for rejected COD records (`max_cod: null` whenever COD is not permitted/effective).
