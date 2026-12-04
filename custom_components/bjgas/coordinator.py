"""北京燃气数据协调器:轮询并聚合多个接口数据."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    API_GET_WEEK,
    API_GET_YEAR,
    API_QUERY_USER_INFO,
    API_STEP_PRICE,
    BASE_HEADERS,
    BASE_URL,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    CONF_USER_CODE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class BeijingGasCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """聚合北京燃气接口数据的协调器."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        interval = entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=__import__("datetime").timedelta(seconds=interval),
        )
        self.token = entry.data[CONF_TOKEN]
        self.user_code = entry.data[CONF_USER_CODE]

    def _headers(self) -> dict[str, str]:
        headers = dict(BASE_HEADERS)
        headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def _get_json(self, session: aiohttp.ClientSession, url: str) -> dict:
        """GET 请求并返回 JSON,失败抛异常."""
        try:
            async with session.get(
                url, headers=self._headers(), timeout=aiohttp.ClientTimeout(total=20)
            ) as resp:
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except Exception as exc:  # noqa: BLE001
            raise UpdateFailed(f"请求 {url} 失败: {exc}") from exc

    async def _async_update_data(self) -> dict[str, Any]:
        """拉取全部接口并汇总."""
        data: dict[str, Any] = {}
        async with aiohttp.ClientSession() as session:
            # 并行请求 4 个接口
            results = await asyncio.gather(
                self._get_json(
                    session,
                    f"{BASE_URL}{API_QUERY_USER_INFO}?userCode={self.user_code}",
                ),
                self._get_json(
                    session,
                    f"{BASE_URL}{API_GET_WEEK}?userCode={self.user_code}",
                ),
                self._get_json(
                    session,
                    f"{BASE_URL}{API_GET_YEAR}?userCode={self.user_code}",
                ),
                self._post_step_price(session),
                return_exceptions=True,
            )

        user_info, week, year, step = results
        for name, res in (
            ("queryUserInfo", user_info),
            ("getWeekQry", week),
            ("getYearQry", year),
            ("stepPrice", step),
        ):
            if isinstance(res, Exception):
                _LOGGER.warning("接口 %s 获取失败: %s", name, res)

        # ---- 解析 queryUserInfo:余额/电量/阀门/气价/日期 ----
        if not isinstance(user_info, Exception) and user_info.get("rows"):
            row = user_info["rows"][0]
            data["balance"] = self._to_float(row.get("remainAmt"))
            data["battery"] = self._to_float(row.get("batteryVoltage"))
            data["valve_status"] = row.get("mtrStatus")
            data["gas_price"] = self._to_float(row.get("gasPrice"))
            data["update_date"] = row.get("fiscalDate")

        # ---- 解析 getWeekQry:近七天每日用量 ----
        if not isinstance(week, Exception) and week.get("rows"):
            info_list = week["rows"][0].get("infoList", [])
            daily = [
                {"day": item.get("day"), "usage": self._to_float(item.get("regQty"))}
                for item in info_list
            ]
            daily.sort(key=lambda x: x["day"] or "", reverse=True)
            data["week_daily"] = daily
            data["week_total"] = round(sum(d["usage"] or 0 for d in daily), 2)
            data["week_latest"] = daily[0]["usage"] if daily else None
            data["week_latest_day"] = daily[0]["day"] if daily else None
            # 拆成独立字段:day_1=最近第1天(昨天) ... day_7
            for idx, item in enumerate(daily[:7], start=1):
                data[f"day_{idx}"] = item["usage"]
                data[f"day_{idx}_date"] = item["day"]

        # ---- 解析 getYearQry:每月用量 ----
        if not isinstance(year, Exception) and year.get("rows"):
            info_list = year["rows"][0].get("infoList", [])
            monthly = [
                {
                    "month": item.get("mon"),
                    "usage": self._to_float(item.get("regQty")),
                    "amount": self._to_float(item.get("amt")),
                }
                for item in info_list
            ]
            monthly.sort(key=lambda x: x["month"] or "", reverse=True)
            data["year_monthly"] = monthly
            # 拆成独立字段:month_1=最近第1个月(上月) ... month_12
            # getYearQry 本身返回滚动 12 个月,正好用于柱状图
            for idx, m in enumerate(monthly[:12], start=1):
                data[f"month_{idx}"] = m["usage"]
                data[f"month_{idx}_label"] = m["month"]
                data[f"month_{idx}_amount"] = m["amount"]

            now = datetime.now()
            now_month = now.strftime("%Y-%m")
            this_year = str(now.year)
            # 接口返回滚动 12 个月,只统计本年度月份
            this_year_monthly = [
                m for m in monthly if (m["month"] or "").startswith(this_year)
            ]
            # 本年度用量(月度口径,可能滞后于表具实时值)
            data["year_total_billed"] = round(
                sum(m["usage"] or 0 for m in this_year_monthly), 2
            )

            # 本月用量:优先取服务端当月出账值;否则用 年度累计 - 本年度已出账合计
            current = next((m for m in monthly if m["month"] == now_month), None)
            if current:
                data["month_usage"] = current["usage"]
                data["month_of"] = current["month"]
            else:
                # 当月未出账,留在后续 step 接口里用 TotalSq 计算
                data["month_usage"] = None
                data["month_of"] = None

        # ---- 解析阶梯气价接口:TotalSq 为年度累计(含未出账) ----
        if not isinstance(step, Exception):
            try:
                output = step["soapenv:Envelope"]["soapenv:Body"]["CM-MOB-IF07"]["output"]
                data["year_total_sq"] = self._to_float(output.get("TotalSq"))
                data["step_prices"] = {
                    "step1": self._to_float(output.get("Step1Price")),
                    "step2": self._to_float(output.get("Step2Price")),
                    "step3": self._to_float(output.get("Step3Price")),
                }
                # 若年度累计可用,优先用它作为本年度用量(与 App 显示一致)
                if data.get("year_total_sq") is not None:
                    data["year_total"] = data["year_total_sq"]
                    # 本月未出账时:本月用量 = 年度累计 - 本年度已出账合计
                    if data.get("month_usage") is None:
                        billed = data.get("year_total_billed", 0) or 0
                        leftover = round(data["year_total_sq"] - billed, 2)
                        if leftover >= 0:
                            data["month_usage"] = leftover
                            data["month_of"] = datetime.now().strftime("%Y-%m")
            except (KeyError, TypeError) as exc:
                _LOGGER.debug("阶梯气价接口解析失败: %s", exc)

        # ---- 计算本月费用 = 本月用量 × 当前气价 ----
        month_usage = data.get("month_usage")
        gas_price = data.get("gas_price")
        if month_usage is not None and gas_price is not None:
            data["month_cost"] = round(month_usage * gas_price, 2)
        else:
            data["month_cost"] = None

        if not data:
            raise UpdateFailed("所有接口均未返回有效数据")
        _LOGGER.debug("北京燃气数据更新: %s", data)
        return data

    async def _post_step_price(self, session: aiohttp.ClientSession) -> dict:
        """POST 阶梯气价/年度累计接口."""
        payload = {"CM-MOB-IF07": {"input": {"UniUserCode": self.user_code}}}
        try:
            async with session.post(
                f"{BASE_URL}{API_STEP_PRICE}",
                headers=self._headers(),
                json=payload,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except Exception as exc:  # noqa: BLE001
            raise UpdateFailed(f"阶梯气价接口失败: {exc}") from exc

    @staticmethod
    def _to_float(value: Any) -> float | None:
        """安全转换为 float."""
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
