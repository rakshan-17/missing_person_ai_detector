import yaml
import streamlit as st
from yaml import SafeLoader
import streamlit_authenticator as stauth

from pages.helper import db_queries

db_queries.create_db()

if "login_status" not in st.session_state:
    st.session_state["login_status"] = False

try:
    with open("login_config.yml") as file:
        config = yaml.load(file, Loader=SafeLoader)
except FileNotFoundError:
    st.error("Configuration file 'login_config.yml' not found")
    st.stop()

authenticator = stauth.Authenticate(
    config["credentials"],
    config["cookie"]["name"],
    config["cookie"]["key"],
    config["cookie"]["expiry_days"],
)

# ── Global neon dark theme ────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');

html, body, [data-testid="stAppViewContainer"] {
    background: #0d0d0d !important;
    color: #e0e0e0 !important;
    font-family: 'Inter', sans-serif;
}
[data-testid="stSidebar"] { background: #111111 !important; }
[data-testid="stSidebar"] * { color: #e0e0e0 !important; }
[data-testid="stHeader"] { background: transparent !important; }

/* Metric cards */
[data-testid="metric-container"] {
    background: linear-gradient(135deg, #1a1a2e, #16213e);
    border: 1px solid #00f5d4;
    border-radius: 12px;
    padding: 1rem;
}
[data-testid="stMetricLabel"] { color: #a0a0b0 !important; }
[data-testid="stMetricValue"] { color: #00f5d4 !important; font-weight: 700 !important; }

/* Buttons */
div.stButton > button {
    background: linear-gradient(90deg, #00f5d4, #a29bfe);
    color: #0d0d0d; font-weight: 700;
    border: none; border-radius: 8px;
    padding: 0.45rem 1.2rem;
}
div.stButton > button:hover { opacity: 0.85; }

/* Inputs */
div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input {
    background: #1a1a2e !important;
    border: 1.5px solid #2d2d5e !important;
    border-radius: 8px !important;
    color: #e0e0e0 !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color: #00f5d4 !important;
    box-shadow: 0 0 0 2px rgba(0,245,212,0.15) !important;
}

/* Login banner */
.login-banner h1 { color: #00f5d4 !important; }
.login-banner .tagline { color: #a0a0b0; }
.login-banner .badge {
    background: #1a1a2e; color: #a29bfe;
    border: 1px solid #a29bfe;
    border-radius: 20px; padding: 4px 14px;
    font-size: 0.78rem; font-weight: 600;
}

/* Form submit button */
div[data-testid="stForm"] button[kind="primaryFormSubmit"],
div[data-testid="stForm"] button[type="submit"] {
    background: linear-gradient(90deg, #00f5d4, #a29bfe) !important;
    color: #0d0d0d !important;
    border-radius: 8px !important; width: 100% !important;
    padding: 0.6rem !important; font-size: 1rem !important;
    font-weight: 700 !important; border: none !important;
}
</style>
""", unsafe_allow_html=True)

# ── Login page ────────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.markdown("""
    <div class="login-banner" style="text-align:center; padding: 2.5rem 0 1.5rem 0">
        <h1 style="font-size:2rem; font-weight:800; margin-bottom:0.3rem">
            🔍 Missing Person ID System
        </h1>
        <p class="tagline" style="font-size:0.97rem; margin-top:0">
            Officer &amp; Admin Portal — Secure Login
        </p>
        <span class="badge">AI-Powered Facial Recognition</span>
    </div>
    """, unsafe_allow_html=True)

authenticator.login(location="main")

# ── Dashboard ─────────────────────────────────────────────────────────────────
if st.session_state.get("authentication_status"):
    authenticator.logout("Logout", "sidebar")

    st.session_state["login_status"] = True
    user_info = config["credentials"]["usernames"][st.session_state["username"]]
    st.session_state["user"] = st.session_state["username"]

    role = user_info.get("role", "Officer")
    st.session_state["role"] = role

    role_colour = "#e74c3c" if role.lower() == "admin" else "#00b894"
    role_badge = (
        f'<span style="background:{role_colour}; color:white; padding:3px 12px; '
        f'border-radius:12px; font-size:13px; font-weight:600">{role}</span>'
    )

    st.markdown(
        f'<p style="font-size:2.2rem; font-weight:700; color:#00f5d4; margin-bottom:0">'
        f'Welcome, {user_info["name"]} 👋</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<p style="color:#a0a0b0; font-size:1rem">'
        f'{user_info["area"]}, {user_info["city"]}&nbsp;&nbsp;{role_badge}</p>',
        unsafe_allow_html=True,
    )
    st.write("---")

    found_cases = db_queries.get_registered_cases_count(st.session_state["user"], "F")
    non_found_cases = db_queries.get_registered_cases_count(st.session_state["user"], "NF")

    c1, c2, c3 = st.columns(3)
    c1.metric("✅ Found Cases", value=len(found_cases))
    c2.metric("❌ Not Found", value=len(non_found_cases))
    c3.metric("📋 Total Cases", value=len(found_cases) + len(non_found_cases))

    st.write("---")
    st.subheader("📍 Cases by City")

    try:
        import folium
        from streamlit_folium import st_folium

        CITY_COORDS = {
            "Delhi": (28.6139, 77.2090), "New Delhi": (28.6139, 77.2090),
            "Mumbai": (19.0760, 72.8777), "Bengaluru": (12.9716, 77.5946),
            "Bangalore": (12.9716, 77.5946), "Hyderabad": (17.3850, 78.4867),
            "Chennai": (13.0827, 80.2707), "Kolkata": (22.5726, 88.3639),
            "Pune": (18.5204, 73.8567), "Ahmedabad": (23.0225, 72.5714),
            "Jaipur": (26.9124, 75.7873), "Lucknow": (26.8467, 80.9462),
            "Coimbatore": (11.0168, 76.9558), "Kochi": (9.9312, 76.2673),
            "Noida": (28.5355, 77.3910), "Gurgaon": (28.4595, 77.0266),
            "Chandigarh": (30.7333, 76.7794), "Surat": (21.1702, 72.8311),
            "Indore": (22.7196, 75.8577), "Bhopal": (23.2599, 77.4126),
            "Unknown": (20.5937, 78.9629),
        }

        counts = db_queries.get_case_counts_by_city()

        if not counts:
            st.info("No cases with city data yet.")
        else:
            m = folium.Map(location=[20.5937, 78.9629], zoom_start=5, tiles="CartoDB dark_matter")

            for city, data in counts.items():
                total = data["found"] + data["not_found"]
                coords = CITY_COORDS.get(city)
                if coords is None:
                    for key, val in CITY_COORDS.items():
                        if key.lower() == city.lower():
                            coords = val
                            break
                if coords is None:
                    continue

                color = "#e74c3c" if data["not_found"] > 0 else "#00b894"
                tooltip = (
                    f"<b>{city}</b><br>"
                    f"Total: {total} | Not Found: {data['not_found']} | Found: {data['found']}"
                )
                folium.CircleMarker(
                    location=coords,
                    radius=max(8, min(40, total * 5)),
                    color=color, fill=True,
                    fill_color=color, fill_opacity=0.7,
                    tooltip=folium.Tooltip(tooltip),
                ).add_to(m)

            st_folium(m, width="100%", height=420, returned_objects=[])
            st.markdown(
                '<span style="color:#e74c3c;">●</span> Has unresolved cases &nbsp;&nbsp;'
                '<span style="color:#00b894;">●</span> All resolved &nbsp;&nbsp;'
                "Circle size = number of cases",
                unsafe_allow_html=True,
            )

    except ImportError:
        st.info("Install `folium` and `streamlit-folium` to enable the map.")

elif st.session_state.get("authentication_status") == False:
    st.error("❌ Username or password is incorrect.")
elif st.session_state.get("authentication_status") is None:
    st.session_state["login_status"] = False
