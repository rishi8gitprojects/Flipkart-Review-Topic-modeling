import streamlit as st
import pandas as pd
import plotly.express as px
import os, sys

# --- Path Setup (Simplified for your local machine) ---
try:
    current_dir = os.path.dirname(os.path.abspath(__file__))
except NameError:
    current_dir = os.getcwd()

project_root = os.path.abspath(os.path.join(current_dir, os.pardir))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from model.getReview import main_review_return
from model.review_classified import get_ai_summary

# --- Page Config ---
st.set_page_config(page_title="Flipkart Sentiment Analyzer", layout="wide", page_icon="🛒")

# Custom CSS for the Topic Boxes
st.markdown("""
    <style>
    .topic-container {
        background-color: #f8f9fa;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #dee2e6;
        text-align: center;
        margin-bottom: 20px;
    }
    .topic-header {
        color: #1e3a8a;
        font-weight: bold;
        font-size: 20px;
    }
    </style>
    """, unsafe_allow_html=True)

st.title("🛒 Flipkart Product Review Analyzer")

# --- Sidebar ---
with st.sidebar:
    st.header("Settings")
    url = st.text_input("Flipkart Product URL", placeholder="https://www.flipkart.com/...")
    scrape_button = st.button("Analyze Reviews")
    


# --- Main Logic ---
if scrape_button or 'result_data' in st.session_state:
    # Use Session State to keep data persistent during filtering
    if scrape_button:
        is_demo = not url or not url.strip().startswith('http')
        with st.spinner("Processing..."):
            target_url = url if not is_demo else None
            st.session_state.result_data = main_review_return(target_url)
            st.session_state.is_demo = is_demo

    result = st.session_state.result_data
    
    if result:
        full_df = pd.DataFrame(result['review'])
        st.write("Shape:", full_df.shape)
        st.write(f"Files in Docker: {os.listdir('.')}")
        test_df = pd.read_csv("sample.csv")
        st.write(f"Rows loaded: {len(test_df)}")
        
        if st.session_state.is_demo:
            st.warning("⚠️ Displaying **Demo Mode** using sample.csv data.")

        # --- 1. Metrics Overview ---
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Brand", result['main'].get('Brand_name', 'N/A'))
        m2.metric("Price", f"₹{result['main'].get('Price', 'N/A')}")
        m3.metric("Rating", result['main'].get('rating', 'N/A'))
        m4.metric("Total Reviews", len(full_df))

        st.divider()

        # --- 2. Topic-Driven Database & Filtering ---
        st.subheader("🎯 Topic-Driven Analysis")
        
        # Get unique topics
        all_topics = sorted(full_df['topic_category'].unique().tolist())
        
        # KEY LOGIC: The filter must have a key and happen BEFORE the dataframe display
        selected_topic = st.selectbox("Filter Database by Topic:", ["All Reviews"] + all_topics, key="topic_selector")

        if selected_topic == "All Reviews":
            display_df = full_df
        else:
            display_df = full_df[full_df['topic_category'] == selected_topic]

        # Topic Box UI
        st.markdown(f"""
            <div class="topic-container">
                <div class="topic-header">{selected_topic}</div>
                <p>Showing <b>{len(display_df)}</b> reviews in this category</p>
            </div>
            """, unsafe_allow_html=True)

        # Show Dataframe
        cols_to_show = ['rating', 'title', 'review']
        available_cols = [c for c in cols_to_show if c in display_df.columns]
        st.dataframe(display_df[available_cols], use_container_width=True, hide_index=True)

        # --- 3. Visualizations (Synced with Filter) ---
        st.divider()
        c1, c2 = st.columns(2)
        chart_df = display_df[display_df['sentiment'] != 'Neutral'].copy()
            
            # 2. Add a new column for absolute polarity
        chart_df['abs_polarity'] = chart_df['polarity'].abs()
        with c1:
            st.write("### Topic Sentiment Strength")
            fig_bar = px.bar(
                chart_df, 
                x='topic_category', 
                y='abs_polarity', 
                color='sentiment',
                barmode='group',
                color_discrete_map={'Positive': '#2ecc71', 'Negative': '#e74c3c'},
                title=f"Polarity Analysis: {selected_topic}"
            )
            st.plotly_chart(fig_bar, use_container_width=True)

        with c2:
            st.write("### Review Distribution")
            topic_counts = full_df['topic_category'].value_counts().reset_index()
            topic_counts.columns = ['Topic', 'Count']
            fig_pie = px.pie(topic_counts, values='Count', names='Topic', hole=0.4, title="Overall Topic Share")
            st.plotly_chart(fig_pie, use_container_width=True)

        # --- 4. AI Summary ---
        st.divider()
        st.subheader("🤖 AI-Powered Executive Summary")
        if st.button("Generate AI Report"):
            with st.spinner("Analyzing sentiments..."):
                try:
                    report = get_ai_summary(full_df[full_df['sentiment']=='Positive'], 
                                           full_df[full_df['sentiment']=='Negative'])
                    st.info(report)
                except:
                    st.error("AI service is currently busy.")
else:
    st.info("Paste a URL or just click 'Analyze Reviews' to see the Demo.")