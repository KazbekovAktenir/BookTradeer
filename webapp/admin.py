from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
from .models import (
    Category,
    Book,
    BookPhoto,
    BookHistory,
    ExchangeProposal,
    Tag,
    Review,
)

class BookPhotoInline(admin.TabularInline):
    model = BookPhoto
    extra = 1


class BookHistoryInline(admin.TabularInline):
    model = BookHistory
    extra = 0
    readonly_fields = ['created_at']
    can_delete = False


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'owner', 'status', 'condition', 'transfer_type', 'latitude', 'longitude', 'created_at']
    list_filter = ['status', 'condition', 'transfer_type', 'category', 'created_at']
    search_fields = ['title', 'author', 'isbn', 'owner__username']
    inlines = [BookPhotoInline, BookHistoryInline]
    date_hierarchy = 'created_at'


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}
# Adding custom fields to the admin interface
fields = list(UserAdmin.fieldsets)
fields.append(
    ("Extra Profile Info", {'fields': ('fullname', 'age', 'country', 'city', 'latitude', 'longitude')})
)
UserAdmin.fieldsets = tuple(fields)

admin.site.register(User, UserAdmin)
admin.site.register(BookPhoto)
admin.site.register(BookHistory)
admin.site.register(ExchangeProposal)
admin.site.register(Tag)
admin.site.register(Review)
