from flask import Flask, jsonify, request, render_template_string
from flask_cors import CORS
import sqlite3
from datetime import timedelta
import time
import requests
import sqlite3
import threading
import random
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

app = Flask(__name__)
CORS(app)

# Veritabanı başlatma
def init_db():
    conn = sqlite3.connect('listings.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS vehicles
                 (id TEXT PRIMARY KEY,
                  title TEXT,
                  brand TEXT,
                  model TEXT,
                  year INTEGER,
                  km INTEGER,
                  price INTEGER,
                  city TEXT,
                  url TEXT,
                  date_added TEXT)''')
    
    conn.commit()
    conn.close()

init_db()

# Gerçek veri çekme fonksiyonu
def get_real_listings(brand, model, year, max_km):
    """
    Selenium ve BeautifulSoup kullanarak Sahibinden.com'dan gerçek verileri çeker
    Piyasa analizi için tüm ilanları (belirli limit dahilinde) getirmeye çalışır
    """
    options = Options()
    # options.add_argument('--headless')  # Görsel debug için kapattık
    options.add_argument('--start-maximized')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    # Bot tespiti önleme (Stealth mode)
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.212 Safari/537.36")
    
    # WebDriver kurulumu
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # navigator.webdriver = undefined yapalım
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    listings = []
    
    try:
        # 1. Önce anasayfaya git
        print("Anasayfaya gidiliyor...")
        driver.get("https://www.sahibinden.com")
        time.sleep(5)
        
        # Pop-up kapatma denemesi
        try:
            # Yaygın çerez/popup kapatma butonları
            bs = driver.find_elements(By.XPATH, "//button[contains(text(), 'Kabul Et') or contains(text(), 'Tamam') or @id='onetrust-accept-btn-handler']")
            for b in bs:
                if b.is_displayed():
                    b.click()
                    time.sleep(1)
        except:
            pass

        # 3. Arama kutusunu bul ve sorguyu yaz
        try:
            # Arama kutusunu bekle
            search_box = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.ID, "searchText"))
            )
            
            # İnsan gibi yazma
            query = f"{brand} {model} {year}"
            print(f"Aranan terim yazılıyor: {query}")
            
            search_box.clear()
            for char in query:
                search_box.send_keys(char)
                time.sleep(random.uniform(0.1, 0.3)) # Tuşlar arası bekleme
            
            time.sleep(1)
            search_box.send_keys(Keys.RETURN)
            
            print("Enter tuşuna basıldı, sonuçlar bekleniyor...")
            
        except Exception as e:
            print(f"❌ ARAMA KUTUSU HATASI: {e}")
            print("Lütfen açılan pencerede arama işlemini ELLE yapınız.")
            # Hata olsa bile kapanmasın, kullanıcının yapmasını beklesin
            time.sleep(5)

        # Login veya Captcha kontrolü
        time.sleep(5)
        if "login" in driver.current_url or "challenge" in driver.current_url:
             print("⚠️ Doğrulama ekranı tespit edildi! Lütfen müdahale edin.")
             # Kullanıcıya süre tanı (60 sn)
             for i in range(60):
                 if "login" not in driver.current_url and "challenge" not in driver.current_url:
                     break
                 time.sleep(1)

        # Sayfanın yüklenmesini bekle
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "tr.searchResultsItem"))
        )
        
        # HTML içeriğini al ve parse et
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # İlanları bul
        items = soup.select('tr.searchResultsItem[data-id]')
        
        for item in items:
            try:
                # Başlık
                title_elem = item.select_one('td.searchResultsTitleValue a.classifiedTitle')
                title = title_elem.text.strip() if title_elem else "Başlık Yok"
                listing_url = f"https://www.sahibinden.com{title_elem['href']}" if title_elem else "#"
                
                # Fiyat
                price_elem = item.select_one('td.searchResultsPriceValue div.classified-price-container span')
                price_text = price_elem.text.strip().split(' ')[0].replace('.', '') if price_elem else "0"
                price = int(price_text) if price_text.isdigit() else 0
                
                # KM, Yıl, Renk
                attrs = item.select('td.searchResultsAttributeValue')
                
                listing_year = 0
                listing_km = 0
                
                if len(attrs) >= 2:
                    listing_year = int(attrs[0].text.strip())
                    km_text = attrs[1].text.strip().replace('.', '').replace(' ', '')
                    listing_km = int(km_text) if km_text.isdigit() else 0
                
                # Şehir
                city_elem = item.select_one('td.searchResultsLocationValue')
                city = city_elem.text.strip().replace('\n', ' ').replace('  ', ' ') if city_elem else "Belirsiz"
                
                # Tarih
                date_elem = item.select_one('td.searchResultsDateValue')
                date_added = date_elem.text.strip().replace('\n', ' ') if date_elem else "Bilinmiyor"
                
                # KM Filtresi ve Veri Ekleme
                if listing_km <= max_km:
                    listings.append({
                        'id': item.get('data-id'),
                        'title': title,
                        'brand': brand,
                        'model': model,
                        'year': listing_year,
                        'km': listing_km,
                        'price': price,
                        'city': city,
                        'url': listing_url,
                        'date_added': date_added
                    })
                    
            except Exception as e:
                print(f"İlan ayrıştırma hatası: {e}")
                continue
                
    except Exception as e:
        print(f"Scraping hatası: {e}")
    finally:
        driver.quit()
        
    return listings

# Veritabanına kaydetme (Değişiklik yok, aynı kalabilir)
def save_listings(listings):
    conn = sqlite3.connect('listings.db')
    c = conn.cursor()
    for listing in listings:
        try:
            c.execute('''INSERT OR REPLACE INTO vehicles 
                        (id, title, brand, model, year, km, price, city, url, date_added)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                     (listing['id'], listing['title'], listing['brand'], listing['model'],
                      listing['year'], listing['km'], listing['price'], listing['city'],
                      listing['url'], listing['date_added']))
        except Exception as e:
            print(f"Veritabanı hatası: {e}")
    conn.commit()
    conn.close()

@app.route('/')
def home():
    html = '''
    <!DOCTYPE html>
    <html lang="tr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Sahibinden Akıllı Piyasa Analizi</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f0f2f5; }
            .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
            .header { background: linear-gradient(135deg, #0f2027 0%, #203a43 50%, #2c5364 100%); 
                     color: white; padding: 40px; border-radius: 15px; margin-bottom: 30px; text-align: center; }
            .search-box { background: white; padding: 30px; border-radius: 15px; 
                         box-shadow: 0 4px 20px rgba(0,0,0,0.08); margin-bottom: 20px; }
            .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; }
            .form-group { margin-bottom: 10px; }
            label { display: block; margin-bottom: 8px; font-weight: 600; color: #444; }
            input { width: 100%; padding: 12px; border: 2px solid #eee; 
                           border-radius: 8px; font-size: 15px; transition: border 0.3s; }
            input:focus { border-color: #2c5364; outline: none; }
            button { background: #2c5364; color: white; padding: 15px 30px; 
                    border: none; border-radius: 8px; cursor: pointer; font-size: 16px; font-weight: bold;
                    width: 100%; margin-top: 20px; transition: background 0.3s, transform 0.2s; }
            button:hover { background: #203a43; transform: translateY(-2px); }
            
            .results { background: white; padding: 25px; border-radius: 15px; 
                      box-shadow: 0 4px 20px rgba(0,0,0,0.08); display: none; }
            
            .market-summary {
                background: linear-gradient(to right, #f8f9fa, #e9ecef);
                padding: 20px;
                border-radius: 10px;
                margin-bottom: 25px;
                border-left: 5px solid #2c5364;
            }
            .market-price {
                font-size: 32px;
                font-weight: 800;
                color: #2c5364;
            }
            
            .listing-card { border: 1px solid #eee; padding: 20px; margin: 15px 0; 
                           border-radius: 10px; transition: all 0.2s; background: white; }
            .listing-card:hover { transform: translateY(-3px); box-shadow: 0 5px 15px rgba(0,0,0,0.1); }
            .listing-header { display: flex; justify-content: space-between; align-items: start; margin-bottom: 10px; }
            .listing-title { font-size: 18px; font-weight: bold; color: #333; margin: 0; }
            .price { font-size: 24px; font-weight: 700; color: #2c5364; }
            
            .deal-badge { 
                background: #27ae60; color: white; padding: 4px 10px; 
                border-radius: 4px; font-size: 13px; font-weight: bold; margin-left: 10px;
                vertical-align: middle;
            }
            
            .listing-details { font-size: 14px; color: #666; display: flex; gap: 15px; margin-top: 5px; }
            .listing-details span { background: #f8f9fa; padding: 5px 10px; border-radius: 5px; }
            
            .loading { display: none; text-align: center; padding: 40px; }
            .spinner { border: 4px solid #f3f3f3; border-top: 4px solid #2c5364; 
                      border-radius: 50%; width: 50px; height: 50px; animation: spin 1s linear infinite; 
                      margin: 0 auto 20px; }
            @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
            
            a.view-btn { 
                display: inline-block; text-decoration: none; color: #2c5364; 
                font-weight: 600; margin-top: 15px; border-bottom: 2px solid transparent; 
                transition: border 0.2s;
            }
            a.view-btn:hover { border-bottom-color: #2c5364; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>� Sahibinden Akıllı Piyasa Analizi</h1>
                <p>Otomatik piyasa fiyatı hesaplama ve fırsat yakalama</p>
            </div>
            
            <div class="search-box">
                <div class="form-grid">
                    <div class="form-group">
                        <label>Marka</label>
                        <input type="text" id="brand" placeholder="Örn: Renault" value="Renault">
                    </div>
                    <div class="form-group">
                        <label>Model</label>
                        <input type="text" id="model" placeholder="Örn: Clio" value="Clio">
                    </div>
                    <div class="form-group">
                        <label>Yıl</label>
                        <input type="number" id="year" placeholder="Örn: 2015" value="2015">
                    </div>
                    <div class="form-group">
                        <label>Maksimum KM</label>
                        <input type="number" id="maxKm" placeholder="Örn: 100000" value="100000">
                    </div>
                </div>
                <button onclick="analyzeMarket()">� Piyasayı Analiz Et</button>
            </div>
            
            <div class="loading" id="loading">
                <div class="spinner"></div>
                <h3>Piyasa Verileri Toplanıyor...</h3>
                <p>Bu işlem sırasında açılan pencerede gerekirse <strong>Login</strong> veya <strong>Captcha</strong> işlemlerini yapınız.</p>
            </div>
            
            <div class="results" id="results">
                <div id="marketSummary" class="market-summary"></div>
                <div id="listings"></div>
            </div>
        </div>
        
        <script>
            async function analyzeMarket() {
                const loading = document.getElementById('loading');
                const results = document.getElementById('results');
                
                loading.style.display = 'block';
                results.style.display = 'none';
                
                const params = {
                    brand: document.getElementById('brand').value,
                    model: document.getElementById('model').value,
                    year: parseInt(document.getElementById('year').value),
                    maxKm: parseInt(document.getElementById('maxKm').value)
                };
                
                try {
                    const response = await fetch('/api/analyze', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify(params)
                    });
                    
                    const data = await response.json();
                    displayResults(data);
                } catch (error) {
                    alert('Hata: ' + error.message);
                } finally {
                    loading.style.display = 'none';
                }
            }
            
            function displayResults(data) {
                const results = document.getElementById('results');
                const marketSummary = document.getElementById('marketSummary');
                const listings = document.getElementById('listings');
                
                results.style.display = 'block';
                
                // Piyasa Özeti
                marketSummary.innerHTML = `
                    <div style="font-size: 14px; color: #666;">ANALİZ EDİLEN İLAN SAYISI: <strong>${data.total_listings}</strong></div>
                    <div style="margin-top: 10px;">
                        <span style="font-size: 16px; color: #444;">HESAPLANAN ORTALAMA PİYASA:</span><br>
                        <span class="market-price">${data.average_price.toLocaleString('tr-TR')} ₺</span>
                    </div>
                    <div style="margin-top: 15px; font-size: 14px;">
                        En Düşük: <strong>${data.min_price.toLocaleString('tr-TR')} ₺</strong> | 
                        Fırsat İlanı: <strong>${data.below_average_count} adet</strong>
                    </div>
                `;
                
                // İlanlar
                listings.innerHTML = '<h3 style="margin: 20px 0; color: #2c5364;">� Piyasa Altındaki Fırsatlar</h3>';
                
                if (data.below_average_listings.length === 0) {
                    listings.innerHTML += '<p style="padding: 20px; color: #666;">Tüm ilanlar ortalamanın üzerinde veya veri yetersiz.</p>';
                } else {
                    data.below_average_listings.forEach(listing => {
                        const savings = data.average_price - listing.price;
                        const savingsPercent = ((savings / data.average_price) * 100).toFixed(1);
                        
                        listings.innerHTML += `
                            <div class="listing-card">
                                <div class="listing-header">
                                    <h4 class="listing-title">${listing.title} <span class="deal-badge">%${savingsPercent} Fırsat</span></h4>
                                    <div class="price">${listing.price.toLocaleString('tr-TR')} ₺</div>
                                </div>
                                <div class="listing-details">
                                    <span>📅 ${listing.year}</span>
                                    <span>🛣️ ${listing.km.toLocaleString('tr-TR')} KM</span>
                                    <span>📍 ${listing.city}</span>
                                    <span>🕒 ${listing.date_added}</span>
                                </div>
                                <div style="margin-top: 15px; font-size: 14px; color: #27ae60;">
                                    <strong>${savings.toLocaleString('tr-TR')} ₺</strong> piyasa altı
                                </div>
                                <a href="${listing.url}" target="_blank" class="view-btn">İlanı İncele →</a>
                            </div>
                        `;
                    });
                }
            }
        </script>
    </body>
    </html>
    '''
    return render_template_string(html)

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.json
    
    brand = data.get('brand', 'Renault')
    model = data.get('model', 'Clio')
    year = data.get('year', 2015)
    max_km = data.get('maxKm', 100000)
    
    # 1. Tüm ilanları çek (Fiyat limiti olmadan)
    listings = get_real_listings(brand, model, year, max_km)
    
    # 2. Veritabanına kaydet
    save_listings(listings)
    
    if not listings:
        return jsonify({
            'total_listings': 0,
            'average_price': 0,
            'min_price': 0,
            'below_average_count': 0,
            'below_average_listings': []
        })
    
    # 3. İstatistiksel Hesaplamalar
    prices = [l['price'] for l in listings if l['price'] > 0]
    
    if not prices:
         return jsonify({'total_listings': 0, 'average_price': 0, 'min_price': 0, 'below_average_count': 0, 'below_average_listings': []})

    # Basit ortalama
    avg_price = int(sum(prices) / len(prices))
    min_price = min(prices)
    
    # 4. Ortalamanın altındakileri bul
    below_avg = [l for l in listings if l['price'] > 0 and l['price'] < avg_price]
    below_avg.sort(key=lambda x: x['price'])
    
    return jsonify({
        'total_listings': len(listings),
        'average_price': avg_price,
        'min_price': min_price,
        'below_average_count': len(below_avg),
        'below_average_listings': below_avg
    })

if __name__ == '__main__':
    print("🚀 Sunucu başlatılıyor...")
    print("📱 Tarayıcınızda http://localhost:5000 adresini açın")
    app.run(debug=True, port=5000)