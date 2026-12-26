from django.db import models

class CaptureState(models.Model):
    """
    One-row control table shared by the API process and capture-agent process.
    status is either stopped or running.
    """
    status = models.CharField(max_length=16, default="stopped")
    interface = models.CharField(max_length=128, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def singleton(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class PacketRecord(models.Model):
    timestamp = models.DateTimeField(db_index=True)
    interface = models.CharField(max_length=128, blank=True, default="")
    src = models.CharField(max_length=128, blank=True, default="", db_index=True)
    dst = models.CharField(max_length=128, blank=True, default="", db_index=True)
    protocol = models.CharField(max_length=24, default="OTHER", db_index=True)
    length = models.PositiveIntegerField(default=0)
    src_port = models.PositiveIntegerField(null=True, blank=True)
    dst_port = models.PositiveIntegerField(null=True, blank=True)
    summary = models.CharField(max_length=512, blank=True, default="")
    layers = models.JSONField(default=list)
    details = models.JSONField(default=dict)

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["-timestamp", "protocol"]),
            models.Index(fields=["src", "dst"]),
        ]
