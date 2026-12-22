import datetime
import hashlib
import hmac
import importlib
import json
import logging
import os
import re
import secrets
import sqlite3
import sys
import time
import urllib.parse
import uuid
from functools import wraps
from pathlib import Path

import jwt
import requests
import yaml
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from security_config import (
    AUDIO_EXTENSIONS,
    build_scoped_filename,
    is_acceptable_jwt_secret,
    is_production,
    is_safe_document_name,
    is_strong_admin_password,
    is_valid_device_id,
    is_valid_model_id,
    parse_bool,
    production_problems,
    resolve_client_ip,
    sign_audio_filename,
    verify_audio_signature,
)

# Load the project .env explicitly (independent of the process cwd). External
# environment variables still win because override defaults to False.
load_dotenv(Path(__file__).resolve().with_name('.env'))

# @app.route('/api/search', methods=['POST'])
# @token_required
def search(current_user):
    """(Disabled duplicate route) Search documents with LLM-generated answer. Supports both RAG and General Chat modes."""
    data = request.get_json()
    query = data.get('query', '').strip()
    mode = data.get('mode', 'auto')  # 'rag', 'general', or 'auto'
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400

    wallet = _get_wallet(current_user)
    if wallet['balance_usd'] < 0.001:
        return jsonify({
            'error': 'INSUFFICIENT_CREDIT',
            'message': 'Tài khoản đã hết credit. Vui lòng nạp thêm để tiếp tục sử dụng.',
            'wallet': wallet,
        }), 402
    
    try:
        # Check for audio file match in datahoc
        datahoc_path = os.path.join(os.path.dirname(__file__), 'data', 'datahoc')
        audio_match = None
        if os.path.exists(datahoc_path):
            from pathlib import Path
            # Loại bỏ các từ dừng phổ biến trong câu lệnh phát nhạc
            query_clean = query.lower()
            for stop_word in ["phát", "bài", "hát", "nghe", "nhạc", "audio", "tệp", "file", "âm", "thanh"]:
                query_clean = query_clean.replace(stop_word, " ")
            
            query_words = [w for w in query_clean.split() if len(w) > 1]
            
            best_score = 0
            best_match = None
            
            for file_path in Path(datahoc_path).glob("*"):
                if file_path.suffix.lower() in {'.wav', '.mp3'}:
                    clean_name = file_path.stem.lower()
                    score = 0
                    
                    # Tính điểm dựa trên số từ khóa khớp
                    for word in query_words:
                        if word in clean_name:
                            score += 1.0
                            if f" {word} " in f" {clean_name} ":
                                score += 0.5  # Ưu tiên khớp chính xác từ
                    
                    # Nếu tên tệp nằm trọn vẹn trong câu hỏi hoặc ngược lại
                    if clean_name in query_clean or query_clean in clean_name:
                        score += 5.0
                        
                    if score > best_score:
                        best_score = score
                        best_match = file_path.name
            
            # Chỉ chấp nhận nếu có điểm khớp tốt (tối thiểu 1.5 điểm)
            if best_match and best_score >= 1.5:
                audio_match = best_match
        
        if audio_match:
            # Found matching audio file! Return it directly so the client can play it!
            return jsonify({
                'query': query,
                'matches': [{
                    'title': audio_match,
                    'content': f"Phát âm thanh: {audio_match}",
                    'source': audio_match
                }],
                'message': f"🎵 Đang phát âm thanh: **{audio_match}**",
                'audio_url': _build_audio_url(audio_match, absolute=True),
                'is_audio': True
            }), 200

        # Analyze query
        analysis = analyze_lookup_query(query, current_user)
        
        # Fulfill query - search for relevant documents
        allowed_sources = [doc.get('name', '') for doc in _get_user_documents(current_user)]
        result = fulfill_lookup_query(query, analysis=analysis, allowed_sources=allowed_sources)
        matches = result.get('matches', [])
        
        # Generate LLM answer - ALWAYS call LLM regardless of matches
        # If mode is 'general', skip document search entirely
        if mode == 'general':
            matches = []
            context = ""
        elif mode == 'rag' and not matches:
            # Force RAG mode but no matches - still try to answer
            context = ""
        else:
            # Build context from top matches
            context_parts = []
            for match in matches[:5]:  # Use top 5 matches
                content = match.get('content', '')
                title = match.get('title', '')
                if content:
                    context_parts.append(f"## {title}\n{content}")
            
            context = "\n\n".join(context_parts) if context_parts else ""
        
        llm_answer = ""
        try:
            logger.info(f"🤖 Calling LLM (context length: {len(context)} chars, mode: {'RAG' if context else 'General Chat'})")
            answer_chunks = []
            for chunk in call_llm_with_fallback(context, query, detailed_mode=True):
                # Check if chunk is an error message
                if chunk.startswith("❌"):
                    logger.error(f"LLM error chunk: {chunk}")
                    continue
                answer_chunks.append(chunk)
            
            llm_answer = "".join(answer_chunks)
            logger.info(f"✅ LLM generated answer: {len(llm_answer)} chars")
            
            # If no valid answer was generated, provide fallback
            if not llm_answer or llm_answer.strip() == "":
                logger.warning("⚠️ LLM answer is empty, using fallback")
                if context:
                    llm_answer = "Đã tìm thấy tài liệu liên quan. Vui lòng xem kết quả chi tiết bên dưới."
                else:
                    llm_answer = "Xin lỗi, tôi không thể tạo câu trả lời cho câu hỏi này. Vui lòng thử lại với câu hỏi khác hoặc kiểm tra cấu hình API key trong Settings."
                    
        except Exception as llm_error:
            logger.error(f"LLM generation error: {llm_error}")
            if context:
                llm_answer = f"Đã tìm thấy tài liệu liên quan nhưng không thể tạo câu trả lời. Vui lòng kiểm tra cấu hình API key trong Settings."
            else:
                llm_answer = f"Trả lời dựa trên tri thức của model gặp lỗi. Vui lòng kiểm tra cấu hình API key trong Settings."
        
        # Detect if this is a general chat question (no context matches)
        if not context and not matches:
            # Format to show it's a general knowledge answer
            response = {
                'query': query,
                'matches': [],
                'message': llm_answer,
                'mode': 'general',  # Indicates this is a general knowledge response
                'show_related': False,
                'analysis': analysis,
            }
        else:
            # RAG mode with document matches
            response = {
                'query': query,
                'matches': matches,
                'message': llm_answer,
                'mode': 'rag',  # Indicates this is a RAG response
                'show_related': result.get('show_related', False),
                'analysis': result.get('analysis', {}),
                'fulfillment': result.get('fulfillment', {}),
            }
        
        return jsonify(response), 200
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({'error': str(e)}), 500





# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Setup logger
logger = logging.getLogger(__name__)

# Force reload modules to avoid cache issues
if 'xiaozhi_lookup_backend' in sys.modules:
    importlib.reload(sys.modules['xiaozhi_lookup_backend'])
if 'xiaozhi_backend' in sys.modules:
    importlib.reload(sys.modules['xiaozhi_backend'])

# Import only lookup backend (doesn't depend on Streamlit)
from xiaozhi_lookup_backend import (
    analyze_lookup_query,
    fulfill_lookup_query,
    search_datahoc,
    get_datahoc_stats,
    get_datahoc_documents,
    ingest_markdown_directory,
    rebuild_vector_index,
    call_llm_with_fallback,
    process_docx_document,
    save_uploaded_text_as_markdown,
    save_uploaded_pdf_as_markdown,
    save_markdown_text_content,
)
from xiaozhi_backend import config
from conversation_memory import get_memory_context, remember_turn
from property_graph_context import get_graph_context
from device_config import get_device_config, list_device_configs, save_device_config

# Production must fail closed on unsafe defaults (placeholder JWT, wildcard
# CORS, default admin password, demo billing, debug mode, public API bind).
APP_ENV = os.getenv('APP_ENV', 'development').strip().lower() or 'development'
IS_PRODUCTION = is_production()
if IS_PRODUCTION:
    _production_problems = production_problems()
    if _production_problems:
        raise RuntimeError(
            "Cấu hình production chưa an toàn:\n- " + "\n- ".join(_production_problems)
        )

# Simple in-memory user store (replace with database in production)
USERS_DB = {
    "admin@xiaozhi.local": {
        "password": "admin123",  # In production, use hashed passwords
        "full_name": "Admin User",
        "role": "admin"
    }
}

# User model configurations (in-memory, replace with database in production)
USER_MODEL_CONFIGS = {}
_DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_urlsafe(32))

BILLING_STATE_PATH = Path(os.path.dirname(os.path.abspath(__file__))) / 'billing_state.json'
DOCUMENT_OWNERS_PATH = Path(os.path.dirname(os.path.abspath(__file__))) / 'document_owners.json'
FREE_TRIAL_CREDIT_USD = 3.0
BILLING_LOCK = None

CREDIT_PACKAGES = [
    {
        'id': 'starter',
        'name': 'Starter Credit',
        'price_usd': 15.0,
        'credit_usd': 15.0,
        'requests_estimate': 5000,
        'description': 'Cá nhân, thử nghiệm RAG và chatbot.',
        'badge': 'Starter',
    },
    {
        'id': 'growth',
        'name': 'Growth Credit',
        'price_usd': 49.0,
        'credit_usd': 49.0,
        'requests_estimate': 25000,
        'description': 'Startup, SME, dùng LLM + TTS thường xuyên.',
        'badge': 'Phổ biến',
    },
    {
        'id': 'scale',
        'name': 'Scale Credit',
        'price_usd': 0.384615,  # 10,000 VND for testing
        'credit_usd': 129.0,
        'requests_estimate': 100000,
        'description': 'Doanh nghiệp vừa, lưu lượng lớn.',
        'badge': 'Scale',
    },
]

VOICE_SERVER_CONFIG_PATH = (
    Path(os.path.dirname(os.path.abspath(__file__)))
    / 'data'
    / '.config.yaml'
)

VIETTEL_TTS_VOICES = [
    {'id': 'hn-quynhanh', 'name': 'Quỳnh Anh - Nữ miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hcm-diemmy', 'name': 'Viettel - Diễm My (HCM)', 'provider': 'viettel_tts_provider'},
    {'id': 'hue-maingoc', 'name': 'Mai Ngọc - Nữ miền Trung', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-phuongtrang', 'name': 'Phương Trang - Nữ miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-thaochi', 'name': 'Thảo Chi - Nữ miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-thanhha', 'name': 'Thanh Hà - Nữ miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hcm-phuongly', 'name': 'Phương Ly - Nữ miền Nam', 'provider': 'viettel_tts_provider'},
    {'id': 'hcm-thuydung', 'name': 'Thùy Dung - Nữ miền Nam', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-thanhtung', 'name': 'Thanh Tùng - Nam miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hue-baoquoc', 'name': 'Bảo Quốc - Nam miền Trung', 'provider': 'viettel_tts_provider'},
    {'id': 'hcm-minhquan', 'name': 'Minh Quân - Nam miền Nam', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-thanhphuong', 'name': 'Thanh Phương - Nữ miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-namkhanh', 'name': 'Nam Khánh - Nam miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-leyen', 'name': 'Lê Yến - Nữ miền Nam', 'provider': 'viettel_tts_provider'},
    {'id': 'hn-tienquan', 'name': 'Tiến Quân - Nam miền Bắc', 'provider': 'viettel_tts_provider'},
    {'id': 'hcm-thuyduyen', 'name': 'Thùy Duyên - Nữ miền Nam', 'provider': 'viettel_tts_provider'},
]

FPT_TTS_VOICES = [
    {'id': 'banmai', 'name': 'FPT - Ban Mai (Nữ miền Bắc)', 'provider': 'fpt_tts_provider'},
    {'id': 'leminh', 'name': 'FPT - Lê Minh (Nam miền Bắc)', 'provider': 'fpt_tts_provider'},
    {'id': 'myan', 'name': 'FPT - Mỹ An (Nữ miền Trung)', 'provider': 'fpt_tts_provider'},
    {'id': 'thuminh', 'name': 'FPT - Thu Minh (Nữ miền Bắc)', 'provider': 'fpt_tts_provider'},
    {'id': 'giahuy', 'name': 'FPT - Gia Huy (Nam miền Trung)', 'provider': 'fpt_tts_provider'},
    {'id': 'linhsan', 'name': 'FPT - Linh San (Nữ miền Nam)', 'provider': 'fpt_tts_provider'},
    {'id': 'lannhi', 'name': 'FPT - Lan Nhi (Nữ miền Nam)', 'provider': 'fpt_tts_provider'},
]

TTS_VOICES = VIETTEL_TTS_VOICES + FPT_TTS_VOICES
TTS_VOICE_MAP = {item['id']: item for item in TTS_VOICES}

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_UPLOAD_BYTES', str(20 * 1024 * 1024)))
app.config['JSON_AS_ASCII'] = False

# Restrict CORS origins (defaults to local frontend origins; set CORS_ALLOWED_ORIGINS in .env for production)
_cors_origins_env = os.getenv('CORS_ALLOWED_ORIGINS', '').strip()
if _cors_origins_env == '*':
    if IS_PRODUCTION:
        raise RuntimeError("CORS_ALLOWED_ORIGINS không được là '*' trong production.")
    CORS(app)
else:
    _allowed_origins = [o.strip() for o in _cors_origins_env.split(',') if o.strip()] or [
        'http://localhost:3000',
        'http://127.0.0.1:3000',
        'http://localhost:3001',
        'http://127.0.0.1:3001',
    ]
    CORS(app, origins=_allowed_origins, supports_credentials=True)

BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
AUTH_DB_PATH = BASE_DIR / 'xiaozhi_auth.sqlite3'
JWT_SECRET_PATH = BASE_DIR / '.secrets' / 'jwt_secret'
JWT_ISSUER = 'xiaozhi-api'
ACCESS_TOKEN_MINUTES = int(os.getenv('ACCESS_TOKEN_MINUTES', '15'))
REFRESH_TOKEN_DAYS = int(os.getenv('REFRESH_TOKEN_DAYS', '30'))
LOGIN_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('LOGIN_RATE_LIMIT_WINDOW_SECONDS', '900'))
LOGIN_RATE_LIMIT_MAX_ATTEMPTS = int(os.getenv('LOGIN_RATE_LIMIT_MAX_ATTEMPTS', '5'))
REGISTER_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('REGISTER_RATE_LIMIT_WINDOW_SECONDS', '3600'))
REGISTER_RATE_LIMIT_MAX_ATTEMPTS = int(os.getenv('REGISTER_RATE_LIMIT_MAX_ATTEMPTS', '10'))
# In production public registration is closed by default. An explicit
# PUBLIC_REGISTRATION_ENABLED=true creates new accounts as pending until an
# admin approves them from the user-management screen.
PUBLIC_REGISTRATION_ENABLED = parse_bool(os.getenv('PUBLIC_REGISTRATION_ENABLED'), not IS_PRODUCTION)
LOGIN_ATTEMPTS = {}  # key -> list of timestamps, also used for registration rate limiting
_LAST_RATE_LIMIT_PRUNE = 0.0


def _load_jwt_secret():
    env_secret = os.getenv('JWT_SECRET_KEY', '').strip()
    if IS_PRODUCTION:
        if not is_acceptable_jwt_secret(env_secret):
            raise RuntimeError(
                "JWT_SECRET_KEY production không hợp lệ; cần chuỗi ngẫu nhiên tối thiểu 32 ký tự, không dùng giá trị mẫu."
            )
        return env_secret
    if env_secret and env_secret != 'your-secret-key-change-in-production':
        return env_secret

    JWT_SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if JWT_SECRET_PATH.exists():
        return JWT_SECRET_PATH.read_text(encoding='utf-8').strip()

    generated_secret = secrets.token_urlsafe(64)
    JWT_SECRET_PATH.write_text(generated_secret, encoding='utf-8')
    try:
        JWT_SECRET_PATH.chmod(0o600)
    except OSError:
        pass
    return generated_secret


# Secret key for JWT
app.config['SECRET_KEY'] = _load_jwt_secret()

GEMINI_RATE_LIMIT_MESSAGE = (
    "Gemini đang bị giới hạn lượt gọi API. "
    "Bạn vui lòng thử lại sau ít phút, hoặc đổi sang API key khác trong Settings."
)


def _llm_error_message(chunk: str) -> str:
    text = chunk or ""
    lowered = text.lower()
    if "freellmapi" in lowered:
        if "401" in text or "403" in text or "thiếu freellmapi_key" in lowered:
            return "FreeLLMAPI: lỗi xác thực hoặc thiếu FREELLMAPI_KEY. Kiểm tra API key trong cấu hình máy chủ."
        if "429" in text or "quota" in lowered:
            return "FreeLLMAPI đang giới hạn lượt gọi (429). Vui lòng thử lại sau."
        return "Không thể nhận câu trả lời từ FreeLLMAPI. Kiểm tra gateway và kết nối mạng; các kết quả tài liệu bên dưới vẫn có thể xem được."
    if "429" in text or "resource_exhausted" in lowered or "quota" in lowered:
        return GEMINI_RATE_LIMIT_MESSAGE
    return "Tôi đang gặp lỗi khi gọi mô hình. Bạn vui lòng thử lại sau."


def _get_billing_lock():
    global BILLING_LOCK
    if BILLING_LOCK is None:
        import threading
        BILLING_LOCK = threading.Lock()
    return BILLING_LOCK


def _load_billing_state():
    if not BILLING_STATE_PATH.exists():
        return {'users': {}}
    try:
        with BILLING_STATE_PATH.open('r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {'users': {}}
        data.setdefault('users', {})
        return data
    except Exception as e:
        logger.error(f"Failed to load billing state: {e}")
        return {'users': {}}


def _save_billing_state(state):
    tmp_path = BILLING_STATE_PATH.with_suffix('.json.tmp')
    with tmp_path.open('w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    tmp_path.replace(BILLING_STATE_PATH)


def _ensure_wallet(state, email):
    users = state.setdefault('users', {})
    wallet = users.get(email)
    if not isinstance(wallet, dict):
        wallet = {
            'balance_usd': FREE_TRIAL_CREDIT_USD,
            'total_topup_usd': 0.0,
            'total_spent_usd': 0.0,
            'plan': 'credit',
            'created_at': datetime.datetime.utcnow().isoformat() + 'Z',
            'transactions': [
                {
                    'id': f"trial-{int(datetime.datetime.utcnow().timestamp())}",
                    'type': 'trial',
                    'amount_usd': FREE_TRIAL_CREDIT_USD,
                    'balance_after_usd': FREE_TRIAL_CREDIT_USD,
                    'description': 'Free trial credit',
                    'created_at': datetime.datetime.utcnow().isoformat() + 'Z',
                }
            ],
        }
        users[email] = wallet
    wallet.setdefault('balance_usd', 0.0)
    wallet.setdefault('total_topup_usd', 0.0)
    wallet.setdefault('total_spent_usd', 0.0)
    wallet.setdefault('plan', 'credit')
    wallet.setdefault('transactions', [])
    return wallet


def _wallet_public(wallet):
    return {
        'balance_usd': round(float(wallet.get('balance_usd', 0.0)), 6),
        'total_topup_usd': round(float(wallet.get('total_topup_usd', 0.0)), 6),
        'total_spent_usd': round(float(wallet.get('total_spent_usd', 0.0)), 6),
        'plan': wallet.get('plan', 'credit'),
        'currency': 'USD',
        'free_trial_credit_usd': FREE_TRIAL_CREDIT_USD,
    }


def _get_wallet(email):
    with _get_billing_lock():
        state = _load_billing_state()
        wallet = _ensure_wallet(state, email)
        _save_billing_state(state)
        return _wallet_public(wallet)


def _estimate_usage_cost(query, answer='', context='', include_tts=True):
    input_chars = len(query or '') + len(context or '')
    output_chars = len(answer or '')
    input_tokens = max(1, int(input_chars / 3.5))
    output_tokens = max(1, int(output_chars / 3.5))
    llm_input_cost = input_tokens / 1_000_000 * 0.55
    llm_output_cost = output_tokens / 1_000_000 * 2.20
    tts_cost = (output_chars / 1_000_000 * 16.0) if include_tts else 0.0
    infra_cost = (llm_input_cost + llm_output_cost + tts_cost) * 0.20
    raw_cost = llm_input_cost + llm_output_cost + tts_cost + infra_cost
    # Small floor keeps request accounting useful while still cheap for testing.
    total_cost = max(raw_cost, 0.001)
    return {
        'input_tokens_estimate': input_tokens,
        'output_tokens_estimate': output_tokens,
        'tts_chars_estimate': output_chars if include_tts else 0,
        'llm_input_cost_usd': round(llm_input_cost, 6),
        'llm_output_cost_usd': round(llm_output_cost, 6),
        'tts_cost_usd': round(tts_cost, 6),
        'infra_cost_usd': round(infra_cost, 6),
        'total_cost_usd': round(total_cost, 6),
    }


def _charge_wallet(email, amount_usd, description, metadata=None):
    amount_usd = round(float(amount_usd), 6)
    with _get_billing_lock():
        state = _load_billing_state()
        wallet = _ensure_wallet(state, email)
        balance = round(float(wallet.get('balance_usd', 0.0)), 6)
        if balance + 1e-9 < amount_usd:
            return False, _wallet_public(wallet), None
        wallet['balance_usd'] = round(balance - amount_usd, 6)
        wallet['total_spent_usd'] = round(float(wallet.get('total_spent_usd', 0.0)) + amount_usd, 6)
        tx = {
            'id': f"usage-{int(datetime.datetime.utcnow().timestamp() * 1000)}",
            'type': 'usage',
            'amount_usd': -amount_usd,
            'balance_after_usd': wallet['balance_usd'],
            'description': description,
            'metadata': metadata or {},
            'created_at': datetime.datetime.utcnow().isoformat() + 'Z',
        }
        wallet.setdefault('transactions', []).insert(0, tx)
        wallet['transactions'] = wallet['transactions'][:200]
        _save_billing_state(state)
        return True, _wallet_public(wallet), tx


def _topup_wallet(email, package_id):
    package = next((pkg for pkg in CREDIT_PACKAGES if pkg['id'] == package_id), None)
    if not package:
        return None, None
    amount = float(package['credit_usd'])
    with _get_billing_lock():
        state = _load_billing_state()
        wallet = _ensure_wallet(state, email)
        wallet['balance_usd'] = round(float(wallet.get('balance_usd', 0.0)) + amount, 6)
        wallet['total_topup_usd'] = round(float(wallet.get('total_topup_usd', 0.0)) + amount, 6)
        wallet['plan'] = 'pro'  # Upgrade user plan to pro
        tx = {
            'id': f"topup-{package_id}-{int(datetime.datetime.utcnow().timestamp() * 1000)}",
            'type': 'topup',
            'amount_usd': amount,
            'balance_after_usd': wallet['balance_usd'],
            'description': f"Nạp gói {package['name']}",
            'package_id': package_id,
            'created_at': datetime.datetime.utcnow().isoformat() + 'Z',
        }
        wallet.setdefault('transactions', []).insert(0, tx)
        wallet['transactions'] = wallet['transactions'][:200]
        _save_billing_state(state)
        return _wallet_public(wallet), tx


def _payment_secret():
    return os.getenv('PAYMENT_WEBHOOK_SECRET') or app.config['SECRET_KEY']


def _payment_signature(payload):
    raw = '&'.join(f"{key}={payload.get(key, '')}" for key in sorted(payload.keys()))
    return hmac.new(
        _payment_secret().encode('utf-8'),
        raw.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()


def _vnd_amount(usd):
    return int(round(float(usd or 0) * 26000))


def _create_payment_order(email, package_id, gateway):
    package = next((pkg for pkg in CREDIT_PACKAGES if pkg['id'] == package_id), None)
    if not package:
        return None

    gateway = gateway if gateway in {'momo', 'zalopay', 'vnpay'} else 'vnpay'
    order_id = f"pay_{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:10]}"
    amount_vnd = _vnd_amount(package['price_usd'])
    created_at = datetime.datetime.utcnow().isoformat() + 'Z'
    signature_payload = {
        'amount_vnd': amount_vnd,
        'gateway': gateway,
        'order_id': order_id,
        'package_id': package_id,
        'user': email,
    }
    signature = _payment_signature(signature_payload)
    order = {
        'id': order_id,
        'user': email,
        'package_id': package_id,
        'package_name': package['name'],
        'credit_usd': float(package['credit_usd']),
        'amount_vnd': amount_vnd,
        'gateway': gateway,
        'status': 'pending',
        'signature': signature,
        'created_at': created_at,
        'updated_at': created_at,
    }

    with _get_billing_lock():
        state = _load_billing_state()
        orders = state.setdefault('payment_orders', {})
        orders[order_id] = order
        _save_billing_state(state)

    return order


def _confirm_payment_order(order_id, signature):
    with _get_billing_lock():
        state = _load_billing_state()
        order = state.setdefault('payment_orders', {}).get(order_id)
        if not order:
            return None, 'ORDER_NOT_FOUND'
        if order.get('status') == 'paid':
            wallet = _ensure_wallet(state, order['user'])
            return {'order': order, 'wallet': _wallet_public(wallet), 'transaction': None}, None

        expected_payload = {
            'amount_vnd': int(order['amount_vnd']),
            'gateway': order['gateway'],
            'order_id': order['id'],
            'package_id': order['package_id'],
            'user': order['user'],
        }
        expected_signature = _payment_signature(expected_payload)
        if not hmac.compare_digest(signature or '', expected_signature):
            return None, 'INVALID_SIGNATURE'

        order['status'] = 'paid'
        order['updated_at'] = datetime.datetime.utcnow().isoformat() + 'Z'
        _save_billing_state(state)

    wallet, tx = _topup_wallet(order['user'], order['package_id'])
    return {'order': order, 'wallet': wallet, 'transaction': tx}, None

# Authentication helpers
def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(dt):
    return dt.astimezone(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')


def _normalize_email(email):
    val = str(email or '').strip().lower()
    clean_phone = re.sub(r'[\s\-\.]', '', val)
    if clean_phone.startswith('+84'):
        return '0' + clean_phone[3:]
    if re.match(r'^0\d{9,10}$', clean_phone):
        return clean_phone
    return val


def _validate_email(email):
    val = str(email or '').strip()
    if not val:
        return False
    if '@' in val:
        return bool(re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', val))
    clean_phone = re.sub(r'[\s\-\.]', '', val)
    if clean_phone.startswith('+84'):
        clean_phone = '0' + clean_phone[3:]
    return bool(re.match(r'^0[3|5|7|8|9]\d{8}$', clean_phone))


def _validate_password(password):
    if len(str(password or '')) < config.PASSWORD_MIN_LENGTH:
        return False, f"Mật khẩu cần tối thiểu {config.PASSWORD_MIN_LENGTH} ký tự."
    if not re.search(r'[A-Za-z]', password):
        return False, 'Mật khẩu cần có ít nhất một chữ cái.'
    if not re.search(r'\d', password):
        return False, 'Mật khẩu cần có ít nhất một chữ số.'
    return True, ''


def _auth_db():
    conn = sqlite3.connect(AUTH_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _hash_refresh_token(refresh_token):
    return hashlib.sha256(refresh_token.encode('utf-8')).hexdigest()


def _create_access_token(user):
    now = _utcnow()
    return jwt.encode({
        'sub': str(user['id']),
        'email': user['email'],
        'role': user['role'],
        'iss': JWT_ISSUER,
        'iat': int(now.timestamp()),
        'exp': int((now + datetime.timedelta(minutes=ACCESS_TOKEN_MINUTES)).timestamp()),
    }, app.config['SECRET_KEY'], algorithm='HS256')


def _create_refresh_session(user, ip_address, user_agent):
    refresh_token = secrets.token_urlsafe(48)
    now = _utcnow()
    expires_at = now + datetime.timedelta(days=REFRESH_TOKEN_DAYS)
    session_id = str(uuid.uuid4())

    with _auth_db() as conn:
        conn.execute(
            '''
            INSERT INTO refresh_sessions
                (id, user_email, token_hash, user_agent, ip_address, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                session_id,
                user['email'],
                _hash_refresh_token(refresh_token),
                str(user_agent or '')[:300],
                str(ip_address or '')[:64],
                _iso(now),
                _iso(expires_at),
            ),
        )

    return refresh_token


def _get_user_by_email(email):
    with _auth_db() as conn:
        return conn.execute(
            'SELECT id, email, password_hash, full_name, role, status, created_at, updated_at, last_login_at FROM users WHERE email = ?',
            (_normalize_email(email),),
        ).fetchone()


def _login_rate_key(email):
    return f"login:{_get_client_ip()}:{_normalize_email(email)}"


def _is_rate_limited(key, max_attempts, window_seconds):
    now = time.time()
    attempts = [ts for ts in LOGIN_ATTEMPTS.get(key, []) if now - ts < window_seconds]
    if attempts:
        LOGIN_ATTEMPTS[key] = attempts
    else:
        LOGIN_ATTEMPTS.pop(key, None)
    return len(attempts) >= max_attempts


def _record_rate_attempt(key):
    LOGIN_ATTEMPTS.setdefault(key, []).append(time.time())


def _prune_rate_limits(now=None):
    global _LAST_RATE_LIMIT_PRUNE
    now = time.time() if now is None else now
    if now - _LAST_RATE_LIMIT_PRUNE < 60 and len(LOGIN_ATTEMPTS) < 2048:
        return
    _LAST_RATE_LIMIT_PRUNE = now
    max_window = max(LOGIN_RATE_LIMIT_WINDOW_SECONDS, REGISTER_RATE_LIMIT_WINDOW_SECONDS)
    for key in list(LOGIN_ATTEMPTS):
        attempts = [ts for ts in LOGIN_ATTEMPTS.get(key, []) if now - ts < max_window]
        if attempts:
            LOGIN_ATTEMPTS[key] = attempts
        else:
            LOGIN_ATTEMPTS.pop(key, None)
    for key, ts in list(_IP_PROBE_STRIKES.items()):
        strikes = [strike for strike in ts if now - strike < _IP_BAN_WINDOW_SECONDS]
        if strikes:
            _IP_PROBE_STRIKES[key] = strikes
        else:
            _IP_PROBE_STRIKES.pop(key, None)
    for ip, until in list(_BANNED_IPS.items()):
        if until <= now:
            _BANNED_IPS.pop(ip, None)


def _is_login_rate_limited(email):
    return _is_rate_limited(
        _login_rate_key(email),
        LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
        LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )


def _record_failed_login(email):
    _record_rate_attempt(_login_rate_key(email))


FREE_DAILY_REQUEST_LIMIT = int(os.getenv('FREE_DAILY_REQUEST_LIMIT', '20'))


def _get_daily_reset_info():
    """Calculate remaining seconds and formatted string until 00:00 midnight local time."""
    now = datetime.datetime.now()
    tomorrow = now.date() + datetime.timedelta(days=1)
    reset_dt = datetime.datetime.combine(tomorrow, datetime.time.min)
    seconds_remaining = max(0, int((reset_dt - now).total_seconds()))
    hours = seconds_remaining // 3600
    minutes = (seconds_remaining % 3600) // 60
    seconds = seconds_remaining % 60
    if hours > 0:
        formatted = f"{hours} giờ {minutes} phút"
    elif minutes > 0:
        formatted = f"{minutes} phút {seconds} giây"
    else:
        formatted = f"{seconds} giây"
    return {
        'reset_time': reset_dt.isoformat(),
        'reset_seconds': seconds_remaining,
        'reset_formatted': formatted,
        'reset_clock': "00:00"
    }


def _get_user_usage_limits(email):
    """Get daily query limits and usage status for a user."""
    user = _get_user_by_email(email)
    wallet = _get_wallet(email)
    role = user['role'] if user and 'role' in user.keys() else 'user'
    plan = wallet.get('plan', 'credit')

    # Admin and Pro accounts have unlimited requests
    is_unlimited = (role == 'admin' or plan == 'pro')
    reset_info = _get_daily_reset_info()
    today = datetime.date.today().isoformat()

    with _get_billing_lock():
        state = _load_billing_state()
        w = _ensure_wallet(state, email)
        dq = w.get('daily_queries')
        if not isinstance(dq, dict) or dq.get('date') != today:
            dq = {'date': today, 'count': 0}
            w['daily_queries'] = dq
            _save_billing_state(state)
        used = dq.get('count', 0)

    limit = -1 if is_unlimited else FREE_DAILY_REQUEST_LIMIT
    remaining = 999999 if is_unlimited else max(0, limit - used)
    is_limit_reached = (not is_unlimited) and (used >= limit)

    return {
        'plan': plan,
        'role': role,
        'is_unlimited': is_unlimited,
        'daily_limit': limit,
        'daily_used': used,
        'daily_remaining': remaining,
        'is_limit_reached': is_limit_reached,
        'reset_time': reset_info['reset_time'],
        'reset_seconds': reset_info['reset_seconds'],
        'reset_formatted': reset_info['reset_formatted'],
        'reset_clock': reset_info['reset_clock']
    }


def _clear_failed_logins(email):
    LOGIN_ATTEMPTS.pop(_login_rate_key(email), None)


def _init_auth_db():
    AUTH_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _auth_db() as conn:
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'user',
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT
            )
            '''
        )
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS refresh_sessions (
                id TEXT PRIMARY KEY,
                user_email TEXT NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                user_agent TEXT NOT NULL DEFAULT '',
                ip_address TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                FOREIGN KEY(user_email) REFERENCES users(email) ON DELETE CASCADE
            )
            '''
        )
        conn.execute('CREATE INDEX IF NOT EXISTS idx_refresh_sessions_user ON refresh_sessions(user_email)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_refresh_sessions_token ON refresh_sessions(token_hash)')

        now = _iso(_utcnow())
        admin_default_pw = os.getenv('ADMIN_INITIAL_PASSWORD', '').strip()
        for email, user in USERS_DB.items():
            normalized_email = _normalize_email(email)
            pw_to_use = admin_default_pw if (normalized_email == 'admin@xiaozhi.local' and admin_default_pw) else user['password']
            exists = conn.execute('SELECT id, password_hash FROM users WHERE email = ?', (normalized_email,)).fetchone()
            if exists:
                if normalized_email == 'admin@xiaozhi.local' and check_password_hash(exists['password_hash'], 'admin123'):
                    if IS_PRODUCTION:
                        raise RuntimeError(
                            "Tài khoản admin@xiaozhi.local vẫn dùng mật khẩu mặc định 'admin123'. "
                            "Chạy: python deploy/reset_admin_password.py --root <APP_DIR> rồi khởi động lại dịch vụ."
                        )
                    logger.warning("⚠️ SECURITY WARNING: Tài khoản admin@xiaozhi.local vẫn đang dùng mật khẩu mặc định 'admin123'. Hãy đổi mật khẩu ngay trước khi deploy lên Internet!")
                continue
            if normalized_email == 'admin@xiaozhi.local' and IS_PRODUCTION and not is_strong_admin_password(pw_to_use):
                raise RuntimeError(
                    "ADMIN_INITIAL_PASSWORD chưa được đặt đủ mạnh cho production (>=12 ký tự, có chữ và số)."
                )
            if normalized_email == 'admin@xiaozhi.local' and pw_to_use == 'admin123':
                logger.warning("⚠️ SECURITY WARNING: Đang khởi tạo admin@xiaozhi.local với mật khẩu mặc định 'admin123'. Hãy đặt ADMIN_INITIAL_PASSWORD trong .env hoặc đổi mật khẩu ngay!")
            conn.execute(
                '''
                INSERT INTO users (id, email, password_hash, full_name, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    str(uuid.uuid4()),
                    normalized_email,
                    generate_password_hash(pw_to_use),
                    user.get('full_name', ''),
                    user.get('role', 'user'),
                    now,
                    now,
                ),
            )


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            # Remove 'Bearer ' prefix if present
            if token.startswith('Bearer '):
                token = token[7:]

            data = jwt.decode(
                token,
                app.config['SECRET_KEY'],
                algorithms=['HS256'],
                issuer=JWT_ISSUER,
            )
            current_user = data['email']
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401

        user_row = _get_user_by_email(current_user)
        if not user_row:
            return jsonify({'error': 'User not found'}), 401
        
        user_dict = dict(user_row)
        user_status = user_dict.get('status', 'active')
        if user_dict.get('role') != 'admin':
            if user_status == 'pending':
                return jsonify({'error': 'ACCOUNT_PENDING', 'message': 'Tài khoản của bạn đang chờ Quản trị viên phê duyệt.'}), 403
            if user_status == 'blocked':
                return jsonify({'error': 'ACCOUNT_BLOCKED', 'message': 'Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.'}), 403
        
        return f(current_user, *args, **kwargs)
    
    return decorated


_init_auth_db()


# ============================================================================
# Signed audio delivery (replaces the public :5002 audio server in production)
# ============================================================================

AUDIO_DIR = (BASE_DIR / 'data' / 'audio_templates').resolve()
DATAHOC_DIR = (BASE_DIR / 'data' / 'datahoc').resolve()
AUDIO_URL_TTL_SECONDS = max(60, int(os.getenv('AUDIO_URL_TTL_SECONDS', '3600')))


def _find_audio_file(filename: str):
    if not is_safe_document_name(filename):
        return None
    if Path(filename).suffix.lower() not in AUDIO_EXTENSIONS:
        return None
    for base_dir in (AUDIO_DIR, DATAHOC_DIR):
        candidate = (base_dir / filename).resolve()
        if candidate.parent == base_dir and candidate.is_file():
            return candidate
    return None


def _public_base_url() -> str:
    configured = os.getenv('PUBLIC_API_BASE_URL', '').strip().rstrip('/')
    if configured:
        return configured
    scheme = request.scheme
    # Behind cloudflared/Nginx the local hop is HTTP; honor the edge scheme.
    remote = request.remote_addr or ''
    from security_config import trusted_proxy_networks, _is_trusted_ip
    if _is_trusted_ip(remote, trusted_proxy_networks()):
        forwarded_proto = (request.headers.get('X-Forwarded-Proto') or '').split(',')[0].strip().lower()
        if forwarded_proto in {'http', 'https'}:
            scheme = forwarded_proto
    return f"{scheme}://{request.host}"


def _build_audio_url(filename: str, absolute: bool = True) -> str:
    expires_at = int(time.time()) + AUDIO_URL_TTL_SECONDS
    signature = sign_audio_filename(app.config['SECRET_KEY'], filename, expires_at)
    path = (
        '/api/audio/play/'
        + urllib.parse.quote(filename, safe='')
        + f'?exp={expires_at}&sig={signature}'
    )
    return (_public_base_url() + path) if absolute else path


@app.route('/api/audio/list', methods=['GET'])
@token_required
def list_audio_files(current_user):
    """List bundled audio templates with short-lived signed URLs."""
    files = []
    if AUDIO_DIR.exists():
        for file_path in AUDIO_DIR.glob('*'):
            if not file_path.is_file() or file_path.suffix.lower() not in AUDIO_EXTENSIONS:
                continue
            files.append({
                'name': file_path.stem,
                'filename': file_path.name,
                'size': file_path.stat().st_size,
                'url': _build_audio_url(file_path.name, absolute=True),
            })
    files.sort(key=lambda item: item['name'].lower())
    return jsonify({'count': len(files), 'files': files}), 200


@app.route('/api/audio/play/<path:filename>', methods=['GET'])
def play_audio_file(filename):
    """Serve audio only with a valid, unexpired HMAC signature."""
    # Werkzeug/Flask already percent-decodes the URL path exactly once. Do not
    # call unquote() again or a literal filename such as "a%20b.wav" would be
    # misread as "a b.wav" (signature mismatch / wrong file lookup).
    if not is_safe_document_name(filename):
        return jsonify({'error': 'Invalid filename'}), 400
    if not verify_audio_signature(
        app.config['SECRET_KEY'],
        filename,
        request.args.get('exp'),
        request.args.get('sig', ''),
    ):
        return jsonify({'error': 'AUDIO_SIGNATURE_REQUIRED'}), 403
    # Look up the file only after the signature check so unauthenticated callers
    # cannot probe which audio filenames exist.
    file_path = _find_audio_file(filename)
    if file_path is None:
        return jsonify({'error': 'File not found'}), 404
    ext = file_path.suffix.lower()
    mimetype = 'audio/mpeg' if ext == '.mp3' else (
        'audio/ogg' if ext == '.ogg' else ('audio/mp4' if ext == '.m4a' else 'audio/wav')
    )
    return send_file(
        file_path,
        mimetype=mimetype,
        as_attachment=False,
        download_name=filename,
        conditional=True,
    )


class _BytesUploadedFile:
    def __init__(self, file_name: str, file_bytes: bytes):
        self.name = file_name
        self._file_bytes = file_bytes
        self.size = len(file_bytes)

    def read(self):
        return self._file_bytes


def _normalize_doc_owner(email: str) -> str:
    return str(email or '').strip().lower()


def _load_document_owners() -> dict:
    try:
        if DOCUMENT_OWNERS_PATH.exists():
            data = json.loads(DOCUMENT_OWNERS_PATH.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                return data
    except Exception as e:
        logger.error(f"Could not load document owners: {e}")
    return {}


def _save_document_owners(owners: dict):
    try:
        DOCUMENT_OWNERS_PATH.write_text(
            json.dumps(owners, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )
    except Exception as e:
        logger.error(f"Could not save document owners: {e}")


def _set_document_owner(filename: str, user_email: str, source_filename: str = ""):
    owners = _load_document_owners()
    owners[str(filename)] = {
        'owner': _normalize_doc_owner(user_email),
        'source_filename': str(source_filename or filename),
        'created_at': _iso(_utcnow()),
    }
    _save_document_owners(owners)


def _remove_document_owner(filename: str):
    owners = _load_document_owners()
    if owners.pop(str(filename), None) is not None:
        _save_document_owners(owners)


def _get_user_documents(user_email: str) -> list:
    owner = _normalize_doc_owner(user_email)
    owners = _load_document_owners()
    docs = []
    for doc in get_datahoc_documents():
        meta = owners.get(doc.get('name', ''))
        if meta and _normalize_doc_owner(meta.get('owner', '')) == owner:
            docs.append({**doc, 'owner': owner})
    return docs


def _is_document_owned_by_user(filename: str, user_or_email) -> bool:
    if isinstance(user_or_email, dict):
        if user_or_email.get('role') == 'admin':
            return True
        user_email = user_or_email.get('email', '')
    else:
        user_email = str(user_or_email or '')
    try:
        user = _get_user_by_email(user_email)
        if user:
            user_dict = dict(user)
            if user_dict.get('role') == 'admin':
                return True
    except Exception as e:
        logger.error(f"Error checking user admin role: {e}")
    meta = _load_document_owners().get(str(filename), {})
    owner = meta.get('owner', '')
    if not owner:
        # Shared/bundled documents without an owner can only be managed by admin.
        return False
    return _normalize_doc_owner(owner) == _normalize_doc_owner(user_email)


def _make_user_scoped_filename(filename: str, user_email: str) -> str:
    return build_scoped_filename(filename, user_email) or ""


def _convert_file_to_markdown(file_name: str, file_bytes: bytes, file_ext: str):
    ext = file_ext.lower()

    if ext == '.md':
        markdown_text = file_bytes.decode('utf-8', errors='ignore').strip()
        if not markdown_text:
            return None, "File Markdown rỗng."
        saved_ok, message = save_markdown_text_content(file_name, markdown_text)
        if not saved_ok:
            return None, message
        return file_name, message

    uploaded_file = _BytesUploadedFile(file_name, file_bytes)

    if ext == '.txt':
        markdown_path, message = save_uploaded_text_as_markdown(uploaded_file)
        if not markdown_path:
            return None, message
        return Path(markdown_path).name, message

    if ext == '.docx':
        _, markdown_path, message = process_docx_document(uploaded_file)
        if not markdown_path:
            return None, message
        return Path(markdown_path).name, message

    if ext == '.pdf':
        markdown_path, message = save_uploaded_pdf_as_markdown(uploaded_file)
        if not markdown_path:
            return None, message
        return Path(markdown_path).name, message

    return None, f"Định dạng {file_ext} chưa được hỗ trợ."


def _preprocess_existing_non_markdown_documents():
    datahoc_path = Path(config.MARKDOWN_SOURCE_DIR).resolve()
    if not datahoc_path.exists():
        return []

    converted_files = []
    for file_path in datahoc_path.glob('*'):
        if not file_path.is_file():
            continue

        file_ext = file_path.suffix.lower()
        if file_ext not in {'.txt', '.docx', '.pdf'}:
            continue

        try:
            file_bytes = file_path.read_bytes()
            markdown_name, message = _convert_file_to_markdown(file_path.name, file_bytes, file_ext)
            if markdown_name:
                converted_files.append({
                    'source': file_path.name,
                    'indexed_as': markdown_name,
                    'message': message,
                })
        except Exception as e:
            logger.error(f"Preprocess failed for {file_path.name}: {e}")

    return converted_files


# ============================================================================
# Authentication Endpoints
# ============================================================================

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Login endpoint"""
    data = request.get_json() or {}
    email = _normalize_email(data.get('email'))
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400

    if _is_login_rate_limited(email):
        return jsonify({'error': 'Quá nhiều lần đăng nhập sai. Vui lòng thử lại sau.'}), 429
    
    user = _get_user_by_email(email)
    # Verify against a dummy hash when the user does not exist to reduce timing leaks.
    password_hash = user['password_hash'] if user else _DUMMY_PASSWORD_HASH
    password_ok = check_password_hash(password_hash, password)
    if not user or not password_ok:
        _record_failed_login(email)
        return jsonify({'error': 'Thông tin đăng nhập không chính xác'}), 401

    user_dict = dict(user)
    user_status = user_dict.get('status', 'active')
    if user_dict.get('role') != 'admin':
        if user_status == 'pending':
            return jsonify({
                'error': 'ACCOUNT_PENDING',
                'message': 'Tài khoản của bạn đang chờ Quản trị viên phê duyệt trước khi có thể đăng nhập.'
            }), 403
        if user_status == 'blocked':
            return jsonify({
                'error': 'ACCOUNT_BLOCKED',
                'message': 'Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.'
            }), 403

    _clear_failed_logins(email)
    now = _iso(_utcnow())
    with _auth_db() as conn:
        conn.execute('UPDATE users SET last_login_at = ?, updated_at = ? WHERE email = ?', (now, now, email))

    token = _create_access_token(user)
    refresh_token = _create_refresh_session(
        user,
        _get_client_ip(),
        request.headers.get('User-Agent', ''),
    )
    
    return jsonify({
        'token': token,
        'refresh_token': refresh_token,
        'expires_in': ACCESS_TOKEN_MINUTES * 60,
        'email': email,
        'message': 'Login successful'
    }), 200


@app.route('/api/auth/register', methods=['POST'])
def register():
    """Register new user with Admin approval logic (pending status)"""
    if not PUBLIC_REGISTRATION_ENABLED:
        return jsonify({'error': 'PUBLIC_REGISTRATION_DISABLED', 'message': 'Đăng ký công khai đang tắt. Vui lòng liên hệ quản trị viên.'}), 403

    register_key = f"register:{_get_client_ip()}"
    if _is_rate_limited(register_key, REGISTER_RATE_LIMIT_MAX_ATTEMPTS, REGISTER_RATE_LIMIT_WINDOW_SECONDS):
        return jsonify({'error': 'Quá nhiều yêu cầu đăng ký. Vui lòng thử lại sau.'}), 429
    _record_rate_attempt(register_key)

    data = request.get_json() or {}
    email = _normalize_email(data.get('email'))
    password = data.get('password', '')
    full_name = str(data.get('full_name', '')).strip()[:120]
    
    if not email or not password:
        return jsonify({'error': 'Vui lòng nhập Số điện thoại/Email và mật khẩu'}), 400

    if not _validate_email(email):
        return jsonify({'error': 'Số điện thoại hoặc Email không hợp lệ (Số điện thoại cần 10 số, ví dụ 0912345678)'}), 400

    valid_password, password_message = _validate_password(password)
    if not valid_password:
        return jsonify({'error': password_message}), 400
    
    try:
        if _get_user_by_email(email):
            return jsonify({'error': 'Số điện thoại hoặc Email này đã được đăng ký'}), 409
        
        now = _iso(_utcnow())
        user_id = str(uuid.uuid4())
        with _auth_db() as conn:
            conn.execute(
                '''
                INSERT INTO users (id, email, password_hash, full_name, role, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (user_id, email, generate_password_hash(password), full_name, 'user', 'pending', now, now),
            )

        logger.info(f"👤 New user registered (pending approval): {email} ({full_name})")
        
        return jsonify({
            'success': True,
            'status': 'pending',
            'email': email,
            'message': 'Đăng ký thành công! Tài khoản của bạn đang chờ Quản trị viên phê duyệt trước khi có thể đăng nhập.'
        }), 201
    except Exception as e:
        logger.error(f"Register error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/auth/refresh', methods=['POST'])
def refresh_token():
    """Rotate refresh token and issue a new access token."""
    data = request.get_json() or {}
    refresh_token_value = str(data.get('refresh_token', '')).strip()
    if not refresh_token_value:
        return jsonify({'error': 'Refresh token is required'}), 400

    token_hash = _hash_refresh_token(refresh_token_value)
    now = _utcnow()
    now_iso = _iso(now)

    with _auth_db() as conn:
        session = conn.execute(
            '''
            SELECT id, user_email, expires_at, revoked_at
            FROM refresh_sessions
            WHERE token_hash = ?
            ''',
            (token_hash,),
        ).fetchone()

        if not session or session['revoked_at']:
            return jsonify({'error': 'Invalid refresh token'}), 401

        expires_at = datetime.datetime.fromisoformat(session['expires_at'].replace('Z', '+00:00'))
        if expires_at <= now:
            conn.execute('UPDATE refresh_sessions SET revoked_at = ? WHERE id = ?', (now_iso, session['id']))
            return jsonify({'error': 'Refresh token expired'}), 401

        user = conn.execute(
            'SELECT id, email, password_hash, full_name, role, status, created_at, updated_at, last_login_at FROM users WHERE email = ?',
            (session['user_email'],),
        ).fetchone()
        if not user or (dict(user).get('role') != 'admin' and dict(user).get('status') != 'active'):
            conn.execute('UPDATE refresh_sessions SET revoked_at = ? WHERE id = ?', (now_iso, session['id']))
            return jsonify({'error': 'Tài khoản không tồn tại hoặc chưa được kích hoạt'}), 401

        conn.execute('UPDATE refresh_sessions SET revoked_at = ? WHERE id = ?', (now_iso, session['id']))

    new_access_token = _create_access_token(user)
    new_refresh_token = _create_refresh_session(
        user,
        _get_client_ip(),
        request.headers.get('User-Agent', ''),
    )

    return jsonify({
        'token': new_access_token,
        'refresh_token': new_refresh_token,
        'expires_in': ACCESS_TOKEN_MINUTES * 60,
        'email': user['email'],
    }), 200


@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_current_user(current_user):
    """Get current user info"""
    user = _get_user_by_email(current_user)
    wallet = _get_wallet(current_user)
    limits = _get_user_usage_limits(current_user)
    return jsonify({
        'email': current_user,
        'full_name': user['full_name'] if user else '',
        'role': user['role'] if user else 'user',
        'auth_provider': 'local',
        'authenticated': True,
        'billing': wallet,
        'usage_limits': limits,
    }), 200


@app.route('/api/users/usage-limits', methods=['GET'])
@token_required
def get_user_usage_limits_route(current_user):
    """Get current user's daily usage limits and countdown info"""
    return jsonify(_get_user_usage_limits(current_user)), 200


@app.route('/api/auth/change-password', methods=['POST'])
@token_required
def change_password(current_user):
    """Change current user's password"""
    data = request.get_json() or {}
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')
    
    if not old_password or not new_password:
        return jsonify({'error': 'Yêu cầu nhập mật khẩu cũ và mới'}), 400
        
    user = _get_user_by_email(current_user)
    if not user:
        return jsonify({'error': 'Người dùng không tồn tại'}), 404
        
    if not check_password_hash(user['password_hash'], old_password):
        return jsonify({'error': 'Mật khẩu cũ không chính xác'}), 400

    valid_password, password_message = _validate_password(new_password)
    if not valid_password:
        return jsonify({'error': password_message}), 400

    now = _iso(_utcnow())
    with _auth_db() as conn:
        conn.execute(
            'UPDATE users SET password_hash = ?, updated_at = ? WHERE email = ?',
            (generate_password_hash(new_password), now, current_user),
        )
        conn.execute(
            'UPDATE refresh_sessions SET revoked_at = ? WHERE user_email = ? AND revoked_at IS NULL',
            (now, current_user),
        )
    return jsonify({'message': 'Đổi mật khẩu thành công'}), 200


@app.route('/api/auth/logout', methods=['POST'])
@token_required
def logout(current_user):
    """Logout (client-side token removal)"""
    data = request.get_json(silent=True) or {}
    refresh_token_value = str(data.get('refresh_token', '')).strip()
    if refresh_token_value:
        with _auth_db() as conn:
            conn.execute(
                'UPDATE refresh_sessions SET revoked_at = ? WHERE token_hash = ? AND user_email = ? AND revoked_at IS NULL',
                (_iso(_utcnow()), _hash_refresh_token(refresh_token_value), current_user),
            )
    return jsonify({'message': 'Logout successful'}), 200


# ============================================================================
# Billing / Credit Endpoints
# ============================================================================

def _demo_billing_enabled():
    # Demo top-up/payment endpoints grant credit without a real gateway. They
    # stay disabled unless explicitly enabled for local development/testing.
    return parse_bool(os.getenv('ENABLE_DEMO_BILLING'), False)


def _demo_billing_disabled_response():
    return jsonify({
        'error': 'DEMO_BILLING_DISABLED',
        'message': 'Chức năng nạp tiền mô phỏng đã bị tắt. Cần tích hợp cổng thanh toán thật trên production.',
    }), 403


@app.route('/api/billing/wallet', methods=['GET'])
@token_required
def get_billing_wallet(current_user):
    wallet = _get_wallet(current_user)
    with _get_billing_lock():
        state = _load_billing_state()
        raw_wallet = _ensure_wallet(state, current_user)
        transactions = raw_wallet.get('transactions', [])[:20]
        _save_billing_state(state)
    return jsonify({
        'wallet': wallet,
        'transactions': transactions,
    }), 200


@app.route('/api/billing/plans', methods=['GET'])
@token_required
def get_billing_plans(current_user):
    return jsonify({
        'currency': 'USD',
        'credit_packages': CREDIT_PACKAGES,
        'usage_pricing': {
            'llm_input_per_1m_tokens_usd': 0.55,
            'llm_output_per_1m_tokens_usd': 2.20,
            'tts_per_1m_chars_usd': 16.0,
            'infra_markup_percent': 20,
            'minimum_request_cost_usd': 0.001,
        },
    }), 200


@app.route('/api/billing/topup', methods=['POST'])
@token_required
def topup_billing_wallet(current_user):
    if not _demo_billing_enabled():
        return _demo_billing_disabled_response()
    data = request.get_json() or {}
    package_id = (data.get('package_id') or '').strip()
    wallet, tx = _topup_wallet(current_user, package_id)
    if not wallet:
        return jsonify({'error': 'Gói nạp không hợp lệ'}), 400
    return jsonify({
        'message': 'Nạp credit thành công',
        'wallet': wallet,
        'transaction': tx,
        'payment_status': 'simulated',
    }), 200


@app.route('/api/billing/downgrade', methods=['POST'])
@token_required
def downgrade_billing_wallet(current_user):
    with _get_billing_lock():
        state = _load_billing_state()
        wallet = _ensure_wallet(state, current_user)
        wallet['plan'] = 'credit'
        _save_billing_state(state)
    return jsonify({
        'message': 'Đã chuyển về gói Free thành công',
        'wallet': _wallet_public(wallet)
    }), 200


@app.route('/api/billing/payments/create', methods=['POST'])
@token_required
def create_billing_payment(current_user):
    if not _demo_billing_enabled():
        return _demo_billing_disabled_response()
    data = request.get_json() or {}
    package_id = (data.get('package_id') or '').strip()
    gateway = (data.get('gateway') or 'vnpay').strip().lower()
    order = _create_payment_order(current_user, package_id, gateway)
    if not order:
        return jsonify({'error': 'Gói nạp không hợp lệ'}), 400

    # Demo hosted URL. In production this is returned by MoMo/ZaloPay/VNPay after backend signing.
    return jsonify({
        'order': {
            'id': order['id'],
            'package_id': order['package_id'],
            'package_name': order['package_name'],
            'credit_usd': order['credit_usd'],
            'amount_vnd': order['amount_vnd'],
            'gateway': order['gateway'],
            'status': order['status'],
            'created_at': order['created_at'],
        },
        'payment_url': f"/pricing?order_id={order['id']}&gateway={order['gateway']}",
        'mock_ipn_signature': order['signature'],
        'security': {
            'card_data_handled_by': 'payment_gateway',
            'signature_algorithm': 'HMAC-SHA256',
            'secret_location': 'backend_env',
            'credit_release': 'ipn_verified_only',
        },
    }), 200


@app.route('/api/billing/payments/mock-ipn', methods=['POST'])
@token_required
def mock_billing_payment_ipn(current_user):
    if not _demo_billing_enabled():
        return _demo_billing_disabled_response()
    data = request.get_json() or {}
    order_id = (data.get('order_id') or '').strip()
    signature = (data.get('signature') or '').strip()
    with _get_billing_lock():
        state = _load_billing_state()
        existing_order = state.setdefault('payment_orders', {}).get(order_id)
        if not existing_order:
            return jsonify({'error': 'Không tìm thấy đơn thanh toán'}), 404
        if existing_order.get('user') != current_user:
            return jsonify({'error': 'Không có quyền xác nhận đơn này'}), 403

    result, error_code = _confirm_payment_order(order_id, signature)
    if error_code == 'ORDER_NOT_FOUND':
        return jsonify({'error': 'Không tìm thấy đơn thanh toán'}), 404
    if error_code == 'INVALID_SIGNATURE':
        return jsonify({'error': 'Chữ ký IPN không hợp lệ'}), 400

    return jsonify({
        'message': 'Thanh toán đã được backend xác minh qua IPN mock',
        'order': result['order'],
        'wallet': result['wallet'],
        'transaction': result['transaction'],
    }), 200


@app.route('/api/billing/payments/status/<order_id>', methods=['GET'])
@token_required
def get_payment_status(current_user, order_id):
    with _get_billing_lock():
        state = _load_billing_state()
        order = state.setdefault('payment_orders', {}).get(order_id)
        if not order:
            return jsonify({'error': 'Không tìm thấy đơn thanh toán'}), 404
        if order.get('user') != current_user:
            return jsonify({'error': 'Không có quyền xem đơn này'}), 403
        return jsonify({
            'order_id': order['id'],
            'status': order['status'],
            'updated_at': order['updated_at']
        }), 200


# ============================================================================
# Search & Query Endpoints
# ============================================================================

@app.route('/api/search', methods=['POST'])
@token_required
def search(current_user):
    """Search documents with LLM-generated answer"""
    data = request.get_json()
    query = data.get('query', '').strip()
    requested_model = (data.get('model', '') or '').strip()
    dataset = (data.get('dataset', '') or '').strip() or None
    requested_mode = (data.get('mode', 'auto') or 'auto').strip().lower()
    conversation_history = data.get('history', []) or []
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400
    
    try:
        # Check plan limits for Free tier
        limits = _get_user_usage_limits(current_user)
        if not limits['is_unlimited']:
            # Block premium models
            premium_keywords = ['gpt-4', 'gemini-1.5-pro', 'gemini-pro', 'claude']
            is_premium_model = any(kw in requested_model.lower() for kw in premium_keywords) if requested_model else False
            if is_premium_model:
                return jsonify({
                    'error': 'PREMIUM_MODEL_RESTRICTED',
                    'message': 'Gói Free chỉ được dùng các mô hình cơ bản. Vui lòng nâng cấp Pro để sử dụng các mô hình cao cấp.',
                    'usage_limits': limits
                }), 403

            # Enforce daily chat limits with countdown time
            if limits['is_limit_reached']:
                return jsonify({
                    'error': 'DAILY_LIMIT_EXCEEDED',
                    'message': f"Bạn đã đạt giới hạn {limits['daily_limit']} yêu cầu miễn phí trong ngày hôm nay. Cuộc trò chuyện tiếp theo sẽ được mở lại sau {limits['reset_formatted']} (lúc 00:00).",
                    'usage_limits': limits
                }), 429

            # Increment count
            with _get_billing_lock():
                state = _load_billing_state()
                w = _ensure_wallet(state, current_user)
                today = datetime.date.today().isoformat()
                dq = w.get('daily_queries')
                if not isinstance(dq, dict) or dq.get('date') != today:
                    dq = {'date': today, 'count': 0}
                dq['count'] = dq.get('count', 0) + 1
                w['daily_queries'] = dq
                _save_billing_state(state)
            
            # Refresh limits after counting this request
            limits = _get_user_usage_limits(current_user)

        # Check for audio file match in datahoc
        datahoc_path = os.path.join(os.path.dirname(__file__), 'data', 'datahoc')
        audio_match = None
        
        # Chỉ tìm kiếm và phát âm thanh nếu người dùng thực sự có ý định phát nhạc/nghe âm thanh
        play_intents = ["phát", "nghe", "mở", "play", "hát", "audio", "nhạc", "bài hát"]
        has_play_intent = any(intent in query.lower() for intent in play_intents)
        
        if has_play_intent and os.path.exists(datahoc_path):
            from pathlib import Path
            import string
            allowed_audio_files = {
                doc.get('name', '')
                for doc in _get_user_documents(current_user)
                if str(doc.get('name', '')).lower().endswith(('.wav', '.mp3'))
            }
            
            # Làm sạch query: loại bỏ dấu câu và chuẩn hóa chữ thường
            query_clean = query.lower()
            for char in string.punctuation:
                query_clean = query_clean.replace(char, " ")
            
            # Loại bỏ các từ dừng nguyên vẹn (không dùng replace substring thô sơ gây hỏng từ)
            stop_words = {"phát", "bài", "hát", "nghe", "nhạc", "audio", "tệp", "file", "âm", "thanh", "mở", "play"}
            query_words = [w for w in query_clean.split() if len(w) > 1 and w not in stop_words]
            
            best_score = 0
            best_match = None
            
            for file_path in Path(datahoc_path).glob("*"):
                if file_path.name not in allowed_audio_files:
                    continue
                if file_path.suffix.lower() in {'.wav', '.mp3'}:
                    # Chuẩn hóa tên file: chuyển dấu gạch ngang thành khoảng trắng để so khớp từ nguyên vẹn
                    clean_name = file_path.stem.lower().replace('-', ' ')
                    file_words = clean_name.split()
                    
                    score = 0
                    # Tính điểm khớp từ
                    for word in query_words:
                        if word in file_words:
                            score += 2.0  # Khớp nguyên vẹn từ được điểm cao
                        elif any(word in fw for fw in file_words):
                            score += 0.5  # Khớp một phần từ
                    
                    # Nếu tên file nằm trọn vẹn trong câu hỏi hoặc ngược lại
                    if clean_name in query_clean or query_clean in clean_name:
                        score += 5.0
                        
                    if score > best_score:
                        best_score = score
                        best_match = file_path.name
            
            # Chỉ chấp nhận nếu điểm khớp thực sự cao và tin cậy (tối thiểu 3.0 điểm)
            if best_match and best_score >= 3.0:
                audio_match = best_match
        
        if audio_match:
            # Found matching audio file! Return it directly so the client can play it!
            return jsonify({
                'query': query,
                'matches': [{
                    'title': audio_match,
                    'content': f"Phát âm thanh: {audio_match}",
                    'source': audio_match
                }],
                'message': f"🎵 Đang phát âm thanh: **{audio_match}**",
                'audio_url': _build_audio_url(audio_match, absolute=True),
                'is_audio': True
            }), 200

        # Check if RAG mode is enabled
        from dotenv import load_dotenv
        load_dotenv(override=True)
        rag_mode = os.getenv("RAG_MODE", "true").lower() == "true"
        effective_mode = requested_mode if requested_mode in {'rag', 'general'} else ('rag' if rag_mode else 'general')

        if effective_mode == 'general':
            logger.info("RAG mode is disabled. Answering query using LLM general knowledge...")
            memory_context = get_memory_context(query, user_id=str(current_user))
            if memory_context:
                conversation_history = [
                    *conversation_history,
                    {"role": "memory", "content": memory_context},
                ]
            answer_chunks = []
            try:
                if requested_model:
                    answer_chunks_gen = call_llm_with_fallback(
                        context="",
                        query=query,
                        detailed_mode=True,
                        model=requested_model,
                        conversation_history=conversation_history,
                        response_mode='general',
                    )
                else:
                    answer_chunks_gen = call_llm_with_fallback(
                        context="",
                        query=query,
                        detailed_mode=True,
                        conversation_history=conversation_history,
                        response_mode='general',
                    )
                for chunk in answer_chunks_gen:
                    if chunk.startswith("❌"):
                        logger.error(f"LLM error chunk: {chunk}")
                        answer_chunks = [_llm_error_message(chunk)]
                        break
                    answer_chunks.append(chunk)
            except Exception as llm_error:
                logger.error(f"LLM general QA generation error: {llm_error}")
                
            llm_answer = "".join(answer_chunks)
            if not llm_answer.strip():
                llm_answer = "Không thể kết nối đến mô hình để trả lời câu hỏi."
            remember_turn(query, llm_answer, user_id=str(current_user))

            usage = _estimate_usage_cost(query, llm_answer, context='', include_tts=True)
            charged, wallet_after, tx = _charge_wallet(
                current_user,
                usage['total_cost_usd'],
                'General model query',
                {
                    'mode': 'general',
                    'model': requested_model or os.getenv("FREELLMAPI_MODEL", "auto"),
                    'query_chars': len(query),
                    'answer_chars': len(llm_answer),
                },
            )
            if not charged:
                return jsonify({
                    'error': 'INSUFFICIENT_CREDIT',
                    'message': 'Credit không đủ để thanh toán lượt sử dụng này. Vui lòng nạp thêm credit.',
                    'wallet': wallet_after,
                    'usage': usage,
                }), 402
                
            return jsonify({
                'query': query,
                'matches': [],
                'message': llm_answer,
                'billing': {
                    'usage': usage,
                    'wallet': wallet_after,
                    'transaction': tx,
                },
                'usage_limits': limits,
                'show_related': False,
                'analysis': {},
                'fulfillment': {
                    'mode': 'llm_only',
                    'strategy': 'general_llm_knowledge',
                    'query_used': query,
                    'show_related': False,
                    'matches_count': 0,
                    'message': ''
                }
            }), 200

        # Analyze query
        analysis = analyze_lookup_query(query, current_user)
        
        # Fulfill query
        allowed_sources = [doc.get('name', '') for doc in _get_user_documents(current_user)]
        result = fulfill_lookup_query(query, analysis=analysis, dataset=dataset, allowed_sources=allowed_sources)
        matches = result.get('matches', [])
        
        # Generate LLM answer if we have matches
        llm_answer = ""
        if matches:
            # Build context from top matches (chỉ lấy tối đa 3 tài liệu khớp nhất để tối ưu tốc độ và tránh quá tải token)
            context_parts = []
            total_chars = 0
            MAX_CONTEXT_CHARS = 12000
            
            for match in matches[:3]:  # Top 3 matches
                content = match.get('content', '')
                title = match.get('title', '')
                if content:
                    part = f"## {title}\n{content}"
                    if total_chars + len(part) > MAX_CONTEXT_CHARS:
                        # Cố gắng lấy một phần văn bản còn lại nếu đủ khoảng trống
                        remaining = MAX_CONTEXT_CHARS - total_chars
                        if remaining > 500:
                            context_parts.append(f"## {title}\n{content[:remaining]}... [Cắt bớt do giới hạn độ dài]")
                        break
                    context_parts.append(part)
                    total_chars += len(part)
            
            context = "\n\n".join(context_parts)
            graph_context = get_graph_context(query, matches=matches)
            if graph_context:
                logger.info(f"🕸️ Property Graph context added: {len(graph_context)} chars")
                context = f"{context}\n\n{graph_context}" if context else graph_context
            
            # Call LLM to generate answer
            try:
                logger.info(f"🤖 Calling LLM with context length: {len(context)} chars")
                answer_chunks = []
                # Truyền model được chọn từ frontend xuống LLM routing
                if requested_model:
                    answer_chunks_gen = call_llm_with_fallback(
                        context,
                        query,
                        detailed_mode=True,
                        model=requested_model,
                        conversation_history=conversation_history,
                        response_mode='rag',
                    )
                else:
                    answer_chunks_gen = call_llm_with_fallback(
                        context,
                        query,
                        detailed_mode=True,
                        conversation_history=conversation_history,
                        response_mode='rag',
                    )


                for chunk in answer_chunks_gen:
                    # Check if chunk is an error message
                    if chunk.startswith("❌"):
                        logger.error(f"LLM error chunk: {chunk}")
                        answer_chunks = [_llm_error_message(chunk)]
                        break
                    answer_chunks.append(chunk)
                
                llm_answer = "".join(answer_chunks)
                logger.info(f"✅ LLM generated answer: {len(llm_answer)} chars")
                
                # If no valid answer was generated or error occurred, provide fallback
                if not llm_answer or llm_answer.strip() == "":
                    logger.warning("⚠️ LLM answer is empty or error, using match snippets fallback")
                    if matches:
                        snippets = [(m.get('content') or '').strip()[:300] for m in matches[:3] if (m.get('content') or '').strip()]
                        llm_answer = "\n\n".join(snippets) if snippets else "Đã tìm thấy tài liệu liên quan. Vui lòng xem kết quả chi tiết bên dưới."
                    else:
                        llm_answer = "Đã tìm thấy tài liệu liên quan. Vui lòng xem kết quả chi tiết bên dưới."
                    
            except Exception as llm_error:
                logger.error(f"LLM generation error: {llm_error}")
                if matches:
                    snippets = [(m.get('content') or '').strip()[:300] for m in matches[:3] if (m.get('content') or '').strip()]
                    llm_answer = "\n\n".join(snippets) if snippets else "Đã tìm thấy tài liệu liên quan. Vui lòng xem kết quả chi tiết bên dưới."
                else:
                    llm_answer = "Đã tìm thấy tài liệu liên quan nhưng tạm thời chưa thể kết nối mô hình. Vui lòng xem chi tiết tài liệu bên dưới."
        else:
            llm_answer = result.get('message', 'Không tìm thấy kết quả phù hợp.')
        
        # Format response
        usage = _estimate_usage_cost(query, llm_answer, context=context if matches else '', include_tts=True)
        charged, wallet_after, tx = _charge_wallet(
            current_user,
            usage['total_cost_usd'],
            'RAG document query' if matches else 'RAG lookup without answer generation',
            {
                'mode': 'rag',
                'model': requested_model or os.getenv("FREELLMAPI_MODEL", "auto"),
                'query_chars': len(query),
                'context_chars': len(context) if matches else 0,
                'answer_chars': len(llm_answer),
                'matches_count': len(matches),
            },
        )
        if not charged:
            return jsonify({
                'error': 'INSUFFICIENT_CREDIT',
                'message': 'Credit không đủ để thanh toán lượt sử dụng này. Vui lòng nạp thêm credit.',
                'wallet': wallet_after,
                'usage': usage,
            }), 402

        response = {
            'query': query,
            'matches': matches,
            'message': llm_answer,  # This is now the LLM-generated answer
            'billing': {
                'usage': usage,
                'wallet': wallet_after,
                'transaction': tx,
            },
            'usage_limits': limits,
            'show_related': result.get('show_related', False),
            'analysis': result.get('analysis', {}),
            'fulfillment': result.get('fulfillment', {}),
        }
        
        return jsonify(response), 200
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/search/history', methods=['GET'])
@token_required
def get_history(current_user):
    """Get search history for current user"""
    try:
        # TODO: Implement search history storage
        history = []
        return jsonify({'history': history}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Document Management Endpoints
# ============================================================================

@app.route('/api/documents', methods=['GET'])
@token_required
def list_documents(current_user):
    """List all documents"""
    try:
        docs = _get_user_documents(current_user)
        return jsonify({'documents': docs}), 200
    except Exception as e:
        logger.error(f"Error getting documents: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/documents/suggested-questions', methods=['GET'])
@token_required
def get_suggested_questions(current_user):
    """Generate 4 suggested questions based on the latest uploaded document"""
    from model_quota import is_quota_error, clean_suggestion_text
    DEFAULT_QUESTIONS = [
        "Hai điểm chính được giới thiệu trong phần I là gì?",
        "Bạn có thể hỗ trợ giải đáp những chủ đề gì?",
        "Làm sao để kết nối và cấu hình thiết bị phần cứng ESP32?",
        "Gói Pro và gói Free khác nhau như thế nào?"
    ]
    try:
        docs = _get_user_documents(current_user)
        # Filter for text/markdown files
        text_docs = [d for d in docs if os.path.splitext(d['name'])[1].lower() in {'.md', '.txt', '.docx', '.pdf'}]
        
        if not text_docs:
            return jsonify({'questions': DEFAULT_QUESTIONS}), 200
            
        # Select the latest document
        latest_doc = text_docs[0]
        filename = latest_doc['name']
        datahoc_path = os.path.join(os.path.dirname(__file__), 'data', 'datahoc')
        file_path = os.path.join(datahoc_path, filename)
        
        if not os.path.exists(file_path):
            return jsonify({'questions': DEFAULT_QUESTIONS}), 200
            
        content = ""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(8000) # Read first 8000 characters
        except Exception as read_err:
            logger.error(f"Error reading file {filename} for suggested questions: {read_err}")
            return jsonify({'questions': DEFAULT_QUESTIONS}), 200
            
        if not content.strip():
            return jsonify({'questions': DEFAULT_QUESTIONS}), 200
            
        # Call LLM to generate questions
        prompt = f"""Bạn là trợ lý học tập quân đội. Dưới đây là nội dung trích từ tài liệu '{filename}':
---
{content}
---
Dựa vào nội dung trên, hãy đặt ra 4 câu hỏi tiêu biểu, ngắn gọn và có liên quan trực tiếp đến các chủ đề, quy định, hoặc mốc thời gian quan trọng trong tài liệu này để gợi ý cho người dùng tìm kiếm hoặc học tập.
Yêu cầu:
1. Trả lời HOÀN TOÀN bằng tiếng Việt.
2. Trả lời dưới dạng danh sách JSON chứa mảng các chuỗi, ví dụ:
["Câu hỏi 1?", "Câu hỏi 2?", "Câu hỏi 3?", "Câu hỏi 4?"]
3. Chỉ xuất ra mảng JSON này mà không thêm bất kỳ văn bản giải thích nào khác."""
        
        logger.info(f"Generating suggested questions for {filename} using LLM...")
        try:
            response_gen = call_llm_with_fallback(context="", query=prompt, detailed_mode=False)
            response_text = "".join(list(response_gen))
        except Exception as llm_err:
            logger.warning(f"Error generating suggested questions via LLM: {llm_err}")
            response_text = ""

        # Check if response indicated quota error or API error
        if is_quota_error(response_text) or "❌" in response_text or not response_text.strip():
            logger.info("Suggested questions response indicated quota limit or API error. Falling back to default questions.")
            return jsonify({'questions': DEFAULT_QUESTIONS}), 200

        questions = []
        try:
            # Try to find JSON list in response
            match = re.search(r'\[\s*".*?"\s*\]', response_text, re.DOTALL)
            if match:
                raw_list = json.loads(match.group(0))
                for q in raw_list:
                    cleaned = clean_suggestion_text(q)
                    if cleaned:
                        questions.append(cleaned)
            else:
                # Find all quoted substrings
                candidates = re.findall(r'"([^"\n\r]+?\??)"', response_text)
                for q in candidates:
                    cleaned = clean_suggestion_text(q)
                    if cleaned:
                        questions.append(cleaned)
        except Exception as parse_err:
            logger.error(f"Failed to parse LLM response: {parse_err}. Raw response: {response_text[:150]}")
            
        # Deduplicate and ensure clean questions
        valid_questions = []
        for q in questions:
            if q and q not in valid_questions and not is_quota_error(q) and len(q) > 8:
                valid_questions.append(q)
        
        # If fewer than 4 valid questions, pad with DEFAULT_QUESTIONS
        if len(valid_questions) < 4:
            for dq in DEFAULT_QUESTIONS:
                if dq not in valid_questions:
                    valid_questions.append(dq)
                if len(valid_questions) == 4:
                    break
            
        return jsonify({'questions': valid_questions[:4]}), 200
        
    except Exception as e:
        logger.error(f"Error generating suggested questions: {e}")
        return jsonify({'questions': DEFAULT_QUESTIONS}), 200


@app.route('/api/documents/stats', methods=['GET'])
@token_required
def get_stats(current_user):
    """Get document statistics"""
    try:
        docs = _get_user_documents(current_user)
        stats = {**get_datahoc_stats(), 'total_files': len(docs)}
        return jsonify(stats), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/documents/upload', methods=['POST'])
@token_required
def upload_document(current_user):
    """Upload new document and auto-rebuild index"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check file extension
        allowed_extensions = {'.md', '.txt', '.pdf', '.docx', '.wav', '.mp3'}
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in allowed_extensions:
            return jsonify({'error': f'File type {file_ext} not supported. Allowed: {", ".join(allowed_extensions)}'}), 400
        
        file_bytes = file.read()
        storage_filename = _make_user_scoped_filename(file.filename, current_user)
        if not storage_filename:
            return jsonify({'error': 'Tên tệp không hợp lệ'}), 400
        
        # Check plan limits for Free tier
        with _get_billing_lock():
            state = _load_billing_state()
            wallet = _ensure_wallet(state, current_user)
            plan = wallet.get('plan', 'credit')
            
            if plan != 'pro':
                # Enforce 2MB size limit
                if len(file_bytes) > 2 * 1024 * 1024:
                    return jsonify({
                        'error': 'FILE_SIZE_LIMIT_EXCEEDED',
                        'message': 'Gói Free chỉ hỗ trợ tải lên tài liệu tối đa 2MB. Vui lòng nâng cấp Pro để tải lên tệp lớn hơn.'
                    }), 403
                
                # Enforce max 3 documents limit
                docs = _get_user_documents(current_user)
                if len(docs) >= 3:
                    return jsonify({
                        'error': 'DOCUMENT_COUNT_LIMIT_EXCEEDED',
                        'message': 'Gói Free chỉ được lưu trữ tối đa 3 tài liệu trong thư viện. Vui lòng nâng cấp Pro để lưu trữ không giới hạn.'
                    }), 403
        
        # If it is an audio file, save it directly to datahoc directory without indexing
        if file_ext in {'.wav', '.mp3'}:
            datahoc_path = os.path.join(os.path.dirname(__file__), 'data', 'datahoc')
            os.makedirs(datahoc_path, exist_ok=True)
            target_path = os.path.join(datahoc_path, storage_filename)
            with open(target_path, 'wb') as f:
                f.write(file_bytes)
            _set_document_owner(storage_filename, current_user, file.filename)
            
            logger.info(f"📄 Audio file uploaded: {file.filename} -> {storage_filename} ({len(file_bytes)} bytes)")
            return jsonify({
                'success': True,
                'message': f'File {file.filename} uploaded successfully',
                'filename': file.filename,
                'indexed_filename': storage_filename,
                'size': len(file_bytes)
            })

        markdown_name, convert_message = _convert_file_to_markdown(storage_filename, file_bytes, file_ext)
        if not markdown_name:
            return jsonify({'error': convert_message}), 400
        _set_document_owner(markdown_name, current_user, file.filename)

        logger.info(f"📄 File uploaded: {file.filename} ({len(file_bytes)} bytes)")
        logger.info(f"🧩 Conversion result: {convert_message}")
        
        # Incremental index for the new file in background so upload returns immediately
        import threading
        def _bg_ingest_new():
            try:
                logger.info(f"🔄 Background incremental indexing for {markdown_name}...")
                ingest_markdown_directory(only_new=True)
                logger.info(f"✅ Background incremental indexing completed for {markdown_name}")
            except Exception as rebuild_error:
                logger.error(f"⚠️ Background incremental indexing failed: {rebuild_error}")
        threading.Thread(target=_bg_ingest_new, daemon=True).start()
        
        return jsonify({
            'success': True,
            'message': f'File {file.filename} uploaded and queued for indexing as {markdown_name}',
            'filename': file.filename,
            'indexed_filename': markdown_name,
            'size': len(file_bytes)
        })
        
    except Exception as e:
        logger.error(f"Upload error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/documents/<doc_id>', methods=['DELETE'])
@token_required
def delete_document(current_user, doc_id):
    """Delete document and rebuild index"""
    try:
        # Decode filename safely and keep every operation inside datahoc.
        import urllib.parse
        filename = urllib.parse.unquote(doc_id)
        if not is_safe_document_name(filename):
            return jsonify({'error': 'Tên tệp không hợp lệ'}), 400

        datahoc_dir = (Path(os.path.dirname(os.path.abspath(__file__))) / 'data' / 'datahoc').resolve()
        file_path = (datahoc_dir / filename).resolve()
        if file_path.parent != datahoc_dir:
            return jsonify({'error': 'Tên tệp không hợp lệ'}), 400
        if not _is_document_owned_by_user(filename, current_user):
            return jsonify({'error': 'Bạn không có quyền xóa tệp này.'}), 403
        if not file_path.is_file():
            return jsonify({'error': 'File not found'}), 404

        # Delete the file
        os.remove(file_path)
        _remove_document_owner(filename)
        logger.info(f"🗑️ File deleted: {filename}")
        
        # Clean up vectors for this document from ChromaDB safely
        try:
            from xiaozhi_lookup_backend import chroma_manager, get_vector_ingested_paths_snapshot
            collection = chroma_manager.get_collection()
            if collection:
                resolved_file_path = str(Path(file_path).resolve())
                try:
                    collection.delete(where={'source': filename})
                except Exception as e1:
                    logger.debug(f"Chroma delete by source notice: {e1}")
                try:
                    collection.delete(where={'path': resolved_file_path})
                except Exception as e2:
                    logger.debug(f"Chroma delete by path notice: {e2}")
                get_vector_ingested_paths_snapshot.cache_clear()
                logger.info(f"🗑️ Removed vector chunks for '{filename}' from ChromaDB")
        except Exception as vec_err:
            logger.warning(f"Chroma direct deletion warning: {vec_err}")
        
        # Background sync vector index
        import threading
        def _bg_rebuild():
            try:
                rebuild_vector_index()
                logger.info("✅ Vector index synced after deletion")
            except Exception as e:
                logger.error(f"Background rebuild error: {e}")
        threading.Thread(target=_bg_rebuild, daemon=True).start()
        
        return jsonify({
            'success': True,
            'message': f'File {filename} deleted successfully'
        })
        
    except Exception as e:
        logger.error(f"Delete error: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Vector Index Management
# ============================================================================

@app.route('/api/vector/status', methods=['GET'])
@token_required
def vector_status(current_user):
    from xiaozhi_lookup_backend import chroma_manager, LIGHT_MODE
    stats = chroma_manager.get_stats()
    available = not LIGHT_MODE or bool(os.getenv('FREELLMAPI_KEY', '').strip())
    return jsonify({**stats, 'backend': stats.get('backend', 'chroma') if available else 'none',
                    'rag_available': available,
                    'rag_mode': os.getenv('RAG_MODE', 'true').lower() == 'true'}), 200

@app.route('/api/vector/rebuild', methods=['POST'])
@token_required
def rebuild_index(current_user):
    """Rebuild vector index"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền rebuild chỉ mục.'}), 403
    try:
        converted_files = _preprocess_existing_non_markdown_documents()
        success, message = rebuild_vector_index()
        if not success:
            return jsonify({'success': False, 'error': message,
                            'message': message + '. Kiểm tra quota/Retry-After; giảm batch hoặc thử lại sau.'}), 500
        return jsonify({
            'success': True,
            'message': 'Vector index rebuilt successfully',
            'preprocessed_files': converted_files,
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/vector/sync', methods=['POST'])
@token_required
def sync_vector(current_user):
    """Sync vector index with documents"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền đồng bộ chỉ mục.'}), 403
    try:
        success, message = rebuild_vector_index()
        if not success:
            return jsonify({'success': False, 'error': message}), 500
        return jsonify({'success': True, 'message': message}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Admin Dashboard Endpoints
# ============================================================================

def _load_admin_console_data() -> dict:
    data_file = Path(os.path.join(os.path.dirname(__file__), 'admin_console_data.json'))
    if not data_file.exists():
        return {}

    try:
        with data_file.open('r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load admin_console_data.json: {e}")
        return {}


def _parse_admin_timestamp(value: str):
    if not value:
        return None

    for fmt in ('%d/%m/%Y %H:%M:%S', '%Y-%m-%d %H:%M:%S'):
        try:
            return datetime.datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _build_dashboard_chart_data(usage_logs: list, documents: list) -> dict:
    bucket_hours = [0, 4, 8, 12, 16, 20]
    bucket_labels = [f"{hour:02d}:00" for hour in bucket_hours]

    buckets = {
        label: {"queries": 0, "success": 0, "response_times": []}
        for label in bucket_labels
    }
    intent_counts = {}

    for log in usage_logs:
        intent = str(log.get('intent') or 'Khác').strip() or 'Khác'
        intent_counts[intent] = intent_counts.get(intent, 0) + 1

        ts = _parse_admin_timestamp(str(log.get('timestamp', '')))
        if not ts:
            continue

        bucket_key = f"{(ts.hour // 4) * 4:02d}:00"
        if bucket_key not in buckets:
            continue

        buckets[bucket_key]['queries'] += 1
        if int(log.get('matches_count', 0) or 0) > 0:
            buckets[bucket_key]['success'] += 1

        response_time = log.get('response_time_ms')
        if isinstance(response_time, (int, float)):
            buckets[bucket_key]['response_times'].append(float(response_time))

    query_trend_data = []
    response_time_data = []
    for label in bucket_labels:
        item = buckets[label]
        query_trend_data.append({
            'time': label,
            'queries': item['queries'],
            'success': item['success'],
        })
        avg_time = (
            round(sum(item['response_times']) / len(item['response_times']), 1)
            if item['response_times']
            else 0
        )
        response_time_data.append({
            'hour': f"{label[:2]}h",
            'time': avg_time,
        })

    color_palette = ['#6366f1', '#0ea5e9', '#10b981', '#f59e0b', '#f43f5e', '#8b5cf6']
    intent_usage_data = [
        {
            'name': name,
            'value': value,
            'color': color_palette[index % len(color_palette)],
        }
        for index, (name, value) in enumerate(
            sorted(intent_counts.items(), key=lambda item: item[1], reverse=True)
        )
    ]
    if not intent_usage_data:
        intent_usage_data = [{'name': 'Chưa có dữ liệu', 'value': 1, 'color': '#64748b'}]

    extension_map = {
        '.md': 'Markdown',
        '.txt': 'Text',
        '.pdf': 'PDF',
        '.docx': 'DOCX',
    }
    category_counts = {}
    for doc in documents:
        ext = Path(doc.get('name', '')).suffix.lower()
        category = extension_map.get(ext, 'Khác')
        category_counts[category] = category_counts.get(category, 0) + 1

    document_category_data = [
        {'category': category, 'count': count}
        for category, count in sorted(category_counts.items(), key=lambda item: item[1], reverse=True)
    ]
    if not document_category_data:
        document_category_data = [{'category': 'Chưa có', 'count': 0}]

    return {
        'queryTrend': query_trend_data,
        'intentUsage': intent_usage_data,
        'responseTime': response_time_data,
        'documentCategory': document_category_data,
    }

@app.route('/api/admin/dashboard', methods=['GET'])
@token_required
def get_dashboard(current_user):
    """Get dashboard statistics"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền xem bảng điều khiển'}), 403
    try:
        stats = get_datahoc_stats()
        documents = get_datahoc_documents()
        admin_data = _load_admin_console_data()
        usage_logs = admin_data.get('usage_logs', []) if isinstance(admin_data, dict) else []

        response_time_values = [
            float(log.get('response_time_ms'))
            for log in usage_logs
            if isinstance(log.get('response_time_ms'), (int, float))
        ]
        avg_response_time = (
            round(sum(response_time_values) / len(response_time_values))
            if response_time_values
            else 0
        )

        latest_user_activity = {}
        latest_seen = None
        for log in usage_logs:
            user_email = log.get('user_email')
            ts = _parse_admin_timestamp(str(log.get('timestamp', '')))
            if not user_email or not ts:
                continue

            previous_ts = latest_user_activity.get(user_email)
            if previous_ts is None or ts > previous_ts:
                latest_user_activity[user_email] = ts

            if latest_seen is None or ts > latest_seen:
                latest_seen = ts

        if latest_seen:
            active_users = sum(
                1
                for ts in latest_user_activity.values()
                if (latest_seen - ts).total_seconds() <= 24 * 3600
            )
        else:
            with _auth_db() as conn:
                active_users = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]

        recent_activities = []
        for log in usage_logs[-6:][::-1]:
            recent_activities.append({
                'user': log.get('user_email', 'unknown'),
                'action': log.get('query', 'Không có nội dung truy vấn'),
                'time': log.get('timestamp', ''),
                'status': 'success' if int(log.get('matches_count', 0) or 0) > 0 else 'warning',
            })

        charts = _build_dashboard_chart_data(usage_logs, documents)

        dashboard = {
            'totalDocuments': stats.get('total_files', 0),
            'totalQueries': len(usage_logs),
            'activeUsers': active_users,
            'avgResponseTime': avg_response_time,
            'charts': charts,
            'recentActivities': recent_activities,
        }
        
        return jsonify(dashboard), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/admin/logs', methods=['GET'])
@token_required
def get_logs(current_user):
    """Get system logs"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền xem log'}), 403
    try:
        # TODO: Implement logging system
        logs = []
        return jsonify({'logs': logs}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _is_admin(current_user):
    user_row = _get_user_by_email(current_user)
    if not user_row:
        return False
    return dict(user_row).get('role') == 'admin'


@app.route('/api/admin/users', methods=['GET'])
@token_required
def get_users(current_user):
    """Get all users for Admin with status"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền xem danh sách người dùng'}), 403
    try:
        with _auth_db() as conn:
            rows = conn.execute(
                'SELECT id, email, full_name, role, status, created_at, last_login_at FROM users ORDER BY created_at DESC'
            ).fetchall()

        users_list = []
        for row in rows:
            r = dict(row)
            users_list.append({
                'id': r['id'],
                'email': r['email'],
                'full_name': r['full_name'],
                'role': r['role'],
                'status': r.get('status', 'active'),
                'created_at': r['created_at'],
                'last_login_at': r['last_login_at'],
            })
        return jsonify({'users': users_list}), 200
    except Exception as e:
        logger.error(f"Error fetching users: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/admin/users/<user_id>/status', methods=['POST'])
@token_required
def update_user_status(current_user, user_id):
    """Approve, reject or block user status (Admin only)"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền phê duyệt'}), 403
    
    data = request.get_json() or {}
    new_status = data.get('status')
    if new_status not in ('active', 'pending', 'blocked'):
        return jsonify({'error': 'Trạng thái không hợp lệ. Chỉ chấp nhận active, pending, blocked'}), 400

    try:
        now = _iso(_utcnow())
        with _auth_db() as conn:
            user = conn.execute('SELECT email, role FROM users WHERE id = ?', (user_id,)).fetchone()
            if not user:
                return jsonify({'error': 'Không tìm thấy người dùng'}), 404
            
            # Prevent admin from blocking themselves
            if user['email'] == current_user and new_status != 'active':
                return jsonify({'error': 'Bạn không thể tự khóa tài khoản của chính mình'}), 400
                
            conn.execute('UPDATE users SET status = ?, updated_at = ? WHERE id = ?', (new_status, now, user_id))

        status_messages = {
            'active': 'Đã phê duyệt tài khoản thành công',
            'pending': 'Đã chuyển tài khoản về trạng thái chờ duyệt',
            'blocked': 'Đã khóa tài khoản'
        }
        logger.info(f"Admin {current_user} updated user {user_id} status to {new_status}")
        return jsonify({
            'success': True, 
            'status': new_status, 
            'message': status_messages.get(new_status, 'Cập nhật thành công')
        }), 200
    except Exception as e:
        logger.error(f"Error updating user status: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/admin/users/<user_id>', methods=['DELETE'])
@token_required
def delete_user(current_user, user_id):
    """Delete a user (Admin only)"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền xóa người dùng'}), 403

    try:
        with _auth_db() as conn:
            user = conn.execute('SELECT email, role FROM users WHERE id = ?', (user_id,)).fetchone()
            if not user:
                return jsonify({'error': 'Không tìm thấy người dùng'}), 404
            if user['email'] == current_user:
                return jsonify({'error': 'Bạn không thể tự xóa tài khoản của chính mình'}), 400
            
            conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
            conn.execute('DELETE FROM refresh_sessions WHERE user_email = ?', (user['email'],))

        logger.info(f"Admin {current_user} deleted user {user['email']}")
        return jsonify({'success': True, 'message': f"Đã xóa tài khoản {user['email']} thành công"}), 200
    except Exception as e:
        logger.error(f"Error deleting user: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Model Configuration Endpoints
# ============================================================================

@app.route('/api/settings/available-models', methods=['GET'])
@token_required
def get_available_models(current_user):
    """Fetch available models from FreeLLMAPI, filtering out exhausted/rate-limited models"""
    from model_quota import is_model_exhausted
    import requests
    allowed_providers = {'google', 'gemini', 'groq', 'cloudflare', 'sambanova', 'openrouter', 'mistral', 'router'}
    try:
        headers = {}
        if config.FREELLMAPI_KEY:
            headers["Authorization"] = f"Bearer {config.FREELLMAPI_KEY}"
        
        url = f"{config.FREELLMAPI_URL}/models"
        logger.info(f"Fetching models from FreeLLMAPI: {url}")
        r = requests.get(url, headers=headers, timeout=5)
        if r.status_code == 200:
            models_data = r.json()
            models = []
            for m in models_data.get("data", []):
                mid = m.get('id')
                if not mid:
                    continue

                mid_lower = mid.lower()
                provider = m.get('owned_by') or (mid.split('/')[0] if '/' in mid else 'other')
                provider_lower = provider.lower()

                # Filter out dead NVIDIA models (NVIDIA NIM free endpoint returns 410 Gone)
                if provider_lower == 'nvidia' or mid_lower.startswith('nvidia/') or 'nv' in provider_lower:
                    continue

                # Filter out models that have reached quota limit
                if is_model_exhausted(mid):
                    logger.info(f"Hiding model '{mid}' because it has reached quota limit.")
                    continue

                # Check if provider or mid contains our allowed keywords
                is_allowed = False
                for p in allowed_providers:
                    if p in provider_lower or p in mid_lower:
                        is_allowed = True
                        break
                
                if mid == 'auto':
                    is_allowed = True
                    provider = 'router'

                if is_allowed:
                    # Filter out small-sized models (< 5B parameters) to ensure high RAG response quality
                    small_keywords = ['0.5b', '1b', '1.2b', '1.5b', '2b', '2.5b', '3b', '4b', 'lfm', 'tiny', 'micro', 'nano']
                    if any(kw in mid_lower for kw in small_keywords):
                        continue
                    elif re.search(r'[:/\-](0\.\d+|1|1\.\d+|2|2\.\d+|3|3\.\d+|4)b(\b|$)', mid_lower):
                        continue
                        
                    model_name = m.get('name') or mid
                    if mid == 'auto':
                        model_name = 'ChatGPT (Tự động - Khuyên dùng)'

                    models.append({
                        'id': mid,
                        'name': model_name,
                        'provider': provider
                    })
            
            # Sort models: 'auto' first, then 'google' (Gemini) models, then others
            def sort_key(model):
                mid = model['id']
                prov = model['provider'].lower()
                if mid == 'auto':
                    return (0, mid)
                if prov == 'google' or 'gemini' in mid.lower():
                    return (1, mid)
                return (2, mid)
                
            models.sort(key=sort_key)
            return jsonify({'models': models}), 200
        else:
            logger.warning(f"FreeLLMAPI returned status code {r.status_code}: {r.text}")
    except Exception as e:
        logger.warning(f"Could not fetch models from FreeLLMAPI: {e}")
    
    # Fallback default models if FreeLLMAPI is down or unreachable
    default_models = [
        {'id': 'auto', 'name': 'ChatGPT (Tự động - Khuyên dùng)', 'provider': 'router'},
        {'id': '@cf/moonshotai/kimi-k2.6', 'name': 'Kimi K2.6 (CF)', 'provider': 'cloudflare'},
        {'id': 'gemini-2.5-flash-lite', 'name': 'Gemini 2.5 Flash-Lite', 'provider': 'google'},
        {'id': 'Meta-Llama-3.3-70B-Instruct', 'name': 'Llama 3.3 70B', 'provider': 'sambanova'},
        {'id': 'llama-3.3-70b-versatile', 'name': 'Llama 3.3 70B (Groq)', 'provider': 'groq'},
    ]
    active_defaults = [m for m in default_models if not is_model_exhausted(m['id'])]
    if not active_defaults:
        active_defaults = [{'id': 'auto', 'name': 'ChatGPT (Tự động - Khuyên dùng)', 'provider': 'router'}]
    return jsonify({'models': active_defaults}), 200


@app.route('/api/settings/model', methods=['GET'])
@token_required
def get_model_config(current_user):
    """Get current user's model configuration from FreeLLMAPI settings"""
    from model_quota import is_model_exhausted
    try:
        current_model = config.FREELLMAPI_MODEL or 'auto'
        user_config = USER_MODEL_CONFIGS.get(current_user, {})
        model = user_config.get('model', current_model)
        
        # Auto fallback if current model is exhausted
        if is_model_exhausted(model):
            model = 'auto'
            
        safe_config = {
            'model': model,
            'provider': 'freellmapi',
            'has_api_key': bool(config.FREELLMAPI_KEY)
        }
        return jsonify(safe_config), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/settings/model', methods=['POST'])
@token_required
def save_model_config(current_user):
    """Save a per-user model preference; only admins change the global default.

    API keys are never accepted through this HTTP endpoint. Configure the
    unified FreeLLMAPI key in the server's .env file only.
    """
    data = request.get_json() or {}
    model = str(data.get('model', '')).strip()
    api_key = str(data.get('api_key', '') or '').strip()

    if not model:
        return jsonify({'error': 'Model is required'}), 400
    if not is_valid_model_id(model):
        return jsonify({'error': 'Mã model không hợp lệ.'}), 400
    if api_key:
        return jsonify({
            'error': 'API_KEY_NOT_ACCEPTED',
            'message': 'Không ghi khóa API qua HTTP. Hãy cấu hình FREELLMAPI_KEY trực tiếp trong tệp .env trên máy chủ.',
        }), 400

    try:
        is_admin = _is_admin(current_user)
        USER_MODEL_CONFIGS[current_user] = {
            'model': model,
            'provider': 'freellmapi',
        }

        if is_admin:
            # FreeLLMAPI always owns provider/model failover, including Gemini
            # models exposed through its unified API.
            llm_primary = 'freellmapi'
            config.FREELLMAPI_MODEL = model
            os.environ['FREELLMAPI_MODEL'] = model
            os.environ['LLM_PRIMARY'] = llm_primary
            _persist_env_value('FREELLMAPI_MODEL', model)
            _persist_env_value('LLM_PRIMARY', llm_primary)
            logger.info(f"Admin selected global FreeLLMAPI model: {model}")

        return jsonify({
            'message': f'Cấu hình mô hình {model} thành công!',
            'model': model,
            'provider': 'freellmapi',
            'scope': 'global' if is_admin else 'user',
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _persist_env_value(key: str, value: str):
    """Atomically update one validated, non-secret key in the project .env."""
    if not re.fullmatch(r'[A-Z][A-Z0-9_]*', key):
        raise ValueError('Invalid env key')
    if any(ch in str(value) for ch in ('\r', '\n', '\x00')):
        raise ValueError('Invalid env value')
    env_path = BASE_DIR / '.env'
    if not env_path.exists():
        return
    content = env_path.read_text(encoding='utf-8')
    lines = content.splitlines()
    replaced = False
    new_lines = []
    for line in lines:
        if line.startswith(f'{key}='):
            new_lines.append(f'{key}={value}')
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f'{key}={value}')
    tmp_path = env_path.with_name('.env.tmp')
    tmp_path.write_text('\n'.join(new_lines) + '\n', encoding='utf-8')
    try:
        tmp_path.chmod(0o600)
    except OSError:
        pass
    os.replace(tmp_path, env_path)


# ============================================================================
# RAG Mode settings endpoints
# ============================================================================

def _save_rag_mode_to_env(rag_mode: bool):
    env_path = Path(os.path.dirname(os.path.abspath(__file__))) / '.env'
    val = 'true' if rag_mode else 'false'
    if env_path.exists():
        content = env_path.read_text(encoding='utf-8')
        new_lines = []
        replaced = False
        for line in content.splitlines():
            if line.startswith('RAG_MODE='):
                new_lines.append(f'RAG_MODE={val}')
                replaced = True
            else:
                new_lines.append(line)
        if not replaced:
            new_lines.append(f'RAG_MODE={val}')
        env_path.write_text('\n'.join(new_lines) + '\n', encoding='utf-8')
    os.environ['RAG_MODE'] = val

def _parse_bool(value, default: bool = True) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {'1', 'true', 'yes', 'on'}
    if value is None:
        return default
    return bool(value)


def _load_voice_server_config():
    if not VOICE_SERVER_CONFIG_PATH.exists():
        return {}
    try:
        return yaml.safe_load(VOICE_SERVER_CONFIG_PATH.read_text(encoding='utf-8')) or {}
    except Exception as e:
        logger.error(f"Failed to read voice server config: {e}")
        return {}


def _save_voice_server_config(config_data):
    VOICE_SERVER_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    VOICE_SERVER_CONFIG_PATH.write_text(
        yaml.safe_dump(config_data, allow_unicode=True, sort_keys=False),
        encoding='utf-8',
    )


def _get_current_tts_voice(config_data):
    selected_provider = (
        config_data.get('selected_module', {}).get('TTS')
        or 'viettel_tts_provider'
    )
    provider_config = config_data.get('TTS', {}).get(selected_provider, {})

    default_voice = 'banmai' if selected_provider == 'fpt_tts_provider' else 'hcm-diemmy'
    return provider_config.get('voice', default_voice), selected_provider

@app.route('/api/settings/rag-mode', methods=['GET'])
@token_required
def get_rag_mode(current_user):
    """Get current RAG mode"""
    from dotenv import load_dotenv
    load_dotenv(override=True)
    rag_mode = os.getenv("RAG_MODE", "true").lower() == "true"
    return jsonify({'rag_mode': rag_mode}), 200

@app.route('/api/settings/rag-mode', methods=['POST'])
@token_required
def save_rag_mode(current_user):
    """Save RAG mode"""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền đổi chế độ RAG toàn hệ thống.'}), 403
    data = request.get_json() or {}
    rag_mode = _parse_bool(data.get('rag_mode'), default=True)
    try:
        _save_rag_mode_to_env(rag_mode)
        return jsonify({'message': 'Cấu hình chế độ hỏi đáp thành công', 'rag_mode': rag_mode}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/settings/tts-voice', methods=['GET'])
@token_required
def get_tts_voice(current_user):
    """Get current TTS voice config for the ESP voice server."""
    try:
        config_data = _load_voice_server_config()
        current_voice, selected_provider = _get_current_tts_voice(config_data)

        return jsonify({
            'provider': selected_provider,
            'voice': current_voice,
            'voices': TTS_VOICES,
            'requires_restart': False,
            'message': 'Đổi giọng TTS sẽ áp dụng từ câu trả lời tiếp theo.',
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/settings/tts-voice', methods=['POST'])
@token_required
def save_tts_voice(current_user):
    """Save selected TTS voice to the ESP voice server custom config."""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền đổi giọng TTS toàn hệ thống.'}), 403
    data = request.get_json() or {}
    voice = (data.get('voice') or '').strip()
    provider = (data.get('provider') or '').strip()
    voice_map = {item['id']: item for item in TTS_VOICES}

    if voice not in voice_map:
        return jsonify({'error': 'Giọng TTS không hợp lệ'}), 400

    inferred_provider = voice_map[voice]['provider']
    if provider and provider != inferred_provider:
        return jsonify({'error': 'Provider TTS không khớp với giọng đã chọn'}), 400
    provider = inferred_provider

    try:
        config_data = _load_voice_server_config()
        config_data.setdefault('selected_module', {})
        config_data.setdefault('TTS', {})
        config_data['selected_module']['TTS'] = provider
        config_data['TTS'].setdefault('viettel_tts_provider', {
            'type': 'viettel_tts_provider',
            'endpoint': 'https://viettelai.vn/tts/speech_synthesis',
            'speed': 1,
            'tts_return_option': 3,
            'without_filter': False,
            'timeout': 20,
            'max_retries': 1,
            'max_segment_chars': 180,
            'cache_dir': 'tmp/viettel_tts_cache',
            'output_dir': 'tmp/',
        })
        config_data['TTS'].setdefault('fpt_tts_provider', {
            'type': 'fpt_tts_provider',
            'endpoint': 'https://api.fpt.ai/hmi/tts/v5',
            'speed': 0,
            'timeout': 20,
            'download_retries': 8,
            'download_delay': 0.35,
            'max_retries': 1,
            'max_segment_chars': 180,
            'cache_dir': 'tmp/fpt_tts_cache',
            'output_dir': 'tmp/',
        })
        config_data['TTS'][provider]['voice'] = voice
        _save_voice_server_config(config_data)

        return jsonify({
            'message': 'Đã lưu giọng TTS. Giọng mới sẽ áp dụng từ câu trả lời tiếp theo.',
            'provider': provider,
            'voice': voice,
            'requires_restart': False,
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================================
# ESP32 Device Registration & Hardware Discovery Endpoints
# ============================================================================

import time
import socket

ESP32_DEVICES = {}
DEVICES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'registered_devices.json')
SERVER_START_TIME = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def _load_registered_devices():
    global ESP32_DEVICES
    try:
        if os.path.exists(DEVICES_FILE):
            with open(DEVICES_FILE, 'r', encoding='utf-8') as f:
                ESP32_DEVICES = json.load(f)
        else:
            ESP32_DEVICES = {}
    except Exception as e:
        logger.error(f"Failed to load devices file: {e}")
        ESP32_DEVICES = {}

def _save_registered_devices():
    try:
        with open(DEVICES_FILE, 'w', encoding='utf-8') as f:
            json.dump(ESP32_DEVICES, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save devices file: {e}")

# Load devices on module import
_load_registered_devices()


def _attach_device_configs(devices):
    configs = list_device_configs()
    enriched = []
    for device in devices:
        item = dict(device)
        device_id = item.get('device_id') or 'default'
        item['config'] = get_device_config(device_id)
        item['has_custom_config'] = device_id in configs
        enriched.append(item)
    return enriched


@app.route('/api/devices/config/<path:device_id>', methods=['GET'])
@token_required
def get_device_config_endpoint(current_user, device_id):
    if not is_valid_device_id(device_id):
        return jsonify({'error': 'device_id không hợp lệ'}), 400
    return jsonify({
        'device_id': device_id,
        'config': get_device_config(device_id),
        'voices': TTS_VOICES,
    }), 200


@app.route('/api/devices/config/<path:device_id>', methods=['POST'])
@token_required
def save_device_config_endpoint(current_user, device_id):
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền sửa cấu hình thiết bị.'}), 403
    if not is_valid_device_id(device_id):
        return jsonify({'error': 'device_id không hợp lệ'}), 400
    data = request.get_json() or {}
    config_data = data.get('config') if isinstance(data.get('config'), dict) else data
    tts_voice = (config_data.get('tts_voice') or '').strip()
    tts_provider = (config_data.get('tts_provider') or '').strip()

    if tts_voice:
        voice_info = TTS_VOICE_MAP.get(tts_voice)
        if not voice_info:
            return jsonify({'error': 'Giọng TTS không hợp lệ'}), 400
        expected_provider = voice_info['provider']
        if tts_provider and tts_provider != expected_provider:
            return jsonify({'error': 'Provider TTS không khớp với giọng đã chọn'}), 400
        config_data['tts_provider'] = expected_provider

    try:
        saved = save_device_config(device_id, config_data)
        return jsonify({
            'message': 'Đã lưu cấu hình thiết bị. Cấu hình mới áp dụng từ câu trả lời tiếp theo.',
            'device_id': device_id,
            'config': saved,
            'requires_restart': False,
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def get_server_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

@app.route('/api/devices/register', methods=['POST'])
@token_required
def register_device(current_user):
    """Admin-only device provisioning endpoint (never expose device inventory publicly)."""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền đăng ký thiết bị.'}), 403
    try:
        import ipaddress
        data = request.get_json() or {}
        device_id = str(data.get('device_id', '')).strip()
        ip_address = str(data.get('ip_address', '')).strip()
        device_type = str(data.get('device_type', 'ESP32 Speaker')).strip()[:64]
        firmware_version = str(data.get('firmware_version', '1.0.0')).strip()[:32]

        if not device_id or not ip_address:
            return jsonify({'error': 'device_id and ip_address are required'}), 400
        if not is_valid_device_id(device_id):
            return jsonify({'error': 'device_id không hợp lệ'}), 400
        try:
            ipaddress.ip_address(ip_address)
        except ValueError:
            return jsonify({'error': 'ip_address không hợp lệ'}), 400

        # Update or add device status
        ESP32_DEVICES[device_id] = {
            'device_id': device_id,
            'ip_address': ip_address,
            'device_type': device_type,
            'firmware_version': firmware_version,
            'last_seen': time.time()
        }
        _save_registered_devices()
        
        logger.info(f"Registered ESP32 device: {device_id} at {ip_address}")
        return jsonify({'message': 'Device registered successfully', 'status': 'online'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/hardware/status', methods=['GET'])
@token_required
def get_hardware_status(current_user):
    """Admin-only endpoint to fetch discovered device status."""
    if not _is_admin(current_user):
        return jsonify({'error': 'Chỉ Quản trị viên mới có quyền xem trạng thái thiết bị.'}), 403
    try:
        import requests
        
        # Thử lấy dữ liệu từ máy chủ WebSocket chạy trên cổng 8003
        try:
            res = requests.get('http://localhost:8003/xiaozhi/status', timeout=2)
            if res.status_code == 200:
                # Proxy thành công dữ liệu từ WebSocket Server
                payload = res.json()
                payload['devices'] = _attach_device_configs(payload.get('devices', []))
                return jsonify(payload), 200
        except Exception as e:
            logger.warning(f"Could not fetch hardware status from WebSocket server (port 8003): {e}")

        # Fallback trả về cấu hình mặc định (khi máy chủ WebSocket đang tắt/khởi động)
        server_ip = get_server_local_ip()
        return jsonify({
            'server': {
                'status': 'offline',
                'ip': server_ip,
                'ws_port': 8001,
                'http_port': 8003,
                'ws_url': f"ws://{server_ip}:8001",
                'uptime_since': SERVER_START_TIME
            },
            'devices': [],
            'summary': {
                'total': 0,
                'online': 0,
                'offline': 0
            }
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Health Check
# ============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'Xiaozhi API Server',
        'version': '1.0.0'
    }), 200


# ============================================================================
# Error Handlers
# ============================================================================

# ============================================================================
# Security Middleware: Bot Probe Blocking & HTTP Security Headers
# ============================================================================

_BOT_PROBE_PATTERNS = (
    '/.env', '/.git', '/.secrets', '/wp-login.php', '/wp-admin',
    '/xmlrpc.php', '/phpmyadmin', '/pma', '/.htaccess', '/.htpasswd',
    '/actuator', '/solr/', '/cgi-bin/', '/.well-known/security.txt',
)
_IP_BAN_WINDOW_SECONDS = 900
_IP_PROBE_STRIKES = {}
_BANNED_IPS = {}


def _get_client_ip():
    # Only a loopback/configured proxy may supply client IP headers. Cloudflare
    # overwrites CF-Connecting-IP at its edge; cloudflared connects from localhost.
    return resolve_client_ip(
        request.remote_addr,
        request.headers.get('X-Forwarded-For'),
        direct_client_ip=request.headers.get('CF-Connecting-IP'),
    )


@app.before_request
def security_guard():
    ip = _get_client_ip()
    now = time.time()
    _prune_rate_limits(now)

    # Check if IP is temporarily banned for repeated exploit probes
    ban_until = _BANNED_IPS.get(ip)
    if ban_until:
        if now < ban_until:
            return jsonify({'error': 'Access temporarily blocked'}), 403
        _BANNED_IPS.pop(ip, None)

    path_lower = (request.path or '').lower()
    raw_query = (request.query_string or b'').decode('utf-8', errors='ignore').lower()
    ua_lower = (request.headers.get('User-Agent') or '').lower()

    is_probe = (
        any(pat in path_lower for pat in _BOT_PROBE_PATTERNS)
        or '${jndi:' in path_lower
        or '${jndi:' in raw_query
        or '${jndi:' in ua_lower
        or '../' in path_lower
        or '..\\' in path_lower
    )
    if is_probe:
        strikes = [ts for ts in _IP_PROBE_STRIKES.get(ip, []) if now - ts < _IP_BAN_WINDOW_SECONDS]
        strikes.append(now)
        _IP_PROBE_STRIKES[ip] = strikes
        logger.warning(f"🛡️ Blocked suspicious probe from {ip}: {request.method} {request.path}")
        if len(strikes) >= 5:
            _BANNED_IPS[ip] = now + _IP_BAN_WINDOW_SECONDS
            logger.warning(f"🚫 Temporarily banned IP {ip} for 15 minutes after {len(strikes)} probe attempts")
        return jsonify({'error': 'Not found'}), 404


@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy'] = 'geolocation=(), camera=(), microphone=(self)'
    response.headers.setdefault('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
    if (request.path or '').startswith('/api/'):
        response.headers.setdefault('Cache-Control', 'no-store')
    return response


@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(413)
def request_too_large(error):
    return jsonify({'error': 'PAYLOAD_TOO_LARGE', 'message': 'Tệp tải lên vượt quá giới hạn cho phép.'}), 413


@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500


# ============================================================================
# Main
# ============================================================================

if __name__ == '__main__':
    host = os.getenv('API_HOST', '127.0.0.1').strip() or '127.0.0.1'
    port = int(os.getenv('API_PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', '').strip().lower() in {'1', 'true', 'yes', 'on'}
    
    print(f"🚀 Xiaozhi API Server starting on {host}:{port}")
    print(f"📡 CORS configured (set CORS_ALLOWED_ORIGINS in .env for production)")
    print(f"🔐 Authentication provider: local JWT + SQLite sessions")
    
    app.run(
        host=host,
        port=port,
        debug=debug,
        use_reloader=False
    )
