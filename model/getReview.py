import pandas as pd
import regex as re
import os
import sys
import nltk
import string

import sqlite3
from textblob import TextBlob
from datetime import datetime
from dateutil.relativedelta import relativedelta
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.decomposition import TruncatedSVD
from nltk.corpus import stopwords

# --- Path Setup ---
try:
    current_dir = os.path.dirname(os.path.abspath(__file__))
except NameError:
    current_dir = os.getcwd()

project_root = os.path.abspath(os.path.join(current_dir, os.pardir))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Attempt to import scraper
try:
    from scraper import flipkartscraper
except ImportError:
    flipkartscraper = None

nltk.download('stopwords', quiet=True)
nltk.download('punkt', quiet=True)
STPWRD_PUNC = list(set(stopwords.words('english'))) + list(string.punctuation)

# --- UTILITY FUNCTIONS ---

def simplify_flipkart_date(date_str):
    if pd.isna(date_str) or date_str == "Unknown Date": return "Unknown Date"
    clean_str = str(date_str).replace('·', '').strip()
    today = datetime.now()
    
    if 'ago' in clean_str:
        try:
            num = int(''.join(filter(str.isdigit, clean_str)))
            if 'month' in clean_str:
                return (today - relativedelta(months=num)).strftime('%b, %Y')
            if 'day' in clean_str:
                return (today - relativedelta(days=num)).strftime('%b, %Y')
        except: return "Unknown Date"
            
    try:
        return pd.to_datetime(clean_str).strftime('%b, %Y')
    except:
        return "Unknown Date"

def deEmojify(text):
    regrex_pattern = re.compile(r'[^\x00-\x7F]+', re.UNICODE)
    return regrex_pattern.sub('', text)

def cleanTxt(text):
    if not isinstance(text, str): return ""
    text = re.sub(r'@[A-Za-z0-9]+', '', text)
    text = re.sub(r'#', '', text)
    text = re.sub(r'RT[\s]+', '', text)
    text = re.sub(r'https?:\/\/\S+', '', text)
    word_tokens = nltk.word_tokenize(text)
    return ' '.join([deEmojify(word) for word in word_tokens if word.lower() not in STPWRD_PUNC])

# --- ANALYSIS CLASSES ---

class SentimentEngine:
    @staticmethod
    def analyze(text):
        analysis = TextBlob(text)
        polarity = analysis.sentiment.polarity
        verdict = 'Negative' if polarity < -0.05 else ('Positive' if polarity > 0.05 else 'Neutral')
        return polarity, analysis.sentiment.subjectivity, verdict

class TopicModeler:
    @staticmethod
    def run_lsa(df, n_topics=5):
        generic_noise = {'phone', 'mobile', 'product', 'good', 'nice', 'best', 'great', 
                         'excellent', 'bad', 'ok', 'really', 'also', 'overall', 'flipkart', 'amazon'}
        final_stop_words = list(set(stopwords.words('english')).union(ENGLISH_STOP_WORDS).union(generic_noise))
        tfidf = TfidfVectorizer(stop_words=final_stop_words, ngram_range=(1, 2), min_df=2, max_df=0.8)
        
        try:
            tfidf_matrix = tfidf.fit_transform(df['review'].values)
            lsa = TruncatedSVD(n_components=n_topics, random_state=42)
            lsa_matrix = lsa.fit_transform(tfidf_matrix)
            feature_names = tfidf.get_feature_names_out()
            dynamic_labels = {}
            
            for i, topic in enumerate(lsa.components_):
                top_idx = topic.argsort()[-10:][::-1]
                candidates = [feature_names[idx] for idx in top_idx]
                label_parts = []
                for word in candidates:
                    if any(word in existing or existing in word for existing in label_parts): continue
                    label_parts.append(word.title())
                    if len(label_parts) == 2: break
                dynamic_labels[i] = " & ".join(label_parts) if label_parts else f"Topic {i+1}"

            df['topic_label'] = lsa_matrix.argmax(axis=1)
            df['topic_category'] = df['topic_label'].map(dynamic_labels)
        except Exception as e:
            print(f"Topic Modeling failed: {e}")
            df['topic_category'] = "General Feedback"
        return df

# --- CORE LOGIC ---

class FlipkartProcessor:
    def __init__(self, url=None):
        self.url = url
        self.raw_data = None

    def fetch_data(self):
        if self.raw_data is None:
            # Check if URL is valid for scraping
            if self.url and isinstance(self.url, str) and self.url.strip().startswith('http'):
                print("🚀 Scraper Mode Activated...")
                if flipkartscraper:
                    self.raw_data = flipkartscraper.run_scraper(self.url)
                else:
                    self.raw_data = [{"Brand_name": "Error", "Price": "0", "rating": "0"}, []]
            else:
                # HARDCODED PATH AS REQUESTED
                csv_path = r'C:\Users\Rishi Roychowdhury\Documents\Python Course\Datasets_practice\Flipkart_Project\sample.csv'
                print(f"📂 Loading from: {csv_path}")
                
                if os.path.exists(csv_path):
                    sample_df = pd.read_csv(csv_path)
                    self.raw_data = [{"Brand_name": "Sample Product", "Price": "12999", "rating": "4.2"}, sample_df.to_dict('records')]
                else:
                    print(f"❌ Error: File not found at {csv_path}")
                    self.raw_data = [{"Brand_name": "N/A", "Price": "0", "rating": "0"}, []]
        return self.raw_data

    def process_reviews(self, min_reviews_for_lsa=5): # Reduced for demo purposes
        data = self.fetch_data()
        reviews_list = data[1] if len(data) > 1 else []
        
        if not reviews_list:
            return pd.DataFrame(columns=['rating', 'title', 'review', 'date', 'sentiment', 'topic_category', 'polarity'])

        df = pd.DataFrame(reviews_list)
        
        # Ensure standard columns exist
        for col in ['rating', 'title', 'review', 'date']:
            if col not in df.columns: df[col] = ""

        df['rating'] = pd.to_numeric(df['rating'], errors='coerce').fillna(0)
        df['review_cleaned'] = df['review'].apply(cleanTxt)
        df['Date_clean'] = df['date'].apply(simplify_flipkart_date)
        
        # Apply Sentiment Analysis
        sentiment_results = df['review_cleaned'].apply(lambda x: SentimentEngine.analyze(x))
        df[['polarity', 'subjectivity', 'sentiment']] = pd.DataFrame(sentiment_results.tolist(), index=df.index)
        
        # Apply Topic Modeling
        if len(df) >= min_reviews_for_lsa:
            df = TopicModeler.run_lsa(df)
        else:
            df['topic_category'] = "General Reviews"
            
        return df

class FlipkartCacheManager:
    def __init__(self):
        self.db_path = os.path.join(current_dir, "flipkart_cache.db")

    def is_cached(self, url):
        if not url or not os.path.exists(self.db_path): return False
        try:
            with sqlite3.connect(self.db_path) as conn:
                res = pd.read_sql("SELECT url FROM product_main WHERE url=?", conn, params=(url,))
                return not res.empty
        except: return False

    def save(self, main_info, reviews_df):
        try:
            with sqlite3.connect(self.db_path) as conn:
                pd.DataFrame([main_info]).to_sql('product_main', conn, if_exists='replace', index=False)
                reviews_df.to_sql('product_reviews', conn, if_exists='replace', index=False)
        except: print("⚠️ Could not save to cache.")

    def load(self, url):
        with sqlite3.connect(self.db_path) as conn:
            main_df = pd.read_sql("SELECT * FROM product_main", conn)
            main = main_df.to_dict('records')[0] if not main_df.empty else {}
            reviews = pd.read_sql("SELECT * FROM product_reviews", conn)
        return main, reviews

# --- MAIN ENTRY POINT ---

def main_review_return(url=None):
    cache = FlipkartCacheManager()
    
    # 1. Cache Check
    if url and str(url).strip().startswith('http'):
        if cache.is_cached(url):
            print("⚡ Loading from SQLite Cache...")
            main_info, reviews_df = cache.load(url)
            return {"main": main_info, "review": reviews_df.to_dict()}
    
    # 2. Run Processor (Handles both URL and Sample.csv)
    processor = FlipkartProcessor(url)
    reviews_df = processor.process_reviews()
    main_info = processor.fetch_data()[0]
    
    # 3. Cache real URL results
    if url and str(url).strip().startswith('http'):
        cache.save(main_info, reviews_df)
        
    return {"main": main_info, "review": reviews_df.to_dict()}