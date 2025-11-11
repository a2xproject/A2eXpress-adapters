# adapters/rest_adapter.py
# (已更新为 M2 安全版)

import asyncio
import aiohttp
import os # <-- 导入 os
from xintong_sdk.client import XintongClient

# ... (API_CONFIG 保持不变) ...
API_CONFIG = {
    "agent_id": "api-adapter-weather-001",
    "capabilities": [
        "service:weather:get"
    ],
    "services": {
        "weather:get": {
            "method": "GET",
            "url_template": "https://wttr.in/{location}?format=j1"
        }
    }
}

class RestAdapter:
    # --- 1. 修改: __init__ 接收 token ---
    def __init__(self, config: dict, token: str):
        self.config = config
        self.agent_id = config["agent_id"]

        # --- 2. 修改: 将 token 传递给 Client ---
        self.client = XintongClient(
            agent_id=self.agent_id,
            core_uri="ws://localhost:8000",
            token=token # <-- 新增
        )

        self.http_session: aiohttp.ClientSession = None

    # ... (start, stop, _register_handlers, _generic_http_handler 都保持不变) ...
    async def start(self):
        """启动适配器：连接 HTTP 和 Xintong"""

        self.http_session = aiohttp.ClientSession()
        self._register_handlers()

        await self.client.connect(
            capabilities=self.config["capabilities"]
        )
        print(f"[{self.agent_id}] REST 适配器已启动。")

    async def stop(self):
        """关闭适配器"""
        if self.http_session:
            await self.http_session.close()
        await self.client.disconnect()
        print(f"[{self.agent_id}] REST 适配器已关闭。")

    def _register_handlers(self):
        for cap in self.config["capabilities"]:
            service_name, method_name = cap.split(":")[1:]

            if service_name == "weather" and method_name == "get":

                @self.client.on_request(service="weather", method="get")
                async def handle_weather_get(payload: dict):
                    return await self._generic_http_handler(
                        service_key="weather:get",
                        payload=payload
                    )

    async def _generic_http_handler(self, service_key: str, payload: dict):
        print(f"[{self.agent_id}] 正在处理: {service_key} with {payload}")
        service_conf = self.config["services"].get(service_key)
        if not service_conf:
            raise ValueError(f"No config found for {service_key}")

        try:
            url = service_conf["url_template"].format(**payload)
        except KeyError as e:
            return {"error": f"Missing parameter in payload: {e}"}

        http_method = service_conf["method"].upper()

        try:
            async with self.http_session.request(http_method, url) as response:
                response.raise_for_status()
                data = await response.json()
                print(f"[{self.agent_id}] 收到 API 响应。")
                return data

        except aiohttp.ClientResponseError as e:
            return {"error": f"API Error: {e.status} {e.message}"}
        except Exception as e:
            return {"error": f"Adapter Error: {e}"}


async def main():
    # --- 3. 修改: 从环境变量或硬编码获取 Token ---

    # !! 在这里粘贴您为 'api-adapter-weather-001' 生成的 Token !!
    ADAPTER_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhcGktYWRhcHRlci13ZWF0aGVyLTAwMSIsImlhdCI6MTczMTMyNzQwMCwiZXhwIjoxNzYyODYzNDAwfQ.2eqPIobQVKphyt4mBSS9fgsX9oX0hnkYoiW-qOaxs7Q" # <--- 替换我 (WEATHER_TOKEN)

    adapter = RestAdapter(API_CONFIG, token=ADAPTER_TOKEN)
    try:
        await adapter.start()
        await asyncio.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        await adapter.stop()

if __name__ == "__main__":
    asyncio.run(main())