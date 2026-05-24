# cybersquatting_ML

Детекция киберсквоттинга в мессенджерах: по логину, display name и ИНН владельца бота определяем, похож ли аккаунт на подделку известного бренда.

---

## Быстрый старт (Docker Compose)

Нужны [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows / macOS) или Docker Engine (Linux).

```bash
cd cybersquatting_ML
docker compose up -d
```

 в браузере: **http://localhost:8501**



---

## Если меняешь датасет, справочник или код

В образ попадают **`models/`**, **`legit_campaigns.json`** и Python-файлы. CSV из `data/` в контейнер не копируются.

###  правки в `legit_campaigns.json` (logins, inn, кампании)

Модель переобучать не обязательно, но образ нужно пересобрать — JSON зашит в image:

```bash
docker compose down
docker compose up -d --build
```

### Новый или изменённый обучающий датасет


```bash

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS
pip install -r requirements.txt

#  Генераторы → train_all.csv → модель
python synthetic_scam.py
python synthetic_scam_personal.py
python synthetic_legit_personal.py
python synthetic_legit_campaign.py
python main_app.py
python train_model.py

# 3. Пересборка образа и запуск
docker compose down
docker compose up -d --build
```

Без шага 2 контейнер будет крутить **старую** модель из предыдущей сборки.



---

## Локальный запуск без Docker

```bash
cd cybersquatting_ML
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Нужны файлы `models/rf_scam.joblib` и `models/model_meta.json` (см. блок про обучение выше).

---

## Структура проекта

| Путь | Назначение |
|------|------------|
| `legit_campaigns.json` | Справочник кампаний: название, latin, logins, inn |
| `features.py` | Фичи, сравнение с брендами, правило по ИНН |
| `synthetic_*.py` | Генераторы обучающих CSV |
| `main_app.py` | Склейка CSV → `data/train_all.csv` |
| `train_model.py` | Random Forest → `models/rf_scam.joblib` |
| `app.py` | Веб-интерфейс (Streamlit) |
| `max_table.py` | Схема колонок датасета |
| `data/` | CSV датасетов  |
| `models/` | Обученная модель |

---

## Стек

- Python 3.12,
- pandas, scikit-learn, joblib, streamlit
- Docker + Docker Compose
