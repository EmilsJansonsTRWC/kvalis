from django.contrib import admin

from .models import Group, Membership


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("name", "invite_code", "created_by", "created_at")


admin.site.register(Membership)