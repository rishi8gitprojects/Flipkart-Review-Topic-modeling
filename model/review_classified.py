import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os, sys
import os
from huggingface_hub import InferenceClient
from openai import OpenAI

# 1. Get the current directory of the notebook
current_dir = os.getcwd() 

# 2. Go one level up to the Project Root (FLIPKART_PROJECT)
project_root = os.path.abspath(os.path.join(current_dir, os.pardir))

# 3. Add that root to Python's search path
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 4. NOW you can import from the 'app' folder
from app import getReview

import os
from dotenv import load_dotenv

load_dotenv("model/.env") 

hf_token = os.getenv("HF_TOKEN")

def return_classified_reviews(url):
    X = getReview.main_review_return(url)
    df = pd.DataFrame(X.get('review'))
    df = df.drop_duplicates()
    positive = df[df['sentiment'] == 'Positive'][['rating', 'title', 'review']]
    negetive = df[df['sentiment'] == 'Negative'][['rating', 'title', 'review']]
    pos = " ".join(positive['review'].values)
    neg = " ".join(negetive['review'].values)
    return positive, negetive


# Get ai summary from gpt-2
def get_ai_summary(pos_reviews, neg_reviews):
    pos_text = " ".join(pos_reviews['review'].head(10).tolist())
    neg_text = " ".join(neg_reviews['review'].head(10).tolist())

    # 1. Chat models work best with a 'Messages' list
    messages = [
        {
            "role": "system", 
            "content": "You are a professional product analyst. Summarize reviews into Overall Sentiment, What people love, Common complaints, and a Verdict."
        },
        {
            "role": "user", 
            "content": f"Summarize these reviews:\nPositives: {pos_text}\nNegatives: {neg_text}"
        }
    ]


    client = OpenAI(
        base_url="https://router.huggingface.co/v1",
        api_key=hf_token
    )

    completion = client.chat.completions.create(
        model="openai/gpt-oss-120b:groq",
        messages=messages)

    return completion.choices[0].message.content
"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"
    