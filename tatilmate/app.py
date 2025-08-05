import streamlit as st
import json
import requests
import os
from dotenv import load_dotenv

# .env'den API anahtarını yükle
load_dotenv()
api_key = os.getenv("GOOGLE_PLACES_API_KEY")

# İl/ilçe verisi (dosyanın var olduğundan emin olun)
try:
    with open("il_ilce_verisi.json", "r", encoding="utf-8") as f:
        il_ilce_verisi = json.load(f)
except FileNotFoundError:
    st.error("il_ilce_verisi.json dosyası bulunamadı.")
    st.stop() # Dosya yoksa uygulamayı durdur

tatil_turleri = ["bungalov", "kamp", "otel", "pansiyon", "dağ evi", "glamping", "tatil köyü"]

def metinden_bilgi_cek(metin, il_ilce_verisi):
    metin = metin.lower()
    yer, tur = None, None
    for il, ilceler in il_ilce_verisi.items():
        if il.lower() in metin:
            yer = il
            break
        for ilce in ilceler:
            if ilce.lower() in metin:
                yer = ilce
                break
        if yer:
            break
    for t in tatil_turleri:
        if t in metin:
            tur = t
            break
    if not tur:
        tur = "tatil yeri"
    return yer, tur

def google_places_ara(api_key, query):
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {"query": query, "key": api_key, "language": "tr"}
    return requests.get(url, params=params).json()

@st.cache_data # Detayları tekrar tekrar çekmemek için cache'e al
def detaylari_getir(place_id):
    url = "https://maps.googleapis.com/maps/api/place/details/json"
    params = {
        "place_id": place_id,
        "fields": "name,rating,formatted_address,formatted_phone_number,reviews,photos,user_ratings_total",
        "key": api_key,
        "language": "tr"
    }
    return requests.get(url, params=params).json()

def foto_url_olustur(photo_reference):
    return f"https://maps.googleapis.com/maps/api/place/photo?maxwidth=400&photoreference={photo_reference}&key={api_key}"

# CSS
st.markdown("""
    <style>
    .review-box {
        background-color: #f3f3f3;
        padding: 8px 12px;
        border-left: 4px solid #4CAF50;
        margin-bottom: 6px;
        border-radius: 6px;
        font-size: 0.9rem;
    }
    .review-box-bad {
        background-color: #fdf2f2;
        padding: 8px 12px;
        border-left: 4px solid #f44336;
        margin-bottom: 6px;
        border-radius: 6px;
        font-size: 0.9rem;
    }
    </style>
""", unsafe_allow_html=True)

st.title("🌍 TatilMate: Yapay Zeka Destekli Tatil Yeri Arama")

user_input = st.text_input("Tatil planınızı yazın", placeholder="Örn: 'Sapanca'da bungalov tatili yapmak istiyorum'")

# --- DEĞİŞİKLİK 1: Session state'i başlangıçta tanımla ---
if 'places' not in st.session_state:
    st.session_state['places'] = []
if 'query' not in st.session_state:
    st.session_state['query'] = ""

if not api_key:
    st.error("❌ API anahtarı eksik. .env dosyasını kontrol edin.")
elif st.button("🔍 Tatil Yeri Bul") and user_input:
    yer, tur = metinden_bilgi_cek(user_input, il_ilce_verisi)
    if not yer:
        st.warning("🌍 Konum belirlenemedi. Lütfen 'Sapanca' gibi bir yer adı yazın.")
        st.session_state['places'] = [] # Yer bulunamazsa eski sonuçları temizle
    else:
        query = f"{yer} {tur}"
        st.session_state['query'] = query # Aramayı session state'e kaydet
        with st.spinner(f"'{query}' için arama yapılıyor..."):
            sonuc = google_places_ara(api_key, query)
            # --- DEĞİŞİKLİK 2: Arama sonuçlarını session state'e kaydet ---
            st.session_state['places'] = sonuc.get("results", [])


# --- DEĞİŞİKLİK 3: GÖSTERİM KISMINI BUTON BLOĞUNUN DIŞINA TAŞI ---
# Bu blok artık her sayfa yenilendiğinde çalışacak ve sonuçlar session_state'de olduğu sürece gösterilecek.
if st.session_state['query']:
    st.subheader(f"✨ Aranan: {st.session_state['query']}")

if not st.session_state['places']:
    if st.session_state['query']: # Sadece arama yapıldıysa bu mesajı göster
        st.info("Bu arama için sonuç bulunamadı.")
else:
    places = st.session_state['places']
    for i, place in enumerate(places):
        place_id = place["place_id"]
        detay_key = f"detay_{place_id}"
        
        # Detay durumunu session_state'de başlat
        if detay_key not in st.session_state:
            st.session_state[detay_key] = False

        st.markdown("### " + place.get('name', 'İsimsiz Yer'))
        st.caption(place.get("formatted_address", "Adres yok"))
        st.write(f"⭐ {place.get('rating', 'N/A')}")

        if "photos" in place and place["photos"]:
            photo_url = foto_url_olustur(place["photos"][0]["photo_reference"])
            st.image(photo_url, use_container_width=True)

        # Butona basıldığında durumu değiştirme. 'on_click' kullanmak daha temiz bir yöntemdir.
        if st.button("📋 Detayları Göster/Gizle", key=f"btn_{place_id}"):
            st.session_state[detay_key] = not st.session_state[detay_key]

        # Duruma göre detayları göster
        if st.session_state[detay_key]:
            with st.spinner("Detaylar yükleniyor..."):
                detay = detaylari_getir(place_id)
                if "result" in detay:
                    d = detay["result"]
                    st.write(f"📞 Telefon: {d.get('formatted_phone_number', 'Yok')}")
                    st.write(f"👥 Değerlendirme: {d.get('user_ratings_total', 0)} kişi")

                    # Ek fotoğraflar
                    photos = d.get("photos", [])
                    if len(photos) > 1:
                        st.markdown("📸 Diğer Fotoğraflar")
                        # Fotoğrafları yan yana göstermek için sütun kullan
                        cols = st.columns(3)
                        for idx, p in enumerate(photos[1:4]):
                            with cols[idx]:
                                st.image(foto_url_olustur(p["photo_reference"]), use_container_width=True)

                    yorumlar = d.get("reviews", [])
                    if yorumlar:
                        # Yorumları rating'e göre sırala (en iyiden en kötüye)
                        yorumlar_sirali = sorted(yorumlar, key=lambda x: x["rating"], reverse=True)

                        st.markdown("#### 👍 En İyi Yorumlar")
                        for y in yorumlar_sirali[:3]:
                            st.markdown(
                                f"<div class='review-box'><b>{y['author_name']}</b> - ⭐ {y['rating']}<br>{y['text']}</div>",
                                unsafe_allow_html=True
                            )

                        st.markdown("#### 👎 En Kötü Yorumlar")
                        # En kötü yorumlar için listeyi tersten al
                        for y in yorumlar_sirali[-3:]:
                            st.markdown(
                                f"<div class='review-box-bad'><b>{y['author_name']}</b> - ⭐ {y['rating']}<br>{y['text']}</div>",
                                unsafe_allow_html=True
                            )
                    else:
                        st.info("Bu mekan için henüz yorum yapılmamış.")
                else:
                    st.error("Detaylar alınamadı.")

        st.markdown("---")