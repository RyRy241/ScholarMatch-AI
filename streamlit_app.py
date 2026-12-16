"""
ScholarMatch AI: Streamlit app.

Owner: Rafael (Team 13)

A student picks a scholarship, enters their details, and gets a preliminary
answer (Eligible / Not Eligible / Needs More Information) with a
requirement-by-requirement table, from one of:
    - Baseline: the shared rule checker (baseline/rule_checker.py)
    - GPT or Gemini, with the basic or structured prompt (llm/clients.py)

Run from the repo root:
    streamlit run app/streamlit_app.py

GPT and Gemini need API keys in a .env file (copy .env.example). Without keys,
the Baseline option still works.
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.eligibility import evaluate, has_rules_for  # noqa: E402
from app.model_adapter import ModelIntegrationUnavailable, evaluate_with_model  # noqa: E402

DATA_PATH = ROOT / "data" / "scholarships.csv"
REQUIRED_COLUMNS = {"scholarship_id", "name", "source_url", "requirements_text", "other_requirements"}

# Choices offered in the form. "" means "not provided": the checker then
# answers "Needs More Information" if a rule needs that fact.
LEVELS = ["", "HS Senior", "Freshman", "Sophomore", "Junior", "Senior",
          "Graduating Senior", "Masters", "Credential", "2nd BA", "PhD"]
ENROLLMENT = ["", "Continuing", "Entering"]
CITIZENSHIP = ["", "U.S. citizen", "Permanent resident", "AB540", "International (F-1 visa)"]
YES_NO = ["", "Yes", "No"]
STATUS_LABELS = {"yes": "Met", "no": "Not met", "unknown": "Missing information"}


def blank_as_not_provided(option):
    return option if option else "Not provided"


def load_scholarships():
    if not DATA_PATH.exists():
        st.error("Scholarship data not found. Put Ryan's `scholarships.csv` in the `data/` folder.")
        st.stop()
    try:
        table = pd.read_csv(DATA_PATH, dtype=str, keep_default_na=False)
    except Exception as exc:
        st.error(f"Could not read `data/scholarships.csv`: {exc}")
        st.stop()
    missing = REQUIRED_COLUMNS - set(table.columns)
    if missing:
        st.error("`data/scholarships.csv` is missing columns: " + ", ".join(sorted(missing)))
        st.stop()
    if table.empty:
        st.info("`data/scholarships.csv` has no scholarships yet.")
        st.stop()
    return table


def student_form():
    """Ask for the facts the scholarship rules use. Returns a profile dict
    with the same column names as data/profiles.csv."""
    st.subheader("Student information")
    st.caption("Leave anything you don't know as “Not provided”: the check will tell you if it matters.")
    left, right = st.columns(2)
    with left:
        name = st.text_input("Name (optional)")
        gpa = st.text_input("GPA", placeholder="e.g., 3.40")
        major = st.text_input("Major", placeholder="e.g., Computer Science or Physics (MS)")
        level = st.selectbox("Class level", LEVELS, format_func=blank_as_not_provided)
        enrollment = st.selectbox("Enrollment status at SF State", ENROLLMENT, format_func=blank_as_not_provided)
        units = st.text_input("Units planned next term", placeholder="e.g., 12")
    with right:
        citizenship = st.selectbox("Citizenship", CITIZENSHIP, format_func=blank_as_not_provided)
        fafsa = st.selectbox("FAFSA or CADAA filed and aid file complete?", YES_NO, format_func=blank_as_not_provided)
        need = st.selectbox("Financial need shown on the FAFSA/CADAA?", YES_NO, format_func=blank_as_not_provided)
        as_staff = st.selectbox("Associated Students staff or board member?", YES_NO, format_func=blank_as_not_provided)
        admitted = st.selectbox("Admitted to a CoSE graduate program? (graduating seniors)", YES_NO,
                                format_func=blank_as_not_provided)
        thesis = st.selectbox("Working on a thesis? (master's students)", YES_NO, format_func=blank_as_not_provided)

    return {
        "name": name.strip(),
        "gpa": gpa.strip(),
        "major": major.strip(),
        "academic_level": level,
        "enrollment_status": enrollment,
        "units": units.strip(),
        "citizenship": citizenship,
        "fafsa_complete": fafsa,
        "financial_need": need,
        "as_staff_or_board": as_staff,
        "admitted_cose_grad_program": admitted,
        "thesis_student": thesis,
    }


def problems_with(profile):
    """Catch typos in number fields before checking."""
    problems = []
    for column, label in (("gpa", "GPA"), ("units", "Units")):
        if profile[column]:
            try:
                float(profile[column])
            except ValueError:
                problems.append(f"{label} must be a number (you entered “{profile[column]}”).")
    return problems


def show_result(result, method, scholarship):
    st.subheader("Result")
    st.markdown(f"### {result.get('decision') or 'No decision returned'}")
    st.write(result.get("explanation", ""))
    st.caption(f"Method: {method}")

    rows = result.get("requirements") or []
    if rows:
        table = pd.DataFrame([{
            "Requirement": row.get("requirement", ""),
            "Student information": row.get("student_value", ""),
            "Status": STATUS_LABELS.get(str(row.get("met", "unknown")).lower(), row.get("met", "")),
            "Details": row.get("reason", ""),
        } for row in rows])
        st.dataframe(table, width="stretch", hide_index=True)
    else:
        st.info("This method did not return a requirement-by-requirement breakdown "
                "(the basic prompt returns only a decision and explanation).")

    other = result.get("soft_requirements") or scholarship.get("other_requirements", "")
    if other:
        st.info("Other requirements listed for this scholarship: " + str(other))
    st.warning("This is a screening result, not an award decision. Review the official requirements "
               "and contact the scholarship office if anything is unclear.")


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
st.set_page_config(page_title="ScholarMatch AI", page_icon="🎓", layout="wide")
st.title("ScholarMatch AI")
st.caption("A preliminary scholarship eligibility screen for the CSC 659-859 class project.")
st.warning("Screening only. Confirm eligibility and deadlines on the scholarship's official page.")

scholarships = load_scholarships()
names = scholarships["name"].tolist()
chosen = st.selectbox("Choose a scholarship", names)
scholarship = scholarships.loc[scholarships["name"] == chosen].iloc[0].to_dict()

with st.expander("Scholarship requirements", expanded=False):
    st.write(scholarship.get("requirements_text") or "No official requirement text has been added.")
    if scholarship.get("source_url"):
        st.markdown(f"[Open the official scholarship page]({scholarship['source_url']})")

profile = student_form()

method = st.radio("Screening method", ["Baseline", "GPT", "Gemini"], horizontal=True)
prompt = st.radio("Prompt", ["Basic", "Structured"], horizontal=True, disabled=method == "Baseline")

if st.button("Check preliminary eligibility", type="primary"):
    problems = problems_with(profile)
    if problems:
        for problem in problems:
            st.error(problem)
        st.stop()

    if method == "Baseline":
        if not has_rules_for(scholarship["scholarship_id"]):
            st.error(f"No rules are written for {chosen} yet (baseline/rule_checker.py).")
            st.stop()
        result = evaluate(scholarship, profile)
        label = "Baseline (rule checker)"
    else:
        try:
            with st.spinner(f"Asking {method}..."):
                result = evaluate_with_model(system=method.lower(), prompt=prompt.lower(),
                                             scholarship=scholarship, profile=profile)
        except ModelIntegrationUnavailable as exc:
            st.error(str(exc))
            st.stop()
        except Exception as exc:
            st.error(f"The {method} check failed: {exc}")
            st.stop()
        label = f"{method} / {prompt} prompt ({result.get('model_version', 'model')})"

    st.session_state["last_result"] = result
    st.session_state["last_method"] = label
    st.session_state["last_scholarship"] = scholarship

if "last_result" in st.session_state:
    show_result(st.session_state["last_result"], st.session_state["last_method"],
                st.session_state["last_scholarship"])
