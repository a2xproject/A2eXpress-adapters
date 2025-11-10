'''
通用工具，它可以读取一个简单的配置，将任何 REST API“伪装”成一个 Xintong Agent。

这样，Agent A 就可以在不写一行 aiohttp 或 requests 代码的情况下，调用“天气 API”或任何其他 API。
'''
# adapters/rest_adapter.py
# 7天计划 - 通用 REST API 适配器

import asyncio
import aiohttp
from xintong_sdk.client import XintongClient

# --- 1. 定义我们要适配的 API ---
# (在真实应用中，这会从一个 config.yaml 文件加载)
API_CONFIG = {
    "agent_id": "api-adapter-weather-001",
    "capabilities": [
        "service:weather:get"
    ],
    "services": {
        "weather:get": {
            "method": "GET",
            # 使用一个免费的天气 API (wttr.in)
            # {location} 是一个占位符
            "url_template": "https://wttr.in/{location}?format=j1"
        }
    }
}

class RestAdapter:
    def __init__(self, config: dict):
        self.config = config
        self.agent_id = config["agent_id"]
        
        # 1. 初始化 Xintong 客户端
        self.client = XintongClient(
            agent_id=self.agent_id,
            core_uri="ws://localhost:8000"
        )
        
        # 2. 创建一个可复用的 HTTP 客户端会话
        self.http_session: aiohttp.ClientSession = None

    async def start(self):
        """启动适配器：连接 HTTP 和 Xintong"""
        
        self.http_session = aiohttp.ClientSession()
        
        # 3. 动态注册所有 handler
        self._register_handlers()
        
        # 4. 连接到 Core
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
        """
        (神奇之处) 自动为 config 中的每个服务创建 handler
        """
        for cap in self.config["capabilities"]:
            # cap = "service:weather:get"
            service_name, method_name = cap.split(":")[1:] # "weather", "get"
            
            # 使用 functools.partial (或 lambda) 来捕获正确的 service_key
            # 以免所有 handler 都指向最后一个循环的 key
            
            # 我们将创建一个 *特定的* handler 函数
            # 并使用 SDK 的 @decorator 来注册它
            
            # 注意：这是一个简化的实现
            # 真实的实现会更动态
            
            if service_name == "weather" and method_name == "get":
                
                @self.client.on_request(service="weather", method="get")
                async def handle_weather_get(payload: dict):
                    return await self._generic_http_handler(
                        service_key="weather:get",
                        payload=payload
                    )

    async def _generic_http_handler(self, service_key: str, payload: dict):
        """
        通用的 HTTP 处理逻辑
        """
        print(f"[{self.agent_id}] 正在处理: {service_key} with {payload}")
        
        service_conf = self.config["services"].get(service_key)
        if not service_conf:
            raise ValueError(f"No config found for {service_key}")

        # 1. 格式化 URL
        # e.g., "https://wttr.in/{location}?format=j1"
        # -> "https://wttr.in/Beijing?format=j1"
        try:
            url = service_conf["url_template"].format(**payload)
        except KeyError as e:
            return {"error": f"Missing parameter in payload: {e}"}

        http_method = service_conf["method"].upper()
        
        # 2. 发起 HTTP 请求
        try:
            async with self.http_session.request(http_method, url) as response:
                response.raise_for_status() # 如果是 4xx/5xx，抛出异常
                
                # wttr.in 返回 JSON，我们直接返回
                data = await response.json()
                print(f"[{self.agent_id}] 收到 API 响应。")
                return data # SDK 会自动包装
                
        except aiohttp.ClientResponseError as e:
            return {"error": f"API Error: {e.status} {e.message}"}
        except aiohttp.ClientError as e:
            return {"error": f"HTTP Client Error: {e}"}
        except Exception as e:
            return {"error": f"Adapter Error: {e}"}


async def main():
    adapter = RestAdapter(API_CONFIG)
    try:
        await adapter.start()
        await asyncio.Event().wait() # 永久运行
    except asyncio.CancelledError:
        pass
    except KeyboardInterrupt:
        pass
    finally:
        await adapter.stop()

if __name__ == "__main__":
    asyncio.run(main())