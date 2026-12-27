"""NLP utilities: tokenization, TF-IDF, BM25, n-grams and semantic similarity.

Semantic similarity uses Hugging Face sentence-transformers embeddings when the
optional package is installed (requirements-optional.txt). Otherwise TF-IDF
cosine similarity is used and the method is reported as such.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from functools import lru_cache

STOPWORDS = set("""
a about above after again against all am an and any are aren't as at be because been before being below between both
but by can can't cannot could couldn't did didn't do does doesn't doing don't down during each few for from further had
hadn't has hasn't have haven't having he he'd he'll he's her here here's hers herself him himself his how how's i i'd
i'll i'm i've if in into is isn't it it's its itself let's me more most mustn't my myself no nor not of off on once only
or other ought our ours ourselves out over own same shan't she she'd she'll she's should shouldn't so some such than that
that's the their theirs them themselves then there there's these they they'd they'll they're they've this those through
to too under until up very was wasn't we we'd we'll we're we've were weren't what what's when when's where where's which
while who who's whom why why's with won't would wouldn't you you'd you'll you're you've your yours yourself yourselves
also just like get got may might must will shall one two three us use used using new home page click read more learn
contact menu login sign search skip content main copyright rights reserved privacy policy terms cookie cookies www com
""".split())

TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9'\-]{1,}")


def tokenize(text: str, *, keep_stopwords: bool = False) -> list[str]:
    tokens = [t.lower().strip("'-") for t in TOKEN_RE.findall(text or "")]
    if keep_stopwords:
        return [t for t in tokens if t]
    return [t for t in tokens if t and t not in STOPWORDS and len(t) > 2]


def ngrams(tokens: list[str], n: int) -> list[str]:
    return [" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def candidate_terms(text: str) -> list[str]:
    """Unigrams plus bigrams/trigrams that do not start/end with a stopword."""
    words = tokenize(text, keep_stopwords=True)
    terms = [w for w in words if w not in STOPWORDS and len(w) > 2]
    for n in (2, 3):
        for gram in ngrams(words, n):
            parts = gram.split()
            if parts[0] in STOPWORDS or parts[-1] in STOPWORDS or any(len(p) < 2 for p in parts):
                continue
            if sum(1 for p in parts if p in STOPWORDS) > 1:
                continue
            terms.append(gram)
    return terms


def tfidf_keywords(documents: dict[str, str], top_k: int = 10) -> dict[str, list[tuple[str, float]]]:
    """TF-IDF over the crawled corpus. Returns {doc_id: [(term, score), ...]}."""
    term_counts = {doc_id: Counter(candidate_terms(text)) for doc_id, text in documents.items()}
    n_docs = max(1, len(documents))
    df: Counter = Counter()
    for counts in term_counts.values():
        df.update(counts.keys())
    out: dict[str, list[tuple[str, float]]] = {}
    for doc_id, counts in term_counts.items():
        total = sum(counts.values()) or 1
        scores = {}
        for term, c in counts.items():
            if c < 2 and " " not in term:
                continue
            idf = math.log((1 + n_docs) / (1 + df[term])) + 1.0
            weight = 1.0 + 0.35 * (term.count(" "))  # mild preference for phrases
            scores[term] = (c / total) * idf * weight
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        out[doc_id] = _dedupe_terms(ranked, top_k)
    return out


def _dedupe_terms(ranked: list[tuple[str, float]], top_k: int) -> list[tuple[str, float]]:
    chosen: list[tuple[str, float]] = []
    for term, score in ranked:
        if any(term in c for c, _ in chosen if " " in c):
            continue
        chosen.append((term, round(score, 5)))
        if len(chosen) >= top_k:
            break
    return chosen


class BM25:
    """Okapi BM25 over tokenized documents."""

    def __init__(self, corpus: dict[str, list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = corpus
        self.doc_len = {d: len(toks) for d, toks in corpus.items()}
        self.avgdl = (sum(self.doc_len.values()) / len(corpus)) if corpus else 0.0
        self.tf = {d: Counter(toks) for d, toks in corpus.items()}
        df: Counter = Counter()
        for toks in corpus.values():
            df.update(set(toks))
        n = len(corpus)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query_tokens: list[str], doc_id: str) -> float:
        tf = self.tf.get(doc_id, Counter())
        dl = self.doc_len.get(doc_id, 0)
        s = 0.0
        for t in query_tokens:
            if t not in tf:
                continue
            f = tf[t]
            denom = f + self.k1 * (1 - self.b + self.b * (dl / (self.avgdl or 1)))
            s += self.idf.get(t, 0.0) * (f * (self.k1 + 1)) / denom
        return s

    def rank(self, query_tokens: list[str]) -> list[tuple[str, float]]:
        return sorted(((d, self.score(query_tokens, d)) for d in self.docs), key=lambda kv: kv[1], reverse=True)


def tf_vector(text: str) -> Counter:
    return Counter(tokenize(text))


def cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    dot = sum(a[t] * b[t] for t in common)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def tfidf_vectors(documents: dict[str, str]) -> dict[str, dict[str, float]]:
    counts = {d: tf_vector(t) for d, t in documents.items()}
    n = max(1, len(documents))
    df: Counter = Counter()
    for c in counts.values():
        df.update(c.keys())
    vecs = {}
    for d, c in counts.items():
        vecs[d] = {t: v * (math.log((1 + n) / (1 + df[t])) + 1) for t, v in c.items()}
    return vecs


def dict_cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(t, 0.0) for t, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def shingles(text: str, k: int = 5) -> set[str]:
    toks = tokenize(text, keep_stopwords=True)
    return {" ".join(toks[i:i + k]) for i in range(max(0, len(toks) - k + 1))}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def content_hash(text: str) -> str:
    return hashlib.sha256(" ".join(tokenize(text, keep_stopwords=True)).encode()).hexdigest()


@lru_cache(maxsize=1)
def _embedding_model():
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    except Exception:
        return None


def semantic_similarity_matrix(documents: dict[str, str]) -> tuple[dict[tuple[str, str], float], str]:
    """Pairwise similarity. Returns (scores, method) where method is 'embeddings' or 'tfidf'."""
    ids = list(documents)
    model = _embedding_model() if len(ids) > 1 else None
    scores: dict[tuple[str, str], float] = {}
    if model is not None:
        try:
            emb = model.encode([documents[i][:5000] for i in ids], normalize_embeddings=True)
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    scores[(ids[i], ids[j])] = float((emb[i] * emb[j]).sum())
            return scores, "embeddings (all-MiniLM-L6-v2)"
        except Exception:
            scores = {}
    vecs = tfidf_vectors(documents)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            scores[(ids[i], ids[j])] = dict_cosine(vecs[ids[i]], vecs[ids[j]])
    return scores, "tfidf-cosine"


INTENT_PATTERNS = {
    "transactional": r"\b(buy|price|pricing|cart|checkout|order|shop|discount|deal|subscribe|purchase|add to cart|free trial|book now|quote)\b",
    "commercial": r"\b(best|top|review|reviews|vs|versus|compare|comparison|alternative|alternatives|features|plans)\b",
    "navigational": r"\b(login|log in|sign in|contact|about us|account|dashboard|support|careers|location|directions)\b",
    "informational": r"\b(how|what|why|guide|tutorial|tips|learn|definition|examples|explained|faq|blog)\b",
}


def classify_intent(text: str) -> dict:
    """Rule-based search-intent estimate from on-page language."""
    lowered = (text or "").lower()
    scores = {k: len(re.findall(p, lowered)) for k, p in INTENT_PATTERNS.items()}
    total = sum(scores.values())
    if total == 0:
        return {"intent": "informational", "confidence": 0.3, "scores": scores}
    intent = max(scores, key=scores.get)
    return {"intent": intent, "confidence": round(min(0.9, 0.4 + scores[intent] / total * 0.5), 2), "scores": scores}
