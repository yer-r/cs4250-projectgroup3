#-------------------------------------------------------------------------
# AUTHOR: Polina Skurikhina, Henry He, Harman Sekhon, Eric Kim
# FILENAME: indexer.py
# SPECIFICATION: Reads the faculty pages found by the crawler, extracts only
#                the designated searchable content, and creates the documents
#                and inverted_index collections.
# FOR: CS4250 Search Engine project (Biology department)
#-------------------------------------------------------------------------

from collections import Counter

import common


def build_index():
    db = common.get_db()
    db["documents"].drop()
    db["inverted_index"].drop()

    documents = []
    index = {}          # term -> list of postings
    doc_id = 0

    # Only target (faculty) pages have a facultyName
    for page in db["pages"].find({"facultyName": {"$ne": None}}).sort("_id", 1):
        content = common.extract_content(page["html"])
        if not content:
            print(f"  [skipped, no searchable content]  {page['url']}")
            continue

        doc_id += 1
        documents.append({
            "_id": doc_id,
            "url": page["url"],
            "facultyName": page["facultyName"],
            "content": content,
        })

        for term, tf in Counter(common.tokenize(content)).items():
            index.setdefault(term, []).append({"docId": doc_id, "tf": tf})

    if documents:
        db["documents"].insert_many(documents)
        db["inverted_index"].insert_many(
            [{"term": term, "postings": postings} for term, postings in sorted(index.items())]
        )
        db["inverted_index"].create_index("term", unique=True)

    return len(documents), len(index)


if __name__ == "__main__":
    n_docs, n_terms = build_index()
    print(f"Indexed {n_docs} documents and {n_terms} terms.")
