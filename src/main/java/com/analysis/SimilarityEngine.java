package com.analysis;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class SimilarityEngine {

    /**
     * Calculates the normalized Levenshtein similarity between two strings.
     * Higher score means more similar (1.0 = identical, 0.0 = completely
     * different).
     */
    public double calculateLevenshtein(String s1, String s2) {
        if (s1 == null || s2 == null)
            return 0.0;
        if (s1.equals(s2))
            return 1.0;
        if (s1.isEmpty() || s2.isEmpty())
            return 0.0;

        int len1 = s1.length();
        int len2 = s2.length();

        int[][] dp = new int[len1 + 1][len2 + 1];

        for (int i = 0; i <= len1; i++)
            dp[i][0] = i;
        for (int j = 0; j <= len2; j++)
            dp[0][j] = j;

        for (int i = 1; i <= len1; i++) {
            for (int j = 1; j <= len2; j++) {
                int cost = (s1.charAt(i - 1) == s2.charAt(j - 1)) ? 0 : 1;
                dp[i][j] = Math.min(Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1), dp[i - 1][j - 1] + cost);
            }
        }

        int distance = dp[len1][len2];
        return 1.0 - ((double) distance / Math.max(len1, len2));
    }

    /**
     * Calculates the Cosine similarity between two strings based on word
     * frequencies.
     * Higher score means more similar.
     */
    public double calculateCosine(String s1, String s2) {
        if (s1 == null || s2 == null)
            return 0.0;
        if (s1.trim().isEmpty() || s2.trim().isEmpty())
            return 0.0;

        Map<String, Integer> freq1 = getWordFrequencies(s1);
        Map<String, Integer> freq2 = getWordFrequencies(s2);

        Set<String> allWords = new HashSet<>(freq1.keySet());
        allWords.addAll(freq2.keySet());

        double dotProduct = 0.0;
        double norm1 = 0.0;
        double norm2 = 0.0;

        for (String word : allWords) {
            int v1 = freq1.getOrDefault(word, 0);
            int v2 = freq2.getOrDefault(word, 0);
            dotProduct += v1 * v2;
            norm1 += Math.pow(v1, 2);
            norm2 += Math.pow(v2, 2);
        }

        if (norm1 == 0 || norm2 == 0)
            return 0.0;
        return dotProduct / (Math.sqrt(norm1) * Math.sqrt(norm2));
    }

    /**
     * Calculates the similarity between two sentences based on their words.
     */
    public double calculateSentenceSimilarity(String s1, String s2) {
        return calculateCosine(s1, s2); // Reusing Cosine as a proxy for word-level similarity aggregation
    }

    /**
     * Calculates the similarity between two paragraphs based on their sentences.
     * This is the 'Cumulative Similarity' (Bottom-Up) approach.
     */
    public double calculateHierarchicalSimilarity(String p1, String p2) {
        if (p1 == null || p2 == null || p1.isEmpty() || p2.isEmpty())
            return 0.0;

        // Basic implementation: Average of sentence similarities
        // In a real scenario, we'd fetch sentences from DB, but here we split by common
        // delimiters
        String[] sentences1 = p1.split("[.!?]+");
        String[] sentences2 = p2.split("[.!?]+");

        double totalSim = 0.0;
        int count = 0;

        for (String sent1 : sentences1) {
            for (String sent2 : sentences2) {
                if (!sent1.trim().isEmpty() && !sent2.trim().isEmpty()) {
                    totalSim += calculateSentenceSimilarity(sent1, sent2);
                    count++;
                }
            }
        }

        return count == 0 ? 0.0 : totalSim / count;
    }

    private Map<String, Integer> getWordFrequencies(String text) {
        Map<String, Integer> freq = new HashMap<>();
        String[] words = text.toLowerCase().split("\\s+");
        for (String word : words) {
            // Basic cleaning: Keep alphanumeric and Turkish specific characters
            word = word.replaceAll(
                    "[^a-zA-Z0-9\\u00e7\\u011f\\u0131\\u00f6\\u015f\\u00fc\\u00c7\\u011e\\u0130\\u00d6\\u015e\\u00dc]",
                    "");
            if (!word.isEmpty()) {
                freq.put(word, freq.getOrDefault(word, 0) + 1);
            }
        }
        return freq;
    }
}
