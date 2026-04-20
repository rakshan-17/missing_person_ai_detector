import streamlit as st

from pages.helper import db_queries, match_algo, train_model
from pages.helper import emailer

st.set_page_config(page_title="Match Cases", page_icon="🔍")

# ── Neon dark theme ───────────────────────────────────────────────────────────
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {
    background: #0d0d0d;
    color: #e0e0e0;
}
[data-testid="stSidebar"] { background: #111111; }
.match-card {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
    border: 1px solid #00f5d4;
    border-radius: 12px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 1rem;
}
.match-header {
    font-size: 1.1rem;
    font-weight: 700;
    color: #00f5d4;
    margin-bottom: 0.4rem;
}
.badge-found {
    background: #00b894; color: white;
    border-radius: 20px; padding: 3px 12px;
    font-size: 0.78rem; font-weight: 600;
}
.badge-nf {
    background: #e17055; color: white;
    border-radius: 20px; padding: 3px 12px;
    font-size: 0.78rem; font-weight: 600;
}
.method-pill {
    background: #2d2d5e; color: #a29bfe;
    border-radius: 20px; padding: 4px 14px;
    font-size: 0.78rem; font-weight: 600;
    display: inline-block; margin-bottom: 0.8rem;
}
div.stButton > button {
    background: linear-gradient(90deg, #00f5d4, #a29bfe);
    color: #0d0d0d; font-weight: 700;
    border: none; border-radius: 8px;
    padding: 0.5rem 1.5rem;
}
div.stButton > button:hover { opacity: 0.85; }
</style>
""", unsafe_allow_html=True)


def case_viewer(registered_case_id: str, public_case_id: str, confidence: float = None):
    try:
        case_details = db_queries.get_registered_case_detail(registered_case_id)[0]
        # (name, complainant_mobile, complainant_email, age, last_seen, birth_marks)

        st.markdown('<div class="match-card">', unsafe_allow_html=True)
        data_col, image_col = st.columns([3, 1])

        labels = ["Name", "Mobile", "Age", "Last Seen", "Birth Marks"]
        display_values = [
            case_details[0], case_details[1], case_details[3],
            case_details[4], case_details[5],
        ]
        for text, value in zip(labels, display_values):
            data_col.write(f"**{text}:** {value}")

        if confidence is not None:
            data_col.write("")
            conf_int = int(confidence)
            color = "#00b894" if conf_int >= 70 else "#fdcb6e" if conf_int >= 40 else "#e17055"
            data_col.markdown(
                f"**Match Confidence:** "
                f'<span style="color:{color}; font-size:1.1rem; font-weight:700">{conf_int}%</span>',
                unsafe_allow_html=True,
            )
            data_col.progress(confidence / 100)

        try:
            image_col.image(
                "./resources/" + registered_case_id + ".jpg",
                width=90, use_container_width=False,
            )
        except Exception:
            image_col.caption("No image")

        db_queries.update_found_status(registered_case_id, public_case_id)
        st.success("✅ Status updated — case is now marked as **Found**.")

        sent = emailer.send_match_notification(registered_case_id, case_details)
        if sent:
            st.info(f"📧 Email notification sent to {case_details[2]}")

        st.markdown('</div>', unsafe_allow_html=True)

    except Exception as e:
        import traceback
        traceback.print_exc()
        st.error(f"❌ Something went wrong: {str(e)}")


# ── Auth guard ────────────────────────────────────────────────────────────────
if "login_status" not in st.session_state:
    st.warning("🔒 Please login first.")
    st.stop()

if not st.session_state.get("login_status"):
    st.warning("🔒 You don't have access to this page.")
    st.stop()

# ── Page ──────────────────────────────────────────────────────────────────────
user = st.session_state.user
is_admin = st.session_state.get("role", "").lower() == "admin"

st.title("🔍 Match Cases")

method_label = match_algo.get_match_method()
st.markdown(f'<div class="method-pill">🧠 Engine: {method_label}</div>', unsafe_allow_html=True)

if not is_admin:
    st.info("🔒 Only **Admin** users can trigger the matching process. Contact your admin.")
    st.stop()

col1, col2 = st.columns([1, 3])
refresh_bt = col1.button("🔄 Run Matching")

st.write("---")

if refresh_bt:
    with st.spinner("Training model and scanning for matches..."):
        train_result = train_model.train(user)
        if not train_result["status"]:
            st.warning(f"⚠️ Training note: {train_result['message']}")

        matched_ids = match_algo.match()

    if not matched_ids["status"]:
        st.info(f"ℹ️ {matched_ids.get('message', 'No matches found.')}")
    elif not matched_ids.get("result"):
        st.info("No matches found between registered and public cases.")
    else:
        method_used = matched_ids.get("method", "unknown")
        st.success(f"✅ Matching complete using **{method_used}**. Results below:")
        st.write("")

        for reg_case_id, submitted_cases in matched_ids["result"].items():
            for entry in submitted_cases:
                if isinstance(entry, tuple) and len(entry) >= 3:
                    pub_id, distance, conf = entry[0], entry[1], entry[2]
                elif isinstance(entry, tuple) and len(entry) == 2:
                    pub_id, distance = entry[0], entry[1]
                    conf = match_algo.confidence_from_distance(distance, match_algo.KNN_THRESHOLD)
                else:
                    pub_id, distance, conf = entry, 0.0, None

                case_viewer(reg_case_id, pub_id, conf)
                st.write("---")
