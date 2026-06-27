import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from .models import ExchangeProposal, ChatMessage
import logging

logger = logging.getLogger(__name__)


class ImageConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()

    async def receive(self, text_data=None, bytes_data=None):
        if text_data:
            data = json.loads(text_data)
        if bytes_data:
            await self.send(bytes_data=bytes_data)


class ExchangeChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        self.proposal_id = self.scope["url_route"]["kwargs"].get("proposal_id")

        logger.info(f"CONNECT: user={self.user}, proposal_id={self.proposal_id}")

        # Проверка 1: proposal_id
        if not self.proposal_id:
            logger.error("No proposal_id")
            await self.close()
            return

        # Проверка 2: авторизация
        if isinstance(self.user, AnonymousUser):
            logger.error("Anonymous user")
            await self.close()
            return

        # Проверка 3: участие в обмене (через database_sync_to_async)
        proposal = await self.get_proposal(self.proposal_id)
        if not proposal:
            logger.error(f"Proposal {self.proposal_id} not found")
            await self.close()
            return

        is_participant = await self.check_participant(proposal, self.user)
        if not is_participant:
            logger.error(f"User {self.user} not participant")
            await self.close()
            return

        logger.info("All checks passed, accepting connection")

        # Подключаемся к группе
        self.room_group_name = f"chat_{self.proposal_id}"
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)

        await self.accept()

    @database_sync_to_async
    def get_proposal(self, proposal_id):
        try:
            return ExchangeProposal.objects.get(id=proposal_id)
        except ExchangeProposal.DoesNotExist:
            return None

    @database_sync_to_async
    def check_participant(self, proposal, user):
        return user in [proposal.sender, proposal.receiver]

    async def disconnect(self, close_code):
        logger.info(f"DISCONNECT: code={close_code}")
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(
                self.room_group_name, self.channel_name
            )

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        message_text = data.get("message", "").strip()
        if not message_text:
            return

        # Сохраняем сообщение
        chat_message = await self.create_message(message_text)

        # Отправляем в группу
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat_message",
                "message": {
                    "id": chat_message.id,
                    "sender": {
                        "id": self.user.id,
                        "username": self.user.username,
                    },
                    "text": chat_message.text,
                    "timestamp": chat_message.timestamp.isoformat(),  # ← простая строка
                    "is_system": False,
                },
            },
        )

        notification = await self.get_message_notification_payload(chat_message)
        await self.channel_layer.group_send(
            f"user_{notification['recipient_id']}",
            {
                "type": "exchange_update",
                "event_type": "new_message",
                "data": notification["data"],
            },
        )

    @database_sync_to_async
    def create_message(self, text):
        return ChatMessage.objects.create(
            proposal_id=self.proposal_id,
            sender=self.user,
            text=text,
            is_system=False,
        )

    @database_sync_to_async
    def get_message_notification_payload(self, chat_message):
        proposal = chat_message.proposal
        recipient = (
            proposal.receiver
            if chat_message.sender_id == proposal.sender_id
            else proposal.sender
        )
        return {
            "recipient_id": recipient.id,
            "data": {
                "proposal_id": proposal.id,
                "message_id": chat_message.id,
                "sender_id": chat_message.sender_id,
                "sender_name": chat_message.sender.username,
                "text": chat_message.text,
                "timestamp": chat_message.timestamp.isoformat(),
            },
        }

    async def chat_message(self, event):
        # Отправляем сообщение клиенту
        await self.send(text_data=json.dumps(event["message"]))


class UserNotificationConsumer(AsyncWebsocketConsumer):
    """
    Персональный WebSocket для уведомлений пользователя о новых обменах и обновлениях.
    Группа: user_{user_id}
    """

    async def connect(self):
        self.user = self.scope.get("user")

        # Проверка авторизации
        if isinstance(self.user, AnonymousUser):
            await self.close()
            return

        self.user_group_name = f"user_{self.user.id}"

        # Добавляем в персональную группу
        await self.channel_layer.group_add(self.user_group_name, self.channel_name)

        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "user_group_name"):
            await self.channel_layer.group_discard(
                self.user_group_name, self.channel_name
            )

    async def receive(self, text_data):
        # Этот consumer только для push-уведомлений,
        # клиент ничего не шлёт, только получает
        pass

    async def exchange_update(self, event):
        # Отправляем клиенту структуру, которую он ждет
        await self.send(
            text_data=json.dumps(
                {
                    "type": event[
                        "event_type"
                    ],  # 'exchange_created' или 'exchange_status_changed'
                    "data": event.get("data", {}),
                }
            )
        )
