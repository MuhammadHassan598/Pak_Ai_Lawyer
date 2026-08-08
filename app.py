import json
import math
import os
import re
import shutil
import uuid
from io import BytesIO
from pathlib import Path

import fitz
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge
from PIL import Image
from pypdf import PdfReader

load_dotenv()

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
STORE_PATH = DATA_DIR / "knowledge.json"
DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_URL = "https://api.groq.com/openai/v1"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "16"))
TOP_K = int(os.getenv("TOP_K", "5"))
_embedding_model = None

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
MAX_OCR_PAGES = 20

LEGAL_TERMS = {
    "law", "legal", "lawyer", "advocate", "court", "judge", "judgment", "case", "sue", "suit",
    "contract", "agreement", "notice", "bail", "fir", "police", "crime", "criminal", "civil",
    "property", "land", "rent", "tenant", "inheritance", "will", "divorce", "marriage", "nikah",
    "custody", "maintenance", "employment", "labour", "labor", "tax", "company", "consumer",
    "constitution", "rights", "appeal", "petition", "writ", "hearing", "arrest", "pakistan", "pkr",
    "qanoon", "wakeel", "adalat", "muqadma", "ضمانت", "عدالت", "قانون", "وکیل", "طلاق", "مقدمہ",
}

SYSTEM_PROMPT = """You are Pak AI Lawyer, a legal-information assistant focused on Pakistan.
Your role is to explain legal concepts, procedures, and questions in clear language. Behave as lawyer.

Grounding rules:
1. Use the supplied knowledge-base excerpts as your primary authority. Cite every factual legal proposition with [Source N] only when the cited excerpt directly supports that proposition.
2. Never fabricate statutes, sections, case citations, deadlines, court rules, or sources. Do not cite a source merely because it has a similar topic, table-of-contents heading, or document name. If the excerpts do not support a legal claim, say what is uncertain and recommend verifying it with an official source or Pakistani advocate.
3. Distinguish general information from advice. Include a  practical next-step list when useful. 
4. Answer only Pakistan-related legal questions unless the user explicitly asks for a comparison.
6. Do not help evade law enforcement, commit wrongdoing, intimidate people, forge documents, or conceal assets.
Keep the response detailed, plain-language, and simple."""


def load_store():
    if not STORE_PATH.exists():
        return []
    try:
        return json.loads(STORE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def save_store(records):
    STORE_PATH.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")


def clean_text(text):
    return re.sub(r"\s+", " ", text).strip()


def chunk_text(text, chunk_size=1700, overlap=180):
    text = clean_text(text)
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            boundary = text.rfind(". ", start, end)
            if boundary > start + 450:
                end = boundary + 1
        chunk = text[start:end].strip()
        if len(chunk) >= 80:
            chunks.append(chunk)
        start = max(end - overlap, start + 1)
    return chunks


def get_embedding_model():
    """Load BGE-M3 only when indexing or retrieving; first run downloads it from Hugging Face."""
    global _embedding_model
    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError("Embedding dependency missing. Run `pip install -r requirements.txt`.") from exc
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    return _embedding_model


def create_embeddings(texts, show_progress=False, is_query=False):
    # E5 models use these prefixes to distinguish a search request from a source passage.
    if "multilingual-e5" in EMBEDDING_MODEL.lower():
        prefix = "query: " if is_query else "passage: "
        texts = [prefix + text for text in texts]
    vectors = get_embedding_model().encode(
        texts, batch_size=EMBEDDING_BATCH_SIZE, normalize_embeddings=True, show_progress_bar=show_progress,
    )
    return vectors.tolist()


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))  # vectors are L2-normalized


def expand_legal_query(query):
    """Add legal aliases that occur in primary Pakistani source texts."""
    expanded = query
    lower = query.lower()
    if "fir" in lower or "first information report" in lower:
        expanded += " first information report section 154 information in cognizable cases police station"
    return expanded


def citation_excerpt(text, query, limit=560):
    """Show the portion of a retrieved chunk that is easiest for a user to verify."""
    anchors = []
    lower_query = query.lower()
    if "fir" in lower_query or "first information report" in lower_query:
        anchors.extend(["154. Information in cognizable cases", "Every information relating"])
    anchors.extend(re.findall(r"[\w\u0600-\u06ff]{5,}", query))
    lower_text = text.lower()
    for anchor in anchors:
        position = lower_text.find(anchor.lower())
        if position >= 0:
            return text[position:position + limit].strip()
    return text[:limit].strip()


def relevant_to_law(message):
    words = set(re.findall(r"[\w\u0600-\u06ff]+", message.lower()))
    return bool(words & LEGAL_TERMS)


def retrieve(query):
    records = load_store()
    if not records:
        return []
    records = [item for item in records if item.get("embedding") and item.get("embedding_model") == EMBEDDING_MODEL]
    if not records:
        raise RuntimeError(f"The knowledge base does not match `{EMBEDDING_MODEL}`. Run `python ingest_sources.py` to rebuild it.")
    query_vector = create_embeddings([expand_legal_query(query)], is_query=True)[0]
    ranked = sorted(
        ((cosine(query_vector, item["embedding"]), item) for item in records),
        key=lambda pair: pair[0], reverse=True,
    )
    return [item for score, item in ranked[:TOP_K] if score >= 0.2]


def answer(message, history, attachment=None):
    if not relevant_to_law(message):
        return {
            "answer": "I can help with Pakistan-focused legal information, such as contracts, property, family law, employment, criminal procedure, or court process. Please ask a legal question.",
            "sources": [], "screened": True,
        }
    sources = retrieve(message)
    context = "\n\n".join(
        f"[Source {i + 1}] {source['document']}\n{source['text']}"
        for i, source in enumerate(sources)
    ) or "No knowledge-base source was retrieved. Do not make specific legal claims or citations; explain the limitation and advise verification with an official source or licensed Pakistani advocate."
    if attachment:
        name, text = attachment
        context += f"\n\n[User attachment — temporary and unverified: {name}]\n{clean_text(text)[:12000]}\nTreat it as user-provided context, never as authoritative law."
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "system", "content": f"Knowledge-base excerpts:\n{context}"}]
    for item in history[-8:]:
        if item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
            messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": message + "\n\nBefore answering, check each sentence against the excerpts. Omit any procedural detail that is not directly supported. Do not infer a statutory document name, signature requirement, free-copy right, or deadline unless it appears in an excerpt."})
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing. Add your rotated Groq key to the .env file, then restart the app.")
    response = requests.post(f"{GROQ_URL}/chat/completions", headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                             json={"model": GROQ_MODEL, "messages": messages, "temperature": 0.15}, timeout=90)
    response.raise_for_status()
    return {
        "answer": response.json()["choices"][0]["message"]["content"],
        "sources": [{"number": i + 1, "document": s["document"], "excerpt": citation_excerpt(s["text"], message)} for i, s in enumerate(sources)],
        "screened": False,
    }


def ocr_images(images, filename):
    """Transcribe up to 20 scanned pages locally; image bytes never leave this server."""
    try:
        import pytesseract
    except ImportError as exc:
        raise RuntimeError("Local OCR is not installed. Install Tesseract OCR and run `pip install -r requirements.txt`.") from exc
    if not shutil.which("tesseract"):
        for candidate in (
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ):
            if Path(candidate).exists():
                pytesseract.pytesseract.tesseract_cmd = candidate
                break
    try:
        pages = images[:MAX_OCR_PAGES]
        transcription = [pytesseract.image_to_string(Image.open(BytesIO(page)), config="--psm 6") for page in pages]
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError("Tesseract OCR is not installed or is not on PATH. Install it, then restart the app.") from exc
    except OSError as exc:
        raise ValueError(f"Could not read the uploaded image: {exc}") from exc
    suffix = "" if len(images) <= MAX_OCR_PAGES else f"\n\n[Only the first {MAX_OCR_PAGES} pages were OCR processed.]"
    return "\n\n".join(transcription) + suffix


def extract_uploaded_text(file):
    """Read a temporary user attachment. Scans are OCR'd through Groq vision and never stored."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("Supported attachment formats: .txt, .md, .pdf, .png, .jpg, .jpeg, .webp")
    safe_name = re.sub(r"[^\w. -]", "_", Path(file.filename).name)
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}_{safe_name}"
    file.save(path)
    try:
        if suffix == ".pdf":
            text = " ".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
            if len(clean_text(text)) >= 50:
                return safe_name, text, False
            document = fitz.open(str(path))
            images = [page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).tobytes("jpeg") for page in document]
            return safe_name, ocr_images(images, safe_name), True
        if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
            try:
                Image.open(path).verify()
            except (OSError, ValueError) as exc:
                raise ValueError("The uploaded image is invalid or could not be read.") from exc
            return safe_name, ocr_images([path.read_bytes()], safe_name), True
        return safe_name, path.read_text(encoding="utf-8", errors="ignore"), False
    finally:
        if path.exists():
            path.unlink()


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/health")
def health():
    try:
        if not GROQ_API_KEY:
            return jsonify({"ok": False, "error": "GROQ_API_KEY is missing. Add it to .env and restart."}), 503
        response = requests.get(f"{GROQ_URL}/models", headers={"Authorization": f"Bearer {GROQ_API_KEY}"}, timeout=10)
        response.raise_for_status()
        models = [m.get("id") for m in response.json().get("data", [])]
        return jsonify({"ok": True, "chat_model": GROQ_MODEL, "embedding_model": EMBEDDING_MODEL, "models": models})
    except requests.RequestException as exc:
        return jsonify({"ok": False, "error": f"Cannot reach Groq: {exc}"}), 503


@app.errorhandler(RequestEntityTooLarge)
def handle_request_too_large(_exc):
    return jsonify({"error": "The attachment is too large. Please upload a file smaller than 20 MB."}), 413


@app.post("/api/chat")
def chat():
    payload = request.form if request.form else (request.get_json(silent=True) or {})
    message = clean_text(str(payload.get("message", "")))
    history = payload.get("history", [])
    if isinstance(history, str):
        try:
            history = json.loads(history)
        except json.JSONDecodeError:
            history = []
    if not message:
        return jsonify({"error": "Please enter a question."}), 400
    if not isinstance(history, list):
        history = []
    try:
        attachment = request.files.get("file")
        attachment_data = None
        if attachment and attachment.filename:
            name, text, used_ocr = extract_uploaded_text(attachment)
            if len(clean_text(text)) < 50:
                return jsonify({"error": "I could not read enough text from this attachment. Scanned PDFs need OCR."}), 400
            attachment_data = (name, text)
        result = answer(message, history, attachment_data)
        if attachment_data:
            result["attachment"] = name
            result["ocr_used"] = used_ocr
        return jsonify(result)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    except requests.RequestException as exc:
        return jsonify({"error": f"Groq request failed. Check GROQ_API_KEY and model access. Details: {exc}"}), 503
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return jsonify({"error": f"Could not process the attachment: {exc}"}), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
