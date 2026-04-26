from django.contrib import admin

from .models import Message, MessageVersion

admin.site.register(Message)
admin.site.register(MessageVersion)
