"""Веб-интерфейс к модели: Streamlit -> HTTP API ClearML Serving."""
import os

import requests
import streamlit as st

URL = os.environ.get("SERVING_URL", "http://clearml-serving:8080/serve/sentiment")
EXAMPLES = {
    "Свой текст": "",
    "Позитивный": "Works perfectly, my kids love it. Highly recommend!",
    "Негативный": "Broke after two days, total waste of money.",
    "С отрицанием": "Not bad at all, I was pleasantly surprised.",
}

st.set_page_config(page_title="Amazon Reviews", page_icon="💬")
st.title("Тональность отзыва Amazon")
st.caption("Модель обучена на английских отзывах и развёрнута через ClearML Serving.")

example = st.selectbox("Пример", list(EXAMPLES))
text = st.text_area("Текст отзыва (на английском)", EXAMPLES[example], max_chars=5000, height=150)

if st.button("Определить", type="primary"):
    if not text.strip():
        st.warning("Введи текст отзыва.")
    else:
        try:
            r = requests.post(URL, json={"text": text}, timeout=20)
            if "английских слов" in r.text:
                st.warning("Не нашёл в тексте английских слов.")
                st.stop()
            r.raise_for_status()
            result = r.json()
            show = st.success if result["polarity"] == 2 else st.error
            show(result["label"])
            with st.expander("Ответ API"):
                st.json(result)
        except requests.RequestException as e:
            st.error("Сервис модели не отвечает. Попробуй через минуту.")
            print("serving error:", e)
