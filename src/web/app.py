from flask import Flask, render_template, jsonify, request
import sqlite3
import os
from functools import lru_cache

app = Flask(__name__)

TRANSLATOR_NAMES = {
    "ahmedali": "Ahmed Ali", "ahmedraza": "Ahmed Raza Khan", "arberry": "A. J. Arberry", "daryabadi": "Abdul Majid Daryabadi", 
    "hilali": "Hilali & Khan", "itani": "Talal Itani", "maududi": "Abul A'la Maududi", "mubarakpuri": "Safi-ur-Rahman al-Mubarakpuri", 
    "pickthall": "Marmaduke Pickthall", "qarai": "Ali Quli Qarai", "qaribullah": "Hasan al-Fatih Qaribullah", "sarwar": "Muhammad Sarwar", 
    "shakir": "M. H. Shakir", "transliteration": "Transliteration", "wahiduddin": "Wahiduddin Khan", "yusufali": "Abdullah Yusuf Ali", 
    "ates": "Süleyman Ateş", "bulac": "Ali Bulaç", "diyanet": "Diyanet İşleri", "golpinarli": "Abdulbaki Gölpınarlı", 
    "ozturk": "Yaşar Nuri Öztürk", "vakfi": "Diyanet Vakfı", "yazir": "Elmalılı Hamdi Yazır", "yildirim": "Suat Yıldırım", "yuksel": "Edip Yüksel"
}

SURAH_NAMES = {
    1: "Fatiha", 2: "Bakara", 3: "Âl-i İmrân", 4: "Nisâ", 5: "Mâide", 6: "En'âm", 7: "A'râf", 8: "Enfâl", 9: "Tevbe", 10: "Yûnus", 
    11: "Hûd", 12: "Yûsuf", 13: "Ra'd", 14: "İbrâhîm", 15: "Hicr", 16: "Nahl", 17: "İsrâ", 18: "Kehf", 19: "Meryem", 20: "Tâhâ", 
    21: "Enbiyâ", 22: "Hac", 23: "Mü'minûn", 24: "Nûr", 25: "Furkân", 26: "Şuarâ", 27: "Neml", 28: "Kasas", 29: "Ankebût", 30: "Rûm", 
    31: "Lokmân", 32: "Secde", 33: "Ahzâb", 34: "Sebe'", 35: "Fâtır", 36: "Yâsîn", 37: "Sâffât", 38: "Sâd", 39: "Zümer", 40: "Mü'min", 
    41: "Fussilet", 42: "Şûrâ", 43: "Zuhruf", 44: "Duhân", 45: "Câsiye", 46: "Ahkâf", 47: "Muhammed", 48: "Fetih", 49: "Hucurât", 50: "Kâf", 
    51: "Zâriyât", 52: "Tûr", 53: "Necm", 54: "Kamer", 55: "Rahmân", 56: "Vâkıa", 57: "Hadîd", 58: "Mücâdele", 59: "Haşr", 60: "Mümtehine", 
    61: "Saff", 62: "Cuma", 63: "Münâfikûn", 64: "Tegâbün", 65: "Talâk", 66: "Tahrîm", 67: "Mülk", 68: "Kalem", 69: "Hâkka", 70: "Meâric", 
    71: "Nûh", 72: "Cin", 73: "Müzzemmil", 74: "Müddessir", 75: "Kıyâme", 76: "İnsân", 77: "Mürselât", 78: "Nebe'", 79: "Nâziât", 80: "Abese", 
    81: "Tekvîr", 82: "İnfitâr", 83: "Mutaffifîn", 84: "İnşikâk", 85: "Burûc", 86: "Târık", 87: "A'lâ", 88: "Gâşiye", 89: "Fecr", 90: "Beled", 
    91: "Şems", 92: "Leyl", 93: "Duhâ", 94: "İnşirâh", 95: "Tîn", 96: "Alak", 97: "Kadr", 98: "Beyyine", 99: "Zilzâl", 100: "Âdiyât", 
    101: "Kâria", 102: "Tekâsür", 103: "Asr", 104: "Hümeze", 105: "Fîl", 106: "Kureyş", 107: "Mâûn", 108: "Kevser", 109: "Kâfirûn", 110: "Nasr", 
    111: "Tebbet", 112: "İhlâs", 113: "Felak", 114: "Nâs"
}

# Veritabanı yolu
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "system.db"))

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/filters")
def filters():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, name FROM works")
        works = [dict(row) for row in cursor.fetchall()]
        
        cursor.execute("SELECT id, work_id, author as name, language FROM translations")
        translations_raw = [dict(row) for row in cursor.fetchall()]
        
        translations = []
        for t in translations_raw:
            raw_name = t["name"]
            formatted_name = TRANSLATOR_NAMES.get(raw_name, raw_name)
            lang = str(t.get("language", "")).strip().upper()
            if lang and lang != "NONE":
                formatted_name = f"[{lang}] {formatted_name}"
            translations.append({"id": t["id"], "name": formatted_name, "work_id": t["work_id"]})
        
        cursor.execute("SELECT chapter_number as id, MAX(title) as name FROM chapters GROUP BY chapter_number ORDER BY chapter_number")
        chapters_raw = [dict(row) for row in cursor.fetchall()]
        
        chapters = []
        for c in chapters_raw:
            c_name = c["name"]
            if not c_name or str(c_name).strip().lower() in ["null", "none", ""]:
                c_name = SURAH_NAMES.get(c["id"], f"Sure {c['id']}")
            chapters.append({"id": c["id"], "name": c_name})
        
        conn.close()
        return jsonify({"works": works, "translations": translations, "chapters": chapters})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@lru_cache(maxsize=32)
def get_cached_base_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    stats = {}
    try:
        cursor.execute("SELECT COUNT(*) FROM paragraphs")
        stats["paragraphs"] = cursor.fetchone()[0]
    except sqlite3.OperationalError:
        stats["paragraphs"] = 0
        
    try:
        cursor.execute("SELECT COUNT(*) FROM similarities")
        stats["similarities"] = cursor.fetchone()[0]
    except sqlite3.OperationalError:
        stats["similarities"] = 0
        
    try:
        cursor.execute("SELECT COUNT(*) FROM words")
        stats["dictionary"] = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(DISTINCT raw_text) FROM words")
        stats["unique_words"] = cursor.fetchone()[0]
    except sqlite3.OperationalError:
        stats["dictionary"] = 0
        stats["unique_words"] = 0
    conn.close()
    return stats

@lru_cache(maxsize=32)
def get_cached_chapter_avg(sure_id, algo_prefix):
    if not sure_id: return 0.0
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
    SELECT AVG(s.score) as avg_score
    FROM similarities s
    JOIN paragraphs p1 ON s.source_item_id = p1.id
    JOIN chapters c1 ON p1.chapter_id = c1.id
    WHERE s.score_type LIKE ? AND c1.chapter_number = ?
    """
    cursor.execute(query, (f"{algo_prefix}INTRA", sure_id))
    res = cursor.fetchone()
    conn.close()
    if res and res["avg_score"] is not None:
        return res["avg_score"] * 100
    return 0.0

@lru_cache(maxsize=32)
def get_cached_translation_avg(t1, t2, sure_id, algo_prefix):
    if not t1 or not t2: return 0.0
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
    SELECT AVG(s.score) as avg_score
    FROM similarities s
    JOIN paragraphs p1 ON s.source_item_id = p1.id
    JOIN paragraphs p2 ON s.target_item_id = p2.id
    JOIN chapters c1 ON p1.chapter_id = c1.id
    JOIN chapters c2 ON p2.chapter_id = c2.id
    WHERE s.score_type LIKE ? AND c1.translation_id = ? AND c2.translation_id = ?
    """
    params = [f"{algo_prefix}INTER", t1, t2]
    if sure_id:
        query += " AND c1.chapter_number = ?"
        params.append(sure_id)
    cursor.execute(query, tuple(params))
    res = cursor.fetchone()
    conn.close()
    if res and res["avg_score"] is not None:
        return res["avg_score"] * 100
    return 0.0

@lru_cache(maxsize=32)
def get_cached_controversial_chapter():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        controversial_query = """
        SELECT c.title as chapter_name, c.chapter_number, AVG(s.score) as avg_score
        FROM similarities s
        JOIN paragraphs p ON s.source_item_id = p.id
        JOIN chapters c ON p.chapter_id = c.id
        WHERE s.level = 'PARAGRAPH' AND s.score_type LIKE '%INTER%'
        GROUP BY c.chapter_number
        ORDER BY avg_score ASC
        LIMIT 1
        """
        cursor.execute(controversial_query)
        controversial_res = cursor.fetchone()
        conn.close()
        if controversial_res and controversial_res['avg_score'] is not None:
            ch_name = controversial_res['chapter_name']
            if not ch_name or str(ch_name).strip().lower() in ["null", "none", ""]:
                ch_name = SURAH_NAMES.get(controversial_res["chapter_number"], f"Sure {controversial_res['chapter_number']}")
            return {
                "name": ch_name,
                "score": round(controversial_res['avg_score'] * 100, 1)
            }
        return None
    except Exception:
        conn.close()
        return None



@app.route("/api/stats")
def stats():
    try:
        t1 = request.args.get('t1', type=int)
        t2 = request.args.get('t2', type=int)
        sure_id = request.args.get('sure_id', type=int)
        algo = request.args.get('algo', type=str)
        algo_prefix = f"{algo}%" if algo else "%"
        stats = get_cached_base_stats().copy()
        
        # Calculate intra-chapter avg
        stats['chapter_avg'] = get_cached_chapter_avg(sure_id, algo_prefix) if sure_id else 0.0
                
        # Calculate inter-translation avg
        stats['translation_avg'] = get_cached_translation_avg(t1, t2, sure_id, algo_prefix) if (t1 and t2) else 0.0

        # Calculate most controversial chapter (lowest avg score across the board)
        stats['controversial_chapter'] = get_cached_controversial_chapter()

        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/surah_info")
def surah_info():
    sure_id = request.args.get('sure_id', type=int)
    if not sure_id:
        return jsonify({})
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Origin
        cursor.execute("""
            SELECT cls.label, COUNT(*) as freq 
            FROM classifications cls 
            JOIN paragraphs p ON cls.paragraph_id = p.id 
            JOIN chapters c ON p.chapter_id = c.id 
            WHERE c.id = ? AND cls.classification_type = 'ORIGIN' 
            GROUP BY cls.label ORDER BY freq DESC LIMIT 1
        """, (sure_id,))
        orig_res = cursor.fetchone()
        
        conn.close()
        
        return jsonify({
            "origin": orig_res['label'] if orig_res else None
        })
    except Exception as e:
        conn.close()
        return jsonify({"error": str(e)}), 500

@lru_cache(maxsize=1)
def get_cached_all_translator_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Total verses per translator author
    verses_query = """
    SELECT t.author, COUNT(p.id) as total_verses
    FROM paragraphs p
    JOIN chapters c ON p.chapter_id = c.id
    JOIN translations t ON c.translation_id = t.id
    GROUP BY t.author
    """
    cursor.execute(verses_query)
    verses_rows = cursor.fetchall()
    verses_dict = {r['author']: r['total_verses'] for r in verses_rows}

    # 2. Total words per translator author
    words_query = """
    SELECT t.author, COUNT(w.id) as total_words
    FROM words w
    JOIN sentences s ON w.sentence_id = s.id
    JOIN paragraphs p ON s.paragraph_id = p.id
    JOIN chapters c ON p.chapter_id = c.id
    JOIN translations t ON c.translation_id = t.id
    GROUP BY t.author
    """
    cursor.execute(words_query)
    words_rows = cursor.fetchall()
    words_dict = {r['author']: r['total_words'] for r in words_rows}

    # 3. Vocabulary count per translator author (filtered)
    vocab_query = """
    SELECT t.author, COUNT(DISTINCT LOWER(w.raw_text)) as unique_words
    FROM words w
    JOIN sentences s ON w.sentence_id = s.id
    JOIN paragraphs p ON s.paragraph_id = p.id
    JOIN chapters c ON p.chapter_id = c.id
    JOIN translations t ON c.translation_id = t.id
    WHERE w.pos_tag NOT IN ('PUNCT', 'SYM', 'X', 'DET', 'ADP', 'CCONJ', 'SCONJ', 'PRON', 'SPACE')
      AND LOWER(w.raw_text) NOT IN (',', '.', '<', '>', '"', 'the', 'and', 'of', 'to', 'in', 'a', 'is', 'that', 'for')
      AND t.author != 'transliteration'
    GROUP BY t.author
    """
    cursor.execute(vocab_query)
    vocab_rows = cursor.fetchall()
    
    # 4. Archaism ratio per translator author
    arch_query = """
    SELECT t.author, COALESCE(AVG(cls.score), 0) as arch_ratio
    FROM classifications cls
    JOIN paragraphs p ON cls.paragraph_id = p.id
    JOIN chapters c ON p.chapter_id = c.id
    JOIN translations t ON c.translation_id = t.id
    WHERE cls.classification_type = 'ARCHAISM'
    GROUP BY t.author
    """
    cursor.execute(arch_query)
    arch_rows = cursor.fetchall()
    
    conn.close()
    
    stats_dict = {}
    for r in vocab_rows:
        author = r['author']
        t_words = words_dict.get(author, 0)
        t_verses = verses_dict.get(author, 0)
        
        vocab = r['unique_words']
        density = (vocab / t_words * 100) if t_words > 0 else 0.0
        avg_verse_len = (t_words / t_verses) if t_verses > 0 else 0.0
        
        stats_dict[author] = {
            "author": TRANSLATOR_NAMES.get(author, author),
            "vocab": vocab,
            "archaic": 0.0,
            "density": density,
            "avg_verse_len": avg_verse_len
        }
        
    for r in arch_rows:
        author = r['author']
        arch_val = r['arch_ratio'] * 100
        if author in stats_dict:
            stats_dict[author]["archaic"] = arch_val
        else:
            t_words = words_dict.get(author, 0)
            t_verses = verses_dict.get(author, 0)
            stats_dict[author] = {
                "author": TRANSLATOR_NAMES.get(author, author),
                "vocab": 0,
                "archaic": arch_val,
                "density": 0.0,
                "avg_verse_len": (t_words / t_verses) if t_verses > 0 else 0.0
            }
            
    sorted_stats = sorted(stats_dict.values(), key=lambda x: x["vocab"], reverse=True)
    return sorted_stats

@app.route("/api/all_translator_stats")
def all_translator_stats():
    try:
        data = get_cached_all_translator_stats()
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/latest_similarities")
def latest_similarities():
    try:
        th = request.args.get('th', default=0.75, type=float)
        t1 = request.args.get('t1', type=int)
        t2 = request.args.get('t2', type=int)
        sure_id = request.args.get('sure_id', type=int)
        algo = request.args.get('algo', type=str)
        ai_synonym = request.args.get('ai_synonym', 'false').lower() == 'true'
        base_query = """
        SELECT s.id, s.level, s.source_item_id, s.target_item_id, s.score_type, s.score, 
               p1.content as content1, p2.content as content2,
               t1.author as trans1, c1.chapter_number as cnum1, p1.paragraph_number as pnum1,
               t2.author as trans2, c2.chapter_number as cnum2, p2.paragraph_number as pnum2
        FROM similarities s
        JOIN paragraphs p1 ON s.source_item_id = p1.id
        JOIN chapters c1 ON p1.chapter_id = c1.id
        JOIN translations t1 ON c1.translation_id = t1.id
        JOIN paragraphs p2 ON s.target_item_id = p2.id
        JOIN chapters c2 ON p2.chapter_id = c2.id
        JOIN translations t2 ON c2.translation_id = t2.id
        WHERE s.level = 'PARAGRAPH'
        """
        
        params = []
        if ai_synonym:
            base_query += """ 
              AND s.score_type LIKE 'BERT%' AND s.score >= 0.90 
              AND EXISTS (
                  SELECT 1 FROM similarities s2 
                  WHERE s2.source_item_id = s.source_item_id
                    AND s2.target_item_id = s.target_item_id
                    AND s2.score_type LIKE 'Levenshtein%' 
                    AND s2.score <= 0.30
              )
            """
        else:
            base_query += " AND s.score >= ?"
            params.append(th)
            if algo:
                base_query += " AND s.score_type LIKE ?"
                params.append(f"{algo}%")
        
        if sure_id:
            base_query += " AND (c1.chapter_number = ? OR c2.chapter_number = ?)"
            params.extend([sure_id, sure_id])
            
        if t1 and t2:
            base_query += " AND ((s.score_type LIKE '%INTER' AND ((t1.id = ? AND t2.id = ?) OR (t1.id = ? AND t2.id = ?))) OR (s.score_type LIKE '%INTRA' AND (t1.id = ? OR t2.id = ?)))"
            params.extend([t1, t2, t2, t1, t1, t2])
        elif t1:
            base_query += " AND (t1.id = ? OR t2.id = ?)"
            params.extend([t1, t1])
        elif t2:
            base_query += " AND (t1.id = ? OR t2.id = ?)"
            params.extend([t2, t2])
            
        base_query += " ORDER BY s.score DESC LIMIT 10"
        
        cursor.execute(base_query, params)
        rows_raw = [dict(row) for row in cursor.fetchall()]
        
        rows = []
        for r in rows_raw:
            tr1_name = TRANSLATOR_NAMES.get(r["trans1"], r["trans1"])
            tr2_name = TRANSLATOR_NAMES.get(r["trans2"], r["trans2"])
            s1_name = SURAH_NAMES.get(r["cnum1"], f"Sure {r['cnum1']}")
            s2_name = SURAH_NAMES.get(r["cnum2"], f"Sure {r['cnum2']}")
            
            rows.append({
                "id": r["id"], "score_type": r["score_type"], "score": r["score"],
                "content1": r["content1"], "content2": r["content2"],
                "source_item_id": f"[{tr1_name}] {s1_name} {r['pnum1']}",
                "target_item_id": f"[{tr2_name}] {s2_name} {r['pnum2']}"
            })
        
        conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/all_results")
def all_results():
    try:
        th = request.args.get('th', default=0.75, type=float)
        t1 = request.args.get('t1', type=int)
        t2 = request.args.get('t2', type=int)
        sure_id = request.args.get('sure_id', type=int)
        algo = request.args.get('algo', type=str)
        ai_synonym = request.args.get('ai_synonym', 'false').lower() == 'true'
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        base_query = """
        SELECT s.id, s.level, s.source_item_id, s.target_item_id, s.score_type, s.score, 
               p1.content as content1, p2.content as content2,
               t1.author as trans1, c1.chapter_number as cnum1, p1.paragraph_number as pnum1,
               t2.author as trans2, c2.chapter_number as cnum2, p2.paragraph_number as pnum2
        FROM similarities s
        JOIN paragraphs p1 ON s.source_item_id = p1.id
        JOIN chapters c1 ON p1.chapter_id = c1.id
        JOIN translations t1 ON c1.translation_id = t1.id
        JOIN paragraphs p2 ON s.target_item_id = p2.id
        JOIN chapters c2 ON p2.chapter_id = c2.id
        JOIN translations t2 ON c2.translation_id = t2.id
        WHERE s.level = 'PARAGRAPH'
        """
        
        params = []
        if ai_synonym:
            base_query += """ 
              AND s.score_type LIKE 'BERT%' AND s.score >= 0.90 
              AND EXISTS (
                  SELECT 1 FROM similarities s2 
                  WHERE s2.source_item_id = s.source_item_id
                    AND s2.target_item_id = s.target_item_id
                    AND s2.score_type LIKE 'Levenshtein%' 
                    AND s2.score <= 0.30
              )
            """
        else:
            base_query += " AND s.score >= ?"
            params.append(th)
            if algo:
                base_query += " AND s.score_type LIKE ?"
                params.append(f"{algo}%")
        
        
        if sure_id:
            base_query += " AND (c1.chapter_number = ? OR c2.chapter_number = ?)"
            params.extend([sure_id, sure_id])
            
        if t1 and t2:
            base_query += " AND ((s.score_type LIKE '%INTER' AND ((t1.id = ? AND t2.id = ?) OR (t1.id = ? AND t2.id = ?))) OR (s.score_type LIKE '%INTRA' AND (t1.id = ? OR t2.id = ?)))"
            params.extend([t1, t2, t2, t1, t1, t2])
        elif t1:
            base_query += " AND (t1.id = ? OR t2.id = ?)"
            params.extend([t1, t1])
        elif t2:
            base_query += " AND (t1.id = ? OR t2.id = ?)"
            params.extend([t2, t2])
            
        base_query += " ORDER BY s.score DESC"
        
        cursor.execute(base_query, params)
        rows_raw = [dict(row) for row in cursor.fetchall()]
        
        rows = []
        for r in rows_raw:
            tr1_name = TRANSLATOR_NAMES.get(r["trans1"], r["trans1"])
            tr2_name = TRANSLATOR_NAMES.get(r["trans2"], r["trans2"])
            s1_name = SURAH_NAMES.get(r["cnum1"], f"Sure {r['cnum1']}")
            s2_name = SURAH_NAMES.get(r["cnum2"], f"Sure {r['cnum2']}")
            
            rows.append({
                "id": r["id"], "score_type": r["score_type"], "score": r["score"],
                "content1": r["content1"], "content2": r["content2"],
                "source_item_id": f"[{tr1_name}] {s1_name} {r['pnum1']}",
                "target_item_id": f"[{tr2_name}] {s2_name} {r['pnum2']}"
            })
        
        conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/chapter_similarity/<int:chapter_id>")
def chapter_similarity(chapter_id):
    """Belirli bir surenin içindeki ayet benzerlik ortalamasını döndürür."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Surenin ayetleri arasındaki benzerliklerin ortalamasını al
        query = """
        SELECT AVG(s.score) as avg_score
        FROM similarities s
        JOIN paragraphs p ON s.source_item_id = p.id
        WHERE p.chapter_id = ? AND s.level = 'PARAGRAPH'
        """
        cursor.execute(query, (chapter_id,))
        result = cursor.fetchone()
        
        conn.close()
        return jsonify({"chapter_id": chapter_id, "average_score": result["avg_score"] or 0})
    except Exception as e:
        return jsonify({"error": str(e)}), 500



@lru_cache(maxsize=32)
def get_cached_intra_repeats(t1=None, sure_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = """
    SELECT s.score, c.title as chapter_name, c.chapter_number,
           p1.paragraph_number as pnum1, p1.content as content1,
           p2.paragraph_number as pnum2, p2.content as content2
    FROM similarities s
    JOIN paragraphs p1 ON s.source_item_id = p1.id
    JOIN paragraphs p2 ON s.target_item_id = p2.id AND p1.chapter_id = p2.chapter_id
    JOIN chapters c ON p1.chapter_id = c.id
    WHERE s.score_type LIKE '%INTRA%' AND s.score >= 0.95
    """
    params = []
    
    if t1:
        query += " AND c.translation_id = ? "
        params.append(t1)
    if sure_id:
        query += " AND c.chapter_number = ? "
        params.append(sure_id)
        
    query += " ORDER BY c.chapter_number, s.score DESC "
    
    cursor.execute(query, tuple(params))
    rows_raw = [dict(row) for row in cursor.fetchall()]
    
    grouped_data = {}
    for row in rows_raw:
        ch_name = row['chapter_name']
        if not ch_name or str(ch_name).strip().lower() in ["null", "none", ""]:
            ch_name = SURAH_NAMES.get(row["chapter_number"], f"Sure {row['chapter_number']}")
            
        if ch_name not in grouped_data:
            grouped_data[ch_name] = []
        
        grouped_data[ch_name].append({
            "score": float(row["score"]),
            "pnum1": row["pnum1"],
            "content1": row["content1"],
            "pnum2": row["pnum2"],
            "content2": row["content2"]
        })
        
    conn.close()
    return grouped_data

@app.route("/api/intra_repeats")
def intra_repeats():
    try:
        t1 = request.args.get('t1', type=int)
        sure_id = request.args.get('sure_id', type=int)
        grouped_data = get_cached_intra_repeats(t1, sure_id)
        return jsonify(grouped_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/translation_similarity/<int:t1_id>/<int:t2_id>")
def translation_similarity(t1_id, t2_id):
    """İki çeviri arasındaki genel benzerlik ortalamasını döndürür."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # İki farklı çeviriye ait paragraflar arasındaki benzerliklerin ortalaması
        query = """
        SELECT AVG(s.score) as avg_score
        FROM similarities s
        JOIN paragraphs p1 ON s.source_item_id = p1.id
        JOIN paragraphs p2 ON s.target_item_id = p2.id
        JOIN chapters c1 ON p1.chapter_id = c1.id
        JOIN chapters c2 ON p2.chapter_id = c2.id
        WHERE c1.translation_id = ? AND c2.translation_id = ?
          AND s.level = 'PARAGRAPH'
        """
        cursor.execute(query, (t1_id, t2_id))
        result = cursor.fetchone()
        
        conn.close()
        return jsonify({"t1_id": t1_id, "t2_id": t2_id, "average_score": result["avg_score"] or 0})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@lru_cache(maxsize=32)
def get_cached_compare_radar(t1, t2):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
    SELECT 
        CASE 
            WHEN s.score_type LIKE 'BERT%' THEN 'BERT'
            WHEN s.score_type LIKE 'Cosine%' THEN 'Cosine'
            WHEN s.score_type LIKE 'Levenshtein%' THEN 'Levenshtein'
            ELSE 'Diger'
        END as algo_group,
        AVG(s.score) as avg_score
    FROM similarities s
    JOIN paragraphs p1 ON s.source_item_id = p1.id
    JOIN paragraphs p2 ON s.target_item_id = p2.id
    JOIN chapters c1 ON p1.chapter_id = c1.id
    JOIN chapters c2 ON p2.chapter_id = c2.id
    WHERE s.level = 'PARAGRAPH' 
      AND ((c1.translation_id = ? AND c2.translation_id = ?) 
           OR (c1.translation_id = ? AND c2.translation_id = ?))
      AND s.score_type NOT LIKE '%INTRA%'
    GROUP BY algo_group
    """
    cursor.execute(query, (t1, t2, t2, t1))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    radar_data = {"BERT": 0, "Cosine": 0, "Levenshtein": 0}
    for row in rows:
        if row["algo_group"] in radar_data:
            radar_data[row["algo_group"]] = row["avg_score"]
    return radar_data

@app.route("/api/compare_radar")
def compare_radar():
    try:
        t1 = request.args.get('t1', type=int)
        t2 = request.args.get('t2', type=int)
        if not t1 or not t2:
            return jsonify({"error": "Missing translation parameters"}), 400
            
        radar_data = get_cached_compare_radar(t1, t2)
        return jsonify(radar_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@lru_cache(maxsize=32)
def get_cached_compare_divergence(t1, t2, algo, limit=20):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    limit_clause = f"LIMIT {limit}" if limit > 0 else ""
    score_type = f"{algo}-INTER"
    
    query = f"""
    SELECT MIN(s.score) as score, MAX(s.score_type) as score_type,
           c1.title as chapter_name, c1.chapter_number,
           p1.paragraph_number as pnum,
           MAX(CASE WHEN c1.translation_id = ? THEN p1.content ELSE p2.content END) as content1,
           MAX(CASE WHEN c1.translation_id = ? THEN p2.content ELSE p1.content END) as content2,
           MAX(CASE WHEN c1.translation_id = ? THEN t1.author ELSE t2.author END) as author1,
           MAX(CASE WHEN c1.translation_id = ? THEN t2.author ELSE t1.author END) as author2
    FROM similarities s
    JOIN paragraphs p1 ON s.source_item_id = p1.id
    JOIN paragraphs p2 ON s.target_item_id = p2.id
    JOIN chapters c1 ON p1.chapter_id = c1.id
    JOIN chapters c2 ON p2.chapter_id = c2.id
    JOIN translations t1 ON c1.translation_id = t1.id
    JOIN translations t2 ON c2.translation_id = t2.id
    WHERE s.level = 'PARAGRAPH' 
      AND ((c1.translation_id = ? AND c2.translation_id = ?) 
           OR (c1.translation_id = ? AND c2.translation_id = ?))
      AND s.score_type = ?
      AND s.score > 0
    GROUP BY c1.chapter_number, p1.paragraph_number
    ORDER BY score ASC
    {limit_clause}
    """
    cursor.execute(query, (t1, t1, t1, t1, t1, t2, t2, t1, score_type))
    rows_raw = [dict(row) for row in cursor.fetchall()]
    
    for row in rows_raw:
        ch_name = row['chapter_name']
        if not ch_name or str(ch_name).strip().lower() in ["null", "none", ""]:
            row['chapter_name'] = SURAH_NAMES.get(row["chapter_number"], f"Sure {row['chapter_number']}")
        row['author1'] = TRANSLATOR_NAMES.get(row["author1"], row["author1"])
        row['author2'] = TRANSLATOR_NAMES.get(row["author2"], row["author2"])
            
    conn.close()
    return rows_raw

@app.route("/api/compare_divergence")
def compare_divergence():
    try:
        t1 = request.args.get('t1', type=int)
        t2 = request.args.get('t2', type=int)
        algo = request.args.get('algo', default='Levenshtein', type=str)
        limit = request.args.get('limit', default=20, type=int)
        if not t1 or not t2:
            return jsonify({"error": "Missing translation parameters"}), 400
            
        rows_raw = get_cached_compare_divergence(t1, t2, algo, limit)
        return jsonify(rows_raw)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/network_graph")
def network_graph():
    """Vis.js için ağ grafiği verisi döndürür (Strong links only)."""
    try:
        th = request.args.get('th', default=0.75, type=float)
        t1 = request.args.get('t1', type=int)
        t2 = request.args.get('t2', type=int)
        sure_id = request.args.get('sure_id', type=int)
        algo = request.args.get('algo', type=str)
        ai_synonym = request.args.get('ai_synonym', 'false').lower() == 'true'
        origin = request.args.get('origin', type=str)
        topic = request.args.get('topic', type=str)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        base_query = """
        SELECT s.source_item_id, s.target_item_id, s.score, s.score_type,
               p1.paragraph_number as label1, p1.content as content1, c1.title as chapter1, t1.author as trans1, t1.language as lang1, c1.chapter_number as cnum1,
               p2.paragraph_number as label2, p2.content as content2, c2.title as chapter2, t2.author as trans2, t2.language as lang2, c2.chapter_number as cnum2
        FROM similarities s
        JOIN paragraphs p1 ON s.source_item_id = p1.id
        JOIN chapters c1 ON p1.chapter_id = c1.id
        JOIN translations t1 ON c1.translation_id = t1.id
        JOIN paragraphs p2 ON s.target_item_id = p2.id
        JOIN chapters c2 ON p2.chapter_id = c2.id
        JOIN translations t2 ON c2.translation_id = t2.id
        """
        
        if origin and origin != "Tümü":
            base_query += " JOIN classifications cls ON p1.id = cls.paragraph_id "
        if topic and topic != "Tümü":
            base_query += " JOIN paragraph_stats ps ON p1.id = ps.paragraph_id "
            
        base_query += " WHERE s.level = 'PARAGRAPH' "
        
        params = []
        if origin and origin != "Tümü":
            base_query += " AND cls.classification_type = 'ORIGIN' AND cls.label = ? "
            params.append(origin)
        if topic and topic != "Tümü":
            base_query += " AND ps.topic_label = ? "
            params.append(topic)
        if ai_synonym:
            base_query += """ 
              AND s.score_type LIKE 'BERT%' AND s.score >= 0.90 
              AND EXISTS (
                  SELECT 1 FROM similarities s2 
                  WHERE s2.source_item_id = s.source_item_id
                    AND s2.target_item_id = s.target_item_id
                    AND s2.score_type LIKE 'Levenshtein%' 
                    AND s2.score <= 0.30
              )
            """
        else:
            base_query += " AND s.score >= ?"
            params.append(th)
            if algo:
                base_query += " AND s.score_type LIKE ?"
                params.append(f"{algo}%")

        if sure_id:
            base_query += " AND (c1.chapter_number = ? OR c2.chapter_number = ?)"
            params.extend([sure_id, sure_id])
            
        if t1 and t2:
            base_query += " AND ((s.score_type LIKE '%INTER' AND ((t1.id = ? AND t2.id = ?) OR (t1.id = ? AND t2.id = ?))) OR (s.score_type LIKE '%INTRA' AND (t1.id = ? OR t2.id = ?)))"
            params.extend([t1, t2, t2, t1, t1, t2])
        elif t1:
            base_query += " AND (t1.id = ? OR t2.id = ?)"
            params.extend([t1, t1])
        elif t2:
            base_query += " AND (t1.id = ? OR t2.id = ?)"
            params.extend([t2, t2])
            
        base_query += " ORDER BY s.score DESC LIMIT 150"
        
        cursor.execute(base_query, params)
        rows = cursor.fetchall()
        
        nodes_dict = {}
        edges = []
        
        for row in rows:
            ch1_name = row["chapter1"]
            if not ch1_name or str(ch1_name).strip().lower() in ["null", "none", ""]:
                ch1_name = SURAH_NAMES.get(row["cnum1"], f"Sure {row['cnum1']}")
                
            ch2_name = row["chapter2"]
            if not ch2_name or str(ch2_name).strip().lower() in ["null", "none", ""]:
                ch2_name = SURAH_NAMES.get(row["cnum2"], f"Sure {row['cnum2']}")

            # Dynamic name formatting with language code prefix
            tr1_name = TRANSLATOR_NAMES.get(row["trans1"], row["trans1"])
            lang1 = str(row["lang1"]).strip().upper() if row["lang1"] else ""
            if lang1 and lang1 != "NONE":
                tr1_name = f"[{lang1}] {tr1_name}"

            tr2_name = TRANSLATOR_NAMES.get(row["trans2"], row["trans2"])
            lang2 = str(row["lang2"]).strip().upper() if row["lang2"] else ""
            if lang2 and lang2 != "NONE":
                tr2_name = f"[{lang2}] {tr2_name}"

            # Kaynak düğüm
            if row["source_item_id"] not in nodes_dict:
                nodes_dict[row["source_item_id"]] = {
                    "id": row["source_item_id"], 
                    "label": f"{tr1_name} {ch1_name}:{row['label1']}",
                    "title": row["content1"],
                    "group": 1
                }
            
            # Hedef düğüm
            if row["target_item_id"] not in nodes_dict:
                nodes_dict[row["target_item_id"]] = {
                    "id": row["target_item_id"], 
                    "label": f"{tr2_name} {ch2_name}:{row['label2']}",
                    "title": row["content2"],
                    "group": 2
                }
            
            # Bağlantı
            edges.append({
                "from": row["source_item_id"],
                "to": row["target_item_id"],
                "value": row["score"] * 5,
                "title": f"Benzerlik: {row['score']:.2f}",
                "score": row["score"],
                "score_type": row["score_type"],
                "content1": row["content1"],
                "content2": row["content2"],
                "source_label": f"[{tr1_name}] {ch1_name} {row['label1']}",
                "target_label": f"[{tr2_name}] {ch2_name} {row['label2']}",
                "trans1": tr1_name,
                "trans2": tr2_name
            })
            
        conn.close()
        return jsonify({
            "nodes": list(nodes_dict.values()),
            "edges": edges
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    print(f"Veritabanı yolu: {DB_PATH}")
    app.run(debug=True, port=5000)
