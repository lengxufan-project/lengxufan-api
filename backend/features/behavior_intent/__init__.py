"""behavior_intent feature。"""
from features.behavior_intent.config_loader import load_behavior_config, reset_cache  # noqa: F401
from features.behavior_intent.extractor import extract_intents  # noqa: F401
from features.behavior_intent.service import process_user_message  # noqa: F401
