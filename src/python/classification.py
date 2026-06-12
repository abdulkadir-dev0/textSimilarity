import sqlite3
import re
import logging
import sys
import os
from tqdm import tqdm

# Logging yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

class VerseClassifier:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        
        # Tam ve Kesin Medeni Sureler Listesi (28 Adet. Diğerleri Mekki kabul edilecek)
        self.medinan_suras = {
            2, 3, 4, 5, 8, 9, 13, 22, 24, 33, 47, 48, 49, 55, 
            57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 76, 98, 110
        }

        # Genişletilmiş Eski/Arkaik Kelimeler Sözlüğü
        self.archaic_words = {
            "tr": {"ol", "anda", "kim", "içün", "şimdi", "pes", "eyitdi", "dahi", "kangı", "anı", "böylece", "nitekim", "vechiyle", "zira", "tâ", "vech", "müşrik", "münafık", "kafir", "taife", "kavim", "beyan", "nazil", "hüküm", "şol", "kıl"},
            "en": {"thou", "thee", "thine", "ye", "hath", "doth", "shalt", "wilt", "art", "unto", "wherefore", "hither", "thither", "whence", "hence", "thy", "hast", "canst", "dost", "didst", "spake", "begat", "saith", "brethren", "kine", "swine"}
        }

    def get_origin(self, chapter_number):
        """Sure numarasına göre Mekki/Medeni tespiti yapar."""
        return "Medeni" if chapter_number in self.medinan_suras else "Mekki"

    def calculate_archaism_score(self, text, lang):
        """Metindeki arkaik kelime oranını hesaplar."""
        if not text or lang not in self.archaic_words:
            return 0.0
        
        words = re.findall(r'\w+', text.lower())
        if not words:
            return 0.0
        
        archaic_set = self.archaic_words[lang]
        archaic_count = sum(1 for w in words if w in archaic_set)
        
        return archaic_count / len(words)

    def process_classifications(self, batch_size=1000):
        """Tüm paragrafları sınıflandırır ve skorlarını hesaplar."""
        cursor = self.conn.cursor()
        
        # Paragraf, sure no, dil ve eser bilgisini getir
        query = """
            SELECT p.id, p.content, c.chapter_number, t.language, w.name as work_name
            FROM paragraphs p
            JOIN chapters c ON p.chapter_id = c.id
            JOIN translations t ON c.translation_id = t.id
            JOIN works w ON t.work_id = w.id
        """
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        if not rows:
            logger.info("İşlenecek paragraf bulunamadı.")
            return

        logger.info(f"{len(rows)} paragraf analiz ediliyor...")

        for i, (p_id, content, ch_num, lang, work_name) in enumerate(tqdm(rows, desc="Classifying"), 1):
            
            # 1. Mekki/Medeni Tespiti (Sadece Kuran için)
            is_quran = work_name in ["Kuran-ı Kerim", "Quran"]
            if is_quran:
                origin = self.get_origin(ch_num)
                cursor.execute(
                    "INSERT OR IGNORE INTO classifications (paragraph_id, classification_type, label, score) VALUES (?, ?, ?, ?)",
                    (p_id, 'ORIGIN', origin, 0.0)
                )
            
            # 2. Archaism Skoru
            arch_score = self.calculate_archaism_score(content, lang)
            cursor.execute(
                "INSERT OR IGNORE INTO classifications (paragraph_id, classification_type, label, score) VALUES (?, ?, ?, ?)",
                (p_id, 'ARCHAISM', None, arch_score)
            )
            
            # Batch-based commit
            if i % batch_size == 0:
                self.conn.commit()
        
        self.conn.commit()
        logger.info("Sınıflandırma işlemi tamamlandı.")

    def close(self):
        if self.conn:
            self.conn.close()

if __name__ == "__main__":
    db_file = "data/system.db"
    if not os.path.exists(db_file):
        logger.error(f"Veritabanı bulunamadı: {db_file}")
        sys.exit(1)
        
    classifier = VerseClassifier(db_file)
    try:
        classifier.process_classifications()
    finally:
        classifier.close()
