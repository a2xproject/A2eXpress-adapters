# adapters/deepseek_adapter.py
# (已更新为 M2 安全版)

import asyncio
import aiohttp
import os
from xintong_sdk.client import XintongClient

DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"
AGENT_ID = "api-adapter-deepseek-001"

class DeepSeekAdapter:
    # --- 1. 修改: __init__ 接收 token ---
    def __init__(self, api_key: str, token: str):
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY 环境变量未设置。")

        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        # --- 2. 修改: 将 token 传递给 Client ---
        self.client = XintongClient(
            agent_id=AGENT_ID,
            core_uri="ws://localhost:8000",
            token=token # <-- 新增
        )

        self.http_session: aiohttp.ClientSession = None

    # ... (start, stop, call_deepseek_api 都保持不变) ...
    async def start(self):
        """启动适配器：连接 HTTP 和 Xintong"""

        self.http_session = aiohttp.ClientSession(headers=self.headers)

        @self.client.on_request(service="llm", method="chat")
        async def handle_chat(payload: dict):
            return await self.call_deepseek_api(payload)

        await self.client.connect(
            capabilities=[
                "service:llm:chat"
            ]
        )
        print(f"[{AGENT_ID}] DeepSeek 适配器已启动。")

    async def stop(self):
        """关闭适配器"""
        if self.http_session:
            await self.http_session.close()
        await self.client.disconnect()
        print(f"[{AGENT_ID}] DeepSeek 适配器已关闭。")

    async def call_deepseek_api(self, payload: dict):
        print(f"[{AGENT_ID}] 收到 LLM 请求: {payload.get('messages', [])[0]}")

        api_data = {
            "model": payload.get("model", "deepseek-chat"),
            "messages": payload.get("messages", []),
            "stream": False
        }

        try:
            async with self.http_session.post(DEEPSEEK_API_URL, json=api_data, timeout=30) as response:
                response.raise_for_status()
                data = await response.json()

                content = data["choices"][0]["message"]["content"]
                print(f"[{AGENT_ID}] 收到 DeepSeek 响应。")
                return {
                    "content": content,
                    "usage": data.get("usage", {})
                }

        except aiohttp.ClientResponseError as e:
            print(f"[{AGENT_ID}] API 错误: {e.status} {e.message}")
            return {"error": f"API Error: {e.status} {e.message}"}
        except Exception as e:
            print(f"[{AGENT_ID}] 适配器错误: {e}")
            return {"error": f"Adapter Error: {e}"}


async def main():
    # 1. 从环境变量中读取 DeepSeek 密钥
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        print("错误: DEEPSEEK_API_KEY 环境变量未设置。")
        return

    # --- 3. 修改: 从环境变量或硬编码获取 Token ---

    # !! 在这里粘贴您为 'api-adapter-deepseek-001' 生成的 Token !!
    # (这 *不是* 您的 DeepSeek API 密钥，这是我们的 Xintong JWT 密钥)
    ADAPTER_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhcGktYWRhcHRlci1kZWVwc2Vlay0wMDEiLCJpYXQiOjE3MzEzMjc0MDAsImV4cCI6MTc2Mjg2MzQwMH0.TiGPIC_yd2KABvQbe-8x9zp2SHH1Hbqtbg3WgCXnyag" # <--- 替换我 (为 'deepseek-001' 生成的 Token)

    adapter = DeepSeekAdapter(api_key, token=ADAPTER_TOKEN)
    try:
        await adapter.start()
        await asyncio.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        await adapter.stop()

if __name__ == "__main__":
    asyncio.run(main())