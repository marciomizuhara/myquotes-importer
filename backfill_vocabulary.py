"""Recover missing vocabulary translations. Dry run by default."""
import argparse

import importer.config  # Load local Gemini credentials

from app import app, db
from models import Vocabulary
from importer.services.translation_service import TranslationService


def recover_pending_translations(apply=False):
    with app.app_context():
        rows = Vocabulary.query.filter(
            (Vocabulary.translation == None) | (Vocabulary.translated_word == None)
        ).order_by(Vocabulary.id).all()
        print(f'Pending: {len(rows)}')
        if not rows:
            return
        results = TranslationService.translate_batch([
            {'word': v.word, 'text': v.text} for v in rows
        ])
        if len(results) != len(rows):
            raise ValueError('Unexpected result count')
        updates = []
        for v, result in zip(rows, results):
            translation = v.translation if v.translation is not None else result['translation']
            word = v.translated_word if v.translated_word is not None else result['translated_word']
            if not word or ((v.text or '').strip() and (not translation or word not in translation)):
                print(f'Skipped {v.id}: incompatible highlight; existing data preserved')
                continue
            print(f'\nID {v.id} | {v.word}')
            print(f'EN: {v.text}')
            print(f'PT: {translation}')
            print(f'Highlight: {word}')
            updates.append((v, translation, word))
        if not apply:
            print(f'\nDRY RUN: {len(updates)} eligible; no database changes.')
            return
        try:
            for v, translation, word in updates:
                if v.translation is None:
                    v.translation = translation
                if v.translated_word is None:
                    v.translated_word = word
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        print(f'\nCommitted: {len(updates)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Persist validated translations')
    args = parser.parse_args()

    recover_pending_translations(apply=args.apply)


if __name__ == '__main__':
    main()
