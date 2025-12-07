# -*- coding: utf-8 -*-
import sqlite3
import config


def pagerank_mapreduce():
    """Реализация PageRank через MapReduce"""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()

    cursor.execute('SELECT id FROM documents')
    docs = [row[0] for row in cursor.fetchall()]
    total_docs = len(docs)

    if total_docs == 0:
        print("No documents found in database!")
        conn.close()
        return

    pagerank = {doc_id: 1.0 / total_docs for doc_id in docs}

    print(f"Calculating PageRank for {total_docs} documents")

    for iteration in range(config.MAX_ITERATIONS):
        outgoing_links = {}
        cursor.execute('SELECT from_doc, GROUP_CONCAT(to_doc) FROM links GROUP BY from_doc')
        for from_doc, to_docs_str in cursor.fetchall():
            if to_docs_str:
                to_docs = list(map(int, to_docs_str.split(',')))
                outgoing_links[from_doc] = to_docs

        dangling_sum = 0.0
        for doc_id in docs:
            if doc_id not in outgoing_links or not outgoing_links[doc_id]:
                dangling_sum += pagerank.get(doc_id, 0)

        new_pagerank = {}
        for doc_id in docs:
            pr_value = (1 - config.DAMPING_FACTOR) / total_docs

            cursor.execute('SELECT from_doc FROM links WHERE to_doc = ?', (doc_id,))
            inbound_links = [row[0] for row in cursor.fetchall()]

            inbound_sum = 0.0
            for from_doc in inbound_links:
                if from_doc in outgoing_links and outgoing_links[from_doc]:
                    inbound_sum += pagerank.get(from_doc, 0) / len(outgoing_links[from_doc])

            if total_docs > 0:
                pr_value += config.DAMPING_FACTOR * (inbound_sum + dangling_sum / total_docs)

            new_pagerank[doc_id] = pr_value

        diff = sum(abs(new_pagerank[d] - pagerank.get(d, 0)) for d in docs)
        pagerank = new_pagerank

        print(f"Iteration {iteration + 1}: Difference = {diff:.10f}")

        if diff < config.TOLERANCE:
            print(f"Converged after {iteration + 1} iterations!")
            break

    total_pr = sum(pagerank.values())
    if total_pr > 0:
        for doc_id in pagerank:
            pagerank[doc_id] /= total_pr

    cursor.execute('DELETE FROM pagerank')
    for doc_id, score in pagerank.items():
        cursor.execute('INSERT INTO pagerank (doc_id, score) VALUES (?, ?)', (doc_id, score))

    conn.commit()

    print("\n" + "=" * 60)
    print("PAGERANK RESULTS (MapReduce)")
    print("=" * 60)
    cursor.execute('''
        SELECT d.url, pr.score 
        FROM pagerank pr
        JOIN documents d ON pr.doc_id = d.id
        ORDER BY pr.score DESC
    ''')

    results = cursor.fetchall()
    for i, (url, score) in enumerate(results, 1):
        title = "Unknown"
        if '/wiki/' in url:
            title = url.split('/wiki/')[1].replace('_', ' ')
            title = title.replace('(machine_learning)', '').title()
        print(f"{i:2}. {title[:40]:40} : {score:.6f}")

    print(f"\nTotal PageRank sum: {sum(score for _, score in results):.6f}")

    conn.close()
    print("\nPageRank (MapReduce) calculation completed.")
