import csv
import hmac
import io
import os
import zipfile
from typing import Iterable, List, Tuple

MAX_EXCEL_UPLOAD_BYTES = 20 * 1024 * 1024       # 20 MB upload cap
MAX_EXCEL_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB ZIP-bomb cap
MAX_CSV_UPLOAD_BYTES = 10 * 1024 * 1024         # 10 MB CSV upload cap
ZIP_MAGIC_BYTES = b"PK\x03\x04"
DISGUISED_BINARY_PREFIXES = (b"PK\x03\x04", b"MZ", b"\x7fELF", b"%PDF-", b"\x89PNG\r\n\x1a\n")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_spreadsheet_cell(value):
    """Defend Excel/CSV exports against formula injection (CSV Injection)."""
    if value is None or isinstance(value, (int, float, bool)):
        return value
    s = str(value)
    if s and s[0] in FORMULA_PREFIXES:
        return "'" + s
    return s


def sanitize_spreadsheet_row(row: Iterable) -> List:
    return [sanitize_spreadsheet_cell(v) for v in row]


def export_safe_csv_bytes(headers: List[str], rows: List[List]) -> bytes:
    """Export UTF-8 BOM CSV with formula-injection escaping on every cell."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(sanitize_spreadsheet_row(headers))
    for r in rows:
        writer.writerow(sanitize_spreadsheet_row(r))
    return buf.getvalue().encode("utf-8-sig")


def validate_excel_upload(filename: str, raw_bytes: bytes) -> Tuple[bool, str]:
    """
    Validate uploaded Excel (.xlsx) bytes before openpyxl touches them:
      1) .xlsx extension check
      2) Max compressed upload size <= 20 MB
      3) ZIP magic bytes (PK\x03\x04) check
      4) ZIP Bomb defense: total uncompressed size <= 100 MB & no path traversal
    """
    fname = os.path.basename(filename or "")
    if not fname.lower().endswith(".xlsx"):
        return False, "보안상 .xlsx 형식의 네이버 통계 엑셀 파일만 업로드할 수 있습니다."
    if not raw_bytes:
        return False, "빈 파일은 업로드할 수 없습니다."
    if len(raw_bytes) > MAX_EXCEL_UPLOAD_BYTES:
        return False, f"파일 크기가 20MB 제한을 초과했습니다 ({len(raw_bytes) / (1024*1024):.1f}MB)."
    if not raw_bytes.startswith(ZIP_MAGIC_BYTES):
        return False, "유효한 XLSX(ZIP 매직바이트 PK\\x03\\x04) 파일이 아닙니다."

    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            total_uncompressed = 0
            for info in zf.infolist():
                if info.filename.startswith("/") or ".." in info.filename.replace("\\", "/").split("/"):
                    return False, "압축 내부에 허용되지 않는 경로가 포함되어 차단되었습니다."
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_EXCEL_UNCOMPRESSED_BYTES:
                    return (
                        False,
                        f"ZIP Bomb 의심 파일 차단: 압축 해제 총량이 100MB를 초과합니다 ({total_uncompressed / (1024*1024):.1f}MB).",
                    )
    except zipfile.BadZipFile:
        return False, "손상된 XLSX 압축 파일입니다."
    except Exception as e:
        return False, f"엑셀 파일 사전 검증 실패: {e}"

    return True, "OK"


def validate_csv_upload(filename: str, raw_bytes: bytes, max_bytes: int = MAX_CSV_UPLOAD_BYTES) -> Tuple[bool, str]:
    """
    Validate uploaded CSV bytes before parsing:
      1) .csv extension check
      2) Non-empty and <= 10 MB size cap
      3) Reject null bytes or disguised binary/executable magic headers
    """
    fname = os.path.basename(filename or "")
    if not fname.lower().endswith(".csv"):
        return False, "보안상 .csv 형식의 파일만 업로드할 수 있습니다."
    if not raw_bytes:
        return False, "빈 CSV 파일은 업로드할 수 없습니다."
    if len(raw_bytes) > max_bytes:
        return False, f"CSV 파일 크기가 {max_bytes // (1024 * 1024)}MB 제한을 초과했습니다."
    for prefix in DISGUISED_BINARY_PREFIXES:
        if raw_bytes.startswith(prefix):
            return False, "CSV 형식이 아닌 바이너리/실행 파일이 감지되어 차단되었습니다."
    if b"\x00" in raw_bytes[:8192]:
        return False, "허용되지 않는 바이너리(NULL 바이트)가 포함된 파일입니다."
    return True, "OK"


def build_allowed_hosts(lan_ip: str = "", tailscale_ip: str = "") -> List[str]:
    """
    Build strict TrustedHostMiddleware host whitelist (never '*').
    Starlette only permits exact hosts or leading-wildcard domains like '*.ts.net'.
    Reads comma-separated STUDIO_ALLOWED_HOSTS from .env and merges safe local/LAN/Tailscale defaults.
    """
    raw = (os.getenv("STUDIO_ALLOWED_HOSTS") or "").strip()
    hosts = []
    if raw:
        for h in raw.split(","):
            h = h.strip()
            if h and h != "*" and "*" not in h[1:]:
                hosts.append(h)

    defaults = [
        "localhost",
        "127.0.0.1",
        "testserver",  # FastAPI TestClient
        "*.ts.net",    # Tailscale MagicDNS private domain
    ]
    if lan_ip and lan_ip not in defaults:
        defaults.append(lan_ip)
    if tailscale_ip and tailscale_ip not in defaults:
        defaults.append(tailscale_ip)

    for d in defaults:
        if d not in hosts:
            hosts.append(d)
    return hosts


def build_allowed_origins(lan_ip: str = "", tailscale_ip: str = "", port: int = 8765) -> Tuple[List[str], str]:
    """
    Build strict CORSMiddleware origin whitelist (never '*').
    Returns (allow_origins, allow_origin_regex) for localhost + LAN/Tailscale private subnets.
    """
    raw = (os.getenv("STUDIO_ALLOWED_ORIGINS") or "").strip()
    origins = []
    if raw:
        for o in raw.split(","):
            o = o.strip().rstrip("/")
            if o and o != "*":
                origins.append(o)

    for p in {port, 8765, 8766}:
        for base in ("http://localhost", "http://127.0.0.1"):
            o = f"{base}:{p}"
            if o not in origins:
                origins.append(o)
        if lan_ip:
            o = f"http://{lan_ip}:{p}"
            if o not in origins:
                origins.append(o)
        if tailscale_ip:
            o = f"http://{tailscale_ip}:{p}"
            if o not in origins:
                origins.append(o)

    # Strict private-network + local Chrome MV3 extension regex (localhost, 127.0.0.1, LAN, Tailscale, exact 32-char chrome-extension ID)
    origin_regex = r"^(https?://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}|100\.(6[4-9]|[7-9]\d|1[0-1]\d|12[0-7])\.\d{1,3}\.\d{1,3})(:\d+)?|chrome-extension://[a-z]{32})$"
    return origins, origin_regex


def get_configured_access_token() -> str:
    return (os.getenv("STUDIO_ACCESS_TOKEN") or "").strip()


def verify_studio_access_token(header_token: str = "", cookie_token: str = "") -> Tuple[bool, str]:
    """
    Verify X-Studio-Token header or studio_token cookie when STUDIO_ACCESS_TOKEN is set.
    If STUDIO_ACCESS_TOKEN is unset, permits local dev usage.
    """
    expected = get_configured_access_token()
    if not expected:
        return True, "unconfigured_dev_pass"
    candidate = (header_token or "").strip() or (cookie_token or "").strip()
    if candidate and hmac.compare_digest(candidate, expected):
        return True, "authenticated"
    return False, "인증 토큰(X-Studio-Token)이 누락되었거나 일치하지 않습니다."
