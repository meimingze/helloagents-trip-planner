"""在行程数据进入第三方服务、响应或存储前过滤常见个人信息。"""

import re
from typing import Any

from ..models.schemas import TripPlan, TripRequest

REDACTED = "[隐私已隐藏]"
_DIGIT = r"[0-9０-９]"
_SEPARATOR = r"[ \t\u00a0-]*"
_PERSONAL_DATA = re.compile(
    rf"(?<![0-9０-９]){_DIGIT}{{6}}(?:19|20|１９|２０){_DIGIT}{{9}}[0-9０-９XxＸｘ](?![0-9０-９])"
    rf"|(?<![0-9０-９])(?:[+＋]?(?:86|８６){_SEPARATOR})?[1１]{_SEPARATOR}[3-9３-９]"
    rf"(?:{_SEPARATOR}{_DIGIT}){{9}}(?![0-9０-９])"
    r"|[a-z0-9.!#$%&'*+/=?^_`{|}~-]+[@＠][a-z0-9-]+(?:[.．][a-z0-9-]+)+",
    re.IGNORECASE,
)
_LABELED_DATA = re.compile(
    r"(?P<label>(?:姓名|联系人|家庭住址|住址|身份证号(?:码)?)\s*[:：][ \t]*)"
    r"[^\s，。；、,;!?！？][^，。；、,;!?！？\n]*"
    r"|(?P<phone>(?:电话|手机号(?:码)?|联系方式)\s*[:：]?[ \t]*)"
    r"[+＋(（0-9０-９][0-9０-９()（）+＋ .\t-]{5,}[0-9０-９]"
)


def redact_personal_data(text: str) -> str:
    text = _LABELED_DATA.sub(lambda match: (match['label'] or match['phone']) + REDACTED, text)
    return _PERSONAL_DATA.sub(REDACTED, text)


def redact_text_values(value: Any) -> Any:
    """保留结构化数据的字段、类型和数值，过滤其中的文本。"""
    if isinstance(value, str):
        return redact_personal_data(value)
    if isinstance(value, list):
        return [redact_text_values(item) for item in value]
    if isinstance(value, dict):
        return {key: redact_text_values(item) for key, item in value.items()}
    return value


def sanitize_trip_request(request: TripRequest) -> TripRequest:
    return request.model_copy(update=redact_text_values(request.model_dump()))


def sanitize_trip_plan(plan: TripPlan) -> TripPlan:
    values = plan.model_dump()
    if values["planning_request"] is not None:
        values["planning_request"]["free_text_input"] = ""
    return TripPlan.model_validate(redact_text_values(values))
