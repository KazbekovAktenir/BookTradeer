from django.urls import re_path
from webapp import consumers

websocket_urlpatterns = [
    re_path(r"ws/image/$", consumers.ImageConsumer.as_asgi()),
    re_path(
        r"ws/chat/(?P<proposal_id>\d+)/$", consumers.ExchangeChatConsumer.as_asgi()
    ),
    re_path(r"ws/user/$", consumers.UserNotificationConsumer.as_asgi()),
]
