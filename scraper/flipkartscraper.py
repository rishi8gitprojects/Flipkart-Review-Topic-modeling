import undetected_chromedriver as uc

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
import os
from urllib.parse import urlparse

import time
from bs4 import BeautifulSoup
import regex as re
from urllib.parse import urlparse, parse_qs



# 🔹 DRIVER CLASS
class FlipkartDriver:

    def __init__(self):
        self.driver = self.get_driver()
        self.main_html = None
        self.review_html = None

    def get_driver(self):
            options = uc.ChromeOptions()
            
            # --- DYNAMIC PATH LOGIC ---
            # 1. Get the directory of the current script
            current_dir = os.path.dirname(os.path.abspath(__file__))
            
            # 2. Move up to the project root 
            # (Assuming this file is in a subfolder like 'model/'. If it is in the root, remove os.path.dirname)
            project_root = os.path.dirname(current_dir) 
            
            # 3. Determine the OS and set the correct binary path
            if os.name == 'nt':  
                # Local Windows environment
                custom_chrome_path = os.path.join(project_root, "chrome_isolated", "chrome.exe")
            else:  
                # Hugging Face / Linux environment (installed via packages.txt)
                custom_chrome_path = "/usr/bin/chromium"
                
            # 4. Apply the binary location to options if the file exists
            if os.path.exists(custom_chrome_path):
                options.binary_location = custom_chrome_path
            # --------------------------

            # Base user arguments
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument('--disable-gpu')
            options.add_argument('--window-size=1920,1080')
            
            # CRITICAL Server Deployment Arguments (Prevents crashes on Hugging Face)
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            
            options.add_argument(
                "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            )

            # Initialize and return the driver
            return uc.Chrome(
                options=options, 
                version_main=148, 
                headless=True,
                use_subprocess=True  # Helps clean up lingering processes on cloud servers
            )
        
    def open_product(self, url):
        try:
            parsed = urlparse(url)
            main_url = f"{parsed.scheme}://{parsed.netloc}"

            print(f"🏠 Landing on homepage: {main_url}")
            self.driver.get(main_url)
            time.sleep(3)

            try:
                self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                print("⌨️ Sent ESCAPE to clear popups.")
            except:
                pass

            print(f"🚀 Navigating to product: {url}")
            self.driver.get(url)
            time.sleep(4) # Allow hidden layers to load

            self.main_html = self.driver.page_source

            return self.main_html
        except Exception as e:
            print(f"❌ Error in open_product: {e}")
            self.driver.get(url)
            return self.driver.page_source

        
    def open_reviews(self):
            try:
                print("🖱️ Preparing physical mouse click sequence...")
                wait = WebDriverWait(self.driver, 10)
                
                # 1. Locate the pill
                btn = wait.until(EC.presence_of_element_located(
                    (By.XPATH, "//*[contains(text(), 'Show all reviews')]")
                ))

                # 2. Prepare the sequence
                # We scroll it precisely into the viewport first
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                time.sleep(0.5)

                # 3. Use ActionChains to mimic a human mouse
                # This is the closest we can get to a real user click
                actions = ActionChains(self.driver)
                actions.move_to_element(btn) \
                    .click_and_hold(btn) \
                    .pause(0.5) \
                    .release(btn) \
                    .perform()
                
                print("✅ Mouse sequence performed.")

                # 4. Check for reaction
                # We wait for EITHER a new tab OR a URL update
                start = time.time()
                while time.time() - start < 5:
                    # Check for new window
                    if len(self.driver.window_handles) > 1:
                        for handle in self.driver.window_handles:
                            if handle != self.driver.current_window_handle:
                                self.driver.switch_to.window(handle)
                                print("🚀 New window opened.")
                                return
                    # Check for same-page navigation
                    if "product-reviews" in self.driver.current_url:
                        print("🚀 Page navigated in same window.")
                        return
                    time.sleep(2)
                
                print("⚠️ Clicked, but no navigation triggered.")

            except Exception as e:
                print(f"❌ Error during mouse click: {e}")



    def scroll_reviews(self):
        last_count = 0
        review_html_list = []
        
        try:
            while True:
                # Find the review elements
                reviews = self.driver.find_elements(By.CSS_SELECTOR, "div.css-146c3p1")

                if len(reviews) == last_count:
                    break

                last_count = len(reviews)
                last_review = reviews[-1]

                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});", last_review
                )

                review_html_list.append(self.driver.page_source)
                time.sleep(3)

        except Exception as e:
            print(f"⚠️ Scrolling stopped early: {e}")
        
        # Ensures we return the best possible page source even if scrolling failed
        self.review_html = review_html_list[-1] if review_html_list else self.driver.page_source
        return self.review_html
    
    def quit(self):
        if self.driver:
            self.driver.quit()




# 🔹 PARSER CLASS
class FlipkartParser:


    def extract_rating_distribution(self, soup):

        rating_dict = {}

        # 🔥 Step 1: find all star symbols
        stars = soup.find_all(string="★")

        for star_tag in stars:

            try:
                # 🔥 go to row container
                row = star_tag.find_parent("div")

                texts = [t.get_text(strip=True) for t in row.find_all("div")]

                # Example: ['5', '★', '', '5,137']

                if len(texts) < 2:
                    continue

                star = texts[0]

                # 🔥 find last numeric value
                count = None
                for t in reversed(texts):
                    if re.search(r"\d", t):
                        count = int(re.sub(r"[^\d]", "", t))
                        break

                # ✅ strict validation
                if star in ["1", "2", "3", "4", "5"] and count:
                    rating_dict[f"{star}_star"] = count

            except:
                continue

        return rating_dict

    def parse_main(self, html_m, html_r):

        soup_m = BeautifulSoup(html_m, 'html.parser')
        soup_r = BeautifulSoup(html_r, "html.parser")


        title_tag = soup_m.find('h1')
        product_title = title_tag.get_text(strip=True) if title_tag else None

        brand_name = product_title.split()[0] if product_title else None

        # 🔹 CATEGORY
        try:
            category = soup_m.find_all('div', class_="vQDoqR")[2].find('a').get_text(strip=True)
        except:
            category = None

        # 🔹 PRICE (TEXT-BASED, NOT CLASS)
        price_tag = soup_m.find(string=lambda x: x and "₹" in x)
        curr_price = re.sub(r"[^\d]+", "", price_tag) if price_tag else None

        # 🔹 TOTAL RATINGS & REVIEWS (TEXT-BASED)
        total_reviews = None
        total_rating = None

        rating_block = soup_m.find(string=lambda x: x and "ratings" in x.lower())

        if rating_block:
            parts = rating_block.split()
            try:
                total_rating = re.sub(r"[^\d]+", "", parts[0])
                total_reviews = re.sub(r"[^\d]+", "", parts[-2])
            except:
                pass

        # 🔹 OVERALL RATING
        rating = None
        rating_tag = soup_m.find(string=re.compile(r"^\d\.\d$"))
        if rating_tag:
            rating = rating_tag.strip()

        rating_distribution = self.extract_rating_distribution(soup_r)
        print(rating_distribution)

        product_data = {
            "Title": product_title,
            "Brand_name": brand_name,
            "Category": category,
            "Price": curr_price,
            "review_count": total_reviews,
            "rating_count": total_rating,
            "rating": rating,
            "rating_distribution": rating_distribution
            }



        # 🔹 REVIEWS
        review_data = []

        review_spans = soup_r.find_all("span", class_="css-1jxf684")

        review_dates = soup_r.find_all(
            "div",
            class_="css-146c3p1 r-dnmrzs r-1udh08x r-1udbk01 r-3s2u2q r-1iln25a"
        )

        for span, d in zip(review_spans, review_dates):

            try:
                review = span.get_text(strip=True)

                raw_date = d.get_text(strip=True)
                date = re.sub(r"Reviewed.*on\s*", "", raw_date)

                # 🔹 MOVE TO REVIEW CONTAINER
                container = span
                for _ in range(6):
                    container = container.find_parent("div")

                texts = [x.get_text(strip=True) for x in container.find_all("div")]

                rating_val = None
                title = None
                comment = None

                for i, t in enumerate(texts):

                    # ⭐ rating
                    if re.match(r'^\d\.\d$', t):
                        rating_val = t

                        if i + 2 < len(texts):
                            possible_title = texts[i + 2]

                            if possible_title == "•" and i + 3 < len(texts):
                                title = texts[i + 3]
                            else:
                                title = possible_title

                    # 📌 comment
                    elif "Review for:" in t:
                        comment = t

                review_data.append({
                    "rating": rating_val,
                    "title": title,
                    "comment": comment,
                    "review": review,
                    "date": date
                })

            except:
                continue

        return product_data, review_data

# 🔹 CONTROLLER USAGE
def run_scraper(url):
    

    driver = FlipkartDriver()
    parser = FlipkartParser()

    try:
        main_html = driver.open_product(url)

        driver.open_reviews()
        review_html = driver.scroll_reviews()

        product_data, review_data = parser.parse_main(main_html, review_html)

        return product_data, review_data

    finally:
        driver.quit()

def run_driver(url):
    driver = FlipkartDriver()
    main_html = driver.open_product(url)
    driver.open_reviews()
    review_html = driver.scroll_reviews()
    return main_html, review_html    


    

    



