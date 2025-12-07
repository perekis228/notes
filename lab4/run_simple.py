# -*- coding: utf-8 -*-
import parser
import pagerank_mr
import pagerank_pregel
import search


def run_simple_demo():
    """Демонстрация"""
    print("SEARCH")
    print("=" * 50)

    # 1. Парсинг
    print("\n[1] PARSING DOCUMENTS")
    print("-" * 30)
    parser.parse_all_documents()

    # 2. PageRank MapReduce
    print("\n[2] CALCULATING PAGERANK (MAPREDUCE)")
    print("-" * 30)
    pagerank_mr.pagerank_mapreduce()

    # 3. PageRank Pregel
    print("\n[3] CALCULATING PAGERANK (PREGEL)")
    print("-" * 30)
    pagerank_pregel.pagerank_pregel()

    # 4. Поиск
    print("\n[4] TESTING SEARCH")
    print("-" * 30)

    test_queries = [
        "machine learning",
        "artificial intelligence",
        "supervised"
    ]

    for query in test_queries:
        print(f"\nSearching for: '{query}'")
        print("-" * 20)

        # DAAT
        print("Document-at-a-time results:")
        results = search.search(query, method='daat', use_pagerank=True)
        if results:
            for i, (doc_id, data) in enumerate(results[:3], 1):
                title = data['title'][:50] if data['title'] else "No title"
                print(f"{i}. {title}")
                print(f"   Score: {data['score']:.4f}")
        else:
            print("No results found.")

        # TAAT
        print("Term-at-a-time results:")
        results = search.search(query, method='taat', use_pagerank=True)
        if results:
            for i, (doc_id, data) in enumerate(results[:3], 1):
                title = data['title'][:50] if data['title'] else "No title"
                print(f"{i}. {title}")
                print(f"   Score: {data['score']:.4f}")
        else:
            print("No results found.")

        print()


if __name__ == "__main__":
    run_simple_demo()
