# -*- coding: utf-8 -*-
import sqlite3
import config


def pagerank_pregel():
    """PageRank в стиле Pregel"""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()

    cursor.execute('SELECT id FROM documents')
    vertices = [row[0] for row in cursor.fetchall()]
    total_vertices = len(vertices)

    if total_vertices == 0:
        print("No documents found in database!")
        conn.close()
        return

    print(f"Found {total_vertices} documents in database")

    existing_docs = set(vertices)

    cursor.execute('''
        SELECT from_doc, to_doc 
        FROM links 
        WHERE from_doc IN ({}) AND to_doc IN ({})
    '''.format(','.join('?' * len(existing_docs)), ','.join('?' * len(existing_docs))),
                   list(existing_docs) * 2)

    edges = cursor.fetchall()
    print(f"Found {len(edges)} valid links between documents")

    outgoing = {doc_id: [] for doc_id in vertices}
    incoming = {doc_id: [] for doc_id in vertices}

    valid_edges = 0
    for from_doc, to_doc in edges:
        if from_doc in existing_docs and to_doc in existing_docs:
            outgoing[from_doc].append(to_doc)
            incoming[to_doc].append(from_doc)
            valid_edges += 1

    print(f"Created graph with {valid_edges} valid edges")

    pagerank = {v: 1.0 / total_vertices for v in vertices}

    print("\nStarting PageRank calculation...")
    print("-" * 40)

    for iteration in range(config.MAX_ITERATIONS):
        new_pagerank = {}

        dangling_sum = 0.0
        dangling_count = 0
        for doc_id in vertices:
            if not outgoing[doc_id]:
                dangling_sum += pagerank[doc_id]
                dangling_count += 1

        if dangling_count > 0:
            print(f"Iteration {iteration + 1}: {dangling_count} dangling nodes found")

        for doc_id in vertices:
            base_pr = (1 - config.DAMPING_FACTOR) / total_vertices

            inbound_sum = 0.0
            for neighbor in incoming[doc_id]:
                if outgoing[neighbor]:
                    inbound_sum += pagerank[neighbor] / len(outgoing[neighbor])

            dangling_contribution = 0.0
            if total_vertices > 0:
                dangling_contribution = config.DAMPING_FACTOR * dangling_sum / total_vertices

            new_pr = base_pr + config.DAMPING_FACTOR * inbound_sum + dangling_contribution
            new_pagerank[doc_id] = new_pr

        diff = 0.0
        for doc_id in vertices:
            diff += abs(new_pagerank[doc_id] - pagerank[doc_id])

        pagerank = new_pagerank

        print(f"Iteration {iteration + 1}: Difference = {diff:.10f}")

        if diff < config.TOLERANCE:
            print(f"\nConverged after {iteration + 1} iterations!")
            break

    total_pr = sum(pagerank.values())
    if abs(total_pr - 1.0) > 0.000001:
        print(f"\nNormalizing PageRank (sum was {total_pr:.6f})")
        for doc_id in pagerank:
            pagerank[doc_id] /= total_pr

    cursor.execute('DELETE FROM pagerank')
    for doc_id, score in pagerank.items():
        cursor.execute('INSERT OR REPLACE INTO pagerank (doc_id, score) VALUES (?, ?)',
                       (doc_id, score))

    conn.commit()

    print("\n" + "=" * 60)
    print("PAGERANK RESULTS (Pregel)")
    print("=" * 60)

    cursor.execute('''
        SELECT d.url, d.title, pr.score 
        FROM pagerank pr
        JOIN documents d ON pr.doc_id = d.id
        ORDER BY pr.score DESC
    ''')

    results = cursor.fetchall()

    if not results:
        print("No PageRank results to display")
    else:
        for i, (url, title, score) in enumerate(results, 1):
            display_title = title
            if not display_title and '/wiki/' in url:
                display_title = url.split('/wiki/')[1].replace('_', ' ').title()
                display_title = display_title.replace('(machine_learning)', '')

            if not display_title:
                display_title = url[:40]

            safe_title = ''.join(c for c in str(display_title) if ord(c) < 128)
            print(f"{i:2}. {safe_title[:40]:40} : {score:.6f}")

        final_sum = sum(score for _, _, score in results)
        print(f"\nTotal PageRank sum: {final_sum:.6f}")
        print(f"Number of documents: {len(results)}")

    conn.close()
    print("\n" + "=" * 60)
    print("PageRank (Pregel) calculation completed successfully!")
