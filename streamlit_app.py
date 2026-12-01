"""Browser demo for the policy-grounding checker."""
import os

import streamlit as st

from checker import check, split_claims
from examples import CASES, POLICY
from model_backend import load_verifier

EXAMPLES = dict(CASES)
VERDICTS = {
    "SUPPORTED": ("Supported", "green"),
    "CONTRADICTED": ("Contradicted", "red"),
    "UNSUPPORTED": ("Unsupported", "orange"),
}


@st.cache_resource
def get_verifier():
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "90")
    return load_verifier("nli")


def load_example():
    chosen = st.session_state.example
    st.session_state.reference = POLICY if chosen in EXAMPLES else ""
    st.session_state.answer = EXAMPLES.get(chosen, "")
    st.session_state.results = None


st.set_page_config(page_title="Grounded Policy Checker", layout="wide")
st.title("Grounded Policy Checker")
st.caption("Check each claim in a support answer against the policy it came from.")

if "reference" not in st.session_state:
    st.session_state.example = "mixed"
    load_example()

st.radio(
    "Load an example",
    ("mixed", "supported", "unsupported", "blank"),
    horizontal=True,
    format_func=str.title,
    key="example",
    on_change=load_example,
)

with st.form("checker"):
    policy_column, answer_column = st.columns(2)
    with policy_column:
        reference = st.text_area("Reference policy", key="reference", height=200, max_chars=20_000)
    with answer_column:
        answer = st.text_area("Support answer", key="answer", height=200, max_chars=4_000)
    submitted = st.form_submit_button("Check answer", type="primary")

if submitted:
    st.session_state.results = None
    if not reference.strip() or not answer.strip():
        st.warning("Enter a reference policy and a support answer.")
    else:
        claims = split_claims(answer)
        if not claims:
            st.info("Enter an answer with at least one factual claim.")
        elif len(claims) > 32:
            st.warning("Check up to 32 claims at a time.")
        else:
            with st.spinner("Checking claims. The first check may need to load the model."):
                st.session_state.results = check(reference, answer, verifier=get_verifier())

if st.session_state.results is not None:
    st.subheader("Claim verdicts")
    for result in st.session_state.results:
        label, color = VERDICTS[result.verdict]
        with st.container(border=True):
            st.badge(label, color=color)
            st.text(result.claim)
            if result.evidence:
                st.caption("Policy evidence")
                for excerpt in result.evidence:
                    st.text(excerpt)
