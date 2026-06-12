package com.analysis;

import java.sql.*;
import java.util.ArrayList;
import java.util.List;

public class App {

    private static final String DB_URL = "jdbc:sqlite:data/system.db";
    private static final int BATCH_SIZE = 1000;

    public static void main(String[] args) {
        System.out.println("Metin Analiz Sistemi - Java İşleme Modülü (Tam Ölçek)");

        App app = new App();
        app.runInterTranslationAnalysis();
        app.runIntraTranslationAnalysis();
    }

    public void runInterTranslationAnalysis() {
        System.out.println("\n--- BAŞLATILIYOR: Çeviriler Arası (Inter-Translation) Analiz ---");
        processAnalysis("INTER");
    }

    public void runIntraTranslationAnalysis() {
        System.out.println("\n--- BAŞLATILIYOR: Çeviri İçi (Intra-Translation) Tekrar Analizi ---");
        processAnalysis("INTRA");
    }

    private void processAnalysis(String mode) {
        SimilarityEngine engine = new SimilarityEngine();
        try (Connection conn = DriverManager.getConnection(DB_URL)) {
            int totalPairs = getTotalPairCount(conn, mode);
            int processedPairs = getProcessedPairCount(conn, mode);

            System.out.println(mode + " için toplam çift: " + totalPairs);
            System.out.println(mode + " için önceden işlenmiş (Skip): " + processedPairs);

            for (int offset = processedPairs; offset < totalPairs; offset += BATCH_SIZE) {
                List<ParagraphPair> pairs = fetchParagraphPairs(conn, BATCH_SIZE, offset, mode);
                System.out.println(mode + " Yığın İşleniyor: " + offset + " - " + (offset + pairs.size()));

                for (ParagraphPair pair : pairs) {
                    double hierScore = engine.calculateHierarchicalSimilarity(pair.content1, pair.content2);
                    saveSimilarity(conn, "PARAGRAPH", pair.id1, pair.id2, "Hierarchical-" + mode, hierScore);

                    double levScore = engine.calculateLevenshtein(pair.content1, pair.content2);
                    saveSimilarity(conn, "PARAGRAPH", pair.id1, pair.id2, "Levenshtein-" + mode, levScore);

                    double cosScore = engine.calculateCosine(pair.content1, pair.content2);
                    saveSimilarity(conn, "PARAGRAPH", pair.id1, pair.id2, "Cosine-" + mode, cosScore);
                }
            }
        } catch (SQLException e) {
            System.err.println("Analiz hatası (" + mode + "): " + e.getMessage());
        }
    }

    private int getProcessedPairCount(Connection conn, String mode) throws SQLException {
        String sql = "SELECT COUNT(*) FROM similarities WHERE score_type = ?";
        try (PreparedStatement pstmt = conn.prepareStatement(sql)) {
            pstmt.setString(1, "Levenshtein-" + mode);
            try (ResultSet rs = pstmt.executeQuery()) {
                return rs.next() ? rs.getInt(1) : 0;
            }
        }
    }

    private int getTotalPairCount(Connection conn, String mode) throws SQLException {
        String sql;
        if (mode.equals("INTER")) {
            sql = "SELECT COUNT(*) FROM paragraphs p1 " +
                    "JOIN chapters c1 ON p1.chapter_id = c1.id " +
                    "JOIN translations t1 ON c1.translation_id = t1.id " +
                    "JOIN paragraphs p2 ON p1.paragraph_number = p2.paragraph_number " +
                    "JOIN chapters c2 ON p2.chapter_id = c2.id " +
                    "JOIN translations t2 ON c2.translation_id = t2.id " +
                    "WHERE t1.work_id = t2.work_id AND t1.language = t2.language AND t1.id < t2.id AND c1.chapter_number = c2.chapter_number";
        } else {
            sql = "SELECT COUNT(*) FROM paragraphs p1 JOIN paragraphs p2 ON p1.chapter_id = p2.chapter_id " +
                    "WHERE p1.id < p2.id";
        }
        try (Statement stmt = conn.createStatement(); ResultSet rs = stmt.executeQuery(sql)) {
            return rs.next() ? rs.getInt(1) : 0;
        }
    }

    private List<ParagraphPair> fetchParagraphPairs(Connection conn, int limit, int offset, String mode)
            throws SQLException {
        List<ParagraphPair> pairs = new ArrayList<>();
        String sql;
        if (mode.equals("INTER")) {
            sql = "SELECT p1.id as id1, p2.id as id2, p1.content as c1, p2.content as c2 " +
                    "FROM paragraphs p1 " +
                    "JOIN chapters c1 ON p1.chapter_id = c1.id " +
                    "JOIN translations t1 ON c1.translation_id = t1.id " +
                    "JOIN paragraphs p2 ON p1.paragraph_number = p2.paragraph_number " +
                    "JOIN chapters c2 ON p2.chapter_id = c2.id " +
                    "JOIN translations t2 ON c2.translation_id = t2.id " +
                    "WHERE t1.work_id = t2.work_id AND t1.language = t2.language AND t1.id < t2.id AND c1.chapter_number = c2.chapter_number "
                    +
                    "ORDER BY p1.id, p2.id LIMIT ? OFFSET ?";
        } else {
            sql = "SELECT p1.id as id1, p2.id as id2, p1.content as c1, p2.content as c2 " +
                    "FROM paragraphs p1 JOIN paragraphs p2 ON p1.chapter_id = p2.chapter_id " +
                    "WHERE p1.id < p2.id ORDER BY p1.id, p2.id LIMIT ? OFFSET ?";
        }

        try (PreparedStatement pstmt = conn.prepareStatement(sql)) {
            pstmt.setInt(1, limit);
            pstmt.setInt(2, offset);
            ResultSet rs = pstmt.executeQuery();
            while (rs.next()) {
                pairs.add(
                        new ParagraphPair(rs.getInt("id1"), rs.getInt("id2"), rs.getString("c1"), rs.getString("c2")));
            }
        }
        return pairs;
    }

    private void saveSimilarity(Connection conn, String level, int sourceId, int targetId, String type, double score)
            throws SQLException {
        String sql = "INSERT OR IGNORE INTO similarities (level, source_item_id, target_item_id, score_type, score) VALUES (?, ?, ?, ?, ?)";
        try (PreparedStatement pstmt = conn.prepareStatement(sql)) {
            pstmt.setString(1, level);
            pstmt.setInt(2, sourceId);
            pstmt.setInt(3, targetId);
            pstmt.setString(4, type);
            pstmt.setDouble(5, score);
            pstmt.executeUpdate();
        }
    }

    private static class ParagraphPair {
        int id1;
        int id2;
        String content1;
        String content2;

        ParagraphPair(int id1, int id2, String content1, String content2) {
            this.id1 = id1;
            this.id2 = id2;
            this.content1 = content1;
            this.content2 = content2;
        }
    }
}
