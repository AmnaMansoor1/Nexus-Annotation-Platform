"""Login and Registration views backed by Firebase Authentication & Firestore."""

from __future__ import annotations

import sys
from pathlib import Path
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from authentication.auth import login_user, register_user


def render_login_page() -> None:
    """Render Firebase Authentication login form."""
    st.subheader("Sign In to NEXUS")
    st.caption("Access your private analysis dashboard, saved history, PDF downloads, and share links.")

    if st.session_state.get("signup_success_msg"):
        st.success(st.session_state.pop("signup_success_msg"))

    with st.form("nexus_login_form", clear_on_submit=False):
        email = st.text_input("Email Address", placeholder="you@example.com")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

    if submitted:
        with st.spinner("Verifying credentials..."):
            res = login_user(email=email, password=password)
        if res.get("success"):
            st.session_state["auth_view"] = None
            st.session_state["nav_page"] = "Single Article Analysis"
            st.success("Logged in successfully!")
            st.rerun()
        else:
            st.error(res.get("error", "Login failed."))

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Don't have an account? Sign Up", use_container_width=True):
            st.session_state["auth_view"] = "signup"
            st.rerun()
    with col2:
        if st.button("Continue as Guest Instead", use_container_width=True):
            st.session_state["auth_role"] = "guest"
            st.session_state["auth_view"] = None
            st.session_state["nav_page"] = "Single Article Analysis"
            st.rerun()


def render_signup_page() -> None:
    """Render user registration form + onboarding questionnaire (any valid email domain)."""
    st.subheader("Create a NEXUS Public Analysis Account")
    st.caption("Any valid email address (Gmail, Yahoo, Outlook, organizational, or academic) is accepted.")

    with st.form("nexus_signup_form", clear_on_submit=False):
        full_name = st.text_input("Full Name *", placeholder="e.g., Ayesha Khan")
        email = st.text_input("Email Address *", placeholder="name@gmail.com")
        c1, c2 = st.columns(2)
        with c1:
            password = st.text_input("Password (min 6 characters) *", type="password")
        with c2:
            confirm_password = st.text_input("Confirm Password *", type="password")

        st.markdown("**Registration Questionnaire**")
        user_type = st.selectbox("User Type *", options=config.USER_TYPES)
        institution = st.text_input("Organization or Institution (optional)", placeholder="University / Newsroom / Independent")
        purpose = st.text_area(
            "Purpose of using NEXUS *",
            placeholder="Briefly describe how you plan to use NEXUS (e.g., academic research, journalism review, media literacy).",
            height=90,
        )

        submitted = st.form_submit_button("Register Account", type="primary", use_container_width=True)

    if submitted:
        with st.spinner("Creating secure account..."):
            res = register_user(
                full_name=full_name,
                email=email,
                password=password,
                confirm_password=confirm_password,
                user_type=user_type,
                institution=institution,
                purpose=purpose,
            )
        if res.get("success"):
            st.session_state["signup_success_msg"] = res.get("message", "Account created! Please log in.")
            st.session_state["auth_view"] = "login"
            st.rerun()
        else:
            st.error(res.get("error", "Registration failed."))

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Already registered? Back to Login", use_container_width=True):
            st.session_state["auth_view"] = "login"
            st.rerun()
    with col2:
        if st.button("Continue as Guest Instead", use_container_width=True):
            st.session_state["auth_role"] = "guest"
            st.session_state["auth_view"] = None
            st.session_state["nav_page"] = "Single Article Analysis"
            st.rerun()
