#!/usr/bin/env python3
"""
Lead Cleaner, Validator & Bounce-Risk Audit Engine (Zero-dependency Python 3).

Sellable B2B/Agency Automation Asset #1:
- Deduplicates messy CSV lead lists (email, normalized phone, company+domain)
- Normalizes Vietnam (+84) & international phone numbers
- Validates email syntax, detects common domain typos (gmial.com -> gmail.com),
  flags disposable & generic role emails (info@, noreply@)
- Optional live DNS domain resolution check (--check-dns)
- Scores every lead 0-100 (Tier A / B / C / REJECT)
- Exports CRM-ready CSV, Fixable/Rejected CSV, and an Executive Audit Report (.md)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import socket
from collections import Counter
from pathlib import Path
from typing import Any

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})$")

TYPO_DOMAINS = {
    "gmial.com": "gmail.com",
    "gamil.com": "gmail.com",
    "gmal.com": "gmail.com",
    "gmail.co": "gmail.com",
    "gmail.con": "gmail.com",
    "gnail.com": "gmail.com",
    "hotmial.com": "hotmail.com",
    "outlok.com": "outlook.com",
    "yaho.com": "yahoo.com",
    "yahoo.con": "yahoo.com",
}

DISPOSABLE_DOMAINS = {
    "mailinator.com",
    "guerrillamail.com",
    "tempmail.com",
    "10minutemail.com",
    "yopmail.com",
    "trashmail.com",
    "sharklasers.com",
}

ROLE_PREFIXES = {
    "info",
    "contact",
    "support",
    "admin",
    "sales",
    "hello",
    "noreply",
    "no-reply",
    "donotreply",
    "billing",
    "hr",
}

FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "live.com",
}


def normalize_phone(raw: str, default_country: str = "VN") -> tuple[str, bool]:
    digits = re.sub(r"\D+", "", raw or "")
    if not digits:
        return "", False
    if default_country == "VN":
        if digits.startswith("0") and len(digits) == 10:
            return "+84" + digits[1:], True
        if digits.startswith("84") and len(digits) == 11:
            return "+" + digits, True
        if len(digits) == 9 and digits[0] in {"3", "5", "7", "8", "9"}:
            return "+84" + digits, True
    if 10 <= len(digits) <= 15:
        return "+" + digits, True
    return raw.strip(), False


def normalize_website(raw: str) -> str:
    url = (raw or "").strip().lower()
    if not url:
        return ""
    url = re.sub(r"^https?://", "", url)
    url = re.sub(r"^www\.", "", url)
    return url.split("/")[0].strip()


def check_domain_dns(domain: str, cache: dict[str, bool], timeout: float = 2.0) -> bool:
    if domain in cache:
        return cache[domain]
    old_timeout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    try:
        socket.getaddrinfo(domain, None)
        cache[domain] = True
    except OSError:
        cache[domain] = False
    finally:
        socket.setdefaulttimeout(old_timeout)
    return cache[domain]


def score_and_validate_row(
    row: dict[str, str],
    check_dns: bool,
    dns_cache: dict[str, bool],
    default_country: str,
) -> dict[str, Any]:
    company = (row.get("company") or row.get("Company") or "").strip()
    name = (row.get("name") or row.get("Name") or row.get("full_name") or "").strip()
    email_raw = (row.get("email") or row.get("Email") or "").strip().lower()
    phone_raw = (row.get("phone") or row.get("Phone") or "").strip()
    website_raw = (row.get("website") or row.get("Website") or "").strip()

    website_domain = normalize_website(website_raw)
    phone_norm, phone_ok = normalize_phone(phone_raw, default_country=default_country)

    issues: list[str] = []
    suggested_fix = ""
    score = 0
    email_status = "missing"
    email_domain = ""

    if email_raw:
        m = EMAIL_RE.match(email_raw)
        if not m:
            email_status = "invalid_syntax"
            issues.append("invalid_email_syntax")
        else:
            local_part, email_domain = email_raw.split("@", 1)
            if email_domain in TYPO_DOMAINS:
                email_status = "typo_domain"
                fixed_domain = TYPO_DOMAINS[email_domain]
                suggested_fix = f"{local_part}@{fixed_domain}"
                issues.append(f"domain_typo({email_domain}->{fixed_domain})")
            elif email_domain in DISPOSABLE_DOMAINS:
                email_status = "disposable"
                issues.append("disposable_email")
            else:
                dns_ok = True
                if check_dns:
                    dns_ok = check_domain_dns(email_domain, dns_cache)
                if not dns_ok:
                    email_status = "dead_domain"
                    issues.append("dns_unresolved")
                else:
                    email_status = "valid"
                    score += 45
                    if local_part in ROLE_PREFIXES:
                        issues.append("role_based_email")
                        score -= 10
                    if email_domain not in FREE_EMAIL_DOMAINS:
                        score += 15  # Corporate B2B domain bonus

    if phone_ok:
        score += 25
    elif phone_raw:
        issues.append("invalid_phone_format")

    if company:
        score += 10
    if name:
        score += 5
    if website_domain:
        score += 5
        if email_domain and email_domain not in FREE_EMAIL_DOMAINS and website_domain == email_domain:
            score += 5  # Verified email matches company website domain

    score = max(0, min(100, score))

    if email_status in {"disposable", "dead_domain", "invalid_syntax"} and not phone_ok:
        tier = "REJECT"
    elif email_status == "typo_domain":
        tier = "FIXABLE"
    elif score >= 80:
        tier = "A"
    elif score >= 55:
        tier = "B"
    elif score >= 30:
        tier = "C"
    else:
        tier = "REJECT"

    return {
        "company": company,
        "name": name,
        "email": email_raw,
        "email_status": email_status,
        "suggested_email_fix": suggested_fix,
        "phone_normalized": phone_norm,
        "phone_valid": phone_ok,
        "website_domain": website_domain,
        "score": score,
        "tier": tier,
        "issues": ";".join(issues) if issues else "none",
        "dedup_key_email": email_raw if email_status == "valid" else "",
        "dedup_key_phone": phone_norm if phone_ok else "",
        "dedup_key_company": f"{company.lower()}|{website_domain}" if company and website_domain else "",
    }


def process_leads(input_csv: Path, out_dir: Path, check_dns: bool, default_country: str, cost_per_bad_lead: float) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    dns_cache: dict[str, bool] = {}

    seen_emails: set[str] = set()
    seen_phones: set[str] = set()
    seen_companies: set[str] = set()

    clean_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []
    tier_counts: Counter[str] = Counter()
    issue_counts: Counter[str] = Counter()
    duplicate_count = 0
    total_rows = 0

    with input_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            total_rows += 1
            rec = score_and_validate_row(row, check_dns=check_dns, dns_cache=dns_cache, default_country=default_country)

            is_dup = False
            dup_reason = ""
            if rec["dedup_key_email"] and rec["dedup_key_email"] in seen_emails:
                is_dup, dup_reason = True, "duplicate_email"
            elif rec["dedup_key_phone"] and rec["dedup_key_phone"] in seen_phones:
                is_dup, dup_reason = True, "duplicate_phone"
            elif rec["dedup_key_company"] and rec["dedup_key_company"] in seen_companies:
                is_dup, dup_reason = True, "duplicate_company_domain"

            if is_dup:
                duplicate_count += 1
                rec["tier"] = "DUPLICATE"
                rec["issues"] = dup_reason if rec["issues"] == "none" else f"{rec['issues']};{dup_reason}"
                rejected_rows.append(rec)
                tier_counts["DUPLICATE"] += 1
                issue_counts[dup_reason] += 1
                continue

            if rec["dedup_key_email"]:
                seen_emails.add(rec["dedup_key_email"])
            if rec["dedup_key_phone"]:
                seen_phones.add(rec["dedup_key_phone"])
            if rec["dedup_key_company"]:
                seen_companies.add(rec["dedup_key_company"])

            tier_counts[rec["tier"]] += 1
            if rec["issues"] != "none":
                for iss in rec["issues"].split(";"):
                    issue_counts[iss] += 1

            if rec["tier"] in {"A", "B", "C"}:
                clean_rows.append(rec)
            else:
                rejected_rows.append(rec)

    clean_rows.sort(key=lambda r: r["score"], reverse=True)
    export_fields = [
        "tier",
        "score",
        "company",
        "name",
        "email",
        "email_status",
        "suggested_email_fix",
        "phone_normalized",
        "phone_valid",
        "website_domain",
        "issues",
    ]

    clean_path = out_dir / "clean_leads_crm_ready.csv"
    with clean_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=export_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(clean_rows)

    rejected_path = out_dir / "rejected_or_fixable_leads.csv"
    with rejected_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=export_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rejected_rows)

    bad_count = len(rejected_rows)
    waste_pct = round((bad_count / total_rows) * 100, 1) if total_rows else 0.0
    est_savings = round(bad_count * cost_per_bad_lead, 2)
    now_str = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    report_lines = [
        "# Lead Data Quality & Bounce-Risk Audit Report",
        "",
        f"- **Generated**: {now_str}",
        f"- **Source file**: `{input_csv.name}`",
        f"- **DNS verification**: `{'enabled' if check_dns else 'offline_syntax_mode'}`",
        "",
        "## Executive Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Total Raw Leads | **{total_rows}** |",
        f"| CRM-Ready Clean Leads (Tier A/B/C) | **{len(clean_rows)}** ({round(100 - waste_pct, 1)}%) |",
        f"| Removed / Fixable / Duplicate Leads | **{bad_count}** ({waste_pct}%) |",
        f"| Tier A (High-Value B2B Ready) | **{tier_counts['A']}** |",
        f"| Tier B (Good Outreach Ready) | **{tier_counts['B']}** |",
        f"| Fixable Typos Recovered | **{tier_counts['FIXABLE']}** |",
        f"| Duplicates Eliminated | **{duplicate_count}** |",
        f"| Estimated Wasted Outreach / Bounce Cost Avoided | **${est_savings:,.2f}** (at ${cost_per_bad_lead:.2f}/bad lead) |",
        "",
        "## Top Data Issues Detected",
        "",
    ]
    if issue_counts:
        for iss, cnt in issue_counts.most_common(10):
            report_lines.append(f"- `{iss}`: **{cnt}** leads")
    else:
        report_lines.append("- No issues detected.")

    report_lines += [
        "",
        "## Deliverable Files Ready for Client",
        f"- Clean CRM CSV: `{clean_path}`",
        f"- Fixable & Rejected Audit CSV: `{rejected_path}`",
    ]

    report_path = out_dir / "client_audit_report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return {
        "total_rows": total_rows,
        "clean_count": len(clean_rows),
        "rejected_or_fixable_count": bad_count,
        "waste_pct": waste_pct,
        "tier_counts": dict(tier_counts),
        "estimated_savings_usd": est_savings,
        "outputs": {
            "clean_csv": str(clean_path),
            "rejected_csv": str(rejected_path),
            "audit_report": str(report_path),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Lead Cleaner, Validator & Bounce-Risk Audit Engine")
    parser.add_argument("input_csv", type=Path, help="Path to raw messy leads CSV")
    parser.add_argument("--out-dir", type=Path, default=Path("/home/antigravity/ai-knowledge-hub/survival/demo_output"))
    parser.add_argument("--check-dns", action="store_true", help="Enable live DNS resolution check on email domains")
    parser.add_argument("--country", default="VN", help="Default country code for phone normalization (default: VN)")
    parser.add_argument("--cost-per-bad-lead", type=float, default=1.50, help="Estimated outreach/bounce cost per bad lead in USD")
    args = parser.parse_args()

    result = process_leads(args.input_csv, args.out_dir, args.check_dns, args.country, args.cost_per_bad_lead)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
