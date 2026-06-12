-- Metin Analizi Sistemi - SQLite Şeması (3NF)

-- 1. Metadata Tabloları
CREATE TABLE works (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, -- Örn: "Kuran-ı Kerim", "Kutsal Kitap (İncil)"
    original_language TEXT,
    description TEXT
);

CREATE TABLE translations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_id INTEGER NOT NULL,
    language TEXT NOT NULL, -- "tr", "en", etc.
    author TEXT,
    publication_year INTEGER,
    translation_method TEXT, -- "Literal", "Interpretive"
    FOREIGN KEY (work_id) REFERENCES works(id) ON DELETE CASCADE
);

-- 2. Hiyerarşik Metin Tabloları
CREATE TABLE chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    translation_id INTEGER NOT NULL,
    chapter_number INTEGER NOT NULL,
    title TEXT,
    original_title TEXT,
    FOREIGN KEY (translation_id) REFERENCES translations(id) ON DELETE CASCADE
);

CREATE TABLE paragraphs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id INTEGER NOT NULL,
    paragraph_number INTEGER NOT NULL, -- Ayet veya Paragraf no
    content TEXT NOT NULL,
    FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE
);

CREATE TABLE sentences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paragraph_id INTEGER NOT NULL,
    sentence_number INTEGER NOT NULL,
    content TEXT NOT NULL,
    FOREIGN KEY (paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE
);

CREATE TABLE words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sentence_id INTEGER NOT NULL,
    position INTEGER NOT NULL,
    raw_text TEXT NOT NULL,
    lemma TEXT,
    stem TEXT,
    pos_tag TEXT, -- Part of Speech (İsim, Fiil vb.)
    dictionary_status TEXT, -- Dictionary analysis status
    FOREIGN KEY (sentence_id) REFERENCES sentences(id) ON DELETE CASCADE
);

-- 3. Analiz ve Zenginleştirme Tabloları
CREATE TABLE footnotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paragraph_id INTEGER NOT NULL,
    footnote_text TEXT NOT NULL,
    marker TEXT, -- Örn: "*", "[1]"
    FOREIGN KEY (paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE
);

CREATE TABLE named_entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id INTEGER NOT NULL,
    entity_type TEXT NOT NULL, -- PERSON, LOCATION, ORGANIZATION
    entity_label TEXT,
    FOREIGN KEY (word_id) REFERENCES words(id) ON DELETE CASCADE
);

CREATE TABLE classifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paragraph_id INTEGER NOT NULL,
    classification_type TEXT NOT NULL, -- 'ORIGIN', 'ARCHAISM'
    label TEXT,                        -- 'Mekki', 'Medeni' veya NULL
    score REAL DEFAULT 0.0,            -- Archaism skoru (0-1)
    FOREIGN KEY (paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE,
    UNIQUE(paragraph_id, classification_type)
);

-- 4. Gelişmiş ANALİZ Tabloları (Advanced NLP)
CREATE TABLE paragraph_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paragraph_id INTEGER NOT NULL UNIQUE,
    word_count INTEGER,
    char_count INTEGER,
    avg_word_length REAL,
    sentence_count INTEGER,
    readability_score REAL,
    sentiment_score REAL,
    topic_label TEXT,
    FOREIGN KEY (paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE
);

CREATE TABLE entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paragraph_id INTEGER NOT NULL,
    entity_text TEXT NOT NULL,
    entity_type TEXT NOT NULL, -- PERSON, LOC, GPE, ORG
    start_char INTEGER,
    end_char INTEGER,
    FOREIGN KEY (paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE,
    UNIQUE(paragraph_id, entity_text, entity_type)
);

-- 4. Benzerlik (Similarity) Tabloları
CREATE TABLE similarities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL, -- 'WORD', 'SENTENCE', 'PARAGRAPH'
    source_item_id INTEGER NOT NULL, -- Kaynak tablodaki ID
    target_item_id INTEGER NOT NULL, -- Hedef tablodaki ID
    score_type TEXT NOT NULL, -- 'Levenshtein', 'Cosine', 'BERT'
    score REAL NOT NULL,
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_item_id, target_item_id, score_type)
);

-- Hızlı erişim için indeksler
CREATE INDEX idx_paragraphs_chapter ON paragraphs(chapter_id);
CREATE INDEX idx_sentences_paragraph ON sentences(paragraph_id);
CREATE INDEX idx_words_sentence ON words(sentence_id);
CREATE INDEX idx_similarities_source ON similarities(source_item_id);
CREATE INDEX idx_similarities_target ON similarities(target_item_id);

-- 5. Sözlük Tablosu
CREATE TABLE dictionary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT UNIQUE,
    word_type TEXT
);
