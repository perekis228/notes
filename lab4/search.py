# -*- coding: utf-8 -*-
import sqlite3
import math
import re


def clean_query(query):
    """Очистка поискового запроса"""
    words = re.findall(r'\b[a-z]{3,}\b', query.lower())
    stop_words = {
        'the', 'and', 'for', 'with', 'from', 'this', 'that',
        'are', 'was', 'were', 'have', 'has', 'had', 'but',
        'not', 'you', 'your', 'they', 'their', 'what', 'which'
    }
    return [word for word in words if len(word) > 2 and word not in stop_words]


def document_at_a_time(query_terms, use_pagerank=False):
    """Document-at-a-time поиск"""
    if not query_terms:
        return []

    conn = sqlite3.connect("search_engine.db")
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) FROM documents')
    total_docs = cursor.fetchone()[0]

    if total_docs == 0:
        conn.close()
        return []

    doc_ids = set()
    term_doc_freq = {}

    for term in query_terms:
        cursor.execute('''
            SELECT DISTINCT d.id
            FROM documents d
            JOIN document_words dw ON d.id = dw.doc_id
            JOIN words w ON dw.word_id = w.id
            WHERE w.word = ?
        ''', (term,))

        doc_list = [row[0] for row in cursor.fetchall()]
        doc_ids.update(doc_list)
        term_doc_freq[term] = len(doc_list)

    if not doc_ids:
        conn.close()
        return []

    results = {}

    for doc_id in doc_ids:
        cursor.execute('SELECT title, url FROM documents WHERE id = ?', (doc_id,))
        doc_info = cursor.fetchone()

        if not doc_info:
            continue

        title, url = doc_info
        score = 0.0

        for term in query_terms:
            cursor.execute('''
                SELECT dw.frequency
                FROM document_words dw
                JOIN words w ON dw.word_id = w.id
                WHERE dw.doc_id = ? AND w.word = ?
            ''', (doc_id, term))

            freq_result = cursor.fetchone()
            if not freq_result:
                continue

            tf = freq_result[0]

            df = term_doc_freq.get(term, 0)
            if df > 0 and total_docs > 0:
                idf = math.log((total_docs + 1) / (df + 1)) + 1
                score += tf * idf

        if score > 0:
            results[doc_id] = {
                'title': title,
                'url': url,
                'score': score
            }

    conn.close()

    if use_pagerank and results:
        conn = sqlite3.connect("search_engine.db")
        cursor = conn.cursor()

        for doc_id in list(results.keys()):
            cursor.execute('SELECT score FROM pagerank WHERE doc_id = ?', (doc_id,))
            pr_result = cursor.fetchone()
            if pr_result:
                tfidf_score = results[doc_id]['score']
                pagerank_score = pr_result[0]

                max_tfidf = max(r['score'] for r in results.values())
                if max_tfidf > 0:
                    normalized_tfidf = tfidf_score / max_tfidf
                else:
                    normalized_tfidf = 0

                combined_score = 0.7 * normalized_tfidf + 0.3 * pagerank_score
                results[doc_id]['score'] = combined_score

        conn.close()

    sorted_results = sorted(results.items(), key=lambda x: x[1]['score'], reverse=True)
    return sorted_results[:10]


def term_at_a_time(query_terms, use_pagerank=False):
    """Term-at-a-time поиск"""
    if not query_terms:
        return []

    conn = sqlite3.connect("search_engine.db")
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) FROM documents')
    total_docs = cursor.fetchone()[0]

    if total_docs == 0:
        conn.close()
        return []

    term_data = {}
    all_doc_ids = set()

    for term in query_terms:
        cursor.execute('''
            SELECT d.id, dw.frequency
            FROM documents d
            JOIN document_words dw ON d.id = dw.doc_id
            JOIN words w ON dw.word_id = w.id
            WHERE w.word = ?
        ''', (term,))

        docs = {}
        for doc_id, freq in cursor.fetchall():
            docs[doc_id] = freq
            all_doc_ids.add(doc_id)

        doc_freq = len(docs)
        term_data[term] = {
            'docs': docs,
            'doc_freq': doc_freq,
            'idf': math.log((total_docs + 1) / (doc_freq + 1)) + 1 if doc_freq > 0 else 0
        }

    results = {}

    for doc_id in all_doc_ids:
        cursor.execute('SELECT title, url FROM documents WHERE id = ?', (doc_id,))
        doc_info = cursor.fetchone()

        if not doc_info:
            continue

        title, url = doc_info
        score = 0.0

        for term in query_terms:
            term_info = term_data.get(term)
            if term_info:
                freq = term_info['docs'].get(doc_id, 0)
                if freq > 0:
                    score += freq * term_info['idf']

        if score > 0:
            results[doc_id] = {
                'title': title,
                'url': url,
                'score': score
            }

    conn.close()

    if use_pagerank and results:
        conn = sqlite3.connect("search_engine.db")
        cursor = conn.cursor()

        for doc_id in list(results.keys()):
            cursor.execute('SELECT score FROM pagerank WHERE doc_id = ?', (doc_id,))
            pr_result = cursor.fetchone()
            if pr_result:
                tfidf_score = results[doc_id]['score']
                pagerank_score = pr_result[0]

                max_tfidf = max(r['score'] for r in results.values())
                if max_tfidf > 0:
                    normalized_tfidf = tfidf_score / max_tfidf
                else:
                    normalized_tfidf = 0

                combined_score = 0.7 * normalized_tfidf + 0.3 * pagerank_score
                results[doc_id]['score'] = combined_score

        conn.close()

    sorted_results = sorted(results.items(), key=lambda x: x[1]['score'], reverse=True)
    return sorted_results[:10]


def search(query, method='daat', use_pagerank=False):
    """Основная функция поиска"""
    query_terms = clean_query(query)

    if not query_terms:
        return []

    if method.lower() == 'daat':
        results = document_at_a_time(query_terms, use_pagerank)
    else:
        results = term_at_a_time(query_terms, use_pagerank)

    return results


def print_results(results):
    """Вывод результатов поиска"""
    if not results:
        print("No results found.")
        return

    print(f"\nFound {len(results)} results:")
    print("=" * 80)

    for i, (doc_id, data) in enumerate(results, 1):
        title = data.get('title', 'No title')
        if title:
            safe_title = ''.join(c for c in str(title) if ord(c) < 128)
        else:
            safe_title = "No title available"

        url = data.get('url', 'No URL')
        score = data.get('score', 0)

        print(f"{i:2}. {safe_title[:60]:60}")
        print(f"    URL: {url}")
        print(f"    Score: {score:.6f}")

        if '/wiki/' in url:
            page_name = url.split('/wiki/')[1].replace('_', ' ').title()
            page_name = page_name.replace('(machine_learning)', '')
            print(f"    Topic: {page_name}")

        print()
