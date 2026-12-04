"""北京燃气集成的配置流程(UI 配置)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME

from .const import (
    API_QUERY_USER_INFO,
    BASE_HEADERS,
    BASE_URL,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    CONF_USER_CODE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class BeijingGasConfigFlow(ConfigFlow, domain=DOMAIN):
    """北京燃气配置流程."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """用户手动配置."""
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_TOKEN].strip()
            user_code = str(user_input[CONF_USER_CODE]).strip()

            # 唯一 ID 用 user_code,避免重复配置
            await self.async_set_unique_id(user_code)
            self._abort_if_unique_id_configured()

            # 验证 token 是否有效
            valid, msg = await self._validate(token, user_code)
            if not valid:
                errors["base"] = msg
            else:
                return self.async_create_entry(
                    title=f"北京燃气 ({user_code})",
                    data={
                        CONF_TOKEN: token,
                        CONF_USER_CODE: user_code,
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_TOKEN): str,
                vol.Required(CONF_USER_CODE): str,
                vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                    vol.Coerce(int), vol.Range(min=60)
                ),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    async def _validate(self, token: str, user_code: str) -> tuple[bool, str]:
        """调用接口验证凭据."""
        headers = dict(BASE_HEADERS)
        headers["Authorization"] = f"Bearer {token}"
        url = f"{BASE_URL}{API_QUERY_USER_INFO}?userCode={user_code}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)
                ) as resp:
                    if resp.status == 401 or resp.status == 403:
                        return False, "invalid_auth"
                    resp.raise_for_status()
                    data = await resp.json(content_type=None)
                    if data.get("success") and data.get("rows"):
                        return True, ""
                    return False, "invalid_user_code"
        except asyncio.TimeoutError:
            return False, "cannot_connect"
        except Exception as exc:  # noqa: BLE001
            _LOGGER.debug("验证失败: %s", exc)
            return False, "cannot_connect"

    async def async_step_import(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        """支持 YAML 导入(可选)."""
        return await self.async_step_user(user_input)
