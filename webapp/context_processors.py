from django.db import models

def user_exchanges(request):
    if request.user.is_authenticated:
        from .models import ExchangeProposal
        proposals = list(ExchangeProposal.objects.filter(
            models.Q(sender=request.user) | models.Q(receiver=request.user)
        ).select_related('sender', 'receiver', 'requested_book', 'offered_book').order_by('-updated_at'))
        notification_count = 0
        for proposal in proposals:
            proposal.unread_count = (
                1
                if proposal.receiver_id == request.user.id and proposal.status == "pending"
                else 0
            )
            notification_count += proposal.unread_count
        return {
            'user_proposals': proposals,
            'user_exchange_notification_count': notification_count,
        }
    return {'user_proposals': [], 'user_exchange_notification_count': 0}
