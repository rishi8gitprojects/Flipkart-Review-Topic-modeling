import pandas as pd
import regex as re
import os
import sys
import nltk
import string
import datetime
from textblob import TextBlob
from dateutil.relativedelta import relativedelta



# Date time correction
from datetime import datetime
from dateutil.relativedelta import relativedelta
import pandas as pd

def simplify_flipkart_date(date_str):
    if pd.isna(date_str): return pd.NaT
    
    clean_str = str(date_str).replace('·', '').strip()
    today = datetime.now()
    
    # 1. Handle Relative (X months/days ago)
    if 'ago' in clean_str:
        num = int(''.join(filter(str.isdigit, clean_str)))
        if 'month' in clean_str:
            dt = today - relativedelta(months=num)
            return dt.strftime('%b, %Y') # Force format: "Jul, 2025"
        if 'day' in clean_str:
            dt = today - relativedelta(days=num)
            return dt.strftime('%b, %Y')
            
    # 2. Handle Absolute (Feb, 2025)
    try:
        # Convert to datetime and then immediately to the specific string format
        return pd.to_datetime(clean_str).strftime('%b, %Y')
    except:
        return "Unknown Date"
    

# 1. Get the directory of getReview.py (which is FLIPKART_PROJECT/app/)
current_dir = os.path.dirname(os.path.abspath(__file__))

# 2. Get the Parent Directory (which is FLIPKART_PROJECT/)
project_root = os.path.abspath(os.path.join(current_dir, os.pardir))

# 3. Add Project Root to sys.path so it can see 'scraper'
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 4. Now the import will work perfectly
from scraper import flipkartscraper


nltk.download('stopwords')
nltk.download('punkt_tab') 
# stop words
stop_words = set(nltk.corpus.stopwords.words('english'))
stpwrd_punc = list(stop_words)+list(string.punctuation)
def deEmojify(text):
    "function to remove emojis from text"
    regrex_pattern = re.compile("["
        u"\U0001F600-\U0001F64F"  # emoticons
        u"\U0001F300-\U0001F5FF"  # symbols & pictographs
        u"\U0001F680-\U0001F6FF"  # transport & map symbols
        u"\U0001F1E0-\U0001F1FF"  # flags (iOS)
        u"\U00002500-\U00002BEF"  # chinese char
        u"\U00002702-\U000027B0"
        u"\U00002702-\U000027B0"
        u"\U000024C2-\U0001F251"
        u"\U0001f926-\U0001f937"
        u"\U00010000-\U0010ffff"
        u"\u2640-\u2642" 
        u"\u2600-\u2B55"
        u"\u200d"
        u"\u23cf"
        u"\u23e9"
        u"\u231a"
        u"\ufe0f"  # dingbats
        u"\u3030"
                      "]+", re.UNICODE)
    return regrex_pattern.sub('',text)


def cleanTxt(text, stop_words=stpwrd_punc):
    correct = TextBlob(text)
    """Function to clean tweets, it will remove
    * Twitter mentions, hashtags, retweet tag, hyperlink
    * Stopwords
    * Emojis
    * Punctuations"""
    text = re.sub('@[A-Za-z0–9]+', '', text) #Removing @mentions
    text = re.sub('#', '', text) # Removing '#' hash tag
    text = re.sub('RT[\s]+', '', text) # Removing RT
    text = re.sub('https?:\/\/\S+', '', text) # Removing hyperlink

    # remove stop words emoji and punctuations
    stpwrd = stop_words
    word_tokens = nltk.word_tokenize(text) 
    filtered_text = ' '.join([deEmojify(word) for word in word_tokens if word not in stop_words])
    return filtered_text

class sentimentAnalysis:
    @staticmethod
    def getSubjectivity(text):
        """This function return the subjectivity of
            tweets"""
        return TextBlob(text).sentiment.subjectivity

    @staticmethod
    def getPolarity(text):
        """This function return the polarity of
            tweets"""
        return  TextBlob(text).sentiment.polarity
    
    @staticmethod
    def getAnalysis(score):
        """A function to classify tweets as 
        negative, neutral and positive
        based on polarity """
        if score < 0:
            return 'Negative'
        elif score == 0:
            return 'Neutral'
        else:
            return 'Positive'
        

class FlipkartProcessor:
    def __init__(self, url):
        self.url = url
        self.raw_data = None

    def fetch_raw_data(self, review=False):
        """Runs the scraper if data hasn't been fetched yet."""
        if self.raw_data is None:
            print("🚀 Running Scraper...")
            self.raw_data = flipkartscraper.run_scraper(self.url)
        return self.raw_data

    def get_cleaned_reviews(self):
        """Processes raw reviews into a polished DataFrame."""
        reviews = self.fetch_raw_data()
        print(f"This is the total number: {len(reviews)} and {type(reviews)}")
        df = pd.DataFrame(reviews[-1])
        
        # Standardize and Clean
        df = df[['rating', 'title', 'review', 'date']]
        df['rating'] = pd.to_numeric(df['rating'], errors='coerce')
        df['review'] = df['review'].apply(cleanTxt)
        df['Date_clean'] = df['date'].apply(simplify_flipkart_date)
        
        # Sentiment Analysis
        df['subjective'] = df['review'].apply(sentimentAnalysis.getSubjectivity)
        df['polarity'] = df['review'].apply(sentimentAnalysis.getPolarity)
        df['sentiment'] = df['polarity'].apply(sentimentAnalysis.getAnalysis)
        df = df.sort_values(by='polarity')

        return df
    def get_main_info(self):
        """Cleans and returns product details."""
        main = self.fetch_raw_data()
        main_page = {k: v for k, v in main[0].items() if v}
        return main_page
    
import sqlite3
import os

class FlipkartCacheManager:
    def __init__(self):
        # Always place the DB in the project root relative to this file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.db_path = os.path.join(current_dir, "..", "flipkart_cache.db")

    def is_cached(self, url):
        """Check if the requested URL is already the active one in the DB."""
        if not os.path.exists(self.db_path):
            return False
        try:
            with sqlite3.connect(self.db_path) as conn:
                query = "SELECT url FROM product_main LIMIT 1"
                existing = pd.read_sql(query, conn)
                return not existing.empty and existing['url'].iloc[0] == url
        except:
            return False

    def update_cache(self, main_info, reviews_df):
        """Wipes the old data and saves the new product data."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                # 'replace' handles the wiping of old data automatically
                pd.DataFrame([main_info]).to_sql('product_main', conn, if_exists='replace', index=False)
                reviews_df.to_sql('product_reviews', conn, if_exists='replace', index=False)
            print(f"✅ Cache refreshed for: {main_info.get('name', 'Product')}")
        except Exception as e:
            print(f"❌ Database error: {e}")

    def fetch_from_cache(self):
        """Retrieves data from the DB if it exists."""
        with sqlite3.connect(self.db_path) as conn:
            main = pd.read_sql("SELECT * FROM product_main", conn).to_dict('records')[0]
            reviews = pd.read_sql("SELECT * FROM product_reviews", conn)
        return main, reviews

    
def main_review_return(url):
    cache = FlipkartCacheManager()
    
    # 1. Check if we can skip the scraper
    if cache.is_cached(url):
        print("⚡ Loading from Database Cache...")
        return cache.fetch_from_cache()

    # 2. If not cached, process fresh data
    processor = FlipkartProcessor(url)
    reviews_df = processor.get_cleaned_reviews()
    main_info = processor.get_main_info()
    
    # 3. Save to DB for next time
    cache.update_cache(main_info, reviews_df)
    
    return {"main": main_info, "review":reviews_df.to_dict()}
