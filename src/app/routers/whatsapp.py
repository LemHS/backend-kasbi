import uuid
import os
import requests
from datetime import datetime, timezone

from pathlib import Path
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, BackgroundTasks, Request, Query
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from app.schemas.common import APIResponse
from app.schemas.chatbot import ChatbotState

from app.agents import instansiate_chatbot_resources
from app.agents.models import OpenRouterModel

from app.config import get_settings

router = APIRouter(prefix="/v1/whatsapp", tags=["Whatsapp"])

settings = get_settings()

def send_whatsapp_message(to: str, body: str):
    """
    Calls the WhatsApp Cloud API to send a text message.
    """
    url = f"https://graph.facebook.com/{settings.VERSION}/{settings.PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body},
    }

    response = requests.post(url, headers=headers, json=payload)
    print("STATUS:", response.status_code)
    print("BODY:", response.text)

    response.raise_for_status()

    return response


@router.post("/webhook", response_model=APIResponse)
async def whatsapp_webhook(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()

    background_tasks.add_task(process_whatsapp_message, data, request)

    return APIResponse(
        status_code=200, 
        message="Message received")

async def process_whatsapp_message(data: dict, request: Request):
    
    from app.database import engine
    from sqlmodel import Session

    with Session(engine) as session:

        entry = data.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
    
        if "messages" not in value:
            return

        messages = value["messages"]
        if not messages:
            return
        # Extract user message
        message = messages[0]
        from_number = message["from"]

        if "text" in message.keys():
            user_text = message["text"]["body"]

            # payload = ChatbotState(
            #     query=user_text
            # )

            # config = {
            #     "configurable": {
            #         "llm": OpenRouterModel(
            #             model=get_settings().OPEN_ROUTER_MODEL,
            #         ),
            #         "session": session,

            #         # ID buat checkpointing
            #         "thread_id": None
            #     }
            # }

            # graph = instansiate_chatbot_resources(request.app)["chatbot_graph"]
            # result_state: ChatbotState = graph.invoke(payload, config=config)
            anser = "Oke mas lemuel bisa dimasukin ke drive yang kemaren saja ya"
            print("sent")

            send_whatsapp_message(to=from_number, body=anser)
        else:
            intro_template = """
                Halo! Selamat datang di layanan informasi Balai Penjaminan Mutu Pendidikan (BPMP) Provinsi Papua. Saya Kasbi, Kawan Setia Berbagi Informasi, siap membantu Anda. 
                
                Apa yang bisa saya bantu hari ini? Apakah Anda ingin mengetahui informasi tentang program BPMP Papua, Dapodik, kurikulum, asesmen nasional, atau layanan ULT kami? Silakan sampaikan pertanyaan Anda! 😊
            """
            send_whatsapp_message(to=from_number, body=intro_template)


@router.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    verify_token = settings.VERIFY_TOKEN
    if hub_mode == "subscribe" and hub_verify_token == verify_token:
        return int(hub_challenge)
    else:
        raise HTTPException(status_code=403, detail="Verification failed")