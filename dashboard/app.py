import json, os
import pandas as pd
import requests
import streamlit as st

API=os.getenv("API_URL","http://localhost:8100")
st.set_page_config(page_title="Failure Forensics",page_icon="🔬",layout="wide")
st.title("Failure Forensics")
st.caption("Visual trace exploration and AI pipeline root-cause analysis")

@st.cache_data(ttl=3)
def get(path):
    r=requests.get(f"{API}{path}",timeout=20); r.raise_for_status(); return r.json()

try:
    analytics=get("/v1/analytics")
except Exception as exc:
    st.error(f"Cannot reach API at {API}: {exc}"); st.stop()

m=analytics["totals"]
cols=st.columns(5)
cols[0].metric("Traces",m.get("trace_count") or 0)
cols[1].metric("Failure rate",f"{m.get('failure_rate',0):.1%}")
cols[2].metric("Flagged",m.get("flagged_count") or 0)
cols[3].metric("Avg final score",f"{(m.get('avg_final_score') or 0):.2f}")
cols[4].metric("Mean diagnosis time",f"{(m.get('avg_diagnosis_latency_ms') or 0):.1f} ms")

left,right=st.columns(2)
with left:
    st.subheader("Root causes by step")
    df=pd.DataFrame(analytics["by_step"])
    if not df.empty: st.bar_chart(df.set_index("root_cause_step")["count"])
with right:
    st.subheader("Failure categories")
    df=pd.DataFrame(analytics["by_category"])
    if not df.empty: st.bar_chart(df.set_index("failure_category")["count"])

st.divider()
traces=get("/v1/traces?limit=200")["traces"]
if not traces:
    st.info("No traces yet. Run `forensics seed-demo --count 50` or submit a document below.")
else:
    labels={f"{t['created_at']} | {t['status']} | {t['trace_id'][:8]}":t['trace_id'] for t in traces}
    selected=st.selectbox("Trace",list(labels))
    trace=get(f"/v1/traces/{labels[selected]}")
    st.subheader("Pipeline trace")
    cols=st.columns(len(trace["spans"]))
    icons={"healthy":"✅","low_confidence":"⚠️","error":"❌","root_cause":"🛑"}
    for col,span in zip(cols,trace["spans"]):
        with col:
            st.markdown(f"### {icons.get(span['status'],'•')} {span['step_index']}. {span['step_name'].title()}")
            st.caption(f"Confidence {span['confidence']}/5 · {span['latency_ms']:.1f} ms")
    selected_step=st.selectbox("Inspect step",[s["step_name"] for s in trace["spans"]])
    span=next(s for s in trace["spans"] if s["step_name"]==selected_step)
    a,b=st.columns(2)
    with a:
        st.markdown("#### Input")
        st.json(span["input_data"])
    with b:
        st.markdown("#### Output")
        st.json(span["output_data"])
    with st.expander("Prompt, raw response, and token data"):
        st.code(span.get("prompt") or "")
        st.code(span.get("raw_response") or "")
        st.json({"input_tokens":span["input_tokens"],"output_tokens":span["output_tokens"],"error":span["error"]})
    if st.button("Diagnose root cause",type="primary"):
        r=requests.post(f"{API}/v1/traces/{trace['trace_id']}/diagnose",timeout=30)
        st.cache_data.clear(); st.rerun()
    if trace.get("diagnosis"):
        st.error(f"Root cause: {trace['diagnosis']['root_cause_step']} · {trace['diagnosis']['failure_category']}")
        st.write(trace["diagnosis"]["explanation"])
        st.dataframe(pd.DataFrame(trace["diagnosis"]["evidence"]),use_container_width=True)
        corrected=st.text_area("Corrected output (optional JSON)","{}")
        if st.button("Confirm failure and add eval case"):
            try: parsed=json.loads(corrected)
            except json.JSONDecodeError: st.error("Corrected output must be valid JSON"); st.stop()
            r=requests.post(f"{API}/v1/traces/{trace['trace_id']}/flag",json={"corrected_output":parsed},timeout=30)
            if r.ok: st.success("Failure added to the eval dataset"); st.cache_data.clear()
            else: st.error(r.text)

st.divider()
st.subheader("Run a document")
doc=st.text_area("Document","Invoice INV-9001. Bill to Northwind Ltd. Amount due USD 1,200 by 2026-09-01.",height=140)
failure=st.selectbox("Failure injection",["none","extraction_hallucination","misclassification","propagation_error","prompt_failure","context_loss"])
if st.button("Process document"):
    payload={"document":doc,"inject_failure":None if failure=="none" else failure}
    r=requests.post(f"{API}/v1/pipeline/run",json=payload,timeout=60)
    if r.ok: st.success(f"Trace created: {r.json()['trace_id']}"); st.cache_data.clear(); st.rerun()
    else: st.error(r.text)
