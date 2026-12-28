from __future__ import annotations

import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests


class TranslationService:
    _endpoint = "https://translate.googleapis.com/translate_a/single"

    _min_interval = 2.0
    _max_retries = 3
    _retry_delay = 5.0
    _last_request = None
    _cache = {}

    @staticmethod
    def _wait_for_request():
        last = TranslationService._last_request

        if last is not None:
            elapsed = time.monotonic() - last
            remaining = TranslationService._min_interval - elapsed

            if remaining > 0:
                time.sleep(remaining)

        TranslationService._last_request = time.monotonic()

    @staticmethod
    def _get_retry_delay(response, attempt):
        delay = TranslationService._retry_delay * (2 ** attempt)

        if response is not None:
            retry_after = response.headers.get("Retry-After")

            if retry_after:
                try:
                    delay = max(delay, float(retry_after))
                except ValueError:
                    try:
                        retry_date = parsedate_to_datetime(retry_after)
                        if retry_date.tzinfo is None:
                            retry_date = retry_date.replace(
                                tzinfo=timezone.utc
                            )
                        remaining = (
                            retry_date - datetime.now(timezone.utc)
                        ).total_seconds()
                        delay = max(delay, remaining)
                    except (ValueError, TypeError, OverflowError):
                        pass

        return delay

    @staticmethod
    def translate_to_pt_br(text: str) -> str:
        t = (text or "").strip()
        if not t:
            return ""

        # Cache temporário da execução
        if t in TranslationService._cache:
            print("⚪ Translation | Memory cache hit")
            return TranslationService._cache[t]

        params = {
            "client": "gtx",
            "sl": "en",
            "tl": "pt",
            "dt": "t",
            "q": t,
        }

        for attempt in range(TranslationService._max_retries + 1):

            res = None

            try:
                TranslationService._wait_for_request()

                res = requests.get(
                    TranslationService._endpoint,
                    params=params,
                    timeout=15
                )

                res.raise_for_status()
                break

            except requests.RequestException as e:

                retryable = (
                    isinstance(
                        e,
                        (requests.Timeout, requests.ConnectionError)
                    )
                    or (
                        res is not None
                        and res.status_code in (
                            429, 500, 502, 503, 504
                        )
                    )
                )

                if (
                    not retryable
                    or attempt >= TranslationService._max_retries
                ):
                    print(f"❌ Translation | Request failed | {e}")
                    raise

                delay = TranslationService._get_retry_delay(
                    res, attempt
                )

                print(
                    f"⚠️ Translation | Temporary failure | "
                    f"Retry {attempt + 1}/"
                    f"{TranslationService._max_retries} | "
                    f"Waiting {delay:.1f}s"
                )

                time.sleep(delay)

        data = res.json()

        if not isinstance(data, list) or not data or not isinstance(data[0], list):
            raise ValueError("Unexpected translation response")

        translated_parts = []
        for part in data[0]:
            if isinstance(part, list) and part and isinstance(part[0], str):
                translated_parts.append(part[0])

        translated = "".join(translated_parts).strip()
        if not translated:
            raise ValueError("Empty translation")

        # Armazena somente traduções bem-sucedidas
        TranslationService._cache[t] = translated

        return translated