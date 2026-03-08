"""Coinbase CDP (Advanced Trade) wallet/account balance client.

This is used to discover which currencies you currently hold, so the bot can
prioritize analyzing assets already in your wallet.

It uses CDP API keys (organizations/{org_id}/apiKeys/{key_id}) and an EC private
key, authenticated via short-lived ES256 JWTs.
"""

from __future__ import annotations

from dataclasses import dataclass
import secrets
import time
from typing import Dict, Iterable, List, Optional

import requests
from loguru import logger


CDP_API_HOST = "api.coinbase.com"
CDP_API_BASE = f"https://{CDP_API_HOST}"


def _normalize_pem_private_key(pem: str) -> str:
    # Secrets are often stored in .env with literal "\\n" sequences.
    return (pem or "").replace("\\n", "\n")


def format_jwt_uri(method: str, path: str) -> str:
    """Format the request identifier expected by Coinbase CDP JWT auth."""
    method_upper = (method or "GET").upper()
    if not path.startswith("/"):
        path = "/" + path
    # Note: this is intentionally host+path without scheme.
    return f"{method_upper} {CDP_API_HOST}{path}"


def build_rest_jwt(method: str, path: str, api_key: str, api_secret_pem: str) -> str:
    """Build a short-lived REST JWT for Coinbase CDP Advanced Trade endpoints."""
    try:
        import jwt  # PyJWT
        from cryptography.hazmat.primitives import serialization
    except Exception as e:  # pragma: no cover
        raise RuntimeError(
            "Missing dependencies for CDP JWT auth. Install 'PyJWT' and 'cryptography'."
        ) from e

    private_key_bytes = _normalize_pem_private_key(api_secret_pem).encode("utf-8")

    try:
        private_key = serialization.load_pem_private_key(private_key_bytes, password=None)
    except Exception as e:
        raise ValueError(
            "Failed to load EC private key for Coinbase CDP. "
            "Ensure COINBASE_API_SECRET is the PEM private key from CDP (including BEGIN/END lines)."
        ) from e

    now = int(time.time())
    jwt_data = {
        "sub": api_key,
        "iss": "cdp",
        "nbf": now,
        "exp": now + 120,
        "uri": format_jwt_uri(method, path),
    }

    token = jwt.encode(
        jwt_data,
        private_key,
        algorithm="ES256",
        headers={"kid": api_key, "nonce": secrets.token_hex()},
    )

    # PyJWT may return bytes in some environments
    if isinstance(token, bytes):
        return token.decode("utf-8")
    return token


@dataclass
class WalletBalance:
    symbol: str
    available: float


class CDPWalletClient:
    """Minimal CDP wallet client used to list account balances."""

    def __init__(self, api_key: str, api_secret_pem: str, timeout: int = 10):
        api_key = (api_key or "").strip()
        # CDP keys are commonly formatted as: organizations/{org_id}/apiKeys/{key_id}
        # Some users store them as: {org_id}/apiKeys/{key_id} (missing the prefix).
        if api_key and not api_key.startswith("organizations/") and "/apiKeys/" in api_key:
            api_key = "organizations/" + api_key

        self.api_key = api_key
        self.api_secret_pem = api_secret_pem
        self.timeout = timeout
        self.session = requests.Session()

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        jwt_token = build_rest_jwt("GET", path, self.api_key, self.api_secret_pem)
        url = f"{CDP_API_BASE}{path}"
        headers = {"Authorization": f"Bearer {jwt_token}"}

        resp = self.session.get(url, params=params, headers=headers, timeout=self.timeout)
        # Try to parse JSON even on error for better logging.
        try:
            data = resp.json()
        except Exception:
            data = None

        if resp.status_code >= 400:
            msg = f"CDP request failed ({resp.status_code}) for {path}"
            if isinstance(data, dict) and data:
                msg += f": {data}"
            logger.debug(msg)
            resp.raise_for_status()

        return data or {}

    def list_balances(self) -> List[WalletBalance]:
        """Return non-zero available balances per currency.

        Uses GET /api/v3/brokerage/accounts.
        """
        balances: List[WalletBalance] = []

        try:
            data = self._get("/api/v3/brokerage/accounts")
        except Exception as e:
            logger.debug(f"CDP wallet balances unavailable: {e}")
            return balances

        accounts = []
        if isinstance(data, dict):
            accounts = data.get("accounts") or data.get("data") or []

        for account in accounts or []:
            try:
                currency = (account.get("currency") or account.get("symbol") or "").strip().upper()
                if not currency:
                    continue

                available_obj = account.get("available_balance") or account.get("availableBalance") or {}
                available_str = available_obj.get("value") if isinstance(available_obj, dict) else None
                if available_str is None:
                    # Some responses may use 'available_balance' as a string
                    available_str = available_obj if isinstance(available_obj, str) else None

                available = float(available_str or 0)
                if available <= 0:
                    continue

                balances.append(WalletBalance(symbol=currency, available=available))
            except Exception:
                continue

        return balances

    def get_held_symbols(self, exclude: Iterable[str] = ("USD",), min_available: float = 0.0) -> Dict[str, float]:
        """Return a mapping of held symbols -> available units."""
        exclude_set = {s.upper() for s in exclude}
        held: Dict[str, float] = {}
        for bal in self.list_balances():
            if bal.symbol in exclude_set:
                continue
            if bal.available <= float(min_available):
                continue
            held[bal.symbol] = float(bal.available)
        return held
