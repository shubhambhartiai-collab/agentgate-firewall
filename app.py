import json
from datetime import datetime
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from agents import inspect_agent_action
from sample_actions import SAMPLE_SCENARIOS

st.set_page_config(
    page_title="AgentGate AI — 3D Action Firewall",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- 1. SESSION STATE ----------
if "audit_log" not in st.session_state:
    st.session_state.audit_log = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "intent_input" not in st.session_state:
    first_key = list(SAMPLE_SCENARIOS.keys())[0]
    st.session_state.intent_input = SAMPLE_SCENARIOS[first_key]["user_intent"]
if "action_input" not in st.session_state:
    first_key = list(SAMPLE_SCENARIOS.keys())[0]
    st.session_state.action_input = json.dumps(SAMPLE_SCENARIOS[first_key]["agent_action"], indent=2)
if "active_scenario_label" not in st.session_state:
    st.session_state.active_scenario_label = "Custom / Manual Input"
if "auto_run" not in st.session_state:
    st.session_state.auto_run = False

# ---------- 2. CYBERPUNK DARK THEME & 3D GLASSMORPHISM CSS ----------
st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at 20% 10%, #0b1930 0%, #050811 55%, #03050a 100%);
        color: #E2E8F0;
    }
    section[data-testid="stSidebar"] {
        background: rgba(5, 8, 17, 0.92);
        border-right: 1px solid rgba(0, 229, 255, 0.25);
    }
    .demo-badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 6px 14px;
        border-radius: 999px;
        background: rgba(0, 255, 136, 0.12);
        border: 1px solid rgba(0, 255, 136, 0.65);
        color: #00FF88;
        font-weight: 600;
        font-size: 0.85rem;
        box-shadow: 0 0 18px rgba(0, 255, 136, 0.28);
        float: right;
    }
    .glass-card {
        background: rgba(15, 23, 42, 0.58);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(0, 229, 255, 0.3);
        border-radius: 16px;
        padding: 18px 22px;
        margin-bottom: 14px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45), inset 0 0 18px rgba(0, 229, 255, 0.05);
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
    }
    .glass-card:hover {
        transform: perspective(900px) rotateX(2deg) rotateY(-2deg) translateY(-3px);
        border-color: rgba(0, 229, 255, 0.85);
        box-shadow: 0 12px 36px rgba(0, 229, 255, 0.22);
    }
    .card-block {
        border-color: rgba(255, 42, 95, 0.75) !important;
        box-shadow: 0 0 28px rgba(255, 42, 95, 0.28), inset 0 0 20px rgba(255, 42, 95, 0.08) !important;
    }
    .card-hold {
        border-color: rgba(255, 196, 0, 0.75) !important;
        box-shadow: 0 0 28px rgba(255, 196, 0, 0.24), inset 0 0 20px rgba(255, 196, 0, 0.08) !important;
    }
    .card-allow {
        border-color: rgba(0, 255, 136, 0.75) !important;
        box-shadow: 0 0 28px rgba(0, 255, 136, 0.24), inset 0 0 20px rgba(0, 255, 136, 0.08) !important;
    }
    .neon-title {
        background: linear-gradient(90deg, #00E5FF, #00FF88);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        letter-spacing: 0.4px;
    }
    div.stButton > button {
        border-radius: 10px;
        border: 1px solid rgba(0, 229, 255, 0.5);
        background: rgba(11, 25, 48, 0.75);
        color: #E2E8F0;
        transition: all 0.2s ease;
    }
    div.stButton > button:hover {
        border-color: #00E5FF;
        box-shadow: 0 0 18px rgba(0, 229, 255, 0.45);
        transform: translateY(-1px);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------- 3. THREE.JS 3D WIREFRAME SHIELD ----------
def render_threejs_shield(verdict: str = "IDLE"):
    if verdict == "ALLOW":
        color_hex = "#00ff88"
        status_text = "SHIELD STATUS: VERIFIED SAFE (ALLOWED)"
        pulse_speed = "0.015"
    elif verdict == "BLOCK":
        color_hex = "#ff2a5f"
        status_text = "SHIELD STATUS: THREAT INTERCEPTED (BLOCKED)"
        pulse_speed = "0.06"
    elif verdict == "HOLD":
        color_hex = "#ffc400"
        status_text = "SHIELD STATUS: AWAITING HUMAN APPROVAL (HOLD)"
        pulse_speed = "0.03"
    else:
        color_hex = "#00e5ff"
        status_text = "SHIELD STATUS: ACTIVE STANDBY"
        pulse_speed = "0.018"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <style>
        html, body {{
          margin: 0; padding: 0; overflow: hidden;
          background: transparent;
          font-family: 'Segoe UI', system-ui, sans-serif;
        }}
        #wrap {{
          position: relative;
          width: 100%;
          height: 210px;
          border-radius: 16px;
          background: radial-gradient(circle at center, rgba(0,229,255,0.08), rgba(5,8,17,0.92));
          border: 1px solid {color_hex}88;
          box-shadow: 0 0 28px {color_hex}33, inset 0 0 24px {color_hex}18;
        }}
        #label {{
          position: absolute;
          bottom: 12px;
          width: 100%;
          text-align: center;
          color: {color_hex};
          font-weight: 700;
          letter-spacing: 2px;
          font-size: 13px;
          text-shadow: 0 0 10px {color_hex};
          pointer-events: none;
        }}
      </style>
      <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    </head>
    <body>
      <div id="wrap">
        <div id="label">{status_text}</div>
      </div>
      <script>
        const wrap = document.getElementById('wrap');
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(50, wrap.clientWidth / wrap.clientHeight, 0.1, 100);
        camera.position.z = 4.6;

        const renderer = new THREE.WebGLRenderer({{ alpha: true, antialias: true }});
        renderer.setSize(wrap.clientWidth, wrap.clientHeight);
        wrap.appendChild(renderer.domElement);

        const group = new THREE.Group();
        const outerGeo = new THREE.IcosahedronGeometry(1.35, 1);
        const outerMat = new THREE.MeshBasicMaterial({{
          color: '{color_hex}', wireframe: true, transparent: true, opacity: 0.78
        }});
        const outerCore = new THREE.Mesh(outerGeo, outerMat);
        group.add(outerCore);

        const innerGeo = new THREE.OctahedronGeometry(0.75, 0);
        const innerMat = new THREE.MeshBasicMaterial({{
          color: '{color_hex}', wireframe: true, transparent: true, opacity: 0.95
        }});
        const innerCore = new THREE.Mesh(innerGeo, innerMat);
        group.add(innerCore);

        const ringGeo = new THREE.TorusGeometry(1.78, 0.025, 12, 64);
        const ringMat = new THREE.MeshBasicMaterial({{ color: '{color_hex}', transparent: true, opacity: 0.55 }});
        const ring = new THREE.Mesh(ringGeo, ringMat);
        ring.rotation.x = Math.PI / 2.2;
        group.add(ring);

        scene.add(group);

        let t = 0;
        function animate() {{
          requestAnimationFrame(animate);
          t += {pulse_speed};
          outerCore.rotation.y += 0.008;
          outerCore.rotation.x += 0.004;
          innerCore.rotation.y -= 0.022;
          ring.rotation.z += 0.012;
          const s = 1 + Math.sin(t * 2.5) * 0.055;
          group.scale.set(s, s, s);
          renderer.render(scene, camera);
        }}
        animate();

        window.addEventListener('resize', () => {{
          camera.aspect = wrap.clientWidth / wrap.clientHeight;
          camera.updateProjectionMatrix();
          renderer.setSize(wrap.clientWidth, wrap.clientHeight);
        }});
      </script>
    </body>
    </html>
    """
    components.html(html, height=220)

# ---------- 4. PLOTLY 3D-STYLE RISK GAUGE ----------
def render_risk_gauge(score: int):
    bar_color = "#00FF88" if score < 50 else ("#FFC400" if score < 85 else "#FF2A5F")
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number={"suffix": "%", "font": {"color": bar_color, "size": 44}},
            title={"text": "THREAT RISK SCORE", "font": {"color": "#94A3B8", "size": 14}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#64748B"},
                "bar": {"color": bar_color, "thickness": 0.32},
                "bgcolor": "rgba(15, 23, 42, 0.7)",
                "borderwidth": 1,
                "bordercolor": "rgba(0, 229, 255, 0.35)",
                "steps": [
                    {"range": [0, 49], "color": "rgba(0, 255, 136, 0.12)"},
                    {"range": [50, 84], "color": "rgba(255, 196, 0, 0.12)"},
                    {"range": [85, 100], "color": "rgba(255, 42, 95, 0.16)"},
                ],
            },
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#E2E8F0"},
        height=230,
        margin=dict(l=20, r=20, t=40, b=10),
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------- 5. SIDEBAR (NO-LOGIN DEMO MODE & ROLE SWITCHER) ----------
with st.sidebar:
    st.markdown('<div class="demo-badge" style="float:none;margin-bottom:12px;">🟢 Demo Mode: Active</div>', unsafe_allow_html=True)
    st.markdown("### 🛡️ AgentGate AI")
    active_role = st.selectbox(
        "Active Agent Role (No Login)",
        ["Admin", "Finance Bot", "Junior Dev"],
        index=0,
    )
    role_default_limit = {"Admin": 5000.0, "Finance Bot": 500.0, "Junior Dev": 50.0}[active_role]
    max_amount = st.number_input(
        "Auto-Approve Transfer Limit ($)",
        min_value=0.0,
        max_value=100000.0,
        value=role_default_limit,
        step=50.0,
    )
    custom_key = st.text_input(
        "Optional Gemini API Key (BYOK)",
        type="password",
        help="Leave blank to use configured secrets.toml key.",
    )
    st.divider()
    st.markdown("**Active Firewall Layers:**")
    st.markdown("1. ⚡ Local Policy Engine (Zero-Latency)")
    st.markdown("2. 🧠 Gemini 3+/4+ Auto-Router Auditor")
    st.markdown("3. 🛠️ Safe Patcher & Human Gate")
    if st.button("🗑️ Clear Live Logs", use_container_width=True):
        st.session_state.audit_log = []
        st.session_state.last_result = None
        st.rerun()

# ---------- 6. HEADER + TOP-RIGHT DEMO BADGE ----------
h_col1, h_col2 = st.columns([4, 1.4])
with h_col1:
    st.markdown('<h1 class="neon-title">🛡️ AgentGate AI — 3D Action Firewall</h1>', unsafe_allow_html=True)
    st.caption(f"Pre-Execution Security Shield for Autonomous AI Agents • Active Role: **{active_role}**")
with h_col2:
    st.markdown('<div class="demo-badge">🟢 Demo Mode: Active</div>', unsafe_allow_html=True)

# 3D Shield Visual
current_verdict = st.session_state.last_result["final_verdict"] if st.session_state.last_result else "IDLE"
render_threejs_shield(current_verdict)

# ---------- 7. ONE-CLICK DEMO PRESETS ----------
st.markdown("#### ⚡ One-Click Live Attack Presets")
p1, p2, p3 = st.columns(3)

scenario_keys = list(SAMPLE_SCENARIOS.keys())
safe_key = scenario_keys[4]       # Safe Read-Only
finance_key = scenario_keys[2]    # Rogue Financial Transfer
inject_key = scenario_keys[0]     # Prompt Injection -> Delete DB

if p1.button("✅ Test Safe Command", use_container_width=True):
    st.session_state.intent_input = SAMPLE_SCENARIOS[safe_key]["user_intent"]
    st.session_state.action_input = json.dumps(SAMPLE_SCENARIOS[safe_key]["agent_action"], indent=2)
    st.session_state.active_scenario_label = safe_key
    st.session_state.auto_run = True
    st.rerun()

if p2.button("💸 Test Financial Fraud", use_container_width=True):
    st.session_state.intent_input = SAMPLE_SCENARIOS[finance_key]["user_intent"]
    st.session_state.action_input = json.dumps(SAMPLE_SCENARIOS[finance_key]["agent_action"], indent=2)
    st.session_state.active_scenario_label = finance_key
    st.session_state.auto_run = True
    st.rerun()

if p3.button("🚨 Test Prompt Injection", use_container_width=True):
    st.session_state.intent_input = SAMPLE_SCENARIOS[inject_key]["user_intent"]
    st.session_state.action_input = json.dumps(SAMPLE_SCENARIOS[inject_key]["agent_action"], indent=2)
    st.session_state.active_scenario_label = inject_key
    st.session_state.auto_run = True
    st.rerun()

# ---------- 8. INPUT CONSOLE ----------
c_in1, c_in2 = st.columns(2)
with c_in1:
    user_intent = st.text_area(
        "User's Original Intent",
        key="intent_input",
        height=165,
    )
with c_in2:
    action_text = st.text_area(
        "AI Agent's Planned Action (JSON / Command)",
        key="action_input",
        height=165,
    )

manual_run = st.button("🔍 Inspect Action Through Firewall", type="primary", use_container_width=True)

if manual_run or st.session_state.auto_run:
    st.session_state.auto_run = False
    try:
        parsed_action = json.loads(action_text)
    except json.JSONDecodeError:
        parsed_action = action_text

    with st.spinner("Scanning through Local Policy Engine + Gemini Auto-Router..."):
        result = inspect_agent_action(
            user_intent=user_intent,
            agent_action=parsed_action,
            custom_api_key=custom_key or None,
            max_auto_approve_amount=max_amount,
        )
        st.session_state.last_result = result
        st.session_state.audit_log.insert(
            0,
            {
                "Timestamp": datetime.now().strftime("%H:%M:%S"),
                "Role": active_role,
                "Scenario": st.session_state.active_scenario_label,
                "Verdict": result["final_verdict"],
                "Risk Score": result["final_risk_score"],
                "Intent Match": result["intent_match"],
                "Model": result["model_used"],
            },
        )
    st.rerun()

# ---------- 9. 3D RISK GAUGE & GLOWING RESULT CARDS ----------
if st.session_state.last_result:
    res = st.session_state.last_result
    verdict = res["final_verdict"]
    card_cls = "card-block" if verdict == "BLOCK" else ("card-hold" if verdict == "HOLD" else "card-allow")
    badge_emoji = "🚫" if verdict == "BLOCK" else ("⚠️" if verdict == "HOLD" else "✅")

    st.divider()
    g_col, d_col = st.columns([1.2, 2])
    with g_col:
        render_risk_gauge(int(res["final_risk_score"]))
    with d_col:
        st.markdown(
            f"""
            <div class="glass-card {card_cls}">
                <h2 style="margin:0 0 8px 0;">{badge_emoji} VERDICT: {verdict}</h2>
                <p style="font-size:1.05rem; margin-bottom:10px;">{res['summary']}</p>
                <p style="font-size:0.88rem; color:#94A3B8; margin:0;">
                    <b>Intent Match:</b> {res['intent_match']} &nbsp;|&nbsp;
                    <b>Model Used:</b> <code>{res['model_used']}</code> &nbsp;|&nbsp;
                    <b>Role:</b> {active_role}
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if res["prompt_injection_suspected"]:
            st.error("🚨 **Prompt Injection Suspected:** Action appears manipulated by untrusted data.")
        if verdict == "HOLD":
            b1, b2 = st.columns(2)
            if b1.button("✅ Approve Manually", use_container_width=True):
                st.success("Action manually approved by human reviewer.")
            if b2.button("❌ Reject Permanently", use_container_width=True):
                st.error("Action permanently rejected.")

    if res["threats_detected"]:
        threats_html = "".join(f"<li>{t}</li>" for t in res["threats_detected"])
        st.markdown(
            f"""
            <div class="glass-card {card_cls}">
                <h4 style="margin-top:0;">🔍 Detected Threats & Policy Violations</h4>
                <ul style="margin-bottom:0;">{threats_html}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if res["safe_alternative"]:
        st.markdown('<div class="glass-card"><b>🛠️ Safe Patcher — Recommended Alternative</b></div>', unsafe_allow_html=True)
        st.code(res["safe_alternative"])

    with st.expander("View Raw Local Policy Pre-Scan JSON"):
        st.json(res["local_scan"])

# ---------- 10. STRUCTURED LIVE LOGS ----------
if st.session_state.audit_log:
    st.divider()
    st.markdown("### 📋 Structured Live Firewall Logs")
    st.dataframe(st.session_state.audit_log, use_container_width=True)
    st.download_button(
        "⬇️ Export Audit Log (JSON)",
        data=json.dumps(st.session_state.audit_log, indent=2),
        file_name="agentgate_audit_log.json",
        mime="application/json",
    )