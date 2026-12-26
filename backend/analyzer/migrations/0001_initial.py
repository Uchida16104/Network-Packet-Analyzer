from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="CaptureState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(default="stopped", max_length=16)),
                ("interface", models.CharField(blank=True, default="", max_length=128)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="PacketRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("timestamp", models.DateTimeField(db_index=True)),
                ("interface", models.CharField(blank=True, default="", max_length=128)),
                ("src", models.CharField(blank=True, db_index=True, default="", max_length=128)),
                ("dst", models.CharField(blank=True, db_index=True, default="", max_length=128)),
                ("protocol", models.CharField(db_index=True, default="OTHER", max_length=24)),
                ("length", models.PositiveIntegerField(default=0)),
                ("src_port", models.PositiveIntegerField(blank=True, null=True)),
                ("dst_port", models.PositiveIntegerField(blank=True, null=True)),
                ("summary", models.CharField(blank=True, default="", max_length=512)),
                ("layers", models.JSONField(default=list)),
                ("details", models.JSONField(default=dict)),
            ],
            options={"ordering": ["-timestamp"]},
        ),
        migrations.AddIndex(
            model_name="packetrecord",
            index=models.Index(fields=["-timestamp", "protocol"], name="analyzer_pa_timesta_1c7f9a_idx"),
        ),
        migrations.AddIndex(
            model_name="packetrecord",
            index=models.Index(fields=["src", "dst"], name="analyzer_pa_src_4f7d2e_idx"),
        ),
    ]
