import sqlite3
import os
import logging
import sys
import xml.etree.ElementTree as ET
import re
from tqdm import tqdm

# Logging yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class DataIngestor:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = self.connect_db()
        self.initialize_schema()
        
    def connect_db(self):
        """SQLite veritabanına bağlanır."""
        try:
            conn = sqlite3.connect(self.db_path)
            logger.info(f"Veritabanına bağlanıldı: {self.db_path}")
            return conn
        except sqlite3.Error as e:
            logger.error(f"Veritabanı bağlantı hatası: {e}")
            sys.exit(1)

    def initialize_schema(self):
        """Eksik tabloları kontrol eder ve yoksa schema.sql'den otomatik oluşturur."""
        cursor = self.conn.cursor()
        # works tablosu var mı diye kontrol ediyoruz
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='works'")
        if not cursor.fetchone():
            logger.info("Tablolar bulunamadı. schema.sql dosyası okunarak tablolar oluşturuluyor...")
            try:
                with open('data/schema.sql', 'r', encoding='utf-8') as f:
                    schema_script = f.read()
                    cursor.executescript(schema_script)
                self.conn.commit()
                logger.info("Harika! Tüm tablolar başarıyla oluşturuldu.")
            except FileNotFoundError:
                logger.error("HATA: data/schema.sql dosyası bulunamadı. Klasör yapısını kontrol et.")
                sys.exit(1)

    def extract_footnotes(self, text):
        """Metindeki dipnotları ([1], (*), (1) vb.) ayıklar ve temizlenmiş metni döner."""
        # Regex paternleri: [1], (1), (*), {1}
        patterns = [
            r'\[\d+\]',
            r'\(\d+\)',
            r'\(\*\)',
            r'\{\d+\}'
        ]
        
        extracted_footnotes = []
        clean_text = text
        
        for pattern in patterns:
            matches = re.findall(pattern, clean_text)
            for match in matches:
                extracted_footnotes.append(match)
                clean_text = clean_text.replace(match, "").strip()
        
        # Fazla boşlukları temizle
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        return clean_text, extracted_footnotes

    def initialize_work(self, work_name="Kuran-ı Kerim"):
        """Eser kaydını oluşturur veya mevcut olanın ID'sini döner."""
        cursor = self.conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO works (name) VALUES (?)", (work_name,))
        self.conn.commit()
        cursor.execute("SELECT id FROM works WHERE name = ?", (work_name,))
        return cursor.fetchone()[0]

    def add_translation(self, work_id, language, author, year=None):
        """Çeviri kaydını oluşturur veya mevcut olanın ID'sini döner."""
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO translations (work_id, language, author, publication_year) VALUES (?, ?, ?, ?)",
            (work_id, language, author, year)
        )
        self.conn.commit()
        cursor.execute(
            "SELECT id FROM translations WHERE work_id = ? AND author = ? AND language = ?",
            (work_id, author, language)
        )
        return cursor.fetchone()[0]

    def get_or_create_chapter(self, translation_id, chapter_no, chapter_title=None):
        """Chapter (Sure/Bölüm) ID'sini döner, yoksa oluşturur."""
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO chapters (translation_id, chapter_number, title) VALUES (?, ?, ?)",
            (translation_id, chapter_no, chapter_title)
        )
        cursor.execute(
            "SELECT id FROM chapters WHERE translation_id = ? AND chapter_number = ?",
            (translation_id, chapter_no)
        )
        return cursor.fetchone()[0]

    def ingest_txt_file(self, file_path, translation_id):
        """Tanzil.net TXT formatındaki dosyayı parse eder."""
        cursor = self.conn.cursor()
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = [l.strip() for l in f if l.strip() and not l.strip().startswith('#')]
            
            for line in tqdm(lines, desc=f"TXT İşleniyor: {os.path.basename(file_path)}", leave=False):
                parts = line.split('|')
                if len(parts) < 3: continue
                
                chapter_no = int(parts[0])
                verse_no = int(parts[1])
                raw_content = parts[2]
                
                chapter_id = self.get_or_create_chapter(translation_id, chapter_no)
                
                # Dipnot Ayıklama
                clean_content, footnotes = self.extract_footnotes(raw_content)

                cursor.execute(
                    "INSERT OR IGNORE INTO paragraphs (chapter_id, paragraph_number, content) VALUES (?, ?, ?)",
                    (chapter_id, verse_no, clean_content)
                )
                
                cursor.execute(
                    "SELECT id FROM paragraphs WHERE chapter_id = ? AND paragraph_number = ?",
                    (chapter_id, verse_no)
                )
                paragraph_id = cursor.fetchone()[0]
                
                # Dipnotları Kaydet (Idempotent: INSERT OR IGNORE)
                for fn in footnotes:
                    cursor.execute(
                        "INSERT OR IGNORE INTO footnotes (paragraph_id, footnote_text, marker) VALUES (?, ?, ?)",
                        (paragraph_id, fn, fn)
                    )
                    
            self.conn.commit()
            logger.info(f"TXT aktarımı tamamlandı: {os.path.basename(file_path)}")
        except Exception as e:
            logger.error(f"TXT aktarım hatası ({file_path}): {e}")
            self.conn.rollback()

    def ingest_xml_file(self, file_path, translation_id):
        """Tanzil.net XML formatındaki dosyayı parse eder."""
        cursor = self.conn.cursor()
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content_str = f.read()
            
            # Yorum satırlarını temizle
            content_str = re.sub(r'', '', content_str, flags=re.DOTALL)
            root = ET.fromstring(content_str)
            
            suras = root.findall('.//sura')
            for sura in tqdm(suras, desc=f"XML İşleniyor: {os.path.basename(file_path)}", leave=False):
                chapter_no = int(sura.get('index'))
                chapter_name = sura.get('name')
                
                chapter_id = self.get_or_create_chapter(translation_id, chapter_no, chapter_name)
                
                for aya in sura.findall('aya'):
                    verse_no = int(aya.get('index'))
                    raw_content = aya.get('text')
                    
                    # Dipnot Ayıklama
                    clean_content, footnotes = self.extract_footnotes(raw_content)

                    cursor.execute(
                        "INSERT OR IGNORE INTO paragraphs (chapter_id, paragraph_number, content) VALUES (?, ?, ?)",
                        (chapter_id, verse_no, clean_content)
                    )
                    
                    cursor.execute(
                        "SELECT id FROM paragraphs WHERE chapter_id = ? AND paragraph_number = ?",
                        (chapter_id, verse_no)
                    )
                    paragraph_id = cursor.fetchone()[0]
                    
                    # Dipnotları Kaydet (Idempotent: INSERT OR IGNORE)
                    for fn in footnotes:
                        cursor.execute(
                            "INSERT OR IGNORE INTO footnotes (paragraph_id, footnote_text, marker) VALUES (?, ?, ?)",
                            (paragraph_id, fn, fn)
                        )
            
            self.conn.commit()
            logger.info(f"XML aktarımı tamamlandı: {os.path.basename(file_path)}")
        except Exception as e:
            logger.error(f"XML aktarım hatası ({file_path}): {e}")
            self.conn.rollback()

    def process_directory(self, raw_dir):
        """Dizindeki tüm .txt ve .xml dosyalarını işler."""
        if not os.path.exists(raw_dir):
            logger.error(f"Klasör bulunamadı: {raw_dir}")
            return

        work_id = self.initialize_work("Kuran-ı Kerim")
        files = [f for f in os.listdir(raw_dir) if f.endswith(('.txt', '.xml'))]
        
        for filename in tqdm(files, desc="Genel İlerleme (Dosyalar)"):
            file_path = os.path.join(raw_dir, filename)
            
            parts = filename.split('.')
            lang = parts[0] if len(parts) > 1 else "unknown"
            author = parts[1] if len(parts) > 2 else filename
            
            if filename.endswith('.txt'):
                trans_id = self.add_translation(work_id, lang, author)
                self.ingest_txt_file(file_path, trans_id)
            elif filename.endswith('.xml'):
                trans_id = self.add_translation(work_id, lang, author)
                self.ingest_xml_file(file_path, trans_id)

    def close(self):
        if self.conn:
            self.conn.close()

if __name__ == "__main__":
    db = "data/system.db"
    raw = "data/raw"
    
    ingestor = DataIngestor(db)
    logger.info("Toplu aktarım başlatılıyor...")
    ingestor.process_directory(raw)
    ingestor.close()
    logger.info("Tüm işlemler bitti.")
