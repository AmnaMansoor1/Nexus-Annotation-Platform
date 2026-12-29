"""End-to-end verification suite for NEXUS Platform 2 (Public Analysis Platform).

Tests ML inference, preprocessing, language detection, bias scoring, explainability,
PDF report generation, Firebase Auth (any email domain), Firestore privacy/ownership,
guest isolation, and public shareable links — while cleaning up all test records.
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from firebase_admin import auth as admin_auth

import config
from analysis.bias_scoring import calculate_provisional_bias_score, get_dominant_bias_category
from analysis.single_analysis import run_single_article_analysis, validate_submission
from authentication.auth import login_user, logout_user, register_user
from database.firebase_config import get_firestore_client, initialize_firebase, verify_id_token
from database.firestore import (
    create_shareable_result,
    get_analysis_by_id,
    get_shared_result,
    get_user_analyses,
    get_user_profile,
    save_analysis,
)
from model.model_loader import load_nexus_model
from model.preprocessing import preprocess_urdu_text
from reports.pdf_generator import generate_analysis_pdf

URDU_SAMPLE_LONG = (
    "پاکستان کے مختلف شہروں میں آج معاشی صورتحال اور مہنگائی کے حوالے سے اہم اجلاس منعقد ہوا جس میں "
    "وفاقی وزراء، معاشی ماہرین اور کاروباری برادری کے نمائندوں نے شرکت کی۔ اجلاس کے دوران حکومتی "
    "نمائندوں نے دعویٰ کیا کہ حالیہ پالیسیوں کے نتیجے میں برآمدات میں اضافہ ہوا ہے جبکہ عوام کو "
    "ریلیف فراہم کرنے کے لیے نئے اقدامات کیے جا رہے ہیں۔ دوسری جانب اپوزیشن جماعتوں اور آزاد "
    "مبصرین نے ان اعداد و شمار کو گمراہ کن قرار دیتے ہوئے کہا کہ بجلی اور گیس کی قیمتوں میں ہوشربا "
    "اضافے نے عام شہری کی زندگی اجیرن کر دی ہے اور یہ صرف جھوٹے وعدے اور عوام دشمن پالیسیاں ہیں۔"
)

URDU_MIXED_NAMES = (
    "اسلام آباد میں BBC Urdu اور Reuters کے نمائندوں سے گفتگو کرتے ہوئے وفاقی وزیر نے بتایا کہ 2026 "
    "کے مالی سال میں IMF پروگرام کے تحت اصلاحات جاری رہیں گی۔ انہوں نے مزید کہا کہ GDP کی شرح نمو "
    "اور برآمدات کے اہداف حاصل کرنے کے لیے تمام صوبوں کے ساتھ مل کر کام کیا جا رہا ہے تاکہ معاشی "
    "استحکام پیدا ہو سکے اور روزگار کے نئے مواقع میسر آئیں۔"
)

URDU_SHORT = "یہ ایک مختصر خبر ہے جس میں الفاظ کی تعداد پچاس سے کم ہے۔"
ENGLISH_ONLY = (
    "This is a purely English news article about economic indicators, inflation trends, and "
    "policy discussions taking place in the capital city today. Government officials stated "
    "that exports have increased over the past quarter while independent analysts raised "
    "concerns about rising utility prices and household purchasing power across the country "
    "during the current fiscal year."
)


def main() -> None:
    created_uids: list[str] = []
    created_analyses: list[str] = []
    created_shares: list[str] = []

    try:
        print("=== 1. MODEL & PREPROCESSING VERIFICATION ===")
        bundle = load_nexus_model()
        assert bundle["model"].config.num_labels == 2
        assert bundle["max_length"] == 256
        print(f"Model loaded: {bundle['model_dir']} | device={bundle['device']} | max_len={bundle['max_length']}")

        ok_short, err_short, _ = validate_submission(URDU_SHORT)
        assert not ok_short
        assert err_short == "Article is too short for analysis. Please provide at least 50 words."
        print("PASS: <50 words exact rejection message verified.")

        ok_eng, err_eng, _ = validate_submission(ENGLISH_ONLY)
        assert not ok_eng
        assert err_eng == "Please submit an Urdu article for analysis."
        print("PASS: Non-Urdu rejection message verified.")

        ok_mixed, err_mixed, meta_mixed = validate_submission(URDU_MIXED_NAMES)
        assert ok_mixed, f"Mixed Urdu failed: {err_mixed} | {meta_mixed}"
        print(f"PASS: Mixed Urdu+English terms accepted (words={meta_mixed['word_count']}).")

        html_dirty = f"<p>  {URDU_SAMPLE_LONG}  </p>&nbsp;"
        cleaned = preprocess_urdu_text(html_dirty)
        assert "<p>" not in cleaned and "&nbsp;" not in cleaned
        print("PASS: HTML/whitespace normalization verified.")

        resp = run_single_article_analysis(
            article_text=URDU_SAMPLE_LONG,
            article_title="معاشی اجلاس اور مہنگائی پر بحث",
            include_explainability=True,
            model_bundle=bundle,
        )
        assert resp["ok"], f"Single article analysis failed: {resp}"
        result = resp["result"]
        prob_sum = result["neutral_probability"] + result["manipulative_probability"]
        assert abs(prob_sum - 1.0) < 1e-4, f"Prob sum mismatch: {prob_sum}"
        expected_bias = calculate_provisional_bias_score(result["manipulative_probability"])["score"]
        assert abs(result["provisional_bias_score"] - expected_bias) < 1e-4
        assert 0.0 <= result["provisional_bias_score"] <= 5.0
        cat = get_dominant_bias_category()
        assert cat["available"] is False
        print(
            f"PASS: Inference label={result['predicted_label']} "
            f"(N={result['neutral_probability']:.4f}, M={result['manipulative_probability']:.4f}, "
            f"bias_score={result['provisional_bias_score']:.2f}/5.0, "
            f"tokens={len(result.get('top_tokens', []))})"
        )

        very_long = " ".join([URDU_SAMPLE_LONG] * 6)
        long_resp = run_single_article_analysis(very_long, "طویل مضمون", include_explainability=False, model_bundle=bundle)
        assert long_resp["ok"]
        long_result = long_resp["result"]
        assert abs(long_result["neutral_probability"] + long_result["manipulative_probability"] - 1.0) < 1e-4
        print("PASS: Long >256-token article handled without overflow.")

        print("\n=== 2. PDF REPORT VERIFICATION ===")
        pdf_bytes = generate_analysis_pdf(result)
        assert pdf_bytes.startswith(b"%PDF-"), "Generated output is not a valid PDF"
        assert len(pdf_bytes) > 5000
        print(f"PASS: PDF generated ({len(pdf_bytes)} bytes, starts with %PDF-).")

        print("\n=== 3. FIREBASE AUTH & FIRESTORE INTEGRATION VERIFICATION ===")
        initialize_firebase()
        db = get_firestore_client()

        suffix = secrets.token_hex(4)
        gmail_addr = f"nexus_test_{suffix}@gmail.com"
        org_addr = f"nexus_test_{suffix}@example.org"
        pw = f"NexusTest!{suffix}"

        reg1 = register_user(
            full_name="Test Gmail User",
            email=gmail_addr,
            password=pw,
            confirm_password=pw,
            user_type="Student",
            institution="Test University",
            purpose="Automated Platform 2 verification test",
        )
        assert reg1["success"], f"Gmail registration failed: {reg1}"
        uid1 = reg1["uid"]
        created_uids.append(uid1)
        print("PASS: 1. Gmail registration succeeded.")

        reg2 = register_user(
            full_name="Test Non-Institutional User",
            email=org_addr,
            password=pw,
            confirm_password=pw,
            user_type="Researcher",
            institution="",
            purpose="Automated Platform 2 verification test",
        )
        assert reg2["success"], f"Non-institutional registration failed: {reg2}"
        uid2 = reg2["uid"]
        created_uids.append(uid2)
        print("PASS: 2. Non-institutional domain (.org) registration succeeded.")

        dup = register_user("Dup", gmail_addr, pw, pw, "Student", "", "Dup check")
        assert not dup["success"] and "already exists" in dup["error"].lower()
        print("PASS: Duplicate email rejected.")

        login_ok = login_user(gmail_addr, pw)
        assert login_ok["success"], f"Login failed: {login_ok}"
        id_token1 = login_ok["user"]["id_token"]
        decoded = verify_id_token(id_token1)
        assert decoded["uid"] == uid1
        profile1 = get_user_profile(uid1, id_token=id_token1)
        assert profile1 is not None and "password" not in profile1
        raw_user_doc = db.collection(config.COLLECTION_USERS).document(uid1).get().to_dict() or {}
        assert "password" not in raw_user_doc
        print("PASS: 3. Login + ID token verified + no plaintext password in Firestore.")

        login_bad = login_user(gmail_addr, "WrongPass!999")
        assert not login_bad["success"]
        print("PASS: 4. Invalid credentials rejected.")

        saved = save_analysis(uid1, result, id_token=id_token1)
        aid = saved["analysis_id"]
        created_analyses.append(aid)

        hist1 = get_user_analyses(uid1, id_token=id_token1)
        assert any(a["analysis_id"] == aid for a in hist1)
        fetched1 = get_analysis_by_id(aid, uid1, id_token=id_token1)
        assert fetched1 is not None and fetched1["analysis_id"] == aid
        print("PASS: 5 & 6. Saved analysis retrieved by owner account.")

        login2 = login_user(org_addr, pw)
        assert login2["success"], f"Login 2 failed: {login2}"
        id_token2 = login2["user"]["id_token"]
        hist2 = get_user_analyses(uid2, id_token=id_token2)
        assert not any(a["analysis_id"] == aid for a in hist2)
        try:
            get_analysis_by_id(aid, uid2, id_token=id_token2)
            raise AssertionError("Cross-account access should have raised PermissionError!")
        except PermissionError:
            print("PASS: 7. Other account blocked from accessing User 1's analysis.")

        guest_resp = run_single_article_analysis(URDU_SAMPLE_LONG, "Guest Article", include_explainability=False, model_bundle=bundle)
        assert guest_resp["ok"]
        guest_res = guest_resp["result"]
        try:
            get_user_analyses("", id_token=None)
            raise AssertionError("Empty UID should raise PermissionError!")
        except PermissionError:
            pass
        hist1_after = get_user_analyses(uid1, id_token=id_token1)
        assert all(a["analysis_id"] != guest_res["analysis_id"] for a in hist1_after)
        print("PASS: 8. Guest analyses excluded from registered-user history.")

        share_doc = create_shareable_result(saved, analysis_id=aid, owner_uid=uid1, id_token=id_token1)
        share_id = share_doc["share_id"]
        created_shares.append(share_id)
        public_view = get_shared_result(share_id)
        assert public_view is not None and public_view["is_active"] is True
        pub_payload = public_view["public_result"]
        for sensitive in ("email", "user_id", "uid", "password", "owner_uid"):
            assert sensitive not in pub_payload, f"Leaked key in public_result: {sensitive}"
        print("PASS: 9. Shareable result generated, fetched, and free of private user fields.")

        # Guest shareable link check (owner_uid=None)
        guest_share = create_shareable_result(guest_res, analysis_id=guest_res["analysis_id"], owner_uid=None)
        guest_sid = guest_share["share_id"]
        created_shares.append(guest_sid)
        guest_public = get_shared_result(guest_sid)
        assert guest_public is not None and guest_public["is_active"] is True
        print("PASS: 9b. Guest shareable result generated and fetched publicly.")

        logout_user()
        print("PASS: Logout helper executed cleanly.")

        root_cols = sorted(c.id for c in db.collections())
        for p1 in ("admin_config", "annotations", "annotators", "articles", "stats"):
            assert p1 in root_cols, f"Missing Platform 1 collection: {p1}"
        print(f"PASS: Platform 1 collections intact ({root_cols}).")

        print("\nALL END-TO-END VERIFICATION CHECKS PASSED.")

    finally:
        try:
            db = get_firestore_client()
            for sid in created_shares:
                db.collection(config.COLLECTION_SHARED_RESULTS).document(sid).delete()
            for aid in created_analyses:
                db.collection(config.COLLECTION_ANALYSES).document(aid).delete()
            for uid in created_uids:
                db.collection(config.COLLECTION_USERS).document(uid).delete()
                try:
                    admin_auth.delete_user(uid)
                except Exception:
                    pass
            print(f"CLEANUP COMPLETE: deleted {len(created_uids)} test users, {len(created_analyses)} test analyses, {len(created_shares)} test shares.")
        except Exception as cleanup_err:
            print(f"CLEANUP WARNING: {cleanup_err}")


if __name__ == "__main__":
    main()
