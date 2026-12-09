"""Production-ready Threaded Python HTTP REST API & Web War-Room Server.

Zero external dependencies — powered by Python standard library ThreadingHTTPServer.
Exposes:
  - GET  /                        Live Interactive Executive War-Room Dashboard
  - GET  /api/health              Service liveness & capability check
  - GET  /api/dashboard-summary   Real-time MENA executive telemetry (?country=EG|SA|AE)
  - POST /api/score-cod           Cash-on-Delivery Return & Fake-Order Risk Engine
  - POST /api/unit-economics      Multi-Currency EGP/SAR/AED VAT, ROAS & Pricing Engine
  - POST /api/cart-recovery       Margin-Safe Bilingual WhatsApp Recovery Generator
  - POST /api/catalog-seo         Arabic/English SEO, GEO/AEO & Schema.org JSON-LD
"""

from __future__ import annotations

import hmac
import json
import mimetypes
import os
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from . import __version__
from .analytics import WarRoomAnalytics
from .cart_recovery_agent import CartRecoveryAgent
from .catalog_seo_optimizer import CatalogSEOOptimizer
from .cod_fraud_scorer import CODFraudScorer
from .margin_pricing_engine import MarginPricingEngine
from .models import COUNTRY_PROFILES

MAX_BODY_BYTES = 1_048_576  # 1 MiB request body safety limit


def _resolve_web_dir() -> Path:
    env_dir = os.environ.get("WARROOM_WEB_DIR")
    if env_dir:
        return Path(env_dir).resolve()
    # Default: <repo_root>/web relative to src/commerce_warroom/server.py
    candidate = Path(__file__).resolve().parents[2] / "web"
    if candidate.is_dir():
        return candidate
    return Path.cwd() / "web"


class WarRoomContext:
    """Shared thread-safe engine instances attached to the HTTP server."""

    def __init__(self, api_key: Optional[str] = None, web_dir: Optional[Path] = None) -> None:
        self.started_at = time.time()
        self.api_key = api_key if api_key is not None else os.environ.get("WARROOM_API_KEY", "").strip()
        self.web_dir = (web_dir or _resolve_web_dir()).resolve()
        self.cod_scorer = CODFraudScorer()
        self.pricing_engine = MarginPricingEngine()
        self.cart_agent = CartRecoveryAgent(pricing_engine=self.pricing_engine)
        self.seo_optimizer = CatalogSEOOptimizer()
        self.analytics = WarRoomAnalytics(
            scorer=self.cod_scorer, pricing_engine=self.pricing_engine
        )


class WarRoomHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer carrying a typed WarRoomContext."""

    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        context: WarRoomContext,
    ) -> None:
        self.context = context
        super().__init__(server_address, WarRoomRequestHandler)


class WarRoomRequestHandler(BaseHTTPRequestHandler):
    """HTTP request router for MENA E-Commerce AI War-Room API & Web UI."""

    server: WarRoomHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if os.environ.get("WARROOM_QUIET_LOGS", "").lower() in ("1", "true", "yes"):
            return
        super().log_message(format, *args)

    def _send_cors_headers(self) -> None:
        allowed_origin = os.environ.get("WARROOM_CORS_ORIGIN", "*")
        self.send_header("Access-Control-Allow-Origin", allowed_origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key, Authorization")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status: int, error_code: str, message: str, details: Any = None) -> None:
        payload: Dict[str, Any] = {"error": error_code, "message": message}
        if details is not None:
            payload["details"] = details
        self._send_json(status, payload)

    def _check_api_auth(self) -> bool:
        expected = self.server.context.api_key
        if not expected:
            return True
        provided = self.headers.get("X-API-Key", "").strip()
        if not provided:
            auth_header = self.headers.get("Authorization", "").strip()
            if auth_header.lower().startswith("bearer "):
                provided = auth_header[7:].strip()
        if provided and hmac.compare_digest(provided, expected):
            return True
        self._send_error_json(
            HTTPStatus.UNAUTHORIZED,
            "unauthorized",
            "Missing or invalid API key. Provide X-API-Key header.",
        )
        return False

    def _read_json_body(self) -> Optional[Dict[str, Any]]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "invalid_content_length", "Invalid Content-Length header.")
            return None

        if length <= 0:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "empty_body", "JSON request body is required.")
            return None
        if length > MAX_BODY_BYTES:
            self._send_error_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                "payload_too_large",
                f"Request body exceeds {MAX_BODY_BYTES} byte limit.",
            )
            return None

        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "invalid_json",
                f"Malformed JSON payload: {exc}",
            )
            return None

        if not isinstance(data, dict):
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "validation_error",
                "JSON payload must be an object.",
            )
            return None
        return data

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        ctx = self.server.context

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "healthy",
                    "service": "mena-ecommerce-ai-warroom",
                    "version": __version__,
                    "uptime_seconds": round(time.time() - ctx.started_at, 2),
                    "supported_countries": list(COUNTRY_PROFILES.keys()),
                    "supported_currencies": [p.currency for p in COUNTRY_PROFILES.values()],
                    "auth_enabled": bool(ctx.api_key),
                    "author": "Eng. Ibrahim Elghazaly | Learn AI Academy (https://tantajobs.com)",
                },
            )
            return

        if path == "/api/dashboard-summary":
            if not self._check_api_auth():
                return
            qs = parse_qs(parsed.query)
            country = qs.get("country", ["EG"])[0]
            try:
                summary = ctx.analytics.build_dashboard_summary(country=country)
                self._send_json(HTTPStatus.OK, summary)
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "validation_error", str(exc))
            return

        if path.startswith("/api/"):
            self._send_error_json(
                HTTPStatus.NOT_FOUND,
                "not_found",
                f"API endpoint '{path}' does not exist.",
            )
            return

        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        ctx = self.server.context

        if not path.startswith("/api/"):
            self._send_error_json(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "POST supported only on /api/*.")
            return

        if not self._check_api_auth():
            return

        data = self._read_json_body()
        if data is None:
            return

        try:
            if path == "/api/score-cod":
                result = ctx.cod_scorer.score_order(data)
                ctx.analytics.record_scored_order(data, result)

                # Attach an immediately actionable WhatsApp confirmation/prepaid script preview
                scenario = (
                    "PREPAID_CONVERSION"
                    if result["recommended_action"] in ("PREPAID_REQUIRED", "MANUAL_REVIEW")
                    else "COD_CONFIRMATION"
                )
                wa_preview = ctx.cart_agent.generate_sequence(
                    {
                        "country": result["country"],
                        "scenario": scenario,
                        "customer_name": data.get("customer_name") or "",
                        "product_name": data.get("product_summary") or "طلبك من المتجر",
                        "city": data.get("city_or_governorate") or data.get("city") or "",
                        "order_id": result["order_id"],
                        "verification_otp": result["verification_otp"],
                        "cart_value": float(data.get("order_total", 0.0) or 0.0) or None,
                        "phone": result["normalized_phone"] or data.get("phone"),
                        "requested_discount_pct": 5.0,
                    }
                )
                result["recommended_whatsapp_script"] = wa_preview["steps"][0]["message_primary"]
                result["whatsapp_sequence_preview"] = wa_preview["steps"]
                self._send_json(HTTPStatus.OK, result)
                return

            if path == "/api/unit-economics":
                result = ctx.pricing_engine.analyze(data)
                self._send_json(HTTPStatus.OK, result)
                return

            if path == "/api/cart-recovery":
                result = ctx.cart_agent.generate_sequence(data)
                self._send_json(HTTPStatus.OK, result)
                return

            if path == "/api/catalog-seo":
                result = ctx.seo_optimizer.optimize(data)
                self._send_json(HTTPStatus.OK, result)
                return

            self._send_error_json(
                HTTPStatus.NOT_FOUND,
                "not_found",
                f"API endpoint '{path}' does not exist.",
            )
        except (ValueError, TypeError, KeyError) as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "validation_error", str(exc))
        except Exception as exc:  # pragma: no cover - defensive 500 handler
            self._send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "internal_error",
                f"Unexpected server error: {exc}",
            )

    def _serve_static(self, request_path: str) -> None:
        web_dir = self.server.context.web_dir
        rel = "index.html" if request_path in ("/", "") else request_path.lstrip("/")
        target = (web_dir / rel).resolve()

        # Prevent directory traversal outside web_dir
        if not str(target).startswith(str(web_dir)) or not target.is_file():
            self._send_error_json(HTTPStatus.NOT_FOUND, "not_found", f"Static asset '{request_path}' not found.")
            return

        content_type, _ = mimetypes.guess_type(str(target))
        if not content_type:
            content_type = "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type = f"{content_type}; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(data)


def create_server(
    host: str = "0.0.0.0",
    port: int = 8080,
    api_key: Optional[str] = None,
    web_dir: Optional[Path] = None,
) -> WarRoomHTTPServer:
    """Instantiate a configured WarRoomHTTPServer ready to serve requests."""
    ctx = WarRoomContext(api_key=api_key, web_dir=web_dir)
    return WarRoomHTTPServer((host, port), ctx)


def main() -> None:
    """CLI entrypoint for launching the MENA E-Commerce AI War-Room server."""
    host = os.environ.get("WARROOM_HOST", "0.0.0.0")
    port = int(os.environ.get("WARROOM_PORT", "8080"))
    server = create_server(host=host, port=port)
    print(f"🚀 MENA E-Commerce AI War-Room v{__version__} listening on http://{host}:{port}")
    print(f"📊 Live Dashboard: http://localhost:{port}/")
    print(f"💚 Health Check:   http://localhost:{port}/api/health")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down MENA E-Commerce AI War-Room server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
