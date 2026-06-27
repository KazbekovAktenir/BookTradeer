from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views
app_name = 'webapp'

urlpatterns = [
    path("", views.index, name="index"),
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.signin_view, name="signin"),
    path("logout/", views.logout_view, name="logout"),
    path("home/", views.home_view, name="home"),
    path("map/", views.map_view, name="map"),
    path("profile/<int:user_id>/", views.profile_view, name="user_profile"),
    # Путь для ссылок по имени пользователя (красивые URL)
    path("profile/u/<str:username>/", views.profile_view, name="user_profile_by_name"),
    # Путь для своего профиля
    path("profile/", views.profile_view, name="my_profile"),
    path("profile/edit", views.profile_edit, name="profile_edit"),
    path("book/add/", views.book_create_view, name="book_create"),
    path("book/<int:pk>/edit/", views.book_edit_view, name="book_edit"),
    path("book/<int:pk>/delete/", views.book_delete_view, name="book_delete"),
    path("books/<int:pk>/read/", views.BookReadView.as_view(), name="book_read"),
    path("book/<int:pk>/", views.book_detail_view, name="book_detail"),
    path("book/<int:book_id>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("api/tags/", views.get_tags_api, name="tags_api"),
    path("api/map/points/", views.map_points_api, name="map_points_api"),
    path("api/search/nearby/", views.nearby_search_api, name="nearby_search_api"),
    path("api/location/update/", views.update_location_api, name="location_update_api"),
    path("profile/upload-avatar/", views.update_avatar, name="avatar-upload"),
    path("user/<int:user_id>/reviews/", views.user_reviews, name="user_reviews"),
    path("user/<int:user_id>/reviews/add/", views.add_review, name="add_review"),
    # Обмены
    path(
        "proposal/<int:proposal_id>/accept/",
        views.accept_exchange_proposal,
        name="accept_proposal",
    ),
    path(
        "proposal/<int:proposal_id>/reject/",
        views.reject_exchange_proposal,
        name="reject_proposal",
    ),
    path(
        "proposal/<int:proposal_id>/complete/",
        views.complete_exchange,
        name="complete_exchange",
    ),
    path("proposal/<int:proposal_id>/review/", views.leave_review, name="leave_review"),
    path(
        "book/<int:book_id>/propose/",
        views.create_exchange_proposal,
        name="create_proposal",
    ),
    path(
        "api/chat/<int:proposal_id>/history/",
        views.ChatHistoryView.as_view(),
        name="history-chat",
    ),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
