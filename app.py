from flask import Flask, jsonify, request, render_template_string
from flask_cors import CORS
import sqlite3
from datetime import datetime, timedelta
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

# Demo veri oluşturma fonksiyonu
def generate_demo_listings(brand='Renault', model='Clio', year=2010, ref_price=400000):
    """
    Test amaçlı demo ilanlar oluşturur
    """
    cities = ['İstanbul', 'Ankara', 'İzmir', 'Bursa', 'Antalya']
    colors = ['Beyaz', 'Gri', 'Siyah', 'Kırmızı', 'Mavi']
    
    listings = []
    
    # Referans fiyatın etrafında ilanlar oluştur
    for i in range(30):
        # Fiyat varyasyonu: bazıları ucuz, bazıları pahalı
        price_variation = random.uniform(-0.25, 0.35)  # -25% ile +35% arası
        price = int(ref_price * (1 + price_variation))
        
        # KM varyasyonu
        km = random.randint(30000, 120000)
        
        # Şehir ve renk
        city = random.choice(cities)
        color = random.choice(colors)
        
        listing = {
            'id': f'demo_{i+1}',
            'title': f'{year} Model {brand} {model} {color}',
            'brand': brand,
            'model': model,
            'year': year,
            'km': km,
            'price': price,
            'city': city,
            'url': f'https://www.sahibinden.com/ilan/vasita-otomobil-{brand.lower()}-{model.lower()}-demo-{i+1}',
            'date_added': (datetime.now() - timedelta(days=random.randint(0, 30))).isoformat()
        }
        
        listings.append(listing)
    
    return listings

# Veritabanına kaydetme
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

# API Endpoints

@app.route('/')
def home():
    html = '''
    <!DOCTYPE html>
    <html lang="tr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Sahibinden Fiyat Takip - Demo</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
            .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                     color: white; padding: 30px; border-radius: 10px; margin-bottom: 30px; }
            .demo-badge { 
                display: inline-block; 
                background: rgba(255,255,255,0.2); 
                padding: 5px 15px; 
                border-radius: 20px; 
                font-size: 14px; 
                margin-top: 10px; 
            }
            .search-box { background: white; padding: 25px; border-radius: 10px; 
                         box-shadow: 0 2px 10px rgba(0,0,0,0.1); margin-bottom: 20px; }
            .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; }
            .form-group { margin-bottom: 15px; }
            label { display: block; margin-bottom: 5px; font-weight: 600; color: #333; }
            input, select { width: 100%; padding: 12px; border: 1px solid #ddd; 
                           border-radius: 5px; font-size: 14px; }
            button { background: #667eea; color: white; padding: 12px 30px; 
                    border: none; border-radius: 5px; cursor: pointer; font-size: 16px; 
                    width: 100%; margin-top: 10px; }
            button:hover { background: #5568d3; }
            .results { background: white; padding: 20px; border-radius: 10px; 
                      box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
            .listing-card { border: 1px solid #e0e0e0; padding: 15px; margin: 10px 0; 
                           border-radius: 8px; transition: all 0.2s; }
            .listing-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
            .price { font-size: 24px; font-weight: bold; color: #667eea; margin: 10px 0; }
            .below-average { background: linear-gradient(to right, #e8f5e9 0%, #ffffff 100%); 
                            border-left: 4px solid #4caf50; }
            .savings { 
                background: #4caf50; 
                color: white; 
                padding: 5px 10px; 
                border-radius: 5px; 
                display: inline-block; 
                font-size: 14px; 
                font-weight: bold; 
            }
            .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); 
                    gap: 20px; margin: 20px 0; }
            .stat-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                        color: white; padding: 20px; border-radius: 8px; text-align: center; }
            .stat-value { font-size: 36px; font-weight: bold; margin: 10px 0; }
            .stat-label { font-size: 14px; opacity: 0.9; }
            .loading { display: none; text-align: center; padding: 20px; }
            .spinner { border: 4px solid #f3f3f3; border-top: 4px solid #667eea; 
                      border-radius: 50%; width: 40px; height: 40px; animation: spin 1s linear infinite; 
                      margin: 20px auto; }
            @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
            .info-box { 
                background: #fff3cd; 
                border-left: 4px solid #ffc107; 
                padding: 15px; 
                margin-bottom: 20px; 
                border-radius: 5px; 
            }
            .listing-details { font-size: 14px; color: #666; margin: 10px 0; }
            .listing-details span { margin-right: 15px; }
            a { color: #667eea; text-decoration: none; font-weight: 600; }
            a:hover { text-decoration: underline; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🚗 Sahibinden Fiyat Takip Sistemi</h1>
                <p>Piyasa ortalamasının altındaki ilanları bulun!</p>
                <span class="demo-badge">📊 DEMO MODU - Test Verileri Kullanılıyor</span>
            </div>
            
            <div class="info-box">
                <strong>ℹ️ Demo Modu:</strong> Bu sürüm test verileri ile çalışmaktadır. 
                Gerçek Sahibinden.com verilerini çekmek için Selenium veya API entegrasyonu gereklidir.
                Şu an rastgele oluşturulmuş 30 ilan üzerinden analiz yapılmaktadır.
            </div>
            
            <div class="search-box">
                <h2>🔍 Arama Kriterleri</h2>
                <div class="form-grid">
                    <div class="form-group">
                        <label>Marka:</label>
                        <input type="text" id="brand" placeholder="Örn: Renault" value="Renault">
                    </div>
                    <div class="form-group">
                        <label>Model:</label>
                        <input type="text" id="model" placeholder="Örn: Clio" value="Clio">
                    </div>
                    <div class="form-group">
                        <label>Yıl:</label>
                        <input type="number" id="year" placeholder="Örn: 2010" value="2010">
                    </div>
                    <div class="form-group">
                        <label>Maksimum KM:</label>
                        <input type="number" id="maxKm" placeholder="Örn: 60000" value="80000">
                    </div>
                    <div class="form-group">
                        <label>Referans Fiyat (TL):</label>
                        <input type="number" id="refPrice" placeholder="Örn: 400000" value="400000">
                    </div>
                </div>
                <button onclick="searchListings()">🔍 Analiz Et ve Uygun İlanları Göster</button>
            </div>
            
            <div class="loading" id="loading">
                <div class="spinner"></div>
                <p>İlanlar oluşturuluyor ve analiz ediliyor...</p>
            </div>
            
            <div class="results" id="results" style="display: none;">
                <h2>📊 Analiz Sonuçları</h2>
                <div class="stats" id="stats"></div>
                <div id="listings"></div>
            </div>
        </div>
        
        <script>
            async function searchListings() {
                const loading = document.getElementById('loading');
                const results = document.getElementById('results');
                
                loading.style.display = 'block';
                results.style.display = 'none';
                
                const params = {
                    brand: document.getElementById('brand').value,
                    model: document.getElementById('model').value,
                    year: parseInt(document.getElementById('year').value),
                    maxKm: parseInt(document.getElementById('maxKm').value),
                    refPrice: parseInt(document.getElementById('refPrice').value)
                };
                
                try {
                    // Demo ilanları oluştur ve analiz et
                    const response = await fetch('/api/analyze', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify(params)
                    });
                    
                    const data = await response.json();
                    displayResults(data, params);
                } catch (error) {
                    alert('Bir hata oluştu: ' + error.message);
                } finally {
                    loading.style.display = 'none';
                }
            }
            
            function displayResults(data, params) {
                const results = document.getElementById('results');
                const stats = document.getElementById('stats');
                const listings = document.getElementById('listings');
                
                results.style.display = 'block';
                
                // İstatistikler
                stats.innerHTML = `
                    <div class="stat-card">
                        <div class="stat-label">Toplam İlan</div>
                        <div class="stat-value">${data.total_listings}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Uygun İlan</div>
                        <div class="stat-value">${data.below_average_count}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Ortalama Fiyat</div>
                        <div class="stat-value">${data.average_price.toLocaleString('tr-TR')} ₺</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">En Ucuz İlan</div>
                        <div class="stat-value">${data.min_price.toLocaleString('tr-TR')} ₺</div>
                    </div>
                `;
                
                // İlanlar
                listings.innerHTML = '<h3 style="margin: 20px 0;">💰 Referans Fiyatın Altındaki İlanlar</h3>';
                
                if (data.below_average_listings.length === 0) {
                    listings.innerHTML += '<p style="text-align: center; padding: 40px; color: #999;">Kriterlere uygun ilan bulunamadı. Referans fiyatı artırmayı deneyin.</p>';
                } else {
                    data.below_average_listings.forEach((listing, index) => {
                        const savings = params.refPrice - listing.price;
                        const savingsPercent = ((savings / params.refPrice) * 100).toFixed(1);
                        
                        const card = document.createElement('div');
                        card.className = 'listing-card below-average';
                        card.innerHTML = `
                            <div style="display: flex; justify-content: space-between; align-items: start;">
                                <div>
                                    <h3 style="margin-bottom: 5px;">🚗 ${listing.title}</h3>
                                    <div class="listing-details">
                                        <span>📅 ${listing.year}</span>
                                        <span>🛣️ ${listing.km.toLocaleString('tr-TR')} KM</span>
                                        <span>📍 ${listing.city}</span>
                                    </div>
                                </div>
                                <div style="text-align: right;">
                                    <div class="price">${listing.price.toLocaleString('tr-TR')} ₺</div>
                                    <span class="savings">%${savingsPercent} ucuz - ${savings.toLocaleString('tr-TR')} ₺ tasarruf</span>
                                </div>
                            </div>
                            <div style="margin-top: 15px; padding-top: 15px; border-top: 1px solid #e0e0e0;">
                                <a href="${listing.url}" target="_blank">İlanı Görüntüle →</a>
                            </div>
                        `;
                        listings.appendChild(card);
                    });
                }
            }
            
            // Sayfa yüklendiğinde otomatik arama yap
            window.onload = () => {
                setTimeout(() => searchListings(), 500);
            };
        </script>
    </body>
    </html>
    '''
    return render_template_string(html)

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.json
    
    # Demo ilanları oluştur
    brand = data.get('brand', 'Renault')
    model = data.get('model', 'Clio')
    year = data.get('year', 2010)
    ref_price = data.get('refPrice', 400000)
    max_km = data.get('maxKm', 100000)
    
    listings = generate_demo_listings(brand, model, year, ref_price)
    
    # KM filtrelemesi
    filtered_listings = [l for l in listings if l['km'] <= max_km]
    
    # Veritabanına kaydet
    save_listings(filtered_listings)
    
    if not filtered_listings:
        return jsonify({
            'total_listings': 0,
            'average_price': 0,
            'min_price': 0,
            'below_average_count': 0,
            'below_average_listings': []
        })
    
    # Fiyat analizi
    prices = [l['price'] for l in filtered_listings]
    avg_price = sum(prices) // len(prices)
    min_price = min(prices)
    
    # Referans fiyatın altındaki ilanlar
    below_avg = [l for l in filtered_listings if l['price'] < ref_price]
    below_avg.sort(key=lambda x: x['price'])
    
    return jsonify({
        'total_listings': len(filtered_listings),
        'average_price': avg_price,
        'min_price': min_price,
        'below_average_count': len(below_avg),
        'below_average_listings': below_avg
    })

if __name__ == '__main__':
    print("🚀 Sunucu başlatılıyor...")
    print("📱 Tarayıcınızda http://localhost:5000 adresini açın")
    print("📊 Demo modu: Test verileri ile çalışıyor")
    app.run(debug=True, port=5000)