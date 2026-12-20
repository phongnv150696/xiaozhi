import json
import os
from pathlib import Path
from typing import Dict, Optional


ROOT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = ROOT_DIR / "data" / "tmp" / "device_configs.json"


DEFAULT_DEVICE_CONFIG = {
    "assistant_name": "Xiaozhi",
    "assistant_role": "trợ lý AI thân thiện, nói tiếng Việt tự nhiên",
    "user_role": "người dùng phổ thông",
    "relationship": "xưng hô lịch sự, gần gũi; gọi người dùng là bạn nếu chưa có tên riêng",
    "communication_style": "ngắn gọn, tự nhiên, rõ ý; hỏi lại khi thiếu ngữ cảnh",
    "tts_provider": "viettel_tts_provider",
    "tts_voice": "hcm-diemmy",
    "notes": "",
}


def _load_all() -> Dict[str, Dict]:
    try:
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _save_all(data: Dict[str, Dict]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = CONFIG_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, CONFIG_PATH)


def normalize_device_config(config: Optional[Dict] = None) -> Dict:
    merged = dict(DEFAULT_DEVICE_CONFIG)
    if isinstance(config, dict):
        for key in merged:
            value = config.get(key)
            if isinstance(value, str):
                merged[key] = value.strip() or merged[key]
    return merged


def get_device_config(device_id: Optional[str]) -> Dict:
    device_id = (device_id or "default").strip() or "default"
    all_configs = _load_all()
    return normalize_device_config(all_configs.get(device_id) or all_configs.get("default"))


def save_device_config(device_id: str, config: Dict) -> Dict:
    device_id = (device_id or "").strip()
    if not device_id:
        raise ValueError("device_id is required")
    all_configs = _load_all()
    normalized = normalize_device_config(config)
    all_configs[device_id] = normalized
    _save_all(all_configs)
    return normalized


def list_device_configs() -> Dict[str, Dict]:
    return {device_id: normalize_device_config(config) for device_id, config in _load_all().items()}


def build_device_system_context(device_id: Optional[str]) -> str:
    config = get_device_config(device_id)
    return (
        f"Tên AI/nhân vật: {config['assistant_name']}.\n"
        f"Vai trò của AI: {config['assistant_role']}.\n"
        f"Đối tượng đang tương tác: {config['user_role']}.\n"
        f"Ngữ cảnh xưng hô: {config['relationship']}.\n"
        f"Phong cách giao tiếp: {config['communication_style']}.\n"
        f"Ghi chú riêng: {config['notes'] or 'Không có'}."
    )
