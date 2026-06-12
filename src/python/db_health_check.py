import sqlite3
import os

DB_PATH = os.path.join("data", "system.db")

def check_row_counts(cursor):
    tables = [
        "works", "chapters", "paragraphs", "sentences", "words", 
        "similarities", "paragraph_stats", "entities", "classifications", "dictionary"
    ]
    print("-" * 30)
    print("TABLO SATIR SAYILARI")
    print("-" * 30)
    for table in tables:
        try:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            print(f"{table:15}: {count}")
        except sqlite3.OperationalError:
            print(f"{table:15}: Tablo bulunamadı!")

def check_null_values(cursor):
    print("\n" + "-" * 30)
    print("NULL DEĞER KONTROLÜ (words)")
    print("-" * 30)
    cursor.execute("SELECT COUNT(*) FROM words WHERE lemma IS NULL OR pos_tag IS NULL")
    null_count = cursor.fetchone()[0]
    print(f"Lemma veya pos_tag NULL olan kayıt sayısı: {null_count}")

def check_duplicates(cursor):
    print("\n" + "-" * 30)
    print("MÜKERRER KAYIT KONTROLÜ (similarities)")
    print("-" * 30)
    query = """
    SELECT source_item_id, target_item_id, score_type, COUNT(*) as count
    FROM similarities
    GROUP BY source_item_id, target_item_id, score_type
    HAVING count > 1
    """
    cursor.execute(query)
    duplicates = cursor.fetchall()
    total_duplicates = sum(d[3] - 1 for d in duplicates)
    print(f"Toplam mükerrer (fazlalık) kayıt sayısı: {total_duplicates}")
    return duplicates

def cleanup_duplicates(conn, cursor):
    print("\n" + "-" * 30)
    print("TEMİZLEME İŞLEMİ (similarities)")
    print("-" * 30)
    
    # Her mükerrer grup için en küçük rowid'yi tutup diğerlerini siliyoruz
    cleanup_query = """
    DELETE FROM similarities
    WHERE rowid NOT IN (
        SELECT MIN(rowid)
        FROM similarities
        GROUP BY source_item_id, target_item_id, score_type
    )
    """
    try:
        cursor.execute(cleanup_query)
        deleted_count = conn.total_changes
        conn.commit()
        print(f"Başarıyla silinen mükerrer kayıt sayısı: {deleted_count}")
    except Exception as e:
        print(f"Temizleme sırasında hata oluştu: {e}")

def main():
    if not os.path.exists(DB_PATH):
        print(f"Hata: {DB_PATH} bulunamadı!")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    check_row_counts(cursor)
    check_null_values(cursor)
    duplicates = check_duplicates(cursor)

    if duplicates:
        cleanup_duplicates(conn, cursor)
    else:
        print("\nMükerrer kayıt bulunmadı, temizleme gerekmiyor.")

    conn.close()

if __name__ == "__main__":
    main()
