import sqlite3
import spacy
import logging
import sys
from tqdm import tqdm

# Logging yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

class NLPProcessor:
    def __init__(self, db_path):
        self.db_path = db_path
        self.nlp_models = {}
        self.conn = sqlite3.connect(self.db_path)
        logger.info(f"Veritabanına bağlanıldı: {self.db_path}")
        
        # N+1 Query çözüm: Sözlük kelimelerini RAM'e yükle
        self.valid_words = self._load_dictionary_to_ram()

    def _load_dictionary_to_ram(self):
        """Dictionary tablosundaki tüm kelimeleri bir set olarak RAM'e yükler (O(1) erişim)."""
        logger.info("Sözlük RAM'e yükleniyor (Performans Optimizasyonu)...")
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT word FROM dictionary")
            words = {row[0].lower() for row in cursor.fetchall()}
            logger.info(f"{len(words)} kelime sözlükten belleğe alındı.")
            return words
        except sqlite3.OperationalError:
            logger.warning("Dictionary tablosu bulunamadı, sözlük kontrolü devredışı.")
            return set()

    def load_model(self, lang):
        """Dile göre spaCy modelini yükler."""
        if lang in self.nlp_models:
            return self.nlp_models[lang]
        
        # Türkçe için 'tr_core_news_trf', diğerleri için 'en_core_web_sm' varsayılan
        model_name = "tr_core_news_trf" if lang == "tr" else "en_core_web_sm"
        try:
            logger.info(f"Model yükleniyor: {model_name} ({lang})")
            nlp = spacy.load(model_name)
            self.nlp_models[lang] = nlp
            return nlp
        except OSError:
            logger.error(f"Model bulunamadı: {model_name}. Lütfen 'python -m spacy download {model_name}' komutu ile indirin.")
            return None

    def check_dictionary(self, lemma):
        """Lemma'nın sözlükte olup olmadığını RAM üzerinden kontrol eder."""
        return "FOUND" if lemma.lower() in self.valid_words else "NOT_FOUND"

    def process_paragraphs(self, limit=None, batch_size=500):
        """Paragrafları işler: Cümlelere böler, kelimeleri ayrıştırır ve sözlük kontrolü yapar."""
        cursor = self.conn.cursor()
        
        # İşlenecek toplam paragraf sayısını bul (Resume mantığı: sentences tablosunda olmayanlar)
        count_query = "SELECT COUNT(*) FROM paragraphs WHERE id NOT IN (SELECT paragraph_id FROM sentences)"
        cursor.execute(count_query)
        total_remaining = cursor.fetchone()[0]
        
        if total_remaining == 0:
            logger.info("İşlenecek yeni paragraf bulunamadı.")
            return

        total_to_process = min(total_remaining, limit) if limit else total_remaining
        logger.info(f"{total_to_process} paragraf işleniyor (Batch size: {batch_size})...")

        processed_count = 0
        pbar = tqdm(total=total_to_process, desc="NLP Processing")

        while processed_count < total_to_process:
            current_batch_limit = min(batch_size, total_to_process - processed_count)
            
            # Batch seçimi: Performans için JOIN kullanılarak dil bilgisini de alıyoruz
            query = """
                SELECT p.id, p.content, t.language 
                FROM paragraphs p
                JOIN chapters c ON p.chapter_id = c.id
                JOIN translations t ON c.translation_id = t.id
                WHERE p.id NOT IN (SELECT paragraph_id FROM sentences)
                LIMIT ?
            """
            cursor.execute(query, (current_batch_limit,))
            rows = cursor.fetchall()
            
            if not rows:
                break

            for p_id, content, lang in rows:
                nlp = self.load_model(lang)
                if not nlp:
                    continue
                
                doc = nlp(content)
                
                # 1. Cümleleri Kaydet (Idempotent: INSERT OR IGNORE)
                for s_idx, sent in enumerate(doc.sents):
                    cursor.execute(
                        "INSERT OR IGNORE INTO sentences (paragraph_id, sentence_number, content) VALUES (?, ?, ?)",
                        (p_id, s_idx + 1, sent.text)
                    )
                    
                    # sentence_id'yi bul
                    cursor.execute("SELECT id FROM sentences WHERE paragraph_id = ? AND sentence_number = ?", (p_id, s_idx + 1))
                    sentence_id_row = cursor.fetchone()
                    if not sentence_id_row: continue
                    sentence_id = sentence_id_row[0]
                    
                    # 2. Kelimeleri Kaydet (Idempotent: INSERT OR IGNORE)
                    word_records = []
                    for t_idx, token in enumerate(sent):
                        dict_status = self.check_dictionary(token.lemma_)
                        word_records.append((sentence_id, t_idx + 1, token.text, token.lemma_, "", token.pos_, dict_status))
                    
                    if word_records:
                        cursor.executemany(
                            """INSERT OR IGNORE INTO words 
                               (sentence_id, position, raw_text, lemma, stem, pos_tag, dictionary_status) 
                               VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            word_records
                        )
                
                processed_count += 1
                pbar.update(1)

            # Her batch sonunda commit
            self.conn.commit()
            
        pbar.close()

    def close(self):
        if self.conn:
            self.conn.close()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Metin Analizi Sistemi - NLP İşlemci (Rewrite)")
    parser.add_argument("--limit", type=int, help="İşlenecek maksimum paragraf sayısı", default=None)
    parser.add_argument("--batch", type=int, help="Batch boyutu", default=100)
    parser.add_argument("--db", type=str, help="Veritabanı yolu", default="data/system.db")
    
    args = parser.parse_args()
    
    processor = NLPProcessor(args.db)
    try:
        processor.process_paragraphs(limit=args.limit, batch_size=args.batch)
    except KeyboardInterrupt:
        logger.info("İşlem kullanıcı tarafından durduruldu.")
    finally:
        processor.close()
    logger.info("NLP işlemi tamamlandı.")
