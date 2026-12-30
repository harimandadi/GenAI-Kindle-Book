"""Schedule a graph on Agent Server. Cron times are UTC."""
import asyncio
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from langgraph_sdk import get_client

def utc_cron(hour, minute, zone="Asia/Kolkata"):
    """A daily local time as a UTC cron expression.
    Recheck it if your zone changes its clocks."""
    local = datetime.now(ZoneInfo(zone)).replace(
        hour=hour, minute=minute)
    utc = local.astimezone(ZoneInfo("UTC"))
    return f"{utc.minute} {utc.hour} * * *"

async def schedule(url, token):
    client = get_client(
        url=url, headers={"Authorization": f"Bearer {token}"})
    return await client.crons.create(
        "waiting_report", schedule=utc_cron(9, 0), input={})

if __name__ == "__main__":
    from dotenv import load_dotenv
    from ch17_01_settings import load_settings
    from ch17_02_identity import make_token
    load_dotenv()
    token = make_token("MGR-7", "manager", load_settings())
    url = os.getenv("AGENT_URL", "http://127.0.0.1:2024")
    print(asyncio.run(schedule(url, token))["schedule"])
