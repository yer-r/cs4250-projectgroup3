#-------------------------------------------------------------------------
# AUTHOR: Polina Skurikhina, Henry He, Harman Sekhon, Eric Kim
# FILENAME: search.py
# SPECIFICATION: Command-line search engine for the faculty pages. Ranks the
#                documents for any query with BM25 using the inverted_index
#                collection, then fetches the ranked documents from the
#                documents collection and shows link, faculty name and a text
#                snippet, 5 results per page.
# FOR: CS4250 Search Engine Project (Biology department)
#-------------------------------------------------------------------------

import math
import re
from collections import defaultdict

import common

K1 = 1.2
B = 0.75
PAGE_SIZE = 5
SNIPPET_LENGTH = 220


# ---------------------------------------------------------
# Ranking (BM25)
# ---------------------------------------------------------
def load_statistics(db):
    """Number of documents, length of each document and average length.
    Document lengths come from the postings (sum of tf per docId)."""
    n_docs = db["documents"].count_documents({})
    lengths = {
        row["_id"]: row["length"]
        for row in db["inverted_index"].aggregate([
            {"$unwind": "$postings"},
            {"$group": {"_id": "$postings.docId", "length": {"$sum": "$postings.tf"}}},
        ])
    }
    average = sum(lengths.values()) / len(lengths) if lengths else 0.0
    return n_docs, lengths, average


def rank_documents(db, query, stats):
    """Returns ([(docId, score), ...] best first, query terms)."""
    n_docs, lengths, average = stats
    terms = sorted(set(common.tokenize(query)))
    scores = defaultdict(float)

    for entry in db["inverted_index"].find({"term": {"$in": terms}}):
        df = len(entry["postings"])
        idf = math.log10(1 + (n_docs - df + 0.5) / (df + 0.5))
        for posting in entry["postings"]:
            tf = posting["tf"]
            norm = K1 * (1 - B + B * lengths[posting["docId"]] / average)
            scores[posting["docId"]] += idf * (tf * (K1 + 1)) / (tf + norm)

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ranked, terms


# ---------------------------------------------------------
# Snippets and display
# ---------------------------------------------------------
def make_snippet(content, terms, length=SNIPPET_LENGTH):
    """A short piece of the indexed text around the first query term found."""
    position = 0
    if terms:
        match = re.search(r"\b(" + "|".join(map(re.escape, terms)) + r")", content, re.I)
        if match:
            position = match.start()

    start = max(0, position - 60)
    if start > 0:                                   # begin at a word boundary
        start = content.find(" ", start) + 1 or start
    end = min(len(content), start + length)
    if end < len(content):                          # end at a word boundary
        end = content.rfind(" ", start, end) if content.rfind(" ", start, end) > start else end

    snippet = content[start:end].strip()
    return ("..." if start > 0 else "") + snippet + ("..." if end < len(content) else "")


def show_page(db, ranked, terms, page):
    chunk = ranked[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    documents = {d["_id"]: d for d in db["documents"].find({"_id": {"$in": [i for i, _ in chunk]}})}

    print()
    for number, (doc_id, score) in enumerate(chunk, start=page * PAGE_SIZE + 1):
        doc = documents[doc_id]
        print(f"{number}. {doc['facultyName']}   (score {score:.3f})")
        print(f"   {doc['url']}")
        print(f"   {make_snippet(doc['content'], terms)}\n")


def main():
    db = common.get_db()
    stats = load_statistics(db)
    if stats[0] == 0:
        print("The documents collection is empty. Run crawler.py and indexer.py first.")
        return

    while True:
        query = input("\nSearch faculty research (blank to quit): ").strip()
        if not query:
            break

        ranked, terms = rank_documents(db, query, stats)
        if not ranked:
            print("No results.")
            continue

        pages = math.ceil(len(ranked) / PAGE_SIZE)
        page = 0
        while True:
            show_page(db, ranked, terms, page)
            print(f"Page {page + 1} of {pages}  ({len(ranked)} results)  "
                  "[n] next  [p] previous  [s] new search  [q] quit")
            command = input("> ").strip().lower()
            if command == "n" and page < pages - 1:
                page += 1
            elif command == "p" and page > 0:
                page -= 1
            elif command == "s":
                break
            elif command == "q":
                return


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print()
