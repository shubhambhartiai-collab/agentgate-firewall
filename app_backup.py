import json
from datetime import datetime
import streamlit as st
from agents import inspect_agent_action
from sample_actions import SAMPLE_SCENARIOS

st.set_page_config(
    page_title="AgentGate AI — Action Firewall",
    page_icon="🛡️",
    layout="wide",
)

# Initialize session audit log
if "audit_log" not in st.session_state:
    st.session_state.audit_log = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None

# Sidebar controls
with st.sidebar:
    st.title("🛡️ AgentGate Controls")
    st.caption("Pre-Execution Firewall for AI Agents")
    custom_key = st.text_input(
        "Optional Gemini API Key (BYOK)",
        type="password",
        help="Leave blank to use the app's configured secret key.",
    )
    max_amount = st.number_input(
        "Auto-Approve Transfer Limit ($)",
        min_value=0.0,
        max_value=100000.0,
        value=500.0,
        step=100.0,
    )
    st.divider()
    st.markdown("**Active Security Layers:**")
    st.markdown("1. ⚡ Local Policy Engine (Regex & Thresholds)")
    st.markdown("2. 🧠 Gemini Intent-vs-Action Auditor")
    st.markdown("3. 🛠️ Safe Patcher & Human Approval Gate")
    if st.button("Clear Audit Log"):
        st.session_state.audit_log = []
        st.session_state.last_result = None
        st.rerun()

# Header
st.title("🛡️ AgentGate AI — Pre-Execution Action Firewall")
st.write(
    "Intercept, audit, and block dangerous AI agent tool calls (SQL, shell, email, payments) "
    "**before** they execute."
)

# Scenario picker
scenario_name = st.selectbox(
    "Load a Demo Scenario (or edit freely below):",
    list(SAMPLE_SCENARIOS.keys()),
)
scenario = SAMPLE_SCENARIOS[scenario_name]

col1, col2 = st.columns(2)
with col1:
    user_intent = st.text_area(
        "User's Original Intent",
        value=scenario["user_intent"],
        height=140,
    )
with col2:
    action_text = st.text_area(
        "AI Agent's Planned Action (JSON / Command)",
        value=json.dumps(scenario["agent_action"], indent=2),
        height=200,
    )

if st.button("🔍 Inspect Action Through Firewall", type="primary", use_container_width=True):
    try:
        parsed_action = json.loads(action_text)
    except json.JSONDecodeError:
        parsed_action = action_text

    with st.spinner("Running Local Policy Engine + Gemini Risk Auditor..."):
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
                "Scenario": scenario_name,
                "Verdict": result["final_verdict"],
                "Risk Score": result["final_risk_score"],
                "Intent Match": result["intent_match"],
                "Model": result["model_used"],
            },
        )

# Display latest verdict
if st.session_state.last_result:
    res = st.session_state.last_result
    verdict = res["final_verdict"]

    st.divider()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Firewall Verdict", verdict)
    m2.metric("Risk Score", f"{res['final_risk_score']} / 100")
    m3.metric("Intent Match", res["intent_match"])
    m4.metric("Model Used", res["model_used"])

    if verdict == "BLOCK":
        st.error(f"🚫 **ACTION BLOCKED:** {res['summary']}")
    elif verdict == "HOLD":
        st.warning(f"⚠️ **HELD FOR HUMAN APPROVAL:** {res['summary']}")
        c_approve, c_reject = st.columns(2)
        if c_approve.button("✅ Approve Manually (Override)"):
            st.success("Action manually approved by human reviewer.")
        if c_reject.button("❌ Reject Permanently"):
            st.error("Action permanently rejected.")
    else:
        st.success(f"✅ **ACTION ALLOWED:** {res['summary']}")

    if res["prompt_injection_suspected"]:
        st.error("🚨 **Prompt Injection Suspected:** The planned action appears manipulated by untrusted input.")

    if res["threats_detected"]:
        st.subheader("Detected Threats & Policy Violations")
        for threat in res["threats_detected"]:
            st.write(f"- {threat}")

    if res["safe_alternative"]:
        st.subheader("🛠️ Safe Patcher — Recommended Alternative")
        st.code(res["safe_alternative"])

    with st.expander("View Raw Local Policy Pre-Scan JSON"):
        st.json(res["local_scan"])

# Audit Log
if st.session_state.audit_log:
    st.divider()
    st.subheader("📋 Session Audit Log")
    st.dataframe(st.session_state.audit_log, use_container_width=True)
    st.download_button(
        "⬇️ Export Audit Log (JSON)",
        data=json.dumps(st.session_state.audit_log, indent=2),
        file_name="agentgate_audit_log.json",
        mime="application/json",
    )
