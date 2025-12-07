# -*- coding: utf-8 -*-
import sqlite3
import re
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
import time
from collections import Counter
import config


def init_database():
    """Инициализация базы данных"""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT UNIQUE,
            title TEXT,
            content TEXT,
            links_count INTEGER DEFAULT 0
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT UNIQUE
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS document_words (
            doc_id INTEGER,
            word_id INTEGER,
            frequency INTEGER,
            FOREIGN KEY (doc_id) REFERENCES documents(id),
            FOREIGN KEY (word_id) REFERENCES words(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS links (
            from_doc INTEGER,
            to_doc INTEGER,
            FOREIGN KEY (from_doc) REFERENCES documents(id),
            FOREIGN KEY (to_doc) REFERENCES documents(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pagerank (
            doc_id INTEGER PRIMARY KEY,
            score REAL,
            FOREIGN KEY (doc_id) REFERENCES documents(id)
        )
    ''')

    conn.commit()
    return conn


def clean_text(text):
    """Очистка текста от лишних символов"""
    text = re.sub(r'\[[0-9]*]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.lower()
    return text


def extract_words(text):
    """Извлечение слов из текста"""
    words = re.findall(r'\b[a-z]{3,}\b', text.lower())
    return words


def parse_page(url, session):
    """Парсинг одной страницы"""
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = session.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        for elem in soup(['script', 'style', 'nav', 'footer', 'aside', 'table']):
            elem.decompose()

        title = soup.title.string if soup.title else url
        content = soup.get_text()
        content = clean_text(content)[:5000]

        words = extract_words(content)
        word_freq = Counter(words[:config.MAX_WORDS_PER_DOC])

        links = []
        for link in soup.find_all('a', href=True):
            full_url = urljoin(url, link['href'])

            for start_url in config.START_URLS:
                if full_url.startswith(start_url) and full_url != url:
                    links.append(start_url)
                    break

        return {
            'url': url,
            'title': title,
            'content': content[:1000],
            'words': word_freq,
            'links': list(set(links))
        }
    except Exception as e:
        print(f"Error parsing {url}: {e}")
        return None


def parse_all_documents():
    """Парсинг всех начальных документов"""
    conn = init_database()
    cursor = conn.cursor()

    session = requests.Session()
    url_to_id = {}

    print("Parsing initial documents...")
    print("=" * 50)

    for url in config.START_URLS:
        print(f"Parsing: {url}")
        data = parse_page(url, session)

        if not data:
            print(f"Failed to parse: {url}")
            continue

        safe_title = data['title'] or url
        safe_title = ''.join(char for char in safe_title if ord(char) < 128)

        cursor.execute('''
            INSERT OR REPLACE INTO documents (url, title, content, links_count)
            VALUES (?, ?, ?, ?)
        ''', (data['url'], safe_title, data['content'], len(data['links'])))

        conn.commit()

        cursor.execute('SELECT id FROM documents WHERE url = ?', (data['url'],))
        result = cursor.fetchone()
        if result:
            doc_id = result[0]
            url_to_id[data['url']] = doc_id
        else:
            continue

        word_count = 0
        for word, freq in data['words'].items():
            cursor.execute('INSERT OR IGNORE INTO words (word) VALUES (?)', (word,))
            cursor.execute('SELECT id FROM words WHERE word = ?', (word,))
            word_result = cursor.fetchone()
            if word_result:
                word_id = word_result[0]
                cursor.execute('''
                    INSERT OR REPLACE INTO document_words (doc_id, word_id, frequency)
                    VALUES (?, ?, ?)
                ''', (doc_id, word_id, freq))
                word_count += 1

        print(f"  [OK] Saved: {safe_title[:60]}...")
        print(f"      Words: {word_count}, Links: {len(data['links'])}")
        time.sleep(1)

    print("\nCreating links between documents...")
    print("-" * 30)

    for url, from_doc_id in url_to_id.items():
        data = parse_page(url, session)
        if data and 'links' in data:
            for link_url in data['links']:
                if link_url in url_to_id and link_url != url:
                    to_doc_id = url_to_id[link_url]
                    cursor.execute('''
                        INSERT OR IGNORE INTO links (from_doc, to_doc)
                        VALUES (?, ?)
                    ''', (from_doc_id, to_doc_id))

    conn.commit()

    cursor.execute('SELECT COUNT(*) FROM documents')
    doc_count = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM links')
    link_count = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(DISTINCT word_id) FROM document_words')
    word_count = cursor.fetchone()[0]

    conn.close()

    print("\n" + "=" * 50)
    print("PARSING COMPLETED!")
    print("=" * 50)
    print(f"Documents: {doc_count}")
    print(f"Links between documents: {link_count}")
    print(f"Unique words: {word_count}")
    print("=" * 50)

    return True
