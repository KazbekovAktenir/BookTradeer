from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from .models import Book, BookHistory, ExchangeProposal, User, Review, ChatMessage
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

@receiver(post_save, sender=ExchangeProposal)
def create_initial_chat_message(sender, instance, created, **kwargs):
    """При создании предложения создаёт системное сообщение с деталями сделки"""
    if created:
        message_parts = []

        if instance.requested_book:
            message_parts.append(
                f"📚 Запрашиваемая книга: «{instance.requested_book.title}»"
            )

        if instance.offered_book:
            message_parts.append(
                f"📖 Предлагаемая книга: «{instance.offered_book.title}»"
            )
        else:
            message_parts.append("🎁 Тип: Подарок (без обмена)")

        if instance.message:
            message_parts.append(f"💬 Сообщение: {instance.message}")

        message_parts.append(f"📋 Статус: {instance.get_status_display()}")

        ChatMessage.objects.create(
            proposal=instance,
            sender=instance.sender,
            text="\n".join(message_parts),
            is_system=True,
        )

@receiver(pre_save, sender=Book)
def store_previous_status(sender, instance, **kwargs):
    """Сохраняем предыдущий статус перед обновлением"""
    if instance.pk:
        try:
            old_book = Book.objects.get(pk=instance.pk)
            instance._previous_status = old_book.status
        except Book.DoesNotExist:
            instance._previous_status = None


@receiver(post_save, sender=Book)
def create_history_record(sender, instance, created, **kwargs):
    """Создаём запись в истории при изменении книги"""
    if created:
        BookHistory.objects.create(
            book=instance,
            action='created',
            new_status=instance.status,
            to_user=instance.owner,
            notes='Книга добавлена в систему'
        )
    else:
        # Проверяем, изменился ли статус
        previous_status = getattr(instance, "previous_status", None)
        if previous_status and previous_status != instance.status:
            BookHistory.objects.create(
                book=instance,
                action='status_changed',
                previous_status=previous_status,
                new_status=instance.status,
                notes=f'Статус изменён с "{previous_status}" на "{instance.status}"'
            )


@receiver(post_save, sender=Book)
def book_created_reputation(sender, instance, created, **kwargs):
    """Начисление репутации при создании книги"""
    if created:
        instance.owner.reputation += 5
        instance.owner.save(update_fields=['reputation'])


@receiver(pre_save, sender=User)
def profile_completion_bonus(sender, instance, **kwargs):
    """Одноразовые бонусы за заполнение профиля"""
    if instance.pk:
        try:
            old = User.objects.get(pk=instance.pk)
            
            # Бонус за телефон
            if instance.phone_number and not old.phone_number and not instance._phone_bonus_applied:
                instance.reputation += 50
                instance._phone_bonus_applied = True
            
            # Бонус за ФИО
            if instance.fullname and not old.fullname and not instance._fullname_bonus_applied:
                instance.reputation += 50
                instance._fullname_bonus_applied = True
                
        except User.DoesNotExist:
            # Новый пользователь - проверяем начальные значения
            if instance.phone_number:
                instance.reputation += 50
                instance._phone_bonus_applied = True
            if instance.fullname:
                instance.reputation += 50
                instance._fullname_bonus_applied = True


@receiver(pre_save, sender=ExchangeProposal)
def exchange_completed_bonus(sender, instance, **kwargs):
    """Начисление репутации при завершении обмена"""
    if instance.pk:
        try:
            old = ExchangeProposal.objects.get(pk=instance.pk)
            # Проверяем переход в статус completed
            if instance.status == 'completed' and old.status != 'completed':
                instance.sender.reputation += 10
                instance.receiver.reputation += 10
                instance.sender.save(update_fields=['reputation'])
                instance.receiver.save(update_fields=['reputation'])
        except ExchangeProposal.DoesNotExist:
            pass


@receiver(post_save, sender=Review, dispatch_uid="review_save_recalculate_user_rating")
def update_user_rating(sender, instance, created, **kwargs):
    """Пересчет рейтинга пользователя после сохранения отзыва"""
    instance.target_user.recalculate_rating()


@receiver(post_save, sender=Review, dispatch_uid="review_received_notification")
def notify_review_received(sender, instance, created, **kwargs):
    if not created:
        return

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"user_{instance.target_user_id}",
        {
            "type": "exchange_update",
            "event_type": "review_received",
            "data": {
                "review_id": instance.id,
                "proposal_id": instance.exchange_id,
                "author_id": instance.author_id,
                "author_name": instance.author.username,
                "score": instance.score,
                "comment": instance.comment,
                "created_at": instance.created_at.isoformat(),
            },
        },
    )


@receiver(post_delete, sender=Review, dispatch_uid="review_delete_recalculate_user_rating")
def recalculate_user_rating_on_review_delete(sender, instance, **kwargs):
    """Recalculate target user rating after a review is deleted."""
    instance.target_user.recalculate_rating()


# @receiver(post_save, sender=ExchangeProposal)
# def exchange_proposal_changed(sender, instance, created, **kwargs):
#     """
#     Отправляет WebSocket-событие при создании или изменении обмена.
#     """
#     channel_layer = get_channel_layer()

#     # Данные для отправки
#     event_data = {
#         "proposal_id": instance.id,
#         "status": instance.status,
#         "sender_id": instance.sender_id,
#         "receiver_id": instance.receiver_id,
#         "sender_name": instance.sender.username,
#         "receiver_name": instance.receiver.username,
#         "requested_book_title": instance.requested_book.title
#         if instance.requested_book
#         else None,
#         "offered_book_title": instance.offered_book.title
#         if instance.offered_book
#         else None,
#         "updated_at": instance.updated_at.isoformat(),
#     }

#     # Определяем тип события
#     if created:
#         event_type = "exchange_created"
#         # Отправляем обоим участникам
#         target_users = [instance.sender_id, instance.receiver_id]
#     else:
#         # Проверяем, изменился ли статус
#         update_fields = kwargs.get("update_fields") or []
#         if "status" in update_fields:
#             event_type = "exchange_status_changed"
#             target_users = [instance.sender_id, instance.receiver_id]

#         else:
#             # Другие изменения (не статус)
#             return

#     # Отправляем в персональные группы пользователей
#     for user_id in target_users:
#         async_to_sync(channel_layer.group_send)(
#             f"user_{user_id}",
#             {
#                 "type": "exchange_update",
#                 "event_type": event_type,
#                 "data": event_data,
#             },
#         )
