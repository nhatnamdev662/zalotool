import httpx
from config import ZALO_BRIDGE_URL


class ZaloClient:
    def __init__(self, base_url: str = ZALO_BRIDGE_URL):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=120.0)

    async def health(self) -> dict:
        r = await self.client.get("/health")
        return r.json()

    async def login_start(self) -> dict:
        r = await self.client.post("/login/start")
        return r.json()

    async def login_status(self) -> dict:
        r = await self.client.get("/login/status")
        return r.json()

    async def logout(self) -> dict:
        r = await self.client.post("/logout")
        return r.json()

    async def me(self) -> dict:
        r = await self.client.get("/me")
        return r.json()

    async def friends(self) -> list | dict:
        r = await self.client.get("/friends")
        return r.json()

    async def groups(self) -> list | dict:
        r = await self.client.get("/groups")
        return r.json()

    async def group_info(self, group_id: str) -> dict:
        r = await self.client.get(f"/groups/{group_id}")
        return r.json()

    async def send_message(self, thread_id: str, message: str, msg_type: str = "user") -> dict:
        r = await self.client.post("/send", json={
            "threadId": thread_id, "message": message, "msgType": msg_type,
        })
        return r.json()

    async def send_image(self, thread_id: str, image_url: str, msg_type: str = "user") -> dict:
        r = await self.client.post("/send-image", json={
            "threadId": thread_id, "imageUrl": image_url, "msgType": msg_type,
        })
        return r.json()

    async def send_link(self, thread_id: str, url: str, msg_type: str = "user") -> dict:
        r = await self.client.post("/send-link", json={
            "threadId": thread_id, "url": url, "msgType": msg_type,
        })
        return r.json()

    async def close(self):
        await self.client.aclose()
