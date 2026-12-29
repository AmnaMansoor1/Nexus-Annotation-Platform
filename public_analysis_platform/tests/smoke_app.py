"""Streamlit UI smoke test using streamlit.testing.v1.AppTest."""

from __future__ import annotations

import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
APP_PATH = str(ROOT / "app.py")


def main() -> None:
    # 1. Landing page renders cleanly with no uncaught exceptions
    at = AppTest.from_file(APP_PATH, default_timeout=90).run(timeout=90)
    assert not at.exception, f"Landing page raised exception: {at.exception}"

    # 2. Simulate Guest session via session state -> Single Article Analysis should render,
    #    while Dashboard / History / Logout must NOT appear in Guest sidebar navigation.
    at.session_state["auth_role"] = "guest"
    at.session_state["nav_page"] = "Single Article Analysis"
    at = at.run()
    assert not at.exception, f"Guest Single Article Analysis raised exception: {at.exception}"

    # Sidebar radio options check
    sidebar_radios = [r for r in at.sidebar.radio]
    assert sidebar_radios, "Expected sidebar navigation radio"
    nav_options = list(sidebar_radios[0].options)
    assert "Dashboard" not in nav_options, f"Guest should not see Dashboard: {nav_options}"
    assert "Analysis History" not in nav_options, f"Guest should not see Analysis History: {nav_options}"
    assert nav_options == ["Home", "Single Article Analysis", "About NEXUS"], f"Unexpected Guest nav: {nav_options}"
    print(f"PASS: Guest navigation verified: {nav_options}")

    # 3. Registered session navigation check (nav options include Dashboard & History)
    at.session_state["auth_role"] = "registered"
    at.session_state["user"] = {
        "uid": "smoke_uid",
        "email": "smoke@example.com",
        "full_name": "Smoke Tester",
        "user_type": "Researcher",
    }
    at.session_state["nav_page"] = "About NEXUS"
    at = at.run()
    assert not at.exception, f"About NEXUS raised exception: {at.exception}"
    reg_nav = list(at.sidebar.radio[0].options)
    assert reg_nav == ["Home", "Single Article Analysis", "Dashboard", "Analysis History", "About NEXUS"]
    print(f"PASS: Registered navigation verified: {reg_nav}")

    # 4. Login / Sign Up pages render cleanly
    at.session_state["auth_role"] = "landing"
    at.session_state["auth_view"] = "login"
    at = at.run(timeout=30)
    assert not at.exception, f"Login page raised exception: {at.exception}"

    at.session_state["auth_view"] = "signup"
    at = at.run(timeout=30)
    assert not at.exception, f"Signup page raised exception: {at.exception}"
    print("PASS: Sign Up / Login pages rendered cleanly.")

    print("ALL STREAMLIT UI SMOKE TESTS PASSED.")


if __name__ == "__main__":
    main()
