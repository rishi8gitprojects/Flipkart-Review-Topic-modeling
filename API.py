from flask import Flask, request, jsonify
import os
import sys

# 1. Get the current directory of the notebook
current_dir = os.getcwd() 

# 2. Go one level up to the Project Root (FLIPKART_PROJECT)
project_root = os.path.abspath(os.path.join(current_dir, os.pardir))

# 3. Add that root to Python's search path
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 4. NOW you can import from the 'app' folder
from model import getReview

app = Flask(__name__)

@app.route('/scrape', methods=['GET'])
def api_scrape():
    # Get the URL from the query parameter: /scrape?url=...
    target_url = request.args.get('url')
    
    if not target_url:
        return jsonify({"error": "No URL provided"}), 400

    # Call your scraper function
    result = getReview.main_review_return(target_url)
    
    # Return the result as JSON
    return jsonify(result)

if __name__ == '__main__':
    app.run(debug=True, port=5000)