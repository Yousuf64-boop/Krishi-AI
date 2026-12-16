from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[('predictor','0001_initial'),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name='DiseaseScan',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('result',models.JSONField()),('created_at',models.DateTimeField(auto_now_add=True,db_index=True)),('owner',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='disease_scans',to=settings.AUTH_USER_MODEL))])]
