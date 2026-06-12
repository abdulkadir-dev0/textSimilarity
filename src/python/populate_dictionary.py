import sqlite3
import nltk
import requests
import os
import logging
import sys

# Logging yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

DB_PATH = os.path.join("data", "system.db")

def setup_nltk():
    """English word listesi için NLTK verisini indirir."""
    logger.info("NLTK 'words' corpus indiriliyor...")
    nltk.download('words')
    from nltk.corpus import words
    return words.words()

def get_turkish_words():
    """GitHub üzerinden güvenilir bir Türkçe kelime listesi çeker."""
    urls = [
        "https://raw.githubusercontent.com/mertemin/turkish-word-list/master/words.txt",
        "https://raw.githubusercontent.com/bilalozdemir/tr-word-list/master/words_meanings_big.txt"
    ]
    
    for url in urls:
        logger.info(f"Türkçe kelime listesi deneniyor: {url}")
        try:
            response = requests.get(url)
            response.raise_for_status()
            # Kelimeleri satır satır ayır, temizle ve küçük harfe çevir
            # Bazı listelerde kelime yanında anlamı olabilir, split ile sadece ilk kısmı alıyoruz
            words = [w.split()[0].strip().lower() for w in response.text.splitlines() if w.strip()]
            logger.info(f"{len(words)} Türkçe kelime başarıyla indirildi.")
            return words
        except Exception as e:
            logger.warning(f"{url} başarısız oldu: {e}")
            continue
    
    logger.error("Hiçbir Türkçe kelime listesi kaynağına ulaşılamadı.")
    return []

def populate_dictionary():
    if not os.path.exists(DB_PATH):
        logger.error(f"Veritabanı bulunamadı: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. İngilizce Kelimeler (en_dict)
    en_words = setup_nltk()
    logger.info(f"{len(en_words)} İngilizce kelime hazırlanıyor...")
    
    en_data = [(w.lower(), 'en_dict') for w in en_words]
    cursor.executemany("INSERT OR IGNORE INTO dictionary (word, word_type) VALUES (?, ?)", en_data)
    en_added = conn.total_changes
    conn.commit()
    logger.info(f"{en_added} İngilizce kelime veritabanına işlendi.")

    # 2. Türkçe Kelimeler (tr_dict)
    tr_words = get_turkish_words()
    if tr_words:
        tr_data = [(w, 'tr_dict') for w in tr_words]
        cursor.executemany("INSERT OR IGNORE INTO dictionary (word, word_type) VALUES (?, ?)", tr_data)
        tr_added = conn.total_changes - en_added
        conn.commit()
        logger.info(f"{tr_added} Türkçe kelime veritabanına işlendi.")
    else:
        tr_added = 0

    # Final Raporu
    cursor.execute("SELECT word_type, COUNT(*) FROM dictionary GROUP BY word_type")
    stats = cursor.fetchall()
    
    print("\n" + "="*30)
    print("SÖZLÜK POPÜLASYON RAPORU")
    print("="*30)
    for w_type, count in stats:
        print(f"{w_type:10}: {count} kelime")
    print("="*30)

    conn.close()

if __name__ == "__main__":
    populate_dictionary()
