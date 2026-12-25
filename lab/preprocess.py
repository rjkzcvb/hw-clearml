"""Очистка текста. Один и тот же код работает и в пайплайне, и в serving:
если чистить по-разному, модель в проде увидит не те данные, на которых училась
(training-serving skew).
"""


def clean_text(text):
    import re
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    # отрицания оставляем: "not bad" и "bad" - разный смысл
    stop = ENGLISH_STOP_WORDS - {"not", "no", "never", "nor", "cannot"}
    text = str(text or "").lower()
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = text.replace("can't", "can not").replace("won't", "will not")
    text = re.sub(r"n't\b", " not", text)
    text = re.sub(r"[^a-z]+", " ", text)
    return " ".join(w for w in text.split() if len(w) > 1 and w not in stop)


class Preprocess(object):
    """Интерфейс clearml-serving: запрос -> preprocess -> model.predict -> postprocess."""

    def preprocess(self, body, state, collect_custom_statistics_fn=None):
        text = clean_text(body.get("text"))
        if not text:
            raise ValueError("в поле text нет английских слов")
        return [text]

    def postprocess(self, data, state, collect_custom_statistics_fn=None):
        polarity = int(data[0])
        return {"polarity": polarity, "label": "Positive" if polarity == 2 else "Negative"}
