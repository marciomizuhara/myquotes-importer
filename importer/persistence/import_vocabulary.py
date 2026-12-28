# importer/persistence/import_vocabulary_db.py

from __future__ import annotations

from importer.config import ENABLE_VOCABULARY_TRANSLATION
from importer.persistence.vocabulary_cache import VocabularyCache
from importer.services.translation_service import TranslationService

from app import app, db
from models import Book, Vocabulary


def import_vocabulary(vocabularies_detected: list[dict]):
    """
    Persiste Vocabulary no DB e atualiza o VocabularyCache
    SOMENTE após commit bem-sucedido.
    """
    if not vocabularies_detected:
        print("📘 Vocabulary | nothing to import.")
        return

    vocab_cache = VocabularyCache()

    inserted = 0
    skipped = 0

    with app.app_context():
        # cache de livros por título (case-insensitive)
        existing_books = {
            b.title.lower(): b
            for b in Book.query.all()
        }

        pending = []
        confirmed_keys = []
        queued_keys = set()
        for v in vocabularies_detected:
            book_title = (v.get("book") or "").strip()
            if not book_title:
                skipped += 1
                continue

            loc_start = v.get("location_start")
            if loc_start is None:
                skipped += 1
                continue

            # ✅ Cache check (idempotência)
            if vocab_cache.exists(book_title, int(loc_start)):
                skipped += 1
                continue

            book = existing_books.get(book_title.lower())
            if not book:
                # tenta encontrar no DB por ilike (fallback)
                book = Book.query.filter(Book.title.ilike(book_title)).first()
                if book:
                    existing_books[book_title.lower()] = book

            if not book:
                print(f"⚠️ Vocabulary skipped (book not found): {book_title}")
                skipped += 1
                continue

            word = (v.get("word") or "").strip()
            if not word:
                skipped += 1
                continue

            # ✅ evita duplicata no DB também (mesma chave lógica)
            key = (book.id, int(loc_start))
            if key in queued_keys:
                skipped += 1
                continue

            existing_vocab = Vocabulary.query.filter(
                Vocabulary.book_id == book.id,
                Vocabulary.location_start == int(loc_start)
            ).first()
            if existing_vocab:
                confirmed_keys.append((book_title, int(loc_start)))
                skipped += 1
                continue

            text_en = (v.get("text") or "").strip()

            translation = None
            translated_word = None

            vocab = Vocabulary(
                book_id=book.id,
                location_start=int(loc_start),
                location_end=int(v.get("location_end") or loc_start),
                text=text_en,
                translation=translation,
                word=word,
                translated_word=translated_word,
                notes=None,
                page=v.get("page"),
                is_active=1,
                status="again",
            )

            db.session.add(vocab)
            pending.append(vocab)
            queued_keys.add(key)
            confirmed_keys.append((book_title, int(loc_start)))
            inserted += 1

            print(
                f"📘 Vocabulary queued | "
                f"Book: {book.title} | "
                f"Word: {word} | "
                f"Location: {vocab.location_start}-{vocab.location_end}"
            )

        if ENABLE_VOCABULARY_TRANSLATION:
            for start in range(0, len(pending), 20):
                batch = pending[start:start + 20]
                try:
                    results = TranslationService.translate_batch([
                        {"word": vocab.word, "text": vocab.text}
                        for vocab in batch
                    ])
                    if len(results) != len(batch):
                        raise ValueError("Unexpected translation count")
                    for vocab, result in zip(batch, results):
                        vocab.translation = result["translation"] or None
                        vocab.translated_word = result["translated_word"]
                        print(
                            f"🌍 ETL | Translated | "
                            f"{vocab.word} → {vocab.translated_word}"
                        )
                except Exception as e:
                    print(
                        f"⚠️ ETL | Translation batch failed | "
                        f"{len(batch)} pending | {e}"
                    )
        elif pending:
            print(f"⏸️ ETL | Translation bypassed | {len(pending)} records")

        db.session.commit()

        # ✅ só marca cache depois do commit
        for book_title, loc_start in confirmed_keys:
            vocab_cache.mark(book_title, loc_start)

        # ✅ persiste o cache
        vocab_cache.save()

    print("✅ Vocabulary commit completed successfully.")
    print(f"🟢 Inserted: {inserted}")
    print(f"⚪ Skipped: {skipped}")