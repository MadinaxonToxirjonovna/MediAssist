"""
AI diagnosis client.

Two modes:
  - "mock"  (default) — rule-based responses. Lets the whole app run with
                        zero external dependencies.
  - "claude"            — calls the Anthropic API. Activated by setting
                        ANTHROPIC_API_KEY. Supports vision via base64 images.

The mock includes a small symptom-keyword table covering common conditions so
the demo feels reasonable. Replace with a real model / API in production.
"""

from __future__ import annotations

import base64
import os
import re
from dataclasses import dataclass
from typing import Any

# Anthropic SDK is optional — only imported if a key is set.
_ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
_ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")


@dataclass
class DiagnosisResponse:
    summary_en: str
    summary_uz: str
    likely_conditions: list[dict]
    advice_en: list[str]
    advice_uz: list[str]
    urgency: str  # 'low' | 'moderate' | 'high' | 'emergency'
    used_model: str


# ---------- Mock rule-based diagnoser ----------

def _c(condition_en, condition_uz, urgency, advice_en, advice_uz):
    return {
        "condition_en": condition_en,
        "condition_uz": condition_uz,
        "urgency": urgency,
        "advice_en": advice_en,
        "advice_uz": advice_uz,
    }


# Broad multi-disease rules (mock mode). Keys are *stems* (root fragments) so
# that natural/inflected forms match too — e.g. the stem "bosh og" matches
# "bosh og'rig'i", "bosh og'riyapti", "boshim og'riyapti". Matching is also
# apostrophe-insensitive ("og'ri" == "ogri") and accent-tolerant.
_SYMPTOM_RULES: list[tuple[list[str], dict]] = [
    (
        ["tashna", "chanqa", "qand", "shakar", "ko'p suv", "tez siy", "tez-tez siy", "polyuri", "thirst", "frequent urin", "glyukoza"],
        _c("Possible diabetes mellitus", "Diabet (qandli diabet) ehtimoli", "moderate",
           ["Get a fasting blood glucose / HbA1c test.", "Use the diabetes screening tool on this site."],
           ["Och qoringa qondagi shakar / HbA1c testidan o'ting.", "Saytdagi diabet skrining vositasidan foydalaning."]),
    ),
    (
        ["bosh og", "boshim og", "bosh ayl", "boshim ayl", "migren", "migraine", "headache"],
        _c("Possible migraine / tension headache", "Migren yoki bosh og'rig'i", "low",
           ["Rest in a dark room, hydrate.", "If it's a sudden 'worst headache ever', seek emergency care."],
           ["Qorong'i xonada dam oling, suyuqlik iching.", "To'satdan juda kuchli bosh og'rig'i bo'lsa shoshilinch yordam chaqiring."]),
    ),
    (
        ["qon bosim", "bosim ko", "bosim bal", "yuqori bosim", "gipertoni", "hypertens", "high blood pressure"],
        _c("Possible hypertension", "Gipertoniya (yuqori qon bosimi)", "moderate",
           ["Measure blood pressure twice daily for several days.", "Reduce salt; consult a doctor about treatment."],
           ["Bir necha kun kuniga 2 marta qon bosimini o'lchang.", "Tuzni kamaytiring; davolanish bo'yicha shifokorga murojaat qiling."]),
    ),
    (
        ["isit", "istma", "harorat", "temperatur", "fever", "junjik", "titroq", "qaltira"],
        _c("Fever — possible infection", "Isitma — infeksiya ehtimoli", "moderate",
           ["Rest, drink fluids, paracetamol for fever.", "See a doctor if fever is above 38.5°C or lasts more than 3 days."],
           ["Dam oling, ko'p suyuqlik iching, isitmaga paratsetamol.", "Isitma 38.5°C dan yuqori yoki 3 kundan ortiq bo'lsa shifokorga boring."]),
    ),
    (
        ["yo'tal", "yotal", "tomoq og", "tomog og", "shamol", "tumov", "nazla", "burun bit", "burun oq", "cough", "sore throat", "runny nose", "gripp", "flu"],
        _c("Possible cold / flu / respiratory infection", "Shamollash, gripp yoki nafas yo'llari infeksiyasi", "low",
           ["Rest, warm fluids, paracetamol.", "See a doctor if breathing is hard or symptoms worsen after 3 days."],
           ["Dam oling, iliq suyuqlik, paratsetamol.", "Nafas qiyinlashsa yoki 3 kundan keyin yomonlashsa shifokorga boring."]),
    ),
    (
        ["covid", "kovid", "hid bilm", "hid sezm", "ta'm yo", "tam yo", "loss of smell", "loss of taste"],
        _c("Possible COVID-19 / viral infection", "COVID-19 yoki virusli infeksiya ehtimoli", "moderate",
           ["Take a COVID test and isolate.", "Seek care if breathing becomes difficult."],
           ["COVID testidan o'ting va izolyatsiya qiling.", "Nafas qiyinlashsa tibbiy yordam oling."]),
    ),
    (
        ["teri", "toshma", "qichi", "qichish", "rash", "itch", "ekzema", "psoriaz", "qizar", "dog'", "chipqon", "yara"],
        _c("Possible skin condition / allergic reaction", "Teri kasalligi yoki allergik reaksiya", "low",
           ["Avoid new soaps/cosmetics; keep the area clean.", "See a dermatologist if it spreads or persists."],
           ["Yangi sovun/kosmetikadan saqlaning; joyni toza saqlang.", "Tarqalsa yoki davom etsa dermatologga boring."]),
    ),
    (
        ["ko'krak og", "kokrak og", "chest pain", "yurak og", "yurak san", "yurak tez", "yurak ur", "nafas qis", "nafas yet", "nafas ol", "shortness of breath", "palpitation", "bo'g'il"],
        _c("Chest pain / breathing difficulty — possible cardiac issue", "Ko'krak og'rig'i / nafas qisilishi — yurak muammosi bo'lishi mumkin", "emergency",
           ["Call emergency services NOW (103 in Uzbekistan).", "Do not drive yourself."],
           ["DARHOL 103 ga qo'ng'iroq qiling.", "O'zingiz mashina haydamang."]),
    ),
    (
        ["qorin og", "qorin san", "ich og", "ich ket", "diarrhea", "qus", "qayt", "ko'ngil ayn", "kongil ayn", "nausea", "vomit", "oshqozon", "gastrit", "ich qot"],
        _c("Possible gastrointestinal issue (gastritis / infection)", "Oshqozon-ichak muammosi (gastrit / infeksiya)", "low",
           ["Drink fluids (ORS), eat bland food.", "See a doctor if there is blood in stool or severe/persistent pain."],
           ["Suyuqlik iching (tuzli eritma), yengil ovqat yeng.", "Najasda qon yoki kuchli/uzoq og'riq bo'lsa shifokorga boring."]),
    ),
    (
        ["siydik", "achish", "peshob", "uti", "urinat", "siydik yo"],
        _c("Possible urinary tract infection", "Siydik yo'llari infeksiyasi ehtimoli", "moderate",
           ["Drink plenty of water.", "See a doctor for a urine test and possible antibiotics."],
           ["Ko'p suv iching.", "Siydik tahlili va antibiotik uchun shifokorga boring."]),
    ),
    (
        ["charcha", "holsiz", "madorsiz", "fatigue", "weakness", "kamqon", "anemia", "rangpar"],
        _c("Possible anemia / vitamin deficiency", "Kamqonlik yoki vitamin yetishmovchiligi", "low",
           ["Get a complete blood count (CBC).", "Eat iron-rich foods; consult a doctor."],
           ["Umumiy qon tahlilini (CBC) topshiring.", "Temirga boy ovqat yeng; shifokor bilan maslahatlashing."]),
    ),
    (
        ["bo'g'im og", "bogim og", "joint pain", "artrit", "arthritis", "tizza og", "bel og", "bo'yin og", "mushak og", "muskul og"],
        _c("Possible joint / muscle inflammation", "Bo'g'im yoki mushak yallig'lanishi", "low",
           ["Rest, gentle movement, anti-inflammatory if tolerated.", "See a doctor if swelling/redness persists."],
           ["Dam oling, yengil harakat, og'riq qoldiruvchi (toqat qilsa).", "Shish/qizarish davom etsa shifokorga boring."]),
    ),
    (
        ["xavotir", "anxiety", "depress", "tushkun", "uyqusiz", "insomnia", "stress", "ruhiy", "asabiy", "qo'rquv", "panika"],
        _c("Possible anxiety / mood concern", "Xavotir yoki kayfiyat bilan bog'liq holat", "low",
           ["Sleep hygiene, exercise, talk to someone you trust.", "Consider speaking to a mental-health professional."],
           ["Uyqu tartibi, jismoniy faollik, yaqinlaringiz bilan suhbat.", "Ruhiy salomatlik mutaxassisiga murojaat qilishni o'ylab ko'ring."]),
    ),
    (
        ["astma", "asthma", "xirilla", "wheez", "nafas siq"],
        _c("Possible asthma / bronchial issue", "Astma yoki bronx muammosi", "moderate",
           ["Avoid triggers; use an inhaler if prescribed.", "Seek urgent care for severe breathlessness."],
           ["Qo'zg'atuvchilardan saqlaning; ingalyator (tayinlangan bo'lsa).", "Kuchli nafas qisilsa shoshilinch yordam oling."]),
    ),
    (
        ["tish og", "tish san", "tooth", "milk qon", "stomatolog"],
        _c("Possible dental problem", "Tish bilan bog'liq muammo", "low",
           ["Rinse with warm salt water; pain relief if needed.", "See a dentist."],
           ["Iliq tuzli suv bilan chayqang; kerak bo'lsa og'riq qoldiruvchi.", "Stomatologga murojaat qiling."]),
    ),
    (
        ["ko'z og", "koz og", "ko'z qizar", "ko'rish yom", "eye pain", "vision", "ko'z yoshlan"],
        _c("Possible eye problem", "Ko'z bilan bog'liq muammo", "low",
           ["Avoid rubbing; rest your eyes.", "See an ophthalmologist if vision changes or pain persists."],
           ["Ishqamang; ko'zlaringizni dam oldiring.", "Ko'rish o'zgarsa yoki og'riq davom etsa oftalmologga boring."]),
    ),
]

# Strong red-flag phrases → force emergency regardless of other matches.
_EMERGENCY_STEMS = [
    "ko'krak og", "chest pain",
    "nafas ololma", "nafas yetm", "can't breathe", "cannot breathe",
    "ong yo'qot", "ong yoqot", "hushdan ket", "loss of consciousness",
    "kuchli qon ket", "ko'p qon ket", "heavy bleeding",
    "falaj", "stroke", "yurak xuruj",
]

# Urgency ranking for combining multiple matches.
_URGENCY_RANK = {"low": 0, "moderate": 1, "high": 2, "emergency": 3}


def _normalize(text: str) -> str:
    """Lowercase and unify the various apostrophe characters used for o'/g'."""
    t = text.lower()
    return re.sub(r"[`´’‘ʻʼ']", "'", t)


def _stem_match(stem: str, norm: str, stripped: str) -> bool:
    s = _normalize(stem)
    s_stripped = s.replace("'", "")
    return s in norm or (bool(s_stripped) and s_stripped in stripped)


def mock_diagnose(symptoms: str, has_image: bool = False) -> DiagnosisResponse:
    norm = _normalize(symptoms)
    stripped = norm.replace("'", "")

    matched: list[dict] = []
    urgency = "low"

    # Red-flag check first.
    if any(_stem_match(k, norm, stripped) for k in _EMERGENCY_STEMS):
        urgency = "emergency"

    for stems, condition in _SYMPTOM_RULES:
        if any(_stem_match(s, norm, stripped) for s in stems):
            matched.append(condition)
            if _URGENCY_RANK[condition["urgency"]] > _URGENCY_RANK[urgency]:
                urgency = condition["urgency"]

    # Build advice (deduped) and always end with "see a doctor".
    advice_en: list[str] = []
    advice_uz: list[str] = []
    for c in matched:
        for a in c["advice_en"]:
            if a not in advice_en:
                advice_en.append(a)
        for a in c["advice_uz"]:
            if a not in advice_uz:
                advice_uz.append(a)

    if matched:
        n = len(matched)
        summary_en = (
            f"Based on your symptoms, {n} possible condition(s) were identified. "
            "This is not a diagnosis — please consult a doctor to confirm."
        )
        summary_uz = (
            f"Alomatlaringiz asosida {n} ta ehtimoliy holat aniqlandi. "
            "Bu tashxis emas — aniqlash uchun shifokorga murojaat qiling."
        )
        see_doc_en = "Consult a doctor for an accurate diagnosis."
        see_doc_uz = "Aniq tashxis uchun shifokorga murojaat qiling."
    else:
        # No keyword hit — still be useful and direct them to a doctor.
        matched.append(
            _c("Symptoms need medical evaluation", "Alomatlar shifokor ko'rigini talab qiladi", "moderate",
               ["Note when symptoms started, how severe they are, and any other signs."],
               ["Alomatlar qachon boshlangani, qanchalik kuchli ekani va boshqa belgilarni yozib oling."])
        )
        urgency = "moderate" if urgency == "low" else urgency
        advice_uz = list(matched[0]["advice_uz"])
        advice_en = list(matched[0]["advice_en"])
        summary_en = (
            "Your symptoms could relate to several conditions. To stay safe, "
            "please see a doctor for a proper evaluation."
        )
        summary_uz = (
            "Alomatlaringiz bir nechta holatga bog'liq bo'lishi mumkin. Xavfsizlik "
            "uchun to'g'ri baholash maqsadida shifokorga murojaat qiling."
        )
        see_doc_en = "Please visit a doctor — do not ignore these symptoms."
        see_doc_uz = "Iltimos, shifokorga boring — bu alomatlarni e'tiborsiz qoldirmang."

    if urgency == "emergency":
        advice_en.insert(0, "⚠️ Possible emergency — call 103 immediately.")
        advice_uz.insert(0, "⚠️ Shoshilinch holat bo'lishi mumkin — darhol 103 ga qo'ng'iroq qiling.")

    if see_doc_en not in advice_en:
        advice_en.append(see_doc_en)
    if see_doc_uz not in advice_uz:
        advice_uz.append(see_doc_uz)

    if has_image:
        summary_en += " (An image was uploaded; set ANTHROPIC_API_KEY to analyse images.)"
        summary_uz += " (Rasm yuklandi; rasmni tahlil qilish uchun ANTHROPIC_API_KEY o'rnating.)"

    return DiagnosisResponse(
        summary_en=summary_en,
        summary_uz=summary_uz,
        likely_conditions=[
            {"name_en": c["condition_en"], "name_uz": c["condition_uz"], "urgency": c["urgency"]}
            for c in matched
        ],
        advice_en=advice_en,
        advice_uz=advice_uz,
        urgency=urgency,
        used_model="mock-v2",
    )


# ---------- Claude integration (optional) ----------

_SYSTEM_PROMPT = """You are a careful medical decision-support assistant.
- Output STRICT JSON with keys: summary_en, summary_uz, likely_conditions
  (list of {name_en, name_uz, urgency}), advice_en (list), advice_uz (list),
  urgency ("low"|"moderate"|"high"|"emergency").
- ALWAYS recommend professional medical confirmation.
- If symptoms suggest emergency (chest pain, severe bleeding, loss of
  consciousness, breathing failure), set urgency to "emergency" and tell
  the user to call 103 (Uzbekistan emergency) immediately.
- Speak both Uzbek (Latin script) and English.
- Never invent definitive diagnoses; phrase as possibilities.
"""


def claude_diagnose(symptoms: str, image_bytes: bytes | None = None, mime: str | None = None) -> DiagnosisResponse:
    try:
        import anthropic  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "anthropic SDK not installed. Run `pip install anthropic`."
        ) from exc

    client = anthropic.Anthropic(api_key=_ANTHROPIC_KEY)

    content: list[dict[str, Any]] = []
    if image_bytes and mime:
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": mime,
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                },
            }
        )
    content.append(
        {
            "type": "text",
            "text": (
                f"Patient symptoms / description (Uzbek or English):\n{symptoms}\n\n"
                "Respond ONLY with the JSON object specified in the system prompt."
            ),
        }
    )

    msg = client.messages.create(
        model=_ANTHROPIC_MODEL,
        max_tokens=1024,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    )

    text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
    import json

    # Strip code fences if the model wraps JSON.
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
    parsed = json.loads(text)

    return DiagnosisResponse(
        summary_en=parsed.get("summary_en", ""),
        summary_uz=parsed.get("summary_uz", ""),
        likely_conditions=parsed.get("likely_conditions", []),
        advice_en=parsed.get("advice_en", []),
        advice_uz=parsed.get("advice_uz", []),
        urgency=parsed.get("urgency", "low"),
        used_model=_ANTHROPIC_MODEL,
    )


# ---------- Public entry point ----------


def diagnose(
    symptoms: str,
    image_bytes: bytes | None = None,
    mime: str | None = None,
) -> DiagnosisResponse:
    if _ANTHROPIC_KEY:
        try:
            return claude_diagnose(symptoms, image_bytes=image_bytes, mime=mime)
        except Exception as exc:  # noqa: BLE001
            # Fail open to mock so the UI still works.
            print(f"[ai_client] Claude call failed, falling back to mock: {exc}")
    return mock_diagnose(symptoms, has_image=bool(image_bytes))


# ---------- Doctor-chat assistant ----------


_CHAT_SYSTEM = """You are 'AI Yordamchi', a polite medical assistant for an Uzbek
health portal. Speak Uzbek by default; switch to English if the user does.
Be brief, suggest seeing a real doctor for any serious concern. Never claim
to be a real doctor. Format short paragraphs; no markdown."""


def chat_reply(history: list[dict[str, str]], user_message: str) -> str:
    """Return an assistant reply for the chat page.

    history is a list of {"role": "user"|"assistant", "content": str}.
    """
    if not _ANTHROPIC_KEY:
        return _mock_chat_reply(user_message)

    try:
        import anthropic  # type: ignore

        client = anthropic.Anthropic(api_key=_ANTHROPIC_KEY)
        messages = [
            {"role": h["role"], "content": h["content"]}
            for h in history
            if h["role"] in ("user", "assistant")
        ]
        messages.append({"role": "user", "content": user_message})
        msg = client.messages.create(
            model=_ANTHROPIC_MODEL,
            max_tokens=512,
            system=_CHAT_SYSTEM,
            messages=messages,
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    except Exception as exc:  # noqa: BLE001
        print(f"[ai_client] chat fallback: {exc}")
        return _mock_chat_reply(user_message)


def _mock_chat_reply(user_message: str) -> str:
    answer, _ = answer_question(user_message)
    if answer:
        return answer["uz"]
    return (
        "Ma'lumot uchun rahmat. Bu AI yordamchi — aniq tashxis va davolash uchun "
        "iltimos malakali shifokorga murojaat qiling."
    )


# ---------- Q&A auto-answer (FAQ) + escalation ----------

# Common health FAQs. Each entry: (keywords, q_uz, q_en, q_ru, a_uz, a_en, a_ru).
FAQ: list[tuple[list[str], str, str, str, str, str, str]] = [
    (
        ["salom", "hello", "hi", "assalom", "здравств", "привет"],
        "Salomlashish",
        "Greeting",
        "Приветствие",
        "Salom! Sog'lig'ingiz bo'yicha qanday savolingiz bor?",
        "Hello! What health question can I help you with?",
        "Здравствуйте! Какой у вас вопрос по здоровью?",
    ),
    (
        ["diabet", "diabetes", "qand kasalligi", "shakar", "диабет", "сахар"],
        "Diabet belgilari qanday?",
        "What are the signs of diabetes?",
        "Каковы признаки диабета?",
        "Diabet belgilari: kuchli tashnalik, tez-tez siyish, charchoq, vazn yo'qotish. "
        "Saytdagi 'Diabet' bo'limida skrining qiling va endokrinologga murojaat qiling.",
        "Diabetes signs: excessive thirst, frequent urination, fatigue, weight loss. "
        "Use the Diabetes screening here and consult an endocrinologist.",
        "Признаки диабета: сильная жажда, частое мочеиспускание, усталость, потеря веса. "
        "Пройдите скрининг в разделе «Диабет» и обратитесь к эндокринологу.",
    ),
    (
        ["qon bosimi", "bosim", "blood pressure", "gipertoniya", "давление", "гипертония"],
        "Normal qon bosimi qancha?",
        "What is normal blood pressure?",
        "Какое нормальное давление?",
        "Normal qon bosimi taxminan 120/80 mm Hg. 140/90 dan yuqori bo'lsa shifokorga "
        "murojaat qiling va tuzni kamaytiring.",
        "Normal blood pressure is around 120/80 mmHg. Above 140/90, see a doctor and reduce salt.",
        "Нормальное давление — около 120/80 мм рт. ст. При показателях выше 140/90 "
        "обратитесь к врачу и уменьшите потребление соли.",
    ),
    (
        ["isitma", "fever", "harorat", "temperatur", "температур", "лихорад", "жар"],
        "Isitmada nima qilish kerak?",
        "What to do about a fever?",
        "Что делать при высокой температуре?",
        "Ko'p suyuqlik iching, dam oling, paratsetamol oling. Isitma 38.5°C dan yuqori va "
        "3 kundan ortiq davom etsa shifokorga boring.",
        "Drink fluids, rest, take paracetamol. If fever is above 38.5°C for more than 3 days, see a doctor.",
        "Пейте больше жидкости, отдыхайте, примите парацетамол. Если температура выше 38.5°C "
        "и держится более 3 дней — обратитесь к врачу.",
    ),
    (
        ["vitamin", "vitamin d", "immunitet", "immunity", "иммунитет", "витамин"],
        "Immunitetni qanday mustahkamlash mumkin?",
        "How to strengthen the immune system?",
        "Как укрепить иммунитет?",
        "Yetarli uyqu, muvozanatli ovqat, jismoniy faollik, vitamin D va C. "
        "Kamqonlik bo'lsa qon tahlilidan o'ting.",
        "Enough sleep, balanced diet, exercise, vitamin D and C. Get a blood test if you suspect anemia.",
        "Достаточный сон, сбалансированное питание, физическая активность, витамины D и C. "
        "При подозрении на анемию сдайте анализ крови.",
    ),
    (
        ["bmi", "vazn", "weight", "semizlik", "obesity", "имт", "вес", "ожирение"],
        "BMI (tana massasi indeksi) nima?",
        "What is BMI (body mass index)?",
        "Что такое ИМТ (индекс массы тела)?",
        "BMI = vazn(kg) / bo'y(m)². 18.5–24.9 normal. 25 dan yuqori — ortiqcha vazn. "
        "Sog'lom ovqatlanish va harakat tavsiya etiladi.",
        "BMI = weight(kg) / height(m)². 18.5–24.9 is normal; above 25 is overweight. "
        "Healthy diet and activity are recommended.",
        "ИМТ = вес(кг) / рост(м)². 18.5–24.9 — норма; выше 25 — избыточный вес. "
        "Рекомендуются здоровое питание и физическая активность.",
    ),
    (
        ["dori", "medication", "qachon ichish", "dozasi", "лекарство", "доз", "напоминан"],
        "Dorilarni qanday eslatib turadi?",
        "How does the app remind about medications?",
        "Как приложение напоминает о лекарствах?",
        "'Dorilar' bo'limida dori nomi, dozasi va vaqtini kiriting — tizim belgilangan "
        "vaqtda brauzer orqali eslatma yuboradi.",
        "In the 'Medications' section add the name, dose and times — the system sends a browser "
        "reminder at the scheduled time.",
        "В разделе «Лекарства» добавьте название, дозу и время — система отправит "
        "напоминание в браузере в назначенное время.",
    ),
]


_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


def _matches_kw(tokens: list[str], joined: str, kw: str) -> bool:
    """Word-boundary keyword match.

    - Multi-word phrases match as substrings in the joined token string.
    - Very short keywords (<= 2 chars) match only as a whole token —
      so "hi" no longer matches "bos**hi**m".
    - Longer keywords match as a token prefix — so "diabet" matches "diabetes"
      and "диабет" matches "диабета", but not random fragments.
    """
    kw = kw.lower()
    if " " in kw:
        return kw in joined
    if len(kw) <= 2:
        return kw in tokens
    return any(t.startswith(kw) for t in tokens)


def _faq_match(text: str):
    tokens = _tokens(text)
    joined = " ".join(tokens)
    best = None
    best_hits = 0
    for entry in FAQ:
        keywords = entry[0]
        a_uz, a_en, a_ru = entry[4], entry[5], entry[6]
        hits = sum(1 for k in keywords if _matches_kw(tokens, joined, k))
        if hits > best_hits:
            best_hits = hits
            best = {"uz": a_uz, "en": a_en, "ru": a_ru}
    return best if best_hits > 0 else None


def faq_list() -> list[dict]:
    return [
        {
            "question_uz": q_uz, "question_en": q_en, "question_ru": q_ru,
            "answer_uz": a_uz, "answer_en": a_en, "answer_ru": a_ru,
        }
        for _kw, q_uz, q_en, q_ru, a_uz, a_en, a_ru in FAQ
    ]


# ---------- Specialty routing ----------

# Map from medical-doctor specialty key (matches the SPECIALTIES list shown
# in the UI) to keyword stems hinting that the question belongs to them.
# Matching is the same stem-based, apostrophe-insensitive logic used by the
# diagnoser, so it tolerates inflected forms like "boshim og'riyapti".
SPECIALTY_KEYWORDS: dict[str, list[str]] = {
    "cardiologist":      ["yurak", "ko'krak og", "kokrak og", "chest pain", "heart", "palpitation", "сердц", "сердечн"],
    "endocrinologist":   ["diabet", "qand", "shakar", "glyukoza", "tashna", "chanqa", "tiroid", "щитовид", "диабет", "сахар"],
    "dermatologist":     ["teri", "toshma", "qichi", "rash", "itch", "skin", "ekzema", "psoriaz", "акне", "кожа", "сыпь"],
    "gastroenterologist":["qorin og", "ich og", "ich ket", "qus", "ko'ngil ayn", "oshqozon", "gastrit", "stomach", "abdomen", "diarrhea", "vomit", "желуд", "живот", "понос", "тошнот"],
    "pulmonologist":     ["yo'tal", "yotal", "nafas qis", "astma", "wheez", "shamol", "tumov", "cough", "asthma", "дыхан", "кашел", "астм", "одышк"],
    "psychiatrist":      ["xavotir", "depress", "ruhiy", "stress", "uyqusiz", "panika", "qo'rquv", "anxiety", "insomnia", "тревог", "депресс", "бессон", "паник"],
    "neurologist":       ["bosh og", "boshim og", "headache", "migren", "migraine", "bosh ayl", "boshim ayl", "tutqanoq", "паралич", "мигрен", "головн"],
    "pediatrician":      ["bola", "child", "kid", "ребён", "детск"],
    "ophthalmologist":   ["ko'z og", "koz og", "ko'rish yom", "eye pain", "vision", "глаз", "зрен"],
    "dentist":           ["tish og", "tish san", "tooth", "stomatolog", "зуб"],
    "urologist":         ["siydik", "peshob", "achish", "uti", "kidney", "buyrak", "почк", "мочев", "урин"],
    "gynecologist":      ["ginekolog", "ayollar", "homila", "hayz", "женск", "беременн", "менстру"],
    "infectious_disease":["covid", "kovid", "gripp", "isit", "istma", "harorat", "infeksiya", "virus", "вирус", "инфекци", "температур"],
}


def classify_topic(text: str) -> str | None:
    """Return the most-likely specialty key for `text`, or None for general."""
    norm = _normalize(text)
    stripped = norm.replace("'", "")
    best, best_hits = None, 0
    for specialty, kws in SPECIALTY_KEYWORDS.items():
        hits = sum(1 for k in kws if _stem_match(k, norm, stripped))
        if hits > best_hits:
            best, best_hits = specialty, hits
    return best  # may be None if nothing matched


def answer_question(text: str) -> tuple[dict | None, bool]:
    """Try to auto-answer a user question.

    Returns (answer, confident). When `confident` is False the caller should
    escalate the question to a doctor/admin.
      - answer is {"uz": ..., "en": ...} or None.
    """
    if _ANTHROPIC_KEY:
        try:
            return _claude_answer_question(text)
        except Exception as exc:  # noqa: BLE001
            print(f"[ai_client] question fallback to FAQ: {exc}")

    match = _faq_match(text)
    if match:
        return match, True
    return None, False  # escalate


def _claude_answer_question(text: str) -> tuple[dict | None, bool]:
    import anthropic  # type: ignore

    client = anthropic.Anthropic(api_key=_ANTHROPIC_KEY)
    system = (
        "You are a careful health-information assistant for a trilingual portal "
        "(Uzbek / English / Russian). "
        "If the question is a general health question you can safely answer, reply with "
        "STRICT JSON: {\"uz\": \"...\", \"en\": \"...\", \"ru\": \"...\", \"confident\": true}. "
        "If it requires a real doctor (specific diagnosis, prescription, emergency, "
        "personal test interpretation), reply: {\"confident\": false}. "
        "Always recommend consulting a professional for serious issues."
    )
    msg = client.messages.create(
        model=_ANTHROPIC_MODEL,
        max_tokens=600,
        system=system,
        messages=[{"role": "user", "content": text}],
    )
    import json

    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
    parsed = json.loads(raw)
    if not parsed.get("confident"):
        return None, False
    return {"uz": parsed.get("uz", ""), "en": parsed.get("en", ""), "ru": parsed.get("ru", "")}, True
