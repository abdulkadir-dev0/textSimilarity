import sqlite3
import torch
import torch.nn.functional as F
import logging
import sys
import os
from sentence_transformers import SentenceTransformer, util
from tqdm import tqdm

# Logging yapılandırması - Enterprise seviyesi için daha detaylı
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

class BertSimilarityEngine:
    def __init__(self, db_path=None, model_name='paraphrase-multilingual-MiniLM-L12-v2'):
        self.db_path = db_path or os.path.join("data", "system.db")
        self.model_name = model_name
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        
        logger.info(f"Model yükleniyor: {self.model_name} (Sistem: {self.device})")
        self.model = SentenceTransformer(self.model_name, device=self.device)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_sim_fast_lookup ON similarities(score_type, source_item_id, target_item_id)")
        self.conn.commit()

    def fetch_inter_pairs(self, batch_size=256):
        """
        Idempotency & Resume Mantığı: 
        Farklı çevirmenlerin AYNI ayetleri.
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT MAX(id) FROM paragraphs")
        row = cursor.fetchone()
        max_id = row[0] if row and row[0] is not None else 0

        query = """
            SELECT p1.id as id1, p2.id as id2, p1.content as c1, p2.content as c2 
            FROM paragraphs p1 
            JOIN chapters c1 ON p1.chapter_id = c1.id 
            JOIN translations t1 ON c1.translation_id = t1.id 
            JOIN chapters c2 ON c1.chapter_number = c2.chapter_number
            JOIN translations t2 ON c2.translation_id = t2.id 
            JOIN paragraphs p2 ON p2.chapter_id = c2.id AND p1.paragraph_number = p2.paragraph_number
            WHERE t1.work_id = t2.work_id 
            AND t1.language = t2.language 
            AND t1.id < t2.id 
            AND p1.id >= ? AND p1.id < ?
            AND NOT EXISTS (SELECT 1 FROM similarities s WHERE s.source_item_id = p1.id AND s.target_item_id = p2.id AND s.score_type = 'BERT-INTER')
        """
        batch = []
        for current_p1 in range(0, max_id + 1, 1000):
            cursor.execute(query, (current_p1, current_p1 + 1000))
            rows = cursor.fetchall()
            if rows:
                batch.extend(rows)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
                
        if batch:
            yield batch

    def fetch_intra_pairs(self, batch_size=256):
        """
        Idempotency & Resume Mantığı: 
        AYNI çevirmenin farklı ayetleri (Sure İçi).
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT MAX(id) FROM paragraphs")
        row = cursor.fetchone()
        max_id = row[0] if row and row[0] is not None else 0

        query = """
            SELECT p1.id as id1, p2.id as id2, p1.content as c1, p2.content as c2 
            FROM paragraphs p1 
            JOIN chapters c1 ON p1.chapter_id = c1.id 
            JOIN translations t1 ON c1.translation_id = t1.id 
            JOIN chapters c2 ON c1.chapter_number = c2.chapter_number
            JOIN translations t2 ON c2.translation_id = t2.id 
            JOIN paragraphs p2 ON p2.chapter_id = c2.id
            WHERE t1.work_id = t2.work_id 
            AND t1.id = t2.id 
            AND p1.id < p2.id
            AND p1.id >= ? AND p1.id < ?
            AND NOT EXISTS (SELECT 1 FROM similarities s WHERE s.source_item_id = p1.id AND s.target_item_id = p2.id AND s.score_type = 'BERT-INTRA')
        """
        batch = []
        for current_p1 in range(0, max_id + 1, 1000):
            cursor.execute(query, (current_p1, current_p1 + 1000))
            rows = cursor.fetchall()
            if rows:
                batch.extend(rows)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
                
        if batch:
            yield batch

    def run_analysis(self, fetch_generator, score_type, batch_size=256):
        """
        PyTorch Batch Optimizasyonu:
        Tüm batch'i modele tek seferde vererek GPU/CPU paralelizminden faydalanır.
        """
        logger.info(f"{score_type} Semantik Analiz başlatılıyor...")
        
        batch_idx = 0
        for batch in fetch_generator:
            batch_idx += 1
            logger.info(f"Batch #{batch_idx} işleniyor (Boyut: {len(batch)})")
            
            p1_ids = [row[0] for row in batch]
            p2_ids = [row[1] for row in batch]
            texts1 = [row[2] for row in batch]
            texts2 = [row[3] for row in batch]
            
            # 1. KRİTİK OPTİMİZASYON: Toplu Encoding (Parallel Processing)
            # convert_to_tensor=True ile direkt tensor olarak alıyoruz
            embeddings1 = self.model.encode(texts1, convert_to_tensor=True, show_progress_bar=False)
            embeddings2 = self.model.encode(texts2, convert_to_tensor=True, show_progress_bar=False)
            
            # 2. KRİTİK OPTİMİZASYON: Direkt Eşleşmeli Kosinüs Benzerliği (Vektörel)
            # util.cos_sim NxM matris hesaplar. Biz sadece karşılıklı elemanların (1-1) benzerliğini istiyoruz.
            # torch.nn.functional.cosine_similarity(A, B) N adet sonuç döner.
            cosine_scores = F.cosine_similarity(embeddings1, embeddings2)
            
            cursor = self.conn.cursor()
            results = []
            for i in range(len(batch)):
                # cosine_scores[i] -> i. metin çifti arasındaki karşılıklı benzerlik
                score = float(cosine_scores[i])
                results.append(('PARAGRAPH', p1_ids[i], p2_ids[i], score_type, score))
            
            # 3. IDEMPOTENCY: INSERT OR IGNORE ve Bulk Insert
            cursor.executemany("""
                INSERT OR IGNORE INTO similarities (level, source_item_id, target_item_id, score_type, score)
                VALUES (?, ?, ?, ?, ?)
            """, results)
            
            self.conn.commit()
            logger.info(f"Batch #{batch_idx} ({score_type}) veritabanına kaydedildi.")

        logger.info(f"{score_type} Analizi başarıyla tamamlandı (İşlenecek yeni veri kalmadı).")

    def close(self):
        if self.conn:
            self.conn.close()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Enterprise BERT Similarity Engine")
    parser.add_argument("--batch", type=int, default=256, help="İşleme batch boyutu (VRAM'e göre ayarlayın)")
    parser.add_argument("--db", type=str, default=None, help="Veritabanı yolu")
    
    args = parser.parse_args()
    
    engine = BertSimilarityEngine(db_path=args.db)
    try:
        engine.run_analysis(engine.fetch_inter_pairs(args.batch), 'BERT-INTER', args.batch)
        engine.run_analysis(engine.fetch_intra_pairs(args.batch), 'BERT-INTRA', args.batch)
    except KeyboardInterrupt:
        logger.info("Kullanıcı tarafından durduruldu.")
    except Exception as e:
        logger.error(f"Kritik hata: {e}")
    finally:
        engine.close()
