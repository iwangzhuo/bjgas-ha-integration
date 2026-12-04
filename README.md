# 北京燃气 Home Assistant 集成

把北京燃气 NB-IoT 智能燃气表的数据接入 Home Assistant。通过北京燃气 App 的云端接口取数,**无需 root、无需 Frida**,只需一个 Bearer Token。

> 非官方项目,与北京燃气公司无关。接口若变动可能导致集成失效。

## 功能
<img width="455" height="869" alt="image" src="https://github.com/user-attachments/assets/df3853ee-a822-4ce1-a1f9-f2d3ad6f73d1" />

共 **28 个传感器**:

| 传感器 | 说明 | 单位 |
|---|---|---|
| 账户余额 | 燃气账户余额 | CNY |
| 本年度用量 | 表具年度累计(与 App 显示一致) | m³ |
| 本月用量 | 本月用气量(未出账时按年度累计推算) | m³ |
| 本月费用 | 本月用量 × 当前气价 | CNY |
| 近七天用气量 | 最近 7 天用量合计 | m³ |
| 用气量-昨天 ~ 用气量-7天前 | 7 个独立实体,便于画柱状图 | m³ |
| 月用量-上月 ~ 月用量-12月前 | 12 个独立实体,便于画柱状图 | m³ |
| 当前气价 | 当前阶梯气价,带三档明细属性 | CNY/m³ |
| 阀门状态 | 开阀 / 关阀 | — |
| 气表电量 | 气表电池电压 | V |
| 数据状态日期 | 表具数据上报时间 | — |

详细字段说明见 [安装说明.md](./安装说明.md)。

## 安装

### 方式一:HACS(推荐)

1. 打开 HACS → **集成** → 右上角 `⋮` → **自定义存储库**
2. 仓库地址填本仓库 URL,类别选 **集成**
3. 搜索「北京燃气」,点击安装
4. 重启 Home Assistant
5. 设置 → 设备与服务 → 添加集成 → 搜索「北京燃气」

### 方式二:手动安装

1. 下载本仓库 ZIP,解压
2. 把 `custom_components/bjgas` 整个文件夹复制到 HA 配置目录:
   ```
   <HA配置目录>/custom_components/bjgas/
   ```
   (例如 `/config/custom_components/bjgas/`)
3. 重启 Home Assistant
4. 设置 → 设备与服务 → 添加集成 → 搜索「北京燃气」

## 配置

添加集成时填写:

| 配置项 | 说明 |
|---|---|
| Bearer Token | 从 App 抓到的 token,**只填 UUID 部分,不带 `Bearer ` 前缀** |
| 用户编号 | 燃气用户编号(纯数字) |
| 刷新间隔 | 秒,默认 3600,最小 60 |

### 如何获取 Token

Token 有时效性(几天到几周),过期后需重新抓取:

1. 在安卓设备上安装 mitmproxy CA 证书为**系统证书**(需 root / Magisk),或把 CA 装进已 root 的模拟器
2. 设置代理为 mitmproxy 监听地址,打开北京燃气 App 触发网络请求
3. 从任意 `zt.bjgas.com` 请求头里复制 `Authorization: Bearer xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`,取 UUID 部分
4. 在 HA 集成选项里更新 token(或删除后重新添加)

> 要点:Android 10+ 不信任用户安装的 CA 证书,必须装成**系统证书**才能解密 HTTPS。已 root 的设备可用 Magisk 模块把证书挂载到 `/system/etc/security/cacerts/`。

## 柱状图配置

每日/每月实体的 **ID 固定,但对应日期会滚动**,读属性对齐横轴:

- 近七天:`day_1` ~ `day_7`,横轴读各自的 `date` 属性
- 近 12 个月:`month_1` ~ `month_12`,横轴读各自的 `month` 属性(如 `2026-11`)

若用 ApexCharts 卡片,可直接读属性数组:

```
[[[sensor.<你的本年度用量实体>.attributes.monthly]]]
[[[sensor.<你的近七天用气量实体>.attributes.daily]]]
```

## 数据口径

- 余额/气价/阀门/电量:表具实时数据(`queryUserInfo`)
- 本年度用量:表具累计值 `TotalSq`,与 App 显示一致
- 本月用量:`TotalSq` - 本年度已出账月份合计;服务端已出账当月时直接用出账值
- 月度用量:`getYearQry` 的滚动 12 个月(含跨年),与「本年度用量」口径不同属正常

## 安全提示

Bearer Token 等价于账户登录凭证。**不要把你自己的 token 提交到仓库或发到公开场合**。本仓库不包含任何真实 token,配置时请在 Home Assistant 界面中填写。
