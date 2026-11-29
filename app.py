from datetime import date

import pandas as pd
import streamlit as st

from analyzer import analyze_resume
from extract import extract_text
from guard import (
    access_granted,
    check_quota,
    record_use,
    MAX_PDF_MB,
    MAX_JD_CHARS,
)

st.set_page_config(
    page_title="Resume Analyzer",
    page_icon="📄",
    layout="wide",
)

CSS = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
.block-container {padding-top: 2rem; max-width: 1200px;}
.hero p {opacity: .75; font-size: 1.05rem;}
div[data-testid="stMetric"] {
    border: 1px solid rgba(128,128,128,.25);
    border-radius: 12px;
    padding: 14px 16px;
    background: rgba(128,128,128,.06);
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

STATUS_LABEL = {
    "Matched": "✅ Matched",
    "Partial": "🟡 Partial",
    "Not found": "❌ Not found",
}


def fmt_pct(value):
    if value is None:
        return "n/a"
    return str(value) + "%"


def build_report(result, meta):
    cov = result["coverage"]
    lines = []
    lines.append("# Resume Analysis Report")
    lines.append("")
    lines.append("- Resume file: " + meta["file"])
    lines.append("- Date: " + meta["date"])
    lines.append("")
    lines.append("## Coverage")
    lines.append("")
    lines.append("- Overall: " + fmt_pct(cov["overall"]))
    lines.append("- Must-have: " + fmt_pct(cov["must_have"]))
    lines.append("- Nice-to-have: " + fmt_pct(cov["nice_to_have"]))
    lines.append("")
    lines.append("## Executive summary")
    lines.append("")
    lines.append(result["summary"])
    lines.append("")
    lines.append("## Requirement matrix")
    lines.append("")
    lines.append("| Requirement | Category | Priority | Status | Evidence |")
    lines.append("|---|---|---|---|---|")
    for r in result["requirements"]:
        evidence = r["evidence"].replace("|", "/")
        row = [r["skill"], r["category"], r["priority"], r["status"], evidence]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("## ATS and format audit")
    lines.append("")
    for c in result["ats_checks"]:
        text = "- " + c["check"] + ": " + c["result"]
        lines.append(text + " (" + c["detail"] + ")")
    lines.append("")
    lines.append("## Recommendations")
    lines.append("")
    for i, rec in enumerate(result["recommendations"], 1):
        lines.append(str(i) + ". **" + rec["gap"] + "**: " + rec["action"])
        if rec["example_bullet"]:
            lines.append("   - Example (use only if true): " + rec["example_bullet"])
    return "\n".join(lines)


# ---------- sidebar ----------
with st.sidebar:
    st.header("About this tool")
    st.write(
        "A four-stage pipeline reviews a resume against a job description:\n\n"
        "1. **Requirement extractor** (LLM)\n"
        "2. **Evidence matcher** (LLM + Python verification)\n"
        "3. **ATS format auditor** (rules only)\n"
        "4. **Career advisor** (LLM)"
    )
    st.divider()
    st.subheader("How coverage is calculated")
    st.caption(
        "Each requirement is Matched (1 point), Partial (0.5) or Not found (0). "
        "Must-have requirements count double. "
        "Coverage = points earned / points possible. "
        "A match needs a quote that Python confirms exists in the resume."
    )
    st.subheader("Privacy")
    st.caption(
        "Emails, phone numbers and profile links are removed before the "
        "text is sent to an external LLM API (Groq). Your name, education "
        "and project details are still sent. Nothing is saved by this app. "
        "For the safest demo, use a dummy resume."
    )
    st.subheader("Limitations")
    st.caption(
        "Results are decision support, not a hiring verdict. "
        "The LLM can misjudge context, scanned PDFs cannot be read, and "
        "requirement lists can vary slightly between job descriptions."
    )

# ---------- header ----------
HERO = (
    '<div class="hero"><h1>📄 Resume Analyzer</h1>'
    "<p>Evidence-based resume review against a job description, "
    "with ATS format checks and targeted recommendations.</p></div>"
)
st.markdown(HERO, unsafe_allow_html=True)

# ---------- access gate (active only if APP_ACCESS_CODE is set in Secrets) ----------
if not access_granted():
    st.stop()

# ---------- inputs ----------
left, right = st.columns(2)
with left:
    uploaded_file = st.file_uploader("Resume (PDF)", type="pdf")
with right:
    job_description = st.text_area(
        "Job description",
        height=180,
        placeholder="Paste the full job description here...",
    )

run = st.button("Analyze resume", type="primary")

if run:
    max_bytes = MAX_PDF_MB * 1024 * 1024
    if uploaded_file is None or not job_description.strip():
        st.warning("Please upload a resume and paste a job description.")
    elif uploaded_file.size > max_bytes:
        st.error("Please upload a smaller PDF.")
    elif len(job_description) > MAX_JD_CHARS:
        st.error("Please shorten the job description.")
    else:
        allowed, message = check_quota()
        if not allowed:
            st.warning(message)
        else:
            resume_text = extract_text(uploaded_file)
            word_count = len(resume_text.split())
            if word_count < 50:
                st.error("Could not read enough text from this PDF.")
            elif word_count > 3000:
                st.error("This resume is too long to analyze.")
            else:
                try:
                    with st.status("Running analysis...", expanded=True) as status:
                        result = analyze_resume(
                            resume_text, job_description, on_step=st.write
                        )
                        status.update(label="Analysis complete", state="complete")
                    record_use()
                    st.session_state["result"] = result
                    st.session_state["meta"] = {
                        "file": uploaded_file.name,
                        "date": date.today().isoformat(),
                    }
                except Exception as e:
                    st.error("Something went wrong: " + str(e))

# ---------- results ----------
result = st.session_state.get("result")
meta = st.session_state.get("meta")

if result:
    cov = result["coverage"]
    counts = result["counts"]

    tab_overview, tab_matrix, tab_ats, tab_recs, tab_export = st.tabs(
        [
            "Overview",
            "Requirement matrix",
            "ATS and format audit",
            "Recommendations",
            "Export",
        ]
    )

    with tab_overview:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Overall coverage", fmt_pct(cov["overall"]))
        c2.metric("Must-have coverage", fmt_pct(cov["must_have"]))
        matched_text = str(counts["matched"]) + " / " + str(counts["total"])
        c3.metric("Requirements matched", matched_text)
        other_text = str(counts["partial"]) + " / " + str(counts["missing"])
        c4.metric("Partial / Not found", other_text)

        st.subheader("Executive summary")
        st.write(result["summary"])

        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Strengths")
            for s in result["strengths"]:
                st.write("- " + s)
        with col_b:
            st.subheader("Coverage by category")
            values = [v if v is not None else 0 for v in cov["by_category"].values()]
            chart_df = pd.DataFrame(
                {"Coverage %": values},
                index=list(cov["by_category"].keys()),
            )
            st.bar_chart(chart_df)

    with tab_matrix:
        st.caption(
            "Each status is backed by a quote from the resume that was "
            "verified against the extracted text."
        )
        df = pd.DataFrame(result["requirements"])
        df["Status"] = df["status"].map(STATUS_LABEL)
        show = df.rename(
            columns={
                "skill": "Requirement",
                "category": "Category",
                "priority": "Priority",
                "evidence": "Evidence from resume",
            }
        )
        show = show[
            ["Requirement", "Category", "Priority", "Status", "Evidence from resume"]
        ]
        options = list(STATUS_LABEL.values())
        chosen = st.multiselect("Filter by status", options, default=options)
        st.dataframe(
            show[show["Status"].isin(chosen)],
            hide_index=True,
            column_config={
                "Evidence from resume": st.column_config.TextColumn(width="large")
            },
        )

    with tab_ats:
        checks = result["ats_checks"]
        passed = sum(1 for c in checks if c["result"] == "Pass")
        st.metric("Checks passed", str(passed) + " / " + str(len(checks)))
        ats_df = pd.DataFrame(checks)
        ats_df["result"] = ats_df["result"].map(
            {"Pass": "✅ Pass", "Review": "⚠️ Review"}
        )
        ats_df = ats_df.rename(
            columns={"check": "Check", "result": "Result", "detail": "Details"}
        )
        st.dataframe(ats_df, hide_index=True)

    with tab_recs:
        if not result["recommendations"]:
            st.success("No major gaps found for this job description.")
        for i, rec in enumerate(result["recommendations"], 1):
            title = str(i) + ". " + rec["gap"]
            with st.expander(title, expanded=(i == 1)):
                st.markdown("**What to do:** " + rec["action"])
                if rec["example_bullet"]:
                    st.markdown("**Example bullet (use only if it is true for you):**")
                    st.code(rec["example_bullet"], language=None)

    with tab_export:
        st.write("Download the full analysis for your records or report.")
        st.download_button(
            "Download report (Markdown)",
            build_report(result, meta),
            file_name="resume_analysis_report.md",
            mime="text/markdown",
        )
        csv = pd.DataFrame(result["requirements"]).to_csv(index=False)
        st.download_button(
            "Download requirement matrix (CSV)",
            csv,
            file_name="requirement_matrix.csv",
            mime="text/csv",
        )