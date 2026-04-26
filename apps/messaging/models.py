from django.db import models
from django.conf import settings


class Message(models.Model):
	STATUS_DRAFT = 'draft'
	STATUS_PUBLISHED = 'published'
	STATUS_ARCHIVED = 'archived'
	STATUS_CHOICES = [
		(STATUS_DRAFT, 'Draft'),
		(STATUS_PUBLISHED, 'Published'),
		(STATUS_ARCHIVED, 'Archived'),
	]

	title = models.CharField(max_length=200)
	status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
	current_version = models.ForeignKey(
		'MessageVersion',
		null=True,
		blank=True,
		on_delete=models.SET_NULL,
		related_name='current_for_messages',
	)
	created_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		null=True,
		blank=True,
		on_delete=models.SET_NULL,
		related_name='messages_created',
	)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ['-updated_at']

	def __str__(self):
		return self.title


class MessageVersion(models.Model):
	message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='versions')
	version_number = models.PositiveIntegerField()
	headline = models.CharField(max_length=200, blank=True)
	content = models.TextField()
	is_published = models.BooleanField(default=False)
	created_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		null=True,
		blank=True,
		on_delete=models.SET_NULL,
		related_name='message_versions_created',
	)
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ['-created_at']
		unique_together = ('message', 'version_number')

	def __str__(self):
		return f"{self.message.title} v{self.version_number}"
