# מערכת ניתוח מכוניות יד שנייה

ניתוח מקצה לקצה של [מערך הנתונים Craigslist Used Cars](https://www.kaggle.com/datasets/austinreese/craigslist-vehicles) (כ־500,000 מודעות): צינור נתונים ב־Docker אל **DuckDB**, חמישה ניתוחים **מקוריים** עם דוח Markdown שנוצר אוטומטית, ו**תובנות AI** מ־Streamlit דרך Gemini `gemini-3.6-flash`.

**נתיב ההרצה הנתמך: `docker-compose.yml` בלבד.** Python במחשב המארח הוא אופציונלי עבור pytest. שלושה שירותים: `pipeline`, `analysis`, `app`.

הפיתוח מתבצע בשיטת **Spec-Driven Development**.

> **סטטוס:** `pipeline` טוען 377,748 מודעות; **Data Pipeline** מציג את דוח הוולידציה; **Original Analysis** מציג את דוח חמשת הניתוחים ב־Markdown; **AI Insights** שולח אגרגציות אל Gemini `gemini-3.6-flash`. כל ארבע שגיאות Gemini טופלו בממשק החי (מפתח חסר, רשת, תגובה לא תקינה, ושגיאת API כללית). ראיות שלב 5 של המטלה נמצאות ב־`screenshots/` וב־`AI_USAGE_LOG.md`.

## Spec-kit / SDD

בודקים: התחילו ב־**`spec-kit/`**.

| ארטיפקט | נתיב |
| --- | --- |
| חוקה | `spec-kit/constitution.md` |
| תוכנית שינוי | `spec-kit/change-plan.md` |
| מפרט הפיצ'ר, תוכנית, משימות | `spec-kit/specs/001-used-cars-system/` |

ה־CLI של spec-kit יצר גם את `.specify/` (תבניות, סקריפטים, זיכרון החוקה) ומיומנויות Cursor תחת `.cursor/skills/` (`/speckit-constitution`, `/speckit-specify`, …). `.specify/feature.json` מצביע אל תיקיית הפיצ'ר של המטלה.

## ארכיטקטורה (שלושה שירותי Compose)

| שירות | תפקיד | פקודה |
| --- | --- | --- |
| **`pipeline`** | הורדה (Kaggle API או קובץ מקומי), ניקוי, טעינה ל־DuckDB, וולידציה | `docker compose run --rm pipeline` |
| **`analysis`** | חמישה ניתוחי SQL מקוריים, גרפים, דוח Markdown | `docker compose run --rm analysis` |
| **`app`** | ממשק Streamlit (דוח pipeline, דוח ניתוח, Generate Insights) | `docker compose up --build app` |

שלושתם חולקים רשת Compose אחת (`used-cars`) ואת אותן תיקיות מארח: `./data` → `/app/data`, `./reports` → `/app/reports`. DuckDB רץ בתהליך (אין שרת מסד נתונים) ב־`data/processed/vehicles.duckdb`.

**סדר הרצה:** `pipeline` → `analysis` → `app`. אין `depends_on` מ־`app` אל משימות האצווה: השירותים האלה יוצאים כשהם מסיימים, וחיבורם כתלויות היה מריץ מחדש את הטעינה של כ־1.5 GB בכל הפעלת ממשק.

## דרישות מקדימות

- Docker Desktop (Compose v2), **פועל**
- Git
- טוקן Kaggle API **או** קובץ zip/CSV של מערך הנתונים שהורד ידנית
- כ־2 GB פנויים בדיסק: הורדה של 275 MB שנפרסת לקובץ CSV של 1.45 GB
- מפתח Gemini API מ־[Google AI Studio](https://aistudio.google.com/apikey) עבור כפתור **Generate Insights**

אם `docker compose` אומר `Docker Desktop is unable to start`, פתחו את Docker Desktop מתפריט Start והמתינו עד שהוא תקין, ואז נסו שוב.

## מכונה נקייה (README בלבד)

בשכפול חדש, עם Docker, נתוני Kaggle או טוקן, ומפתחות:

### Windows (PowerShell)

```powershell
# 1. Clone the project and enter its directory
git clone https://github.com/shaninadav5/Used-Cars-Analysis-System.git
cd Used-Cars-Analysis-System

# 2. Prepare the personal configuration file and insert keys (or place the dataset file manually)
copy .env.example .env
notepad .env

# 3. Run the pipeline and analysis steps via Docker
docker compose run --rm pipeline
docker compose run --rm analysis

# 4. Bring up the application (interface)
docker compose up --build app
```


פתחו http://127.0.0.1:8501/

### Unix (macOS / Linux)

```sh
git clone https://github.com/shaninadav5/Used-Cars-Analysis-System.git
cd Used-Cars-Analysis-System

cp .env.example .env
# edit .env (same variables as above)

docker compose run --rm pipeline
docker compose run --rm analysis
docker compose up --build app
```

פתחו http://127.0.0.1:8501/

אין טוקן Kaggle? הורידו את מערך הנתונים מ[דף המערך](https://www.kaggle.com/datasets/austinreese/craigslist-carstrucks-data)
והניחו את ה־`.zip` או את ה־`.csv` ב־`data/raw/` במקום. קובץ קיים תמיד
מנצח את ה־API, כך שההורדה של כ־275 MB קורית לכל היותר פעם אחת; הרצות מאוחרות
משתמשות בו מחדש ובונות את הטבלה מאפס.

**הממשק כבר בנוי, הנתונים כבר טעונים:** `docker compose up app` (הוסיפו `--build` אחרי שינויי קוד). צרו מחדש את `app` אחרי שינוי `GEMINI_API_KEY` ב־`.env`.

## פרטי Pipeline

צפו לכדקה של טעינה אחרי ההורדה. ההרצה מדפיסה כל
בדיקת וולידציה וכותבת את [`reports/pipeline_validation.md`](reports/pipeline_validation.md).

קודי יציאה: `0` נטען ותקין, `1` נטען אבל בדיקה נכשלה, `2` אין מערך נתונים
זמין.

## פרטי Analysis

כותב את [`reports/original_analysis.md`](reports/original_analysis.md) וחמישה קובצי PNG תחת `reports/charts/`. קודי יציאה: `0` הדוח נכתב, `2` אין מחסן DuckDB (הריצו קודם את ה־pipeline).

לשונית Streamlit **Data Pipeline** מציגה את דוח הוולידציה. **Original Analysis** מציגה את הדוח והגרפים שנוצרו. **AI Insights** קוראת ל־Gemini `gemini-3.6-flash` עם סטטיסטיקות מצטברות. שגיאות משוימות מכסות מפתח חסר, רשת, JSON לא תקין, מכסה, וגם Gemini HTTP 400 / 403 / 404. הרצה מוצלחת נשמרת במטמון ב־`reports/last_insights.json` כדי שאפשר יהיה להדגים את הנקודות בלי קריאה בתשלום שנייה. רעננו את הלשוניות אחרי הרצה מחדש של `pipeline` או `analysis`.

## בדיקות

בדיקות יחידה בלבד (בלי Kaggle, בלי Gemini, בלי ה־CSV המלא):

```powershell
docker compose run --rm app pytest tests/unit -q
```

אותה פקודה ב־Unix. האימג'ים הם Python **3.11** (`python:3.11-slim-bookworm`); התלויות מקובעות ב־`requirements.txt`.

## סביבה

ראו `.env.example`. אל תעשו commit ל־`.env`, ל־JSON של Kaggle, או למערך הנתונים הגולמי.

| משתנה | בשימוש על ידי | הערות |
| --- | --- | --- |
| `KAGGLE_API_TOKEN` | pipeline | אופציונלי. טוקן אחד מ[הגדרות Kaggle API](https://www.kaggle.com/settings/api) ("Generate New Token"). בלעדיו, הניחו בעצמכם את ה־zip או ה־CSV ב־`data/raw/` |
| `KAGGLE_USERNAME` / `KAGGLE_KEY` | pipeline | חלופה ישנה לטוקן, מתוך `kaggle.json` שנוצר תחת "Legacy API Credentials". הגדירו אחת מהצורות, לא את שתיהן |
| `GEMINI_API_KEY` | Generate Insights | נדרש לכפתור AI Insights. העתיקו `.env.example` אל `.env`, הגדירו את המפתח מ־[Google AI Studio](https://aistudio.google.com/apikey), והפעילו מחדש את `app` |
| `UC_SIMULATE_INSIGHTS_ERROR` | Generate Insights | לדמו בלבד. `network`, `missing`, או `invalid`, ואז צרו מחדש את `app`. השאירו ריק לקריאה אמיתית |
| `UC_DATA_DIR` | כולם | דריסת ברירת מחדל אופציונלית לשורש `data/`; בשימוש בבדיקות יחידה |
| `UC_REPORTS_DIR` | כולם | דריסת ברירת מחדל אופציונלית לשורש `reports/` |
| `UC_DUCKDB_PATH` | כולם | דריסת ברירת מחדל אופציונלית לנתיב קובץ ה־DuckDB |

### מיקומי נתונים

| נתיב | תוכן |
| --- | --- |
| `data/raw/` | zip/CSV של מערך המקור. ב־gitignore, בשימוש חוזר בין הרצות |
| `data/processed/vehicles.duckdb` | טבלת `listings` הנקייה |
| `reports/` | Markdown וגרפים שנוצרו |

## שימוש ב־AI

כל סיוע AI במהלך הפיתוח מתועד ב־[`AI_USAGE_LOG.md`](AI_USAGE_LOG.md).

## צילומי מסך

צילומי המערכת הפועלת נמצאים ב־`screenshots/`. כל ארבע שגיאות Gemini צולמו באפליקציה החיה. צילומי OpenAI הישנים הם `OPENAI-step3.1`–`OPENAI-step3.4`.

| צילום מסך | מציג |
| --- | --- |
| `step1.1.png` | **Data Pipeline** אחרי הטעינה האמיתית: הוולידציה עברה |
| `step1.2.png` | בדיקות אחרי טעינה: 377,748 שורות, כל החמש PASS |
| `step2.1.png` | כותרת דוח **Original Analysis** |
| `step2.1b.png` | ניתוח 1, מקטע SQL (שאילתה מכווצת) |
| `step2.2.png` | KPI של ניתוח 1 (20 מותגים; Ford 1985 / Porsche 2005) וגרף השפל |
| `step2.3.png` | KPI של ניתוח 2 (4WD +88.5% מול FWD ב־150k+) |
| `step2.3-chart.png` | תרשים קופסה של ניתוח 2 לפי הנעה |
| `step2.4.png` | ניתוח 3, פרמיית מדינה ל־F-150 (UT +12.8%, MD −13.9%) |
| `step2.5.png` | ניתוח 4, מס דילר (+103.3% בממוצע) |
| `step2.6.png` | ניתוח 5, אי־התאמה 4.14% (4,613 מתוך 111,447) ומפת חום |
| `collector_tipping_age.png` | קובץ הגרף של ניתוח 1 |
| `price_per_mile_by_drivetrain.png` | קובץ הגרף של ניתוח 2 |
| `state_model_premium.png` | קובץ הגרף של ניתוח 3 |
| `dealer_vs_owner.png` | קובץ הגרף של ניתוח 4 |
| `title_condition_mismatch.png` | קובץ הגרף של ניתוח 5 |
| `OPENAI-step3.1.png` | שגיאת חלק 3 (OpenAI, היסטורי): מפתח חסר |
| `OPENAI-step3.2.png` | שגיאת חלק 3 (OpenAI, היסטורי): מכסה חרגה |
| `OPENAI-step3.3.png` | שגיאת חלק 3 (OpenAI, היסטורי): לא ניתן להגיע ל־API |
| `OPENAI-step3.4.png` | שגיאת חלק 3 (OpenAI, היסטורי): ה־API החזיר שגיאה |
| `step3.5.png` | הצלחת חלק 3: בדיקות היחידה של pytest עברו |
| `step5.1.png` | לשונית **AI Insights** עם Generate Insights והערת מטמון |
| `step5.2.png` | נקודות מגמה, חריגה ומתאם מהמטמון |
| `insights.png` | **AI Insights** עם נקודות מגמה, חריגה ומתאם |
| `insights-missing-key.png` | הודעת **AI Insights** על `OPENAI_API_KEY` חסר (היסטורי) |
| `gemini-missing-api-key.png` | שגיאת Gemini: חסר `GEMINI_API_KEY` |
| `gemini-network-error.png` | שגיאת Gemini: לא ניתן להגיע ל־API |
| `gemini-invalid-response.png` | שגיאת Gemini: תגובת מודל לא קריאה |
| `gemini-api-error.png` | שגיאת Gemini: שגיאת API כללית (מפתח או תוכנית) |
