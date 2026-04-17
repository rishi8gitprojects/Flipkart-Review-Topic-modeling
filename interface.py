import streamlit as st
import pandas as pd
import plotly.express as px
import os, sys

# --- Path Setup (Matches your Notebook logic) ---
current_dir = os.getcwd() 
project_root = os.path.abspath(os.path.join(current_dir, os.pardir))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Now imports will work correctly
from app.getReview import main_review_return
from model.review_classified import get_ai_summary

# --- Classification Logic ---
def return_classified_reviews(result_data):
    """
    Takes the dictionary from main_review_return and splits it 
    into positive and negative DataFrames.
    """
    df = pd.DataFrame(result_data.get('review', []))
    
    # Filtering based on your 'sentiment' column
    # Using .copy() to avoid SettingWithCopy warnings later
    positive = df[df['sentiment'] == 'Positive'][['rating', 'title', 'review']].copy()
    negative = df[df['sentiment'] == 'Negative'][['rating', 'title', 'review']].copy()
    
    return positive, negative



# --- Page Config ---
st.set_page_config(page_title="Flipkart Sentiment Analyzer", layout="wide", page_icon="🛒")

st.title("🛒 Flipkart Product Review Analyzer")

# --- Sidebar / Input ---
with st.sidebar:
    st.header("Settings")
    url = st.text_input("Flipkart Product URL", placeholder="https://www.flipkart.com/...")
    scrape_button = st.button("Analyze Reviews")

if scrape_button and url:
    with st.spinner("Scraping and Classifying..."):
        try:
            result = main_review_return(url) 
            
            if result:
                st.success("Analysis Complete!")
                
                # --- Top Metrics ---
                m1, m2, m3 = st.columns(3)
                m1.metric("Brand", result['main'].get('Brand_name', 'N/A'))
                m2.metric("Price", f"₹{result['main'].get('Price', 'N/A')}")
                m3.metric("Overall Rating", result['main'].get('rating', 'N/A'))

                st.divider()

                # --- Side-by-Side Classification ---
                st.subheader("📊 Classified Reviews")
                pos_df, neg_df = return_classified_reviews(result)

                col_left, col_right = st.columns(2)

                with col_left:
                    st.success(f"✅ Positive Reviews ({len(pos_df)})")
                    st.dataframe(pos_df, use_container_width=True, hide_index=True)

                with col_right:
                    st.error(f"❌ Negative Reviews ({len(neg_df)})")
                    st.dataframe(neg_df, use_container_width=True, hide_index=True)

                # --- Charts Section ---
                st.divider()
                st.subheader("📈 Sentiment Trends")
                
                full_df = pd.DataFrame(result['review'])
                c1, c2 = st.columns(2)
                
                with c1:
                    fig = px.histogram(full_df, x="polarity", nbins=15, 
                                     title="Polarity Distribution",
                                     color_discrete_sequence=['#2ecc71'])
                    st.plotly_chart(fig, use_container_width=True)

                with c2:
                    if 'Date_clean' in full_df.columns:
                        df_time = full_df.groupby('Date_clean').size().reset_index(name='counts')
                        fig_line = px.line(df_time, x='Date_clean', y='counts', title="Review Volume")
                        st.plotly_chart(fig_line, use_container_width=True)
                # --- 3. NEW: AI Analysis Section ---
                st.divider()
                st.subheader("🤖 AI-Powered Executive Summary")

                if not pos_df.empty or not neg_df.empty:
                    try:
                        # This runs automatically because it's inside the 'if result' block
                        ai_report = get_ai_summary(pos_df, neg_df)
                        
                        # Displaying in a nice container
                        with st.container(border=True):
                            st.markdown(ai_report)
                    except Exception as ai_err:
                        st.warning(f"AI Summary temporarily unavailable: {ai_err}")
                else:
                    st.info("Not enough reviews found to generate an AI summary.")

        except Exception as e:
            st.error(f"Error: {e}")
else:
    st.info("Paste a URL in the sidebar to begin.")